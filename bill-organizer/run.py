"""bill-organizer Job 入口（仅 bill 阶段）。

约定：run(*, progress, params=None, ctx=None) -> dict
params: stage(仅 bill) / platform / shop_code / shop_name / period / s_date / e_date /
        file_paths / extra_files / export / batch_id
--sync 1 由 actions.start_recon 层处理；run() 本身不消费 sync。
失败一律返回 ok=False + 可读 message + error_detail，绝不 exit()。
"""
from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any, Callable

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def _progress_wrapper(progress):
    def fn(pct: int, msg: str) -> None:
        try:
            progress(int(pct), str(msg))
        except Exception:
            name = type(progress).__name__
            if "Cancel" in name:
                raise
    return fn


def run(*, progress: Callable[[int, str], None],
        params: dict[str, Any] | None = None,
        ctx: dict[str, Any] | None = None, **kwargs: Any) -> dict[str, Any]:
    params = {**(params or {}), **kwargs}
    _ = ctx
    prog = _progress_wrapper(progress)
    stage = str(params.get("stage") or "bill").strip().lower()
    t0 = time.time()
    try:
        from core import joblog, pipeline
    except Exception as exc:
        return {"ok": False, "status": "failed",
                "message": f"引擎加载失败：{type(exc).__name__}: {exc}"}

    if stage != "bill":
        return {"ok": False, "status": "failed",
                "message": f"未知阶段：{stage}（本技能仅支持 bill 账单整理）"}

    try:
        res = pipeline.run_bill(
            platform=str(params.get("platform") or ""),
            shop_code=str(params.get("shop_code") or ""),
            shop_name=str(params.get("shop_name") or ""),
            period=str(params.get("period") or ""),
            s_date=str(params.get("s_date") or ""),
            e_date=str(params.get("e_date") or ""),
            file_paths=pipeline._as_list(params.get("file_paths")),
            extra_files=pipeline._as_file_map(params.get("extra_files")),
            batch_id=str(params.get("batch_id") or ""),
            export=str(params.get("export", "1")) not in ("0", "false", "False"),
            progress=prog,
        )
    except Exception as exc:
        exc_name = type(exc).__name__
        message = str(getattr(exc, "message", "") or exc)[:500]
        detail = getattr(exc, "detail", None)
        prog(100, f"执行失败：{message}")
        try:
            joblog.save_job_log(
                str(params.get("batch_id") or f"failed-{int(t0)}"),
                stage=stage, status="failed",
                platform=str(params.get("platform") or ""),
                shop_code=str(params.get("shop_code") or ""),
                period=str(params.get("period") or ""),
                message=f"{exc_name}: {message}", duration_sec=time.time() - t0,
            )
        except Exception:
            pass
        return {"ok": False, "status": "failed",
                "message": f"{exc_name}: {message}",
                "error_detail": detail if isinstance(detail, dict) else {},
                "duration_sec": round(time.time() - t0, 2)}

    data = dict(res.data or {})
    out = {
        "ok": res.status not in ("failed",),
        "status": res.status,
        "message": res.message,
        "row_count": int(data.get("bill_rows") or 0),
        "stage": res.stage,
        "batch_id": res.batch_id,
        "data": data,
        "duration_sec": round(time.time() - t0, 2),
    }
    return out
