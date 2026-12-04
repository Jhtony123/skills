"""skill 版本地作业管理（2026-11-19：替代宿主 extensions.jobs，零宿主依赖）。

长任务（bill/match/cost/writeback/chuanyun）用**分离子进程**跑 run.py 的
run()，进度与终态落 {runtime}/jobs/{job_id}.json（原子替换），父进程立即返回
job_id；`recon job --id …` / actions.job_status 轮询该文件。

为什么子进程而不是线程：CLI 调用方（Bash/会话）随时可能结束，线程会随之被杀；
分离子进程（Windows DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP）独立存活，
与插件版 Job 管理器「后台跑、页面轮询」语义一致。

状态机：running → success/partial/skipped/deferred/failed；
进程消失但状态仍 running → 读取时判 interrupted（不假装成功）。
取消：写 {job_id}.cancel 标记 + terminate 进程树（run.py 的 progress 包装
不识别标记文件，故取消走硬终止；半截批次由重跑覆盖纪律兜底）。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

_TERMINAL = ("success", "partial", "skipped", "deferred", "failed", "interrupted", "cancelled")


def jobs_dir() -> Path:
    from .config import runtime_dir

    d = runtime_dir() / "jobs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _path(job_id: str) -> Path:
    return jobs_dir() / f"{job_id}.json"


def _read(job_id: str) -> dict[str, Any]:
    p = _path(job_id)
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(job_id: str, data: dict[str, Any]) -> None:
    p = _path(job_id)
    fd, tmp = tempfile.mkstemp(prefix=".job-", suffix=".tmp", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1, default=str)
        os.replace(tmp, p)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _pid_alive(pid: int) -> bool:
    if not pid:
        return False
    if os.name == "nt":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            return bool(ok) and code.value == 259  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


def start_job(params: dict[str, Any]) -> dict[str, Any]:
    """启动分离子进程跑 recon_cli._job_worker；返回 {job_id, pid, status}。"""
    skill_root = Path(__file__).resolve().parent.parent
    job_id = f"job-{time.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
    params = dict(params or {})
    params.pop("agent_session_id", None)  # skill 版无宿主会话通知
    rec = {
        "job_id": job_id, "status": "running", "pct": 0, "message": "作业已启动",
        "params": params, "pid": 0, "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    _write(job_id, rec)
    cmd = [sys.executable, str(skill_root / "recon_cli.py"), "_job_worker",
           "--id", job_id]
    # worker 崩溃诊断：stdout/stderr 落 jobs/{id}.log（DEVNULL 会让启动即崩无从查起）
    log_fp = open(jobs_dir() / f"{job_id}.log", "ab")
    kwargs: dict[str, Any] = {
        "cwd": str(skill_root),
        "stdin": subprocess.DEVNULL,
        "stdout": log_fp,
        "stderr": subprocess.STDOUT,
        "env": {**os.environ, "RECON_JOB_ID": job_id},
    }
    if os.name == "nt":
        kwargs["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    try:
        proc = subprocess.Popen(cmd, **kwargs)
    finally:
        log_fp.close()  # 子进程已继承句柄，父进程侧关闭
    rec["pid"] = int(proc.pid)
    rec["log_file"] = str(jobs_dir() / f"{job_id}.log")
    _write(job_id, rec)
    return {"job_id": job_id, "pid": int(proc.pid), "status": "running"}


def get_job(job_id: str) -> dict[str, Any]:
    """读作业状态；running 但进程已死 → interrupted（如实报告，不假装成功）。"""
    rec = _read(str(job_id or "").strip())
    if not rec:
        return {}
    if rec.get("status") == "running" and not _pid_alive(int(rec.get("pid") or 0)):
        # 给 worker 一点落盘宽限：刚启动/刚结束时文件可能还没更新
        updated = str(rec.get("updated_at") or "")
        try:
            age = time.time() - time.mktime(time.strptime(updated, "%Y-%m-%d %H:%M:%S"))
        except (ValueError, OverflowError):
            age = 999
        if age > 10:
            rec["status"] = "interrupted"
            rec["message"] = "作业进程已退出但未写终态（可能被终止/崩溃）；请检查产物或重跑"
            _write(rec["job_id"], rec)
    return rec


def list_jobs(limit: int = 10) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p in sorted(jobs_dir().glob("job-*.json"), reverse=True):
        rec = _read(p.stem)
        if rec:
            out.append(rec)
        if limit and len(out) >= int(limit):
            break
    return out


def update_progress(job_id: str, pct: int, message: str) -> None:
    """worker 侧进度回调：合并写状态文件（失败忽略，不影响主流程）。"""
    rec = _read(job_id)
    if not rec:
        rec = {"job_id": job_id, "status": "running", "params": {}}
    rec.update({"pct": int(pct), "message": str(message)[:500],
                "updated_at": time.strftime("%Y-%m-%d %H:%M:%S")})
    try:
        _write(job_id, rec)
    except OSError:
        pass


def finish_job(job_id: str, result: dict[str, Any]) -> None:
    """worker 侧终态：run() 返回字典整体并入状态文件。"""
    rec = _read(job_id) or {"job_id": job_id, "params": {}}
    status = str(result.get("status") or ("success" if result.get("ok") else "failed"))
    rec.update({
        "status": status,
        "pct": 100,
        "message": str(result.get("message") or "")[:500],
        "result": result,
        "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    })
    _write(job_id, rec)


def cancel_job(job_id: str) -> dict[str, Any]:
    """取消作业：terminate 进程（Windows 用 taskkill /T 杀树）+ 标 cancelled。"""
    rec = get_job(job_id)
    if not rec:
        return {"ok": False, "message": f"未找到作业 {job_id}"}
    if rec.get("status") in _TERMINAL:
        return {"ok": True, "message": f"作业已是终态 {rec['status']}，无需取消", "status": rec["status"]}
    pid = int(rec.get("pid") or 0)
    if pid and _pid_alive(pid):
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                               capture_output=True, timeout=15)
            else:
                os.kill(pid, 15)
        except Exception:
            pass
    rec.update({"status": "cancelled", "message": "用户取消（进程已终止；半截批次重跑覆盖）",
                "updated_at": time.strftime("%Y-%m-%d %H:%M:%S")})
    _write(job_id, rec)
    return {"ok": True, "message": "已取消", "status": "cancelled"}
