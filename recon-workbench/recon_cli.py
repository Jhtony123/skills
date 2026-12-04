# -*- coding: utf-8 -*-
"""对账工作台 skill 版统一 CLI 入口（2026-11-19：零宿主依赖、零本地数据库）。

用法（AI 经 Bash 调用；输出恒为单行/多行 JSON，ok/status/summary/data 归一）：
  python recon_cli.py <子命令> [--参数 值 ...] [--json '{...}']

同步子命令（直接调 actions 同名函数）：
  capability_status / env_status / overview / data_status / db_status / platforms
  precheck_source --platform … --file_paths …        # 数据源秒级预校验（只读表头）
  preview_bill --platform douyin --file_paths "D:\\账单;D:\\微信"
  bill_batches / query_bill_rows / sku_batches / query_job_log
  shops / load_shop_file --file_path … [--version v20261101]
  query_rules / upsert_rule / delete_rule
  bill_pivot_summary --period 2026-10 / sku_pivot_summary --period 2026-10 [--state …]
  verify_batch --period 2026-10 [--stage bill|match|cost|all]   # 一键体检（文件态秒级）
  unmatched_report --period 2026-10 [--categories … --sample_n 5 --export 0]
  issues_report --period 2026-10 [--source_dirs "<原始账单根目录>"]  # 问题汇总两表（固定名覆盖）
  get_settings / save_settings [--results_dir "D:\\财务对账结果"]
  clear_history --confirm yes [--period … --platform … --shop_code …]
  dist_check [--include_git 0]
  job_status / job_cancel                    # 与下方 job/cancel 别名等价

长任务（分离子进程后台跑，立即返回 job_id；用 job 轮询终态）：
  bill      --platform … --period 2026-10 --file_paths "…" [--shop_code … --extra_files '{…}']
  match     (--bill_batch_id … | --period … --platform …) [--shop_code …]
  cost      --period 2026-10 [--cost_file … --bill_batch_id …]
  writeback --period 2026-10 [--dry_run 0]   # 缺省 dry_run=1 预检不写库
  chuanyun  --period 2026-10 [--dry_run 0] [--transport direct|bridge]
            # 缺省 dry_run=1 预检不写氚云（direct 零 HTTP；bridge 走服务端只读预检）
            # bridge=chatmcp 桥接（飞书扫码身份，免本地氚云密钥）
  job       [--id job-…]                     # 不传 id = 最近一次
  jobs      [--limit 10]
  cancel    --id job-…
  run       --stage bill --json '{…}'        # 通用入口（等价 start_recon）
  # 长任务通用 --sync 1：当前进程同步直跑返回终态（宿主回收分离 worker 的环境必用）
  # sku_batches/sku_pivot_summary --state 未匹配成本|已匹配成本|已回传数据库
  # 参数分工：读数/体检/报告类用 --batch_id；阶段定位（match/cost/writeback/chuanyun/汇总）用 --bill_batch_id
  # 店铺名称由店铺映射决定（load_shop_file 维护），--shop_name 传入会被显式提示忽略

纪律：writeback/chuanyun 真实写外部系统必须显式 --dry_run 0 且先经用户确认；
clear_history 必须 --confirm yes。凭据只走环境变量（RECON_ADB_* / RECON_H3_*）；
chuanyun --transport bridge 走飞书扫码身份（前提 yxds-cli auth live_ok）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

#: 长任务子命令 → start_recon stage
_JOB_STAGES = {"bill": "bill", "match": "match", "cost": "cost",
               "writeback": "writeback", "chuanyun": "chuanyun", "run": ""}

#: 同步子命令 → actions 函数名（同名直转）
_SYNC = (
    "capability_status", "env_status", "overview", "data_status", "db_status",
    "platforms", "precheck_source", "preview_bill", "bill_batches", "query_bill_rows", "sku_batches",
    "query_job_log", "shops", "load_shop_file", "query_rules", "upsert_rule",
    "delete_rule", "bill_pivot_summary", "sku_pivot_summary", "get_settings",
    "save_settings", "clear_history", "dist_check", "job_status", "job_cancel",
    "unmatched_report", "verify_batch", "issues_report",
)


def _emit(obj: dict) -> None:
    print(json.dumps(obj, ensure_ascii=False, default=str))


def _params_from_args(args: argparse.Namespace) -> dict:
    """--k v 收集为 dict；--json 提供底层 dict（--k v 覆盖之）。"""
    params: dict = {}
    if args.json:
        try:
            base = json.loads(args.json)
            if isinstance(base, dict):
                params.update(base)
        except ValueError as exc:
            raise SystemExit(json.dumps(
                {"ok": False, "status": "failed", "summary": f"--json 不是合法 JSON：{exc}"},
                ensure_ascii=False))
    for k, v in vars(args).items():
        if k in ("command", "json", "id") or v is None:
            continue
        params[k] = v
    if getattr(args, "id", None):
        params["job_id"] = args.id
    return params


def _job_worker(job_id: str) -> int:
    """分离子进程入口：读 jobs/{id}.json 的 params → run() → 写终态。"""
    from core import localjobs

    rec = localjobs.get_job(job_id)
    params = dict(rec.get("params") or {})

    def progress(pct: int, msg: str) -> None:
        localjobs.update_progress(job_id, pct, msg)

    try:
        import run as engine

        result = engine.run(progress=progress, params=params)
    except Exception as exc:
        # F7：ReconError.detail（分摊差额三元组/硬门差额等诊断）必须透传终态，
        # 否则财务只看到异常字符串、看不到差多少元（2026-11-19 专家审核 P1）。
        detail = getattr(exc, "detail", None)
        result = {"ok": False, "status": "failed",
                  "message": f"{type(exc).__name__}: {exc}"}
        if isinstance(detail, dict):
            result["error_detail"] = detail
    localjobs.finish_job(job_id, result)
    return 0 if result.get("ok") else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="recon_cli", add_help=True)
    parser.add_argument("command", help="子命令（见模块 docstring）")
    parser.add_argument("--json", default="", help="参数 JSON（与 --k v 合并，后者覆盖）")
    parser.add_argument("--id", default="", help="job/cancel 的作业 id")
    # 常用参数显式声明（其余未知参数按 --k v 收集）
    for name in ("stage", "platform", "shop_code", "shop_name", "period", "s_date",
                 "e_date", "file_paths", "extra_files", "export", "bill_batch_id",
                 "cost_file", "include_tax", "lookback_months", "dry_run", "confirm",
                 "keyword", "limit", "state", "rule_kind", "rule_key", "rule_value",
                 "note", "active", "active_only", "file_path", "version",
                 "results_dir", "include_git", "days", "batch_id", "transport", "sync",
                 "source_dirs", "categories", "sample_n"):
        parser.add_argument(f"--{name}", default=None)
    args, unknown = parser.parse_known_args(argv)
    # 未知 --k v 兜底收集（成对出现）
    i = 0
    while i < len(unknown):
        tok = unknown[i]
        if tok.startswith("--"):
            key = tok[2:].replace("-", "_")
            if i + 1 < len(unknown) and not unknown[i + 1].startswith("--"):
                setattr(args, key, unknown[i + 1])
                i += 2
                continue
            setattr(args, key, "1")
        i += 1

    cmd = str(args.command or "").strip().lower()

    if cmd == "_job_worker":
        jid = str(args.id or "").strip()
        if not jid:
            _emit({"ok": False, "summary": "_job_worker 需要 --id"})
            return 2
        return _job_worker(jid)

    import actions

    if cmd in _JOB_STAGES:
        params = _params_from_args(args)
        stage = _JOB_STAGES[cmd] or str(params.pop("stage", "") or "bill")
        res = actions.start_recon(stage=stage, **params)
        _emit(res)
        return 0 if res.get("ok") else 1

    if cmd == "job":
        res = actions.job_status(job_id=args.id or "")
        _emit(res)
        return 0 if res.get("ok") else 1
    if cmd == "jobs":
        from core import localjobs

        rows = localjobs.list_jobs(limit=int(args.limit or 10))
        _emit({"ok": True, "status": "completed",
               "summary": f"本地作业 {len(rows)} 条（新→旧）", "data": {"rows": rows}})
        return 0
    if cmd == "cancel":
        res = actions.job_cancel(job_id=args.id or "")
        _emit(res)
        return 0 if res.get("ok") else 1

    if cmd in _SYNC:
        fn = getattr(actions, cmd)
        params = _params_from_args(args)
        try:
            res = fn(**params)
        except TypeError as exc:
            res = {"ok": False, "status": "failed", "summary": f"参数错误：{exc}"}
        except Exception as exc:
            res = {"ok": False, "status": "failed",
                   "summary": f"{type(exc).__name__}: {exc}"}
        _emit(res)
        return 0 if res.get("ok") else 1

    _emit({"ok": False, "status": "failed",
           "summary": f"未知子命令：{cmd}",
           "data": {"sync": list(_SYNC), "jobs": sorted(_JOB_STAGES),
                    "extra": ["job", "jobs", "cancel"]}})
    return 2


if __name__ == "__main__":
    sys.exit(main())
