"""recon-workbench — CLI action 实现（recon_cli.py 同名直转）。

【2026-11-14 方案改版】只做影刀现有能力：
  · 账单整理     —— 可用（结果落文件，不入数据库）
  · SKU 对账     —— 可用（2026-11-17 启用，2026-11-18 入口接线补齐）
  · 成本匹配     —— 可用（2026-11-18 启用，SKU 对账下游，成功后迁移 已匹配成本/）
  · 数据库回传   —— 可用（2026-11-18 启用，缺省 dry-run 预检不写库；
                   真实落库须显式 dry_run=0 且经用户确认）
  · 氚云对接     —— 可用（2026-11-18 启用，缺省 dry-run 预检零 HTTP 不推送；
                   真实推送须显式 dry_run=0 且经用户确认）

因此本文件**不再有** query_match_detail / unmatched_summary / query_pivot /
cost_summary / query_writeback / load_cost_file 这些工具（对应表已退役，
查询走文件态批次工具 bill_batches/sku_batches/query_bill_rows + 底稿）。
改版前库表版编排未随 skill 分发（见插件仓库 git 历史 core/pipeline_dormant.py，仅历史口径参考）。

所有 action 返回归一结构：{ok, status, summary, data}；大结果只回摘要 + 分页读取入口。
财务口径纪律写在本技能根 SKILL.md 与 references/*-methodology.md，主脑按那里执行。
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_PLUGIN_DIR = Path(__file__).resolve().parent
if str(_PLUGIN_DIR) not in sys.path:
    sys.path.insert(0, str(_PLUGIN_DIR))

from core import artifacts, db, joblog, pipeline, repo, rules_store, summaries  # noqa: E402
from core.errors import ReconError  # noqa: E402
from core.pipeline import _as_file_map, _as_list  # noqa: E402
from core.platforms.registry import list_platforms, parse_platform  # noqa: E402

#: 真实可跑的阶段；其余为占位暂缓
ACTIVE_STAGES = pipeline.ACTIVE_STAGES
DEFERRED_STAGES = pipeline.DEFERRED_STAGES


def _ok(summary: str, data: Any = None, **extra) -> dict:
    """归一出口。

    注意：Runtime Kit 的 normalize_action_result 要求 data 必须是 dict，
    传 list 会被静默丢成 {}。所以列表一律包成 {"rows": [...]}。
    """
    if data is None:
        payload: dict = {}
    elif isinstance(data, dict):
        payload = data
    else:
        payload = {"rows": data}
    out = {"ok": True, "status": "completed", "summary": summary, "data": payload}
    out.update(extra)
    return out


def _fail(message: str, **extra) -> dict:
    out = {"ok": False, "status": "failed", "summary": message,
           "error": {"code": "recon_error", "message": message}}
    out.update(extra)
    return out


def _deferred(stage: str) -> dict:
    """占位能力的归一终态：ok=True + status=deferred，绝不假装成功也不报系统错。"""
    res = pipeline.deferred_result(stage)
    return {
        "ok": True,
        "status": "deferred",
        "summary": res.message,
        "data": dict(res.data or {}),
    }


def _int(value: Any, default: int) -> int:
    try:
        n = int(str(value).strip())
        return n if n > 0 else default
    except (TypeError, ValueError):
        return default


# ------------------------------------------------------------------ 状态与概览


def dist_check(include_git: Any = "1", **_) -> dict:
    """分发前安全自检（2026-11-18，凭据防泄露机制；只读，不改文件不连库不发HTTP）。

    扫描插件目录工作区 + git 全历史：本机真实凭据值是否出现在文件里、
    硬编码口令样赋值、PEM 私钥、混入的运行时文件（settings/plugin.db/结果/日志）。
    返回 verdict（safe/caution/blocked）+ findings（文件+行号，秘密打码）+
    打包排除清单 + 凭据存储架构说明。分享插件给其他用户前先调它。
    """
    from core import distcheck

    try:
        data = distcheck.dist_check(
            include_git=str(include_git or "1") not in ("0", "false", "False"))
    except Exception as exc:
        return _fail(f"分发安全自检失败：{type(exc).__name__}: {exc}")
    v = data["verdict"]
    n_ws = len(data["workspace"]["findings"])
    n_git = len(data["git_history"].get("findings") or [])
    n_rt = len(data["workspace"]["runtime_files_in_plugin_dir"])
    summary = {
        "safe": f"分发安全自检通过：工作区与 git 历史均无凭据命中，插件目录无运行时文件，可分享",
        "caution": f"可分享但须按排除清单打包：插件目录混入 {n_rt} 个运行时文件/残留（非凭据）",
        "blocked": f"禁止直接分享：发现凭据/私钥命中（工作区 {n_ws} / git历史 {n_git}），先清理 findings 所列文件",
    }[v]
    return _ok(summary, data)


def env_status(**_) -> dict:
    """skill 运行环境自检（分发用户入口；只读，不连库不发HTTP不安装）。

    返回逐包安装状态/版本（required/conditional/optional 三层）、六能力就绪矩阵、
    缺失包 venv_install 安装指引、ADB/氚云凭据就绪状态（不暴露口令）。
    缺依赖时让 AI 按 install_guidance 调宿主 venv_install 安装到 sidecar 运行时。
    """
    from core import envcheck

    try:
        data = envcheck.env_status()
    except Exception as exc:
        return _fail(f"环境自检失败：{type(exc).__name__}: {exc}")
    miss = data.get("missing") or {}
    n_miss = sum(len(v) for v in miss.values())
    if data["overall"] == "ok":
        summary = "运行环境就绪：全部依赖已安装"
    elif data["overall"] == "error":
        summary = (f"核心依赖缺失：{', '.join(miss.get('required') or [])}，"
                   "插件不可用，请按 install_guidance 调 venv_install 安装")
    else:
        parts = []
        if miss.get("conditional"):
            parts.append(f"条件依赖缺失 {', '.join(miss['conditional'])}（对应功能真实路径不可用，dry-run 不受影响）")
        if miss.get("optional"):
            parts.append(f"可选加速缺失 {', '.join(miss['optional'])}（自动回落，功能不受影响）")
        summary = "核心依赖已齐；" + "；".join(parts)
    return _ok(summary, data)


def capability_status(**_) -> dict:
    """五个能力的开放状态（五能力全可用；回传/氚云缺省 dry-run 预检）。"""
    rows = pipeline.capability_status()
    active = [r["name"] for r in rows if r["status"] == "active"]
    deferred = [r["name"] for r in rows if r["status"] != "active"]
    summary = f"可用：{'、'.join(active)}"
    if deferred:
        summary += f"；暂缓：{'、'.join(deferred)}"
    summary += "（回传与氚云缺省 dry-run 预检，不写外部系统）"
    return _ok(
        summary,
        {"rows": rows, "active": active, "deferred": deferred,
         "note": pipeline.DEFERRED_NOTE},
    )


def overview(days: Any = 90, **_) -> dict:
    """对账总览：账单整理覆盖、最近批次、店铺映射与规则条数。

    总览不做跨批次「匹配率/未匹配差异」聚合（防重跑叠加误读）；
    SKU/成本结果按批次下钻（sku_batches + 底稿）。
    """
    try:
        data = repo.overview(_int(days, 90))
    except Exception as exc:
        return _fail(f"读取总览失败：{type(exc).__name__}: {exc}")

    totals = data.get("totals") or {}
    latest = data.get("latest_job") or {}
    parts = [
        f"账单批次 {totals.get('bill_batches', 0)}",
        f"账单行 {totals.get('bill_rows', 0)}",
        f"店铺映射 {totals.get('shop_map', 0)} 家",
        f"规则 {totals.get('rules', 0)} 条",
    ]
    if latest:
        parts.append(
            f"最近批次 {latest.get('batch_id', '')}"
            f"（{latest.get('platform', '')}/{latest.get('shop_code', '')}/{latest.get('period', '')}："
            f"{latest.get('status', '')}）"
        )
    parts.append("SKU对账/成本匹配/数据库回传/氚云对接（回传与氚云缺省 dry-run 预检）可用")
    return _ok("；".join(parts), data)


def data_status(**_) -> dict:
    """数据态：skill 版零本地数据库；店铺映射/账单批次/规则/作业留痕全部文件态。"""
    try:
        return _ok("数据态已读取", repo.data_status())
    except Exception as exc:
        return _fail(f"读取数据态失败：{type(exc).__name__}: {exc}")


def db_status(**_) -> dict:
    """巨益数据库凭据状态（不暴露口令）。

    账单整理**不连数据库**；ADB 仅 SKU 对账取数与回传真实落库需要（均已启用）。
    凭据未配置 / 连不上都属于「需要用户处理的引导态」，不是系统失败：
    action 层一律返回 ok=True，连通性放在 data.ok 里——未连通是引导态不是故障。
    """
    try:
        res = db.test_connection()
    except Exception as exc:
        return _ok(f"数据库探测异常：{type(exc).__name__}: {exc}",
                   {"ok": False, "stage": "probe_error", "message": str(exc)[:300],
                    "needed_by": "SKU对账取数 / 数据库回传真实落库（回传缺省 dry-run 不连库）"})
    ready = bool(res.get("ok"))
    msg = res.get("message") or res.get("hint") or ("已连接" if ready else "未就绪")
    res = dict(res)
    res["needed_by"] = "SKU对账取数 / 数据库回传真实落库（账单整理不需要数据库；回传缺省 dry-run 不连库）"
    return _ok(str(msg), res)


# ------------------------------------------------------------------ 平台与规则


def platforms(**_) -> dict:
    """已接入平台清单与各自需要的附加数据源。"""
    rows = list_platforms()
    return _ok(f"已接入 {len(rows)} 个平台", rows)


def query_rules(platform: Any = "", active_only: Any = "1", limit: Any = 500, **_) -> dict:
    """查询平台解析规则（数据源为 rules/{platform}.json，不在数据库）。"""
    plat = parse_platform(str(platform or ""))
    rows = rules_store.query_rules(
        plat, active_only=str(active_only) not in ("0", "false", "False"),
        limit=_int(limit, 500))
    return _ok(f"{plat or '全部平台'}：{len(rows)} 条规则（文件态）",
               {"rows": rows, "rules_dir": str(rules_store.rules_dir())})


def upsert_rule(platform: Any = "", rule_kind: Any = "", rule_key: Any = "",
                rule_value: Any = "", note: Any = "", active: Any = "1", **_) -> dict:
    """新增/修改一条平台解析规则（如 biz_code: 0010001 → 货款），写入规则文件。"""
    plat = parse_platform(str(platform or ""))
    kind = str(rule_kind or "").strip()
    key = str(rule_key or "").strip()
    if not plat or not kind or not key:
        return _fail("platform / rule_kind / rule_key 均必填")
    if kind not in rules_store.VALID_RULE_KINDS:
        return _fail(
            f"rule_kind 非法：{kind}"
            f"（可选 {'/'.join(rules_store.VALID_RULE_KINDS)}）")
    try:
        rules_store.upsert_rule(plat, kind, key, str(rule_value or ""), note=str(note or ""),
                                active=str(active) not in ("0", "false", "False"))
    except ReconError as exc:
        return _fail(exc.message, data=exc.detail)
    except Exception as exc:
        return _fail(f"写入规则失败：{type(exc).__name__}: {exc}")
    return _ok(f"规则已保存到文件：{plat}/{kind}/{key} = {rule_value}",
               {"rule_file": str(rules_store._path(plat))})  # noqa: SLF001


def delete_rule(platform: Any = "", rule_kind: Any = "", rule_key: Any = "", **_) -> dict:
    """停用一条规则（置 active=0，保留条目便于追溯）。"""
    plat = parse_platform(str(platform or ""))
    kind = str(rule_kind or "").strip()
    key = str(rule_key or "").strip()
    if not plat or not kind or not key:
        return _fail("platform / rule_kind / rule_key 均必填")
    try:
        rules_store.delete_rule(plat, kind, key)
    except ReconError as exc:
        return _fail(exc.message, data=exc.detail)
    except Exception as exc:
        return _fail(f"停用规则失败：{type(exc).__name__}: {exc}")
    return _ok(f"规则已停用：{plat}/{kind}/{key}")


# ------------------------------------------------------------------ 执行


def start_recon(stage: Any = "bill", platform: Any = "", shop_code: Any = "",
                period: Any = "", s_date: Any = "", e_date: Any = "",
                file_paths: Any = "", extra_files: Any = "", export: Any = "1",
                agent_session_id: Any = "", bill_batch_id: Any = "",
                cost_file: Any = "", include_tax: Any = "0",
                lookback_months: Any = "", dry_run: Any = "1",
                sync: Any = "0", transport: Any = "direct",
                shop_name: Any = "", **_) -> dict:
    """触发对账作业（异步 Job；--sync 1 同步直跑）。2026-11-18 cost-match spec C5：按 stage 分发。

    sync=1（2026-11-20 workbuddy 分发反馈）：宿主沙箱会回收分离子进程（job 恒
    interrupted）时，改为当前进程同步执行引擎并直接返回终态结果，不起 worker。
    批量驱动脚本逐店调用时推荐 sync=1（失败不中断由驱动层控制）。

    stage=bill  账单整理（platform/period/file_paths 必填）；
    stage=match SKU 对账（bill_batch_id 或 period+platform+shop_code 定位账单批次）；
    stage=cost  成本匹配（period 必填；cost_file 缺省查 结果根/{YYYY-MM}/物料成本_YYYYMM.xlsx）；
    stage=writeback 数据库回传（period 必填；dry_run 缺省 1=预检不写库，
                    真实落库须显式 dry_run=0 且经用户确认）；
    stage=chuanyun 氚云对接（period 必填；dry_run 缺省 1=预检零 HTTP，
                    真实推送须显式 dry_run=0 且经用户确认）；
    full 仍占位暂缓（status=deferred）。
    """
    st = str(stage or "bill").strip().lower()
    # --shop_name 显式拒绝优于静默吞参（2026-11-20 终审 P1）：店铺名称由店铺映射
    # 决定（load_shop_file 维护，基准口径），传入值忽略但必须可见提示。
    _name_note = ("。注意：--shop_name 传入值已忽略——店铺名称由店铺映射决定，"
                  "用 load_shop_file 维护") if str(shop_name or "").strip() else ""
    if st in DEFERRED_STAGES and st not in ACTIVE_STAGES:
        return _deferred(st)
    if st not in ACTIVE_STAGES:
        return _fail(
            f"stage 非法：{st}（当前仅支持 {'/'.join(ACTIVE_STAGES)}；"
            f"{'/'.join(DEFERRED_STAGES)} 暂缓开放）")

    plat = parse_platform(str(platform or "")) if str(platform or "").strip() else ""
    params: dict[str, Any] = {"stage": st}

    if st == "bill":
        if not plat:
            return _fail("platform 必填（如 taobao / douyin / jd / pdd）")
        if not (str(period or "").strip() or str(s_date or "").strip()):
            return _fail("period 或 s_date/e_date 至少提供一组")
        files = _as_list(file_paths)
        if not files:
            # 无账单文件就不该启动作业：旧版会起一个必失败的 Job，
            # 在「作业与日志」里留一条红色失败记录，看起来像插件坏了。
            return _fail("file_paths 必填（账单目录或文件，分号分隔）；"
                         "只想验证映射请用 preview_bill（不落盘）")
        params.update({
            "platform": plat,
            "shop_code": str(shop_code or ""),
            # 店铺名称留空 → pipeline 查店铺映射取氚云名称（基准 Excel 同口径）
            "shop_name": "",
            "period": str(period or ""),
            "s_date": str(s_date or ""),
            "e_date": str(e_date or ""),
            "file_paths": files,
            "extra_files": _as_file_map(extra_files),
            "export": str(export if export != "" else "1"),
        })
    elif st == "match":
        if not (str(bill_batch_id or "").strip()
                or (str(period or "").strip() and plat)):
            return _fail("match 需要 bill_batch_id，或 period+platform（+shop_code）定位账单整理批次")
        params.update({
            "platform": plat, "shop_code": str(shop_code or ""),
            "period": str(period or ""), "s_date": str(s_date or ""),
            "e_date": str(e_date or ""),
            "bill_batch_id": str(bill_batch_id or ""),
            "export": str(export if export != "" else "1"),
        })
        if str(lookback_months or "").strip():
            params["lookback_months"] = str(lookback_months).strip()
    elif st == "cost":
        if not str(period or "").strip():
            return _fail("cost 需要 period（YYYY-MM）")
        params.update({
            "period": str(period).strip(),
            "cost_file": str(cost_file or ""),
            "bill_batch_id": str(bill_batch_id or ""),
            "platform": plat, "shop_code": str(shop_code or ""),
            "include_tax": str(include_tax or "0"),
        })
    elif st == "writeback":
        if not str(period or "").strip():
            return _fail("writeback 需要 period（YYYY-MM）")
        params.update({
            "period": str(period).strip(),
            "bill_batch_id": str(bill_batch_id or ""),
            "platform": plat, "shop_code": str(shop_code or ""),
            "s_date": str(s_date or ""), "e_date": str(e_date or ""),
            # 缺省 dry-run 预检：只统计+SQL预览，不连库不写库（2026-11-18 用户决策）
            "dry_run": "0" if str(dry_run or "1").strip() in ("0", "false", "False") else "1",
        })
    elif st == "chuanyun":
        if not str(period or "").strip():
            return _fail("chuanyun 需要 period（YYYY-MM）")
        _tp = str(transport or "direct").strip().lower()
        if _tp not in ("direct", "bridge"):
            return _fail(f"transport 仅支持 direct/bridge，收到：{_tp!r}")
        params.update({
            "period": str(period).strip(),
            "bill_batch_id": str(bill_batch_id or ""),
            "platform": plat, "shop_code": str(shop_code or ""),
            # 缺省 dry-run 预检（2026-11-18 用户决策）；transport=bridge 经 chatmcp
            # 异步任务体系（2026-11-20 二期），本地零氚云凭据
            "dry_run": "0" if str(dry_run or "1").strip() in ("0", "false", "False") else "1",
            "transport": _tp,
        })

    if str(agent_session_id or "").strip():
        params["agent_session_id"] = str(agent_session_id).strip()

    # --sync 1：当前进程同步直跑（2026-11-20 workbuddy 分发反馈：宿主沙箱回收
    # 分离子进程 → job 恒 interrupted）。不起 worker，直接返回终态结果。
    if str(sync or "0").strip() in ("1", "true", "True", "yes"):
        try:
            import run as engine

            result = engine.run(progress=lambda pct, msg: None, params=params)
        except Exception as exc:
            detail = getattr(exc, "detail", None)
            data: dict[str, Any] = {"sync": True,
                                    "message": f"{type(exc).__name__}: {exc}"}
            if isinstance(detail, dict):
                data["error_detail"] = detail
            return {"ok": False, "status": "failed",
                    "summary": f"同步执行失败：{type(exc).__name__}: {str(exc)[:200]}",
                    "data": data}
        result = dict(result or {})
        result.setdefault("data", {})
        if isinstance(result.get("data"), dict):
            result["data"]["sync"] = True
        if _name_note:
            result["summary"] = str(result.get("summary") or result.get("message") or "") + _name_note
        return result

    try:
        from core import localjobs

        job = localjobs.start_job(params)
    except Exception as exc:
        return _fail(f"作业启动失败：{type(exc).__name__}: {exc}")

    job_id = str((job or {}).get("job_id") or "")
    label = {"bill": "账单整理", "match": "SKU对账", "cost": "成本匹配",
             "writeback": "数据库回传", "chuanyun": "氚云对接"}[st]
    note = {
        "bill": "结果落 results/YYYY-MM/账单整理/{批次}/（重跑覆盖；爱库存无店铺段；"
                "唯品会为 YYYY-MM-唯品会-唯品中国，旬文件在目录内累积）",
        "match": "结果落 results/YYYY-MM/sku匹配/未匹配成本/{批次}/；不写生产库",
        "cost": "读 未匹配成本/ 批次底稿回填成本；全部成功后整批迁移 已匹配成本/（VIP 全旬成功才迁移）",
        "writeback": ("按 OMS 单据 id 回写 mid_jedz_datas（bill_state=已对账 / bill_period=中文账期）。"
                      + ("当前为 dry-run 预检：不连库不写库，只出统计与 SQL 预览"
                         if params.get("dry_run") == "1"
                         else "真实回传：成功后整批迁移 已回传数据库/，失败批次留守")),
        "chuanyun": ("「氚云导入模板」sheet → 店铺资金账单主表+子表 → CreateBizObject 推送。"
                     + (("当前为 dry-run 预检：不写氚云（direct 零 HTTP，payload 预览落 底稿/chuanyun_preview/；"
                         "bridge 走服务端只读预检，有网络调用零写入）")
                        if params.get("dry_run") == "1"
                        else "真实推送：成功文件移入批次内 氚云导入成功/，失败留守")),
    }[st]
    return _ok(
        f"{label}作业已启动（{plat or '全平台'} · {params.get('period') or params.get('s_date', '')}）"
        + _name_note,
        {"job_id": job_id,
         "params": {k: v for k, v in params.items() if k != "agent_session_id"},
         "stored_in_db": False,
         "output_note": note},
    )


def job_status(job_id: Any = "", **_) -> dict:
    """查询作业进度/终态（本地 jobs/*.json）；不传 job_id 返回最近一次。"""
    try:
        from core import localjobs

        jid = str(job_id or "").strip()
        if jid:
            job = localjobs.get_job(jid)
            if not job:
                return _fail(f"未找到作业 {jid}")
            return _ok(
                f"作业 {jid}：{job.get('status')} {job.get('message') or ''}", job
            )
        jobs = localjobs.list_jobs(limit=10)
        if not jobs:
            return _ok("还没有对账作业记录", {})
        job = jobs[0]
    except Exception as exc:
        return _fail(f"查询作业失败：{type(exc).__name__}: {exc}")

    return _ok(
        f"作业 {job.get('job_id') or job.get('id')}：{job.get('status')} {job.get('message') or ''}",
        job,
    )


def job_cancel(job_id: Any = "", **_) -> dict:
    """取消运行中的作业（terminate 进程树 + 标 cancelled）。半截批次重跑覆盖。"""
    from core import localjobs

    jid = str(job_id or "").strip()
    if not jid:
        return _fail("job_id 必填")
    res = localjobs.cancel_job(jid)
    if not res.get("ok"):
        return _fail(str(res.get("message") or "取消失败"))
    return _ok(str(res.get("message") or "已取消"), {"job_id": jid, "status": res.get("status")})


# ------------------------------------------------------------------ 账单整理读数


def precheck_source(platform: Any = "", file_paths: Any = "", extra_files: Any = "",
                    period: Any = "", s_date: Any = "", e_date: Any = "", **_) -> dict:
    """数据源预校验（秒级、只读表头，不做全量解析、不落盘）。

    2026-11-19 用户需求：用户可能提供错误的账单（错路径/错平台/错账期/错报表类型），
    正式 bill 前先跑本命令把问题显式暴露。检查四层：
      1) 路径存在性；2) 各数据源文件发现（含 zip 解压/多源子目录）；
      3) 表头必需列比对（带实际列头证据）；4) 账期粗探（抽样日期范围 vs 账期，warn 级）。
    error 级 → ok=False（不应发起 bill）；warn 级 → ok=True 但须向用户转述。
    bill 作业内部也会自动跑同一预校验（error 直接失败），本命令供提前独立体检。
    """
    plat = parse_platform(str(platform or ""))
    if not plat:
        return _fail("platform 必填")
    files = _as_list(file_paths)
    if not files:
        return _fail("file_paths 必填（目录或文件，分号分隔）")
    try:
        rules = rules_store.load_rules_map(plat)
        from core.platforms import ParseContext, get_adapter

        adapter = get_adapter(plat, rules)
        p = str(period or "").strip()
        sd, ed = str(s_date or ""), str(e_date or "")
        if p and not sd and not ed:
            import calendar
            from datetime import date, timedelta
            try:
                y, m = int(p[:4]), int(p[5:7])
                sd = str(date(y, m, 1))
                ed = str(date(y, m, calendar.monthrange(y, m)[1]))
                if plat == "jd":
                    sd = str(date(y, m, 1) - timedelta(days=1))
            except (ValueError, IndexError):
                pass
        ctx = ParseContext(platform=plat, period=p, s_date=sd, e_date=ed,
                           file_paths=files, extra_files=_as_file_map(extra_files))
        res = adapter.precheck(ctx)
        n_err = sum(1 for i in res.get("issues", []) if i.get("level") == "error")
        n_warn = sum(1 for i in res.get("issues", []) if i.get("level") == "warn")
        if res.get("ok"):
            msg = f"{adapter.display_name} 数据源预校验通过"
            if n_warn:
                msg += f"（{n_warn} 条警告须人工核对）"
            return _ok(msg, res)
        first = next((i for i in res["issues"] if i.get("level") == "error"), {})
        return _fail(f"数据源预校验未通过（{n_err} 错误/{n_warn} 警告）：{first.get('message', '')}",
                     data=res)
    except ReconError as exc:
        return _fail(exc.message, data=exc.detail)
    except Exception as exc:
        return _fail(f"预校验失败：{type(exc).__name__}: {exc}")


def preview_bill(platform: Any = "", file_paths: Any = "", limit: Any = 20, **_) -> dict:
    """账单解析试跑（不落盘、不入库）：走各平台完整 parse() 口径，返回前 N 行与列名。

    新增平台或改规则后用它验证映射是否正确，对应原脚本「跑一次才知道对不对」。
    2026-11-19 专家审核 P0 修复：原实现固定 read→clean→normalize，但 11 平台中
    9 个的归一在各自 parse() 内（taobao normalize 直接 NotImplementedError，
    其余落基类缺列必报错）——改走 adapter.parse(ctx)，分类链/硬门全部生效，
    试跑报错即真实口径信号（京东 E卡/淘系收支/快手净额/好衣库现金流硬门）。
    金额样例为「分」int（*_fen），与落盘口径一致。
    """
    plat = parse_platform(str(platform or ""))
    if not plat:
        return _fail("platform 必填")
    files = _as_list(file_paths)
    if not files:
        return _fail("file_paths 必填（目录或文件，分号分隔）")

    try:
        rules = rules_store.load_rules_map(plat)
        from core.platforms import ParseContext, get_adapter

        adapter = get_adapter(plat, rules)
        ctx = ParseContext(platform=plat, file_paths=files)
        rows_obj = adapter.parse(ctx)
        # 原始列名/行数另读一次首帧（read 各平台均兼容基类；试跑可接受双读）
        raw_columns: list[str] = []
        raw_rows = 0
        try:
            frames = adapter.read(ctx)
            raw_rows = int(sum(len(f) for f in frames))
            if frames:
                raw_columns = [str(c) for c in frames[0].columns][:40]
        except Exception:
            pass  # 原始列信息缺失不影响试跑主结论
        if not rows_obj:
            return _ok("文件已读取但没有归一行（检查账期过滤/编码/表头）",
                       {"platform": plat, "raw_rows": raw_rows,
                        "raw_columns": raw_columns, "sample": []})
        n = _int(limit, 20)
        sample = [r.to_dict(ctx) for r in rows_obj[:n]]
        sample = [{k: (None if isinstance(v, float) and v != v else v)
                   for k, v in r.items()} for r in sample]
        return _ok(
            f"{adapter.display_name} 解析成功：{raw_rows} 行原始 → {len(rows_obj)} 行归一",
            {
                "platform": plat,
                "display_name": adapter.display_name,
                "raw_rows": raw_rows,
                "normalized_rows": int(len(rows_obj)),
                "raw_columns": raw_columns,
                "normalized_columns": list(sample[0].keys()) if sample else [],
                "sample": sample,
                "rules_loaded": {k: len(v) for k, v in rules.items()},
                "rules_source": str(rules_store.rules_dir()),
            },
        )
    except ReconError as exc:
        return _fail(exc.message, data=exc.detail)
    except Exception as exc:
        return _fail(f"试跑失败：{type(exc).__name__}: {exc}")


def bill_batches(period: Any = "", platform: Any = "", shop_code: Any = "",
                 limit: Any = 50, **_) -> dict:
    """账单整理批次清单（扫 results/ 目录，新→旧）。数据库里没有账单结果。"""
    rows = repo.query_bill_batches(
        period=str(period or ""), platform=parse_platform(str(platform or "")),
        shop_code=str(shop_code or ""), limit=_int(limit, 50))
    cov = artifacts.coverage(limit=500)
    return _ok(f"账单批次 {len(rows)} 个（合计 {cov.get('detail_rows', 0)} 行）",
               {"rows": rows, "coverage": cov})


def query_bill_rows(batch_id: Any = "", period: Any = "", platform: Any = "",
                    shop_code: Any = "", limit: Any = 200, **_) -> dict:
    """账单标准行查询（读 parquet，金额已转元）。

    **只返回单个批次**：未指定 batch_id 时取该范围内最新一次整理。
    每次整理都新建批次目录，不收敛会把历次结果叠在一起。
    """
    try:
        rows = repo.query_bill_rows(
            batch_id=str(batch_id or ""), period=str(period or ""),
            platform=parse_platform(str(platform or "")),
            shop_code=str(shop_code or ""), limit=_int(limit, 200))
        meta = repo.bill_batch_detail(
            batch_id=str(batch_id or ""), period=str(period or ""),
            platform=parse_platform(str(platform or "")), shop_code=str(shop_code or ""))
    except Exception as exc:
        return _fail(f"读取账单结果失败：{type(exc).__name__}: {exc}")
    if not rows:
        return _ok("还没有账单整理结果（结果只落文件，不入库）",
                   {"rows": [], "batch": meta})
    return _ok(f"账单行 {len(rows)} 条（批次 {meta.get('batch_id', '-')}）",
               {"rows": rows, "batch": meta})


def query_job_log(limit: Any = 60, **_) -> dict:
    """作业留痕查询（读 logs/jobs.jsonl，新→旧）。"""
    rows = joblog.read_records(_int(limit, 60))
    return _ok(f"作业留痕 {len(rows)} 条（JSONL 文件态）",
               {"rows": rows, "log_file": joblog.stats().get("log_file", "")})


def verify_batch(batch_id: Any = "", period: Any = "", platform: Any = "",
                 shop_code: Any = "", stage: Any = "all", **_) -> dict:
    """单批次/账期一键体检（2026-11-19 专家审核 P0：分发用户无基准时的核对手段）。

    纯文件态读底稿+交付 Excel（不连库、秒级同步）：账单行数/合计自洽、货款层勾稽、
    未匹配探查、透视对平（100倍探针）、货款/分摊守恒（分侧）、秒退两侧一致性、
    处理意见分布、毛利率非全空（假绿探针）、成本五列守恒与缺失敞口。
    体检结果必须随批次交付一起汇报；FAIL 禁止静默；skip 项要说明绿的范围。
    """
    from core import checks

    try:
        res = checks.verify_batch(batch_id=str(batch_id or ""), period=str(period or ""),
                                  platform=parse_platform(str(platform or "")) if str(platform or "").strip() else "",
                                  shop_code=str(shop_code or ""), stage=str(stage or "all"))
    except (ValueError, ReconError) as exc:
        return _fail(str(getattr(exc, "message", None) or exc))
    except Exception as exc:
        return _fail(f"体检失败：{type(exc).__name__}: {exc}")
    ok = res["status"] != "fail"
    out = {"ok": ok, "status": res["status"], "summary": res["summary"], "data": res}
    return out


def unmatched_report(period: Any = "", platform: Any = "", shop_code: Any = "",
                     batch_id: Any = "", categories: Any = "未匹配,其他,其它,未知",
                     sample_n: Any = 5, export: Any = "1", **_) -> dict:
    """未匹配资金流水类型报告（2026-11-19：新类型发现→财务确认→热修闭环的第一步）。

    扫该账期账单整理批次的 bill_detail 底稿，筛业务类别 ∈ categories（缺省
    未匹配/其他/未知），按 批次×类别 聚合行数与收/退款合计（元），附样例行
    （订单编号/资金日期/来源文件/来源行号——凭 source_file+source_row 可回原始
    账单定位业务编号/备注原文）。export=1 时落 问题汇总/未匹配类型报告.xlsx
    （固定名覆盖，v1.7.4）供发给财务确认定类；正式闭环首选 issues_report（原始字段回查+机制提示）。

    闭环（见 references/bill-methodology.md §4.2）：
      本报告 → 财务确认每个新编码/话术归哪个业务类别 →
      upsert_rule(biz_code) 热修（淘系微信副字典用 wx_id:/wx_type: 前缀）→
      重跑该平台该店账单 → 复查本报告金额清零或仅剩确认挂账部分。
    """
    p = str(period or "").strip()
    if not p:
        return _fail("period 必填（YYYY-MM）")
    plat = parse_platform(str(platform or "")) if str(platform or "").strip() else ""
    cats = {c.strip() for c in str(categories or "").replace("，", ",").split(",") if c.strip()}
    if not cats:
        return _fail("categories 不能为空")
    n_sample = max(0, _int(sample_n, 5))
    try:
        batches = artifacts.list_batches(period=p, platform=plat,
                                         shop_code=str(shop_code or ""),
                                         limit=500, include_hidden=True)
        if str(batch_id or "").strip():
            target = str(batch_id).strip()
            batches = [b for b in batches if target in (b.batch_id, b.dir.name)]
    except Exception as exc:
        return _fail(f"扫描批次失败：{type(exc).__name__}: {exc}")
    if not batches:
        return _ok("该范围内没有账单整理批次（先跑 bill）",
                   {"rows": [], "samples": [], "totals": {}, "batches": 0})

    # F9 同店多目录检测（VIP/AKC/旧布局残留会双计——DY014 同款坑换入口）：
    # 只警告不自动收敛，由 AI 向用户确认后用 --batch_id 收敛。
    dup_dirs = summaries._dup_shop_dirs(batches)
    agg: list[dict] = []
    samples: list[dict] = []
    total_rows = total_receipt = total_refund = 0
    for b in batches:
        df = artifacts.read_detail(batch=b)
        if df.empty or "biz_category" not in df.columns:
            continue
        hit = df[df["biz_category"].astype(str).isin(cats)]
        if hit.empty:
            continue
        for cat, g in hit.groupby("biz_category", sort=True):
            rec = int(g["receipt_fen"].sum())
            ref = int(g["refund_fen"].sum())
            total_rows += len(g)
            total_receipt += rec
            total_refund += ref
            agg.append({
                "batch_id": b.batch_id, "platform": b.platform,
                "shop_code": b.shop_code, "shop_name": b.shop_name,
                "period": b.period, "biz_category": str(cat), "rows": int(len(g)),
                "receipt_yuan": round(rec / 100, 2), "refund_yuan": round(ref / 100, 2),
                "net_yuan": round((rec - ref) / 100, 2),
            })
            for r in g.head(n_sample).to_dict(orient="records"):
                samples.append({
                    "batch_id": b.batch_id, "platform": b.platform,
                    "shop_code": b.shop_code, "biz_category": str(cat),
                    "order_no": str(r.get("order_no") or ""),
                    "fund_date": str(r.get("fund_date") or ""),
                    "receipt_yuan": round(int(r.get("receipt_fen") or 0) / 100, 2),
                    "refund_yuan": round(int(r.get("refund_fen") or 0) / 100, 2),
                    "source_file": str(r.get("source_file") or ""),
                    "source_row": r.get("source_row"),
                })

    out_file = ""
    if agg and str(export or "1").strip() not in ("0", "false", "False"):
        try:
            import pandas as pd

            from core import exporters  # summaries 用模块级导入（局部 import 会遮蔽致 UnboundLocalError）

            # v1.7.4 终审：迁 问题汇总/ 固定名覆盖（与透视汇总表同口径，
            # 汇总/ 目录不再累积时间戳报告；正式闭环首选 issues_report）。
            from core import issues as _issues

            out_file = str(_issues._fixed_issues_path(p, "未匹配类型报告"))
            exporters.export_native_book(
                Path(out_file).parent, file_name=Path(out_file).name,
                sheets=[
                    {"name": "按批次类别汇总", "df": pd.DataFrame(agg), "kind": "yuan"},
                    {"name": "样例行(回原始账单定位)", "df": pd.DataFrame(samples), "kind": "yuan"},
                ])
        except Exception as exc:
            out_file = ""
            agg_note = f"Excel 导出失败（不影响报告数据）：{type(exc).__name__}: {exc}"
        else:
            agg_note = ""
    else:
        agg_note = ""

    totals = {"rows": total_rows,
              "receipt_yuan": round(total_receipt / 100, 2),
              "refund_yuan": round(total_refund / 100, 2),
              "net_yuan": round((total_receipt - total_refund) / 100, 2)}
    if not agg:
        return _ok(f"{p} 无未匹配/其他/其它/未知类资金流水（{len(batches)} 批次全部已定类）",
                   {"rows": [], "samples": [], "totals": totals,
                    "batches": len(batches), "file": "", "duplicate_dirs": dup_dirs})
    msg = (f"未匹配类型报告：{len(agg)} 个批次×类别组合 / {total_rows} 行，"
           f"收款 {totals['receipt_yuan']} / 退款 {totals['refund_yuan']} 元。"
           "请把汇总表发财务确认定类，确认后 upsert_rule(biz_code) 热修并重跑该平台账单")
    if agg_note:
        msg += f"。{agg_note}"
    if dup_dirs:
        msg += ("。⚠️ 同店多目录并存（可能双计）："
                + "；".join(f"{d['platform']}/{d['shop_code']}={len(d['dirs'])}目录" for d in dup_dirs)
                + "——先与用户确认保留哪个，再用 --batch_id 收敛")
    return _ok(msg, {"rows": agg, "samples": samples, "totals": totals,
                     "batches": len(batches), "categories": sorted(cats),
                     "file": out_file, "duplicate_dirs": dup_dirs})


def issues_report(period: Any = "", platform: Any = "", shop_code: Any = "",
                  batch_id: Any = "", categories: Any = "未匹配,其他,其它,未知",
                  sample_n: Any = 5, source_dirs: Any = "", **_) -> dict:
    """问题汇总（2026-11-20 用户需求）：一次生成两张固定名表到 {账期}/问题汇总/。

    ① 未匹配映射问题表：店铺+原始账单字段（source_file/source_row 回查原始行；
       source_dirs 给原始账单根目录可提升命中率）+ 平台映射机制提示——天猫/淘宝
       等组合规则平台须查原始 业务类型/业务描述/备注 找规律提炼规则。
    ② 缺成本产品清单：产品信息 + 标准成本单价(含税,DB) + 参考除税单价(÷1.13)——
       财务认可后可按除税值当实际成本补成本表重跑 cost。
    两表固定文件名直接覆盖，不保留历史版本。只读底稿，不连库不发网络请求。
    """
    from core import issues

    p = str(period or "").strip()
    if not p:
        return _fail("period 必填（YYYY-MM）")
    try:
        res = issues.issues_report(
            period=p, platform=str(platform or ""), shop_code=str(shop_code or ""),
            batch_id=str(batch_id or ""), categories=str(categories or "未匹配,其他,其它,未知"),
            sample_n=_int(sample_n, 5), source_dirs=_as_list(source_dirs))
    except ReconError as exc:
        return _fail(str(exc))
    except Exception as exc:
        return _fail(f"问题汇总失败：{type(exc).__name__}: {str(exc)[:300]}")
    return _ok(res["message"], res)


# ------------------------------------------------------------------ SKU对账 / 成本匹配（2026-11-18 启用）


def sku_match(platform: Any = "", shop_code: Any = "", period: Any = "",
              s_date: Any = "", e_date: Any = "", bill_batch_id: Any = "",
              lookback_months: Any = "", agent_session_id: Any = "", **_) -> dict:
    """SKU 对账（不带成本表，异步 Job）。2026-11-17 启用、2026-11-18 接线补齐。

    输入 = 账单整理批次（bill_batch_id 或 period+platform+shop_code 定位）；
    产物落 sku匹配/未匹配成本/，不写生产库。
    """
    return start_recon(stage="match", platform=platform, shop_code=shop_code,
                       period=period, s_date=s_date, e_date=e_date,
                       bill_batch_id=bill_batch_id, lookback_months=lookback_months,
                       agent_session_id=agent_session_id)


def cost_match(period: Any = "", cost_file: Any = "", bill_batch_id: Any = "",
               platform: Any = "", shop_code: Any = "", include_tax: Any = "0",
               agent_session_id: Any = "", **_) -> dict:
    """实际成本匹配（异步 Job）。2026-11-18 cost-match-stage spec 启用。

    period 必填；cost_file 缺省查 结果根/{YYYY-MM}/物料成本_YYYYMM.xlsx；
    bill_batch_id 缺省 = 该账期全部 SKU 对账批次（含 已匹配成本/ 重跑）。
    成功后整批迁移 未匹配成本→已匹配成本（VIP 全旬成功才迁移）。
    """
    return start_recon(stage="cost", period=period, cost_file=cost_file,
                       bill_batch_id=bill_batch_id, platform=platform,
                       shop_code=shop_code, include_tax=include_tax,
                       agent_session_id=agent_session_id)


def sku_batches(period: Any = "", platform: Any = "", shop_code: Any = "",
                state: Any = "", **_) -> dict:
    """SKU 对账批次清单（扫 sku匹配/{状态}/，供 cost 选批次；缺省只列前两态）。

    state 缺省列 未匹配成本+已匹配成本 两态；可指定单态。
    """
    st = str(state or "").strip()
    states = (st,) if st in artifacts.SKU_STATES else (
        artifacts.SKU_STATE_PENDING_COST, artifacts.SKU_STATE_COSTED)
    if not str(period or "").strip():
        return _fail("period 必填（YYYY-MM）")
    try:
        batches = artifacts.list_sku_batches(
            str(period).strip(), states=states,
            platform=parse_platform(str(platform or "")) if str(platform or "").strip() else "",
            shop_code=str(shop_code or ""))
    except Exception as exc:
        return _fail(f"扫描 SKU 批次失败：{type(exc).__name__}: {exc}")
    rows = []
    for b in batches:
        units = artifacts.sku_batch_units(b.dir)
        rows.append({
            "batch_id": b.batch_id, "dir": str(b.dir), "name": b.dir.name,
            "state": b.dir.parent.name, "platform": b.platform,
            "shop_code": b.shop_code, "shop_name": b.shop_name,
            "period": b.period, "status": b.status,
            "units": [u.get("label") or "(整批)" for u in units],
            "excel": b.files.get("excel", ""),
        })
    return _ok(f"SKU 批次 {len(rows)} 个（{'/'.join(states)}）", {"rows": rows})


def writeback(period: Any = "", bill_batch_id: Any = "", platform: Any = "",
              shop_code: Any = "", s_date: Any = "", e_date: Any = "",
              dry_run: Any = "1", agent_session_id: Any = "", **_) -> dict:
    """数据库回传（异步 Job，2026-11-18 启用，承接影刀 look_sku.update_sql）。

    按 SKU 对账产物「已匹配的巨益单号」的 OMS 单据 id 回写 ADB：
    UPDATE mid_jedz_datas SET bill_state='已对账', bill_period=中文账期 WHERE id=%s。
    **dry_run 缺省 1 = 预检**：只统计 + SQL 预览，不连库不写库（当前版本纪律）。
    真实落库须显式 dry_run=0 且先经用户确认；成功后批次迁移 已回传数据库/。
    """
    return start_recon(stage="writeback", period=period, bill_batch_id=bill_batch_id,
                       platform=platform, shop_code=shop_code,
                       s_date=s_date, e_date=e_date, dry_run=dry_run,
                       agent_session_id=agent_session_id)


def chuanyun_sync(period: Any = "", bill_batch_id: Any = "", platform: Any = "",
                  shop_code: Any = "", dry_run: Any = "1",
                  transport: Any = "direct",
                  agent_session_id: Any = "", **_) -> dict:
    """氚云对接（异步 Job，2026-11-18 启用，承接影刀 api_chuanyun.file_arrange）。

    把账单整理交付 Excel 的「氚云导入模板」sheet 经五张氚云主数据表映射，
    组装「店铺资金账单」主表+子表 → OpenAPI CreateBizObject 推送。
    **dry_run 缺省 1 = 预检**；真实推送须显式 dry_run=0 且先经用户确认。
    **transport**（2026-11-20 二期）：direct（缺省）=本地 RECON_H3_* 凭据直连，
    预检零 HTTP；bridge=经 chatmcp corp-data 异步任务体系（飞书扫码身份 +
    服务端密钥/SchemaCode + 幂等台账 + 金额勾稽硬校验），本地零氚云凭据，
    预检也走服务端 task（零氚云写入）。桥接 pending/conflict/indeterminate
    不当普通失败自动重试，须人工核对。成功文件移入批次内 氚云导入成功/。
    """
    return start_recon(stage="chuanyun", period=period, bill_batch_id=bill_batch_id,
                       platform=platform, shop_code=shop_code, dry_run=dry_run,
                       transport=transport, agent_session_id=agent_session_id)


# ------------------------------------------------------------------ 独立透视汇总工具（2026-11-18）


def bill_pivot_summary(period: Any = "", platform: Any = "", shop_code: Any = "",
                       bill_batch_id: Any = "", **_) -> dict:
    """店铺账单整理透视汇总（同步，承接影刀 cost_match.final_bill_pivot）。

    扫该账期账单整理批次交付 Excel 的 8 列透视 sheet（按列结构识别，
    不依赖 sheet 位置），concat 输出「账单整理透视汇总表.xlsx」（固定名直接覆盖，
    写前清本工具旧时间戳版，v1.7.3）到 results/{YYYY-MM}/汇总/，附收/退款/现金流合计。
    纯本地聚合：不连数据库、不推氚云、不修改批次产物。period 必填。
    """
    try:
        res = summaries.bill_pivot_summary(
            period=str(period or "").strip(),
            platform=parse_platform(str(platform or "")) if str(platform or "").strip() else "",
            shop_code=str(shop_code or ""), bill_batch_id=str(bill_batch_id or ""))
    except ReconError as exc:
        return _fail(exc.message, error_detail=exc.detail)
    except Exception as exc:
        return _fail(f"账单透视汇总失败：{type(exc).__name__}: {exc}")
    return _ok(res["message"], res)


def sku_pivot_summary(period: Any = "", platform: Any = "", shop_code: Any = "",
                      bill_batch_id: Any = "", state: Any = "", **_) -> dict:
    """店铺sku匹配透视汇总（同步，承接影刀 cost_match.final_pivot）。

    扫该账期 SKU 批次交付 Excel 的 5 sheet：店铺/款号/匹配三张透视 concat；
    收退款明细按 店铺名称×订单年月 汇总货款分摊金额后 outer merge。
    输出「sku匹配数据透视汇总表.xlsx」4 sheet（固定名直接覆盖，v1.7.3）到 results/{YYYY-MM}/汇总/。
    state 缺省三态全扫（同一批次只在一个状态目录，不重复）；可指定单态。
    纯本地聚合：不连数据库、不推氚云、不修改批次产物。period 必填。
    """
    try:
        res = summaries.sku_pivot_summary(
            period=str(period or "").strip(),
            platform=parse_platform(str(platform or "")) if str(platform or "").strip() else "",
            shop_code=str(shop_code or ""), bill_batch_id=str(bill_batch_id or ""),
            state=str(state or ""))
    except ReconError as exc:
        return _fail(exc.message, error_detail=exc.detail)
    except Exception as exc:
        return _fail(f"SKU透视汇总失败：{type(exc).__name__}: {exc}")
    return _ok(res["message"], res)


# ------------------------------------------------------------------ 设置与历史清理（2026-11-16）


def get_settings(**_) -> dict:
    """读设置：结果存储路径（自定义/默认）与当前生效目录。

    skill 版无【设置】页面：未自定义时返回 needs_setup=True + 引导文案，
    AI 应按 SKILL.md「首次使用」章节询问用户输出目录后 save_settings 落盘；
    用户明确用默认则不再追问（每会话至多引导一次）。
    """
    from core import config as cfg

    settings = cfg.load_settings()
    custom = str(settings.get("results_dir") or "").strip()
    effective = cfg.results_root()
    if custom:
        msg = f"结果存储路径：{effective}（自定义）"
    else:
        msg = (
            f"结果存储路径：{effective}（默认，未自定义）。"
            "首次使用建议询问用户期望的输出目录（绝对路径，如 D:\\财务对账结果），"
            "再 save_settings --results_dir \"…\" 落盘；用户明确用默认则无需设置。"
            "模板见 assets/settings.example.json。"
        )
    return _ok(
        msg,
        {
            "results_dir": custom,
            "effective_dir": str(effective),
            "default_dir": str(cfg.default_results_dir()),
            "is_custom": bool(custom),
            "needs_setup": not custom,
            "settings_file": str(cfg.settings_path()),
            "template_file": str(_PLUGIN_DIR / "assets" / "settings.example.json"),
        },
    )


def save_settings(results_dir: Any = None, **_) -> dict:
    """保存设置。results_dir 传空串=恢复默认；非空则校验可创建可写后落 settings.json。"""
    from core import config as cfg

    patch: dict = {}
    if results_dir is not None:
        raw = str(results_dir or "").strip().strip('"')
        if raw:
            p = Path(raw)
            if not p.is_absolute():
                return _fail(f"结果存储路径必须是绝对路径：{raw}")
            try:
                p.mkdir(parents=True, exist_ok=True)
                probe = p / ".recon_write_probe.tmp"
                probe.write_text("ok", encoding="utf-8")
                probe.unlink()
            except OSError as exc:
                return _fail(f"结果存储路径不可写：{raw}（{exc}）")
            patch["results_dir"] = str(p)
        else:
            patch["results_dir"] = ""
    try:
        cfg.save_settings(patch)
    except OSError as exc:
        return _fail(f"保存设置失败：{exc}")
    return get_settings()


def clear_history(confirm: Any = "", period: Any = "", platform: Any = "",
                  shop_code: Any = "", **_) -> dict:
    """清空历史记录（只清插件内信息，**不删输出目录任何文件**）。

    清理范围：作业留痕 logs/jobs.jsonl（支持条件过滤）+ downloads 下载副本
    （插件运行时缓存，仅全清时删）+ 全清时记「清理水位」：总览/批次清单等
    展示层隐藏此前整理的批次（2026-11-19 bugfix：清完页面数字不变=清理失效）。
    输出目录（results/ 或自定义 results_dir）下的批次目录、交付 Excel、底稿、
    汇总簿一律原样保留；执行链路（SKU对账/成本匹配/回传/氚云/透视汇总）不受
    水位影响。恢复历史展示=删运行时目录 history_cleared.json。
    保留：店铺映射、rules/ 规则、settings.json。
    必须显式传 confirm="yes" 才执行（AI 先向用户确认），防误触。
    细粒度：给 period/platform/shop_code 任一时只删命中条件的作业留痕，
    downloads 副本保留、不记水位；全空则留痕全清 + downloads 清空 + 记水位。
    """
    if str(confirm or "").strip().lower() != "yes":
        return _fail("清空历史需要二次确认（confirm=yes）。只清插件内记录（作业留痕/下载副本）并隐藏历史批次展示，输出目录文件不受影响。")
    try:
        res = artifacts.clear_history(period=str(period or "").strip(),
                                      platform=str(platform or "").strip(),
                                      shop_code=str(shop_code or "").strip())
    except Exception as exc:
        return _fail(f"清空历史失败：{type(exc).__name__}: {exc}")
    if res.get("scoped"):
        sc = res.get("scope") or {}
        cond = "/".join(v for v in (sc.get("period"), sc.get("platform"), sc.get("shop_code")) if v)
        msg = f"已按条件（{cond}）清理作业留痕 {res['joblog_removed']} 条（输出目录文件与下载副本保留，批次展示不受影响）"
    else:
        msg = (f"已清空插件内记录：作业留痕 {res['joblog_removed']} 条、下载副本 {res['downloads_removed']} 个，"
               f"总览/批次清单已隐藏历史批次 {res.get('batches_hidden', 0)} 个"
               "（输出目录的批次/Excel/底稿全部保留，后续作业仍可使用）")
    if res["errors"]:
        msg += f"；{len(res['errors'])} 项删除失败（可能被占用）"
    return _ok(msg, res)


# ------------------------------------------------------------------ 本地数据源


def load_shop_file(file_path: Any = "", version: Any = "", **_) -> dict:
    """导入店铺信息表（Excel，需含 shopCode 列）到 shops.json —— 文件态主数据，带版本留痕。"""
    path = str(file_path or "").strip()
    if not path or not Path(path).exists():
        return _fail(f"店铺表路径不存在：{path}")
    try:
        import pandas as pd

        df = pd.read_excel(path, index_col=None, dtype={"shopId": "str", "shopCode": "str"})
    except Exception as exc:
        return _fail(f"读取店铺表失败：{type(exc).__name__}: {exc}")

    if df.empty or "shopCode" not in df.columns:
        return _fail("店铺表缺少 shopCode 列", data={"columns": [str(c) for c in df.columns][:20]})

    import time as _time

    ver = str(version or "").strip() or _time.strftime("%Y%m%d%H%M%S")
    rows = []
    for rec in df.to_dict(orient="records"):
        code = str(rec.get("shopCode") or "").strip()
        if not code:
            continue
        name = str(rec.get("shopName") or "").strip()
        rows.append({
            "shop_code": code,
            "shop_id": str(rec.get("shopId") or "").strip(),
            "shop_name": f"{code}_{name}" if name else code,
            "platform": str(rec.get("platform") or rec.get("平台") or "").strip(),
            "chuanyun_name": str(rec.get("氚云名称") or "").strip(),
            "active": 1,
            "source_file": Path(path).name,
            "version": ver,
        })
    if not rows:
        return _fail("店铺表没有有效行")
    try:
        n = repo.save_shops(rows)
    except Exception as exc:
        return _fail(f"写入店铺映射失败：{type(exc).__name__}: {exc}")
    from core import shop_store

    return _ok(f"店铺映射已导入：{n} 家（版本 {ver}）",
               {"version": ver, "rows": n, "store": str(shop_store.shops_path())})


def shops(keyword: Any = "", limit: Any = 500, **_) -> dict:
    """店铺清单查询（供选择店铺编码）。数据源=shops.json 文件（零本地数据库）。"""
    try:
        rows = repo.query_shops(keyword=str(keyword or ""), limit=_int(limit, 500))
    except Exception as exc:
        return _fail(f"查询店铺映射失败：{type(exc).__name__}: {exc}")
    return _ok(f"店铺 {len(rows)} 家", rows)
