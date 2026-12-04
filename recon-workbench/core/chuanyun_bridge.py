# -*- coding: utf-8 -*-
"""氚云桥接 transport（2026-11-20 二期接线）：经 chatmcp corp-data 异步任务体系推送。

链路：本地 build_payload → corp-data CLI task submit（h3yun_tool_invoke）→
服务端 H3_chuanyun recon 分支（飞书身份 RBAC + 服务端密钥/SchemaCode + 幂等台账 +
金额勾稽硬校验）→ task get 终态 → ack → 本地 manifest 更新。

与直连（core/chuanyun.push_biz_object）的差异：
  · 本地**零氚云凭据**：不需要 RECON_H3_*；身份走 corp-data 飞书换票 JWT；
  · 主数据经 h3yun_recon_query_master_data 取（服务端白名单），转成与
    fetch_master_data 同构的 DataFrame dict，build_payload 复用不改；
  · 幂等键 = cy-{账期}-{批次目录名}-{文件名}（ASCII 安全化）：同键重放不重复建单；
  · 错误语义对齐服务端：business=确定失败可重试；indeterminate/pending=结果未知
    **禁止自动重推**，须人工核对（h3yun_recon_push_status / 氚云侧）。

纪律（沿 yxds-cli 硬规则）：只调 CLI（python -m corp_data_cli），禁手写 HTTP；
业务前 auth status live 验真（ok=true 且 live_verified=true），失败抛可读错误
引导扫码，绝不静默降级直连。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pandas as pd

from .config import runtime_dir
from .errors import ChuanyunError, ReconError

#: corp-data CLI 模块名（Windows 硬规则：python -m，不用 .exe 短名）
CLI_MODULE = "corp_data_cli"
TASK_TYPE = "h3yun_tool_invoke"
TOOL_QUERY_MASTER = "h3yun_recon_query_master_data"
TOOL_PUSH = "h3yun_recon_push_shop_bill"
TOOL_PUSH_STATUS = "h3yun_recon_push_status"

#: 轮询参数：间隔 3s，单任务最长 300s（推送含服务端 5s 限流与氚云响应）
POLL_INTERVAL_SEC = 3.0
POLL_TIMEOUT_SEC = 300.0
_CLI_TIMEOUT_SEC = 120

_TERMINAL = {"completed", "failed", "cancelled", "acked"}


def _run_cli(args: list[str], *, timeout: float = _CLI_TIMEOUT_SEC) -> dict:
    """调 corp-data CLI 并解析 stdout JSON。失败抛 ChuanyunError（可读原因）。"""
    cmd = [sys.executable, "-m", CLI_MODULE, *args]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)
    except FileNotFoundError as exc:
        raise ChuanyunError(
            "corp-data CLI 不可用：未找到 python -m corp_data_cli",
            detail={"hint": "先安装 yxds-cli（pip install corp-skill-installer && "
                            "corp-skill install yxds-cli），或改用 --transport direct"},
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise ChuanyunError(f"corp-data CLI 超时（{timeout:.0f}s）：{' '.join(args[:3])}") from exc
    out = (proc.stdout or "").strip()
    if not out:
        raise ChuanyunError(
            f"corp-data CLI 无输出（exit={proc.returncode}）",
            detail={"stderr": (proc.stderr or "")[-400:]},
        )
    try:
        data = json.loads(out)
    except json.JSONDecodeError as exc:
        raise ChuanyunError(
            "corp-data CLI 输出不是 JSON",
            detail={"stdout_head": out[:300], "stderr": (proc.stderr or "")[-200:]},
        ) from exc
    if not isinstance(data, dict):
        raise ChuanyunError("corp-data CLI 返回非对象", detail={"head": out[:200]})
    return data


def ensure_auth() -> dict:
    """业务前硬门禁：auth status 服务端 live 验真。失败抛错引导扫码，禁止先 submit。"""
    data = _run_cli(["auth", "status"])
    if data.get("ok") is True and data.get("live_verified") is True:
        return data
    state = str(data.get("auth_state") or "unknown")
    raise ChuanyunError(
        f"corp-data 授权未通过（auth_state={state}），桥接推送已停止",
        detail={"next_action": data.get("next_action") or
                "python -m corp_data_cli auth login --no-wait --json → 扫码 → "
                "--device-code 换票 → auth status 复核 live_ok",
                "hint": "桥接模式身份=飞书扫码 JWT（约12h）；勿以本地缓存未过期冒充有效"},
    )


def _scope_id(period: str) -> str:
    return f"recon_cy_{str(period or '').strip().replace('-', '_')}"


def _submit_and_wait(tool_name: str, arguments: dict, *, period: str,
                     idempotency_key: str = "") -> dict:
    """task submit → 轮询 task get 至终态 → 返回服务端 result（含 payload=工具原返回）。

    args 走 --args-file（payload 可能很大，避免命令行引号/长度坑）。
    落盘 runtime/bridge_args/（临时文件，提交后删除）。
    """
    scope = _scope_id(period)
    args_dir = runtime_dir() / "bridge_args"
    args_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", idempotency_key or tool_name)[:80]
    args_file = args_dir / f"{stamp}_{safe}.json"
    payload = {"tool_name": tool_name, "arguments": arguments}
    args_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    try:
        sub = _run_cli(["task", "submit", "--type", TASK_TYPE,
                        "--args-file", str(args_file), "--scope-id", scope])
    finally:
        try:
            args_file.unlink()
        except OSError:
            pass
    if sub.get("ok") is not True:
        raise ChuanyunError(
            f"桥接任务提交失败：{sub.get('error') or sub.get('message') or sub.get('error_code') or '未知'}",
            detail={"tool": tool_name, "response_head": str(sub)[:400]},
        )
    task_id = str(sub.get("task_id") or "").strip()
    if not task_id:
        raise ChuanyunError("桥接任务提交成功但无 task_id", detail={"response_head": str(sub)[:300]})

    deadline = time.monotonic() + POLL_TIMEOUT_SEC
    last: dict = {}
    while time.monotonic() < deadline:
        last = _run_cli(["task", "get", task_id, "--scope-id", scope])
        task = last.get("task") if isinstance(last.get("task"), dict) else last
        status = str(task.get("status") or last.get("status") or "").strip().lower()
        if status in _TERMINAL:
            result = task.get("result") if isinstance(task.get("result"), dict) else {}
            if status in ("completed", "acked"):
                return {"task_id": task_id, "status": status, "result": result}
            # failed/cancelled：result.payload 里可能有工具级 decision（pending/conflict 等）
            return {"task_id": task_id, "status": status, "result": result,
                    "error": str(task.get("error") or last.get("error") or "")}
        time.sleep(POLL_INTERVAL_SEC)
    # 轮询超时 ≠ 推送失败：服务端任务仍在跑，结果未知 → indeterminate 语义
    raise ChuanyunError(
        f"桥接任务轮询超时（{POLL_TIMEOUT_SEC:.0f}s），结果未知：task_id={task_id}",
        detail={"error_kind": "indeterminate", "scope_id": scope,
                "hint": "勿自动重推；稍后用 task get 或 h3yun_recon_push_status 核对终态"},
    )


def _ack(task_id: str, *, period: str) -> None:
    """终态确认后 ack（失败不阻断主流程，仅留痕）。"""
    try:
        _run_cli(["task", "ack", task_id, "--scope-id", _scope_id(period)])
    except ReconError:
        pass


def _tool_payload(result: dict) -> dict:
    """从 task result 提取工具原返回（completed: result.payload；failed: result.payload 或顶层）。"""
    r = result.get("result") or {}
    p = r.get("payload")
    return p if isinstance(p, dict) else r


def fetch_master_data_bridge(*, period: str) -> dict[str, pd.DataFrame]:
    """经桥接取五张主数据表 → 与 core.chuanyun.fetch_master_data 同构的 DataFrame dict。

    服务端已完成启用/账户性质过滤与 ObjectId 保留；这里只做列名对齐
    （服务端返回中文业务列 + ObjectId，与直连 rename 后一致）。
    """
    ensure_auth()
    res = _submit_and_wait(TOOL_QUERY_MASTER, {"form_keys": "", "limit": 2000},
                           period=period, idempotency_key="master")
    if res["status"] not in ("completed", "acked"):
        raise ChuanyunError(
            f"桥接主数据查询失败：{res.get('error') or _tool_payload(res).get('message') or '未知'}",
            detail={"task_id": res["task_id"]},
        )
    body = _tool_payload(res)
    if body.get("success") is not True:
        raise ChuanyunError(f"桥接主数据查询失败：{body.get('message') or '未知'}",
                            detail={"rejected": body.get("rejected_form_keys")})
    forms = body.get("forms") or {}
    out: dict[str, pd.DataFrame] = {}
    for key, form in forms.items():
        if not isinstance(form, dict) or form.get("success") is not True:
            raise ChuanyunError(
                f"桥接主数据表单 {key} 取数失败：{(form or {}).get('message') or '未知'}")
        rows = form.get("rows") or []
        df = pd.DataFrame(rows)
        if df.empty:
            df = pd.DataFrame(columns=["ObjectId"])
        out[key] = df
    _ack(res["task_id"], period=period)
    return out


def make_idempotency_key(period: str, batch_dir_name: str, file_name: str) -> str:
    """cy-{账期}-{批次目录}-{文件名} → ASCII 安全化（服务端键字符集 [A-Za-z0-9-_.] ≤200）。

    中文部分转拼音不做——用稳定哈希后缀保唯一性，可读前缀保留账期与扩展名。
    """
    raw = f"cy-{period}-{batch_dir_name}-{file_name}"
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", raw)
    if safe != raw:
        import hashlib

        digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]
        safe = f"{safe[:150]}_{digest}"
    return safe[:200]


def push_via_bridge(params: dict, *, period: str, idempotency_key: str,
                    dry_run: bool = True, file_name: str = "") -> dict:
    """经桥接推送一个文件（params=build_payload 产物，含 ActionName/SchemaCode/BizObject）。

    返回与直连 push_biz_object 可比的 dict，另带桥接语义字段：
      success / message / decision / error_kind / task_id / replayed。
    SchemaCode 由服务端白名单固定——这里剥掉 params 外壳只传 BizObject，
    客户端不向服务端透传表单编码。
    """
    ensure_auth()
    biz_raw = params.get("BizObject")
    biz = json.loads(biz_raw) if isinstance(biz_raw, str) else biz_raw
    if not isinstance(biz, dict) or not biz:
        raise ChuanyunError("桥接推送缺少 BizObject（build_payload 产物异常）")
    arguments: dict[str, Any] = {
        "biz_object": biz,
        "idempotency_key": idempotency_key,
        "dry_run": bool(dry_run),
        "period": period,
        "file_name": file_name,
    }
    res = _submit_and_wait(TOOL_PUSH, arguments, period=period,
                           idempotency_key=idempotency_key)
    body = _tool_payload(res)
    decision = str(body.get("decision") or "")
    ok = res["status"] in ("completed", "acked") and body.get("success") is True
    out = {
        "success": ok,
        "message": str(body.get("message") or res.get("error") or ""),
        "decision": decision,
        "task_id": res["task_id"],
        "replayed": bool(body.get("replayed")),
        "validation": body.get("validation") or {},
        "push_result": body.get("push_result"),
    }
    if not ok:
        # pending/conflict/indeterminate → 结果未知或须人工，禁止当普通失败自动重试
        if decision in ("pending", "conflict") or body.get("error_kind") == "indeterminate":
            out["error_kind"] = "indeterminate" if decision == "pending" else decision
        elif res["status"] in ("failed", "cancelled") and not decision:
            # 任务级失败（RBAC 拒绝/网络等）：未到氚云，确定失败
            out["error_kind"] = "business"
    if res["status"] in ("completed", "acked"):
        _ack(res["task_id"], period=period)
    return out


def push_status_bridge(idempotency_key: str, *, period: str) -> dict:
    """查服务端幂等台账（断线重连核对）。返回 {found, record}。"""
    ensure_auth()
    res = _submit_and_wait(TOOL_PUSH_STATUS, {"idempotency_key": idempotency_key},
                           period=period, idempotency_key=f"status_{idempotency_key}"[:80])
    body = _tool_payload(res)
    if res["status"] in ("completed", "acked"):
        _ack(res["task_id"], period=period)
    return {"found": bool(body.get("found")), "record": body.get("record"),
            "message": body.get("message"), "task_id": res["task_id"]}