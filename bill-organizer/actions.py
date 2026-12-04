"""bill-organizer — CLI action 实现（bill_cli.py 同名直转）。

仅账单整理：11 平台归一 + 规则热修 + 透视汇总 + 未匹配问题表 + 一键体检。
不含下游对账/成本/外部系统对接（属客户专属场景，不随包）。
所有 action 返回归一结构：{ok, status, summary, data}。
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from core import artifacts, joblog, pipeline, rules_store, summaries  # noqa: E402
from core.errors import ReconError  # noqa: E402
from core.pipeline import _as_file_map, _as_list  # noqa: E402
from core.platforms.registry import list_platforms, parse_platform  # noqa: E402

ACTIVE_STAGES = pipeline.ACTIVE_STAGES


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


def _int(value: Any, default: int) -> int:
    try:
        n = int(str(value).strip())
        return n if n > 0 else default
    except (TypeError, ValueError):
        return default


def dist_check(include_git: Any = "0", **_) -> dict:
    """分发前安全自检（只读，不改文件不发网络请求）。

    扫描技能目录：硬编码口令样赋值、PEM 私钥、混入的运行时文件
    （settings/结果/日志）。返回 verdict（safe/caution/blocked）+ findings
    （文件+行号，秘密打码）+ 打包排除清单。分享技能给其他客户前先调它。
    """
    from core import distcheck

    try:
        data = distcheck.dist_check()
    except Exception as exc:
        return _fail(f"分发安全自检失败：{type(exc).__name__}: {exc}")
    v = data["verdict"]
    n_ws = len(data["workspace"]["findings"])
    n_rt = len(data["workspace"]["runtime_files_in_plugin_dir"])
    summary = {
        "safe": "分发安全自检通过：无凭据命中，技能目录无运行时文件，可分享",
        "caution": f"可分享但须按排除清单打包：技能目录混入 {n_rt} 个运行时文件/残留（非凭据）",
        "blocked": f"禁止直接分享：发现凭据/私钥命中（{n_ws} 处），先清理 findings 所列文件",
    }[v]
    return _ok(summary, data)


def env_status(**_) -> dict:
    """skill 运行环境自检（分发用户入口；纯本地只读，不发网络请求不安装）。

    返回逐包安装状态/版本（required/optional）、两能力就绪矩阵（账单整理/透视汇总）、
    缺失包 venv_install 安装指引。本技能无任何凭据依赖。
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
                   "技能不可用，请按 install_guidance 调 venv_install 安装")
    else:
        parts = []
        if miss.get("conditional"):
            parts.append(f"条件依赖缺失 {', '.join(miss['conditional'])}（对应功能真实路径不可用，dry-run 不受影响）")
        if miss.get("optional"):
            parts.append(f"可选加速缺失 {', '.join(miss['optional'])}（自动回落，功能不受影响）")
        summary = "核心依赖已齐；" + "；".join(parts)
    return _ok(summary, data)


def capability_status(**_) -> dict:
    """能力开放状态（本技能仅账单整理）。"""
    rows = pipeline.capability_status()
    return _ok("可用：账单整理（11 平台归一，纯本地，无外部系统依赖）",
               {"rows": rows, "active": ["账单整理"]})


def overview(days: Any = 90, **_) -> dict:
    """整理总览：批次覆盖、最近批次、规则条数。"""
    try:
        jobs = joblog.read_records(20)
        st = joblog.stats()
        cov = artifacts.coverage(limit=200)
        data = {
            "latest_job": jobs[0] if jobs else None,
            "job_count": int(st.get("records") or 0),
            "totals": {
                "bill_rows": int(cov.get("detail_rows") or 0),
                "bill_batches": int(cov.get("batch_count") or 0),
                "goods_rows": int(cov.get("goods_rows") or 0),
                "rules": rules_store.count_rules(),
            },
            "platforms": cov.get("platforms") or [],
            "periods": cov.get("periods") or [],
            "recent_batches": [artifacts.batch_rows(b) for b in artifacts.list_batches(limit=10)],
            "results_dir": cov.get("results_dir") or "",
            "job_log_file": st.get("log_file") or "",
        }
    except Exception as exc:
        return _fail(f"读取总览失败：{type(exc).__name__}: {exc}")
    t = data["totals"]
    return _ok(f"账单批次 {t['bill_batches']}；账单行 {t['bill_rows']}；规则 {t['rules']} 条", data)


def platforms(**_) -> dict:
    """已接入平台清单与各自需要的附加数据源。"""
    rows = list_platforms()
    return _ok(f"已接入 {len(rows)} 个平台", rows)


def query_rules(platform: Any = "", active_only: Any = "1", limit: Any = 500, **_) -> dict:
    """查询平台解析规则（数据源为 rules/{platform}.json，文件态）。"""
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


def start_recon(stage: Any = "bill", platform: Any = "", shop_code: Any = "",
                period: Any = "", s_date: Any = "", e_date: Any = "",
                file_paths: Any = "", extra_files: Any = "", export: Any = "1",
                sync: Any = "0", shop_name: Any = "", batch_id: Any = "", **_) -> dict:
    """触发账单整理作业（异步 Job；--sync 1 同步直跑）。

    stage 仅支持 bill。shop_code / shop_name 均为可选纯标签（无任何反查、无店铺映射表）。
    sync=1：当前进程同步执行并直接返回终态（宿主回收分离子进程的环境必用）。
    """
    st = str(stage or "bill").strip().lower()
    if st != "bill":
        return _fail(f"stage 非法：{st}（本技能仅支持 bill 账单整理）")
    plat = parse_platform(str(platform or "")) if str(platform or "").strip() else ""
    if not plat:
        return _fail("platform 必填（如 taobao / douyin / jd / pdd）")
    if not (str(period or "").strip() or str(s_date or "").strip()):
        return _fail("period 或 s_date/e_date 至少提供一组")
    files = _as_list(file_paths)
    if not files:
        return _fail("file_paths 必填（账单目录或文件，分号分隔）；"
                     "只想验证映射请用 preview_bill（不落盘）")
    params: dict[str, Any] = {
        "stage": "bill",
        "platform": plat,
        "shop_code": str(shop_code or ""),
        "shop_name": str(shop_name or ""),
        "period": str(period or ""),
        "s_date": str(s_date or ""),
        "e_date": str(e_date or ""),
        "file_paths": files,
        "extra_files": _as_file_map(extra_files),
        "export": str(export if export != "" else "1"),
        "batch_id": str(batch_id or ""),
    }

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
        return result

    try:
        from core import localjobs

        job = localjobs.start_job(params)
    except Exception as exc:
        return _fail(f"作业启动失败：{type(exc).__name__}: {exc}")
    job_id = str((job or {}).get("job_id") or "")
    return _ok(
        f"账单整理作业已启动（{plat} · {params.get('period') or params.get('s_date', '')}）",
        {"job_id": job_id, "params": params,
         "output_note": "结果落 results/YYYY-MM/账单整理/{批次}/（重跑覆盖；爱库存无店铺段；"
                        "唯品会为 YYYY-MM-唯品会-唯品中国，旬文件在目录内累积）"},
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
    """账单整理批次清单（扫 results/ 目录，新→旧）。"""
    batches = artifacts.list_batches(
        period=str(period or ""), platform=parse_platform(str(platform or "")),
        shop_code=str(shop_code or ""), limit=_int(limit, 50))
    rows = [artifacts.batch_rows(b) for b in batches]
    cov = artifacts.coverage(limit=500)
    return _ok(f"账单批次 {len(rows)} 个（合计 {cov.get('detail_rows', 0)} 行）",
               {"rows": rows, "coverage": cov})


def query_bill_rows(batch_id: Any = "", period: Any = "", platform: Any = "",
                    shop_code: Any = "", limit: Any = 200, **_) -> dict:
    """账单标准行查询（读底稿表格，金额已转元）。只返回单个批次（缺省最新）。"""
    from core.money import fen_to_float

    try:
        b = artifacts.resolve_batch(
            batch_id=str(batch_id or ""), period=str(period or ""),
            platform=parse_platform(str(platform or "")), shop_code=str(shop_code or ""))
        meta = artifacts.batch_rows(b) if b else {}
        df = artifacts.read_detail(batch=b) if b else artifacts.read_detail()
    except Exception as exc:
        return _fail(f"读取账单结果失败：{type(exc).__name__}: {exc}")
    if df.empty:
        return _ok("还没有账单整理结果（结果只落文件）", {"rows": [], "batch": meta})
    n = _int(limit, 200)
    out = df.head(n) if n > 0 else df
    rows = out.to_dict(orient="records")
    for r in rows:
        for c in ("receipt_fen", "refund_fen", "net_fen"):
            if c in r:
                r[c.replace("_fen", "_yuan")] = fen_to_float(r.get(c))
    return _ok(f"账单行 {len(rows)} 条（批次 {meta.get('batch_id', '-')}）",
               {"rows": rows, "batch": meta})


def query_job_log(limit: Any = 60, **_) -> dict:
    """作业留痕查询（读 logs/jobs.jsonl，新→旧）。"""
    rows = joblog.read_records(_int(limit, 60))
    return _ok(f"作业留痕 {len(rows)} 条（JSONL 文件态）",
               {"rows": rows, "log_file": joblog.stats().get("log_file", "")})


def verify_batch(batch_id: Any = "", period: Any = "", platform: Any = "",
                 shop_code: Any = "", **_) -> dict:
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
                                  shop_code=str(shop_code or ""))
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

    # F9 同店多目录检测（VIP/AKC/旧布局残留会双计——DY00Y 同款坑换入口）：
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
    """问题汇总（2026-11-20 用户需求）：生成未匹配映射问题表到 {账期}/问题汇总/。

    ① 未匹配映射问题表：店铺+原始账单字段（source_file/source_row 回查原始行；
       source_dirs 给原始账单根目录可提升命中率）+ 平台映射机制提示——天猫/淘宝
       等组合规则平台须查原始 业务类型/业务描述/备注 找规律提炼规则。
    固定文件名直接覆盖，不保留历史版本。只读底稿，不连库不发网络请求。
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


def bill_pivot_summary(period: Any = "", platform: Any = "", shop_code: Any = "",
                       bill_batch_id: Any = "", **_) -> dict:
    """店铺账单整理透视汇总（同步，承接历史脚本 final_bill_pivot 口径）。

    扫该账期账单整理批次交付 Excel 的 8 列透视 sheet（按列结构识别，
    不依赖 sheet 位置），concat 输出「账单整理透视汇总表.xlsx」（固定名直接覆盖，
    写前清本工具旧时间戳版，v1.7.3）到 results/{YYYY-MM}/汇总/，附收/退款/现金流合计。
    纯本地聚合：纯本地聚合、不修改批次产物。period 必填。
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
            "template_file": str(_ROOT / "assets" / "settings.example.json"),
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
                probe = p / ".bill_write_probe.tmp"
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
    """清空历史记录（只清技能内信息，**不删输出目录任何文件**）。

    清理范围：作业留痕 logs/jobs.jsonl（支持条件过滤）+ downloads 下载副本
    （技能运行时缓存，仅全清时删）+ 全清时记「清理水位」：总览/批次清单等
    展示层隐藏此前整理的批次（2026-11-19 bugfix：清完页面数字不变=清理失效）。
    输出目录（results/ 或自定义 results_dir）下的批次目录、交付 Excel、底稿、
    汇总簿一律原样保留；执行链路（透视汇总）不受
    水位影响。恢复历史展示=删运行时目录 history_cleared.json。
    保留：rules/ 规则、settings.json。
    必须显式传 confirm="yes" 才执行（AI 先向用户确认），防误触。
    细粒度：给 period/platform/shop_code 任一时只删命中条件的作业留痕，
    downloads 副本保留、不记水位；全空则留痕全清 + downloads 清空 + 记水位。
    """
    if str(confirm or "").strip().lower() != "yes":
        return _fail("清空历史需要二次确认（confirm=yes）。只清技能内记录（作业留痕/下载副本）并隐藏历史批次展示，输出目录文件不受影响。")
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
        msg = (f"已清空技能内记录：作业留痕 {res['joblog_removed']} 条、下载副本 {res['downloads_removed']} 个，"
               f"总览/批次清单已隐藏历史批次 {res.get('batches_hidden', 0)} 个"
               "（输出目录的批次/Excel/底稿全部保留，后续作业仍可使用）")
    if res["errors"]:
        msg += f"；{len(res['errors'])} 项删除失败（可能被占用）"
    return _ok(msg, res)


