"""问题汇总（2026-11-20 用户需求）：{results}/{YYYY-MM}/问题汇总/ 两张固定名表。

① 未匹配映射问题表.xlsx —— 需要财务补映射类型的账单行：
   标明店铺 + 原始账单信息（回查 source_file/source_row 取原始行全字段），
   并附平台映射机制提示。天猫/淘宝等平台不是纯业务编码映射：编码未命中时
   走备注关键字链（顺序敏感）+ 后处理细分等**组合规则**——当月新科目无法
   匹配时，必须看原始账单对应字段（业务类型/业务描述/备注等）找规律提炼规则。
表固定文件名直接覆盖（与汇总表同口径，不保留历史版本）。
只读底稿 + 可选回查原始账单；只读本地文件、不发任何网络请求。
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pandas as pd

from . import artifacts, exporters, rules_store, summaries
from .config import runtime_dir
from .platforms.registry import get_adapter, parse_platform

ISSUES_DIRNAME = "问题汇总"

#: 平台映射机制提示（bill-methodology §2/§3 + platforms/taobao.py 头注口径）
PLATFORM_HINTS: dict[str, str] = {
    "taobao": ("组合规则映射：支付宝按『业务类型』编码字典，未命中走备注关键字链"
               "（顺序敏感：品牌新享在软件服务费之前）+ 后处理细分（支付服务费取备注'['前缀、"
               "运费险取'-'与'收'之间子串等）；微信按『入帐类型』+ 专属备注链。"
               "新科目请查原始『业务类型/业务描述/备注』字段找规律：编码类→upsert_rule biz_code "
               "热修；话术类→改 NOTE_RULES（注意关键字包含关系排序）+回归。"),
    "pdd": "编码字典为主（业务编码→类别）；新编码→upsert_rule biz_code 热修（整表覆盖语义，见 bill-methodology §3）。",
    "douyin": "动账场景/计费类型组合映射；新场景查原始『动账场景/计费类型/备注』字段，编码类热修、话术类改码+回归。",
    "jd": "钱包按费用项编码+备注；结算单按业务类型。查原始对应字段后定类。",
    "sph": "编码+备注关键字（如『保证金账户充值』归保证金）；新类型查原始备注字段，upsert_rule 热修。",
    "kuaishou": "订单流水组件行+费用类型映射；查原始费用类型/备注字段。",
    "xhs": "分类在代码内（规则表不生效）；新科目需改码+回归，先查原始『业务类型/备注』字段定类。",
    "hyk": "结算类型映射；查原始结算类型/备注字段。",
    "youzan": "交易类型/费用项映射；查原始对应字段。",
    "vip": "B2B 全部货款（无费用分类链）；出现未匹配先查文件族识别/sheet 名漂移（platform-vip.md §4）。",
    "akc": "B2B 多店一簿；出现未匹配先查店铺ID/品牌反推规则（shop:/brand: 副字典）。",
}
_DEFAULT_HINT = ("查原始账单对应字段（编码/费用项/备注）找规律：编码类→upsert_rule biz_code 热修；"
                 "备注话术类→改 NOTE_RULES（顺序敏感）+回归。见 bill-methodology §4.2 闭环。")


def issues_root(period: str) -> Path:
    d = artifacts.output_dir() / artifacts.period_month(period) / ISSUES_DIRNAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def _fixed_issues_path(period: str, stem: str) -> Path:
    """固定文件名覆盖；清掉旧时间戳版本（只删本工具命名模式）。"""
    import re

    root = issues_root(period)
    for old in root.glob(f"{stem}_*.xlsx"):
        if re.fullmatch(rf"{re.escape(stem)}_\d{{8}}_\d{{6}}\.xlsx", old.name):
            try:
                old.unlink()
            except OSError:
                pass
    return root / f"{stem}.xlsx"


def _expand_bill_batches(period: str, platform: str = "", shop_code: str = "",
                         batch_id: str = "") -> list:
    """账单批次发现 + VIP 多旬展开（与 summaries.bill_pivot_summary 同口径）。"""
    from dataclasses import replace as _dc_replace

    batches = artifacts.list_batches(period=period, platform=platform,
                                     shop_code=shop_code, limit=500,
                                     include_hidden=True)
    expanded: list = []
    for b in batches:
        nested = sorted((b.dir / artifacts.DRAFTS_DIRNAME).glob(
            f"*/{artifacts.MANIFEST_NAME}"))
        if len(nested) > 1:
            for mp in nested:
                man = artifacts.read_manifest(mp)
                if not man:
                    continue
                expanded.append(_dc_replace(
                    b, batch_id=str(man.get("batch_id") or b.batch_id),
                    files=dict(man.get("files") or {}),
                    drafts_subdir=str(man.get("drafts_subdir")
                                      or f"{artifacts.DRAFTS_DIRNAME}/{mp.parent.name}"),
                ))
        else:
            expanded.append(b)
    if batch_id:
        target = str(batch_id).strip()
        expanded = [b for b in expanded if target in (b.batch_id, b.dir.name)]
    return expanded


# ------------------------------------------------------------------ 原始账单回查

def _find_source_file(basename: str, source_dirs: list[str]) -> Path | None:
    """按 basename 找原始账单文件：用户给的 source_dirs → runtime extracted 缓存。

    manifest 未存原始路径（历史批次），只能按名搜索；同名多份取第一份并在
    报告里注明路径，人工可核。找不到返回 None（报告保留 source_file/row 定位信息）。
    """
    if not basename:
        return None
    roots: list[Path] = [Path(p) for p in source_dirs if str(p).strip()]
    roots.append(runtime_dir() / "extracted")
    for root in roots:
        if not root.is_dir():
            continue
        if (root / basename).is_file():
            return root / basename
        hits = sorted(root.rglob(basename))
        if hits:
            return hits[0]
    return None


def _read_raw_row(path: Path, source_row: int, plat: str) -> dict[str, Any] | None:
    """按平台读取参数重读原始文件，取 source_row（0 基，表头后）那一行全字段。

    与 base.read 同口径：xlsx 走 _excel_opts；csv 走 read_option（encoding/
    skiprows/sep…），utf-8 失败回落 gb18030。多 sheet xlsx 逐 sheet 找行号
    落在范围内的那份（base 逐文件读，source_row 是单文件内索引）。
    """
    try:
        rules = rules_store.load_rules_map(plat)
        adapter = get_adapter(plat, rules)
        opts = adapter.read_options()
    except Exception:
        opts = {}
    try:
        if path.suffix.lower() in (".xlsx", ".xls"):
            excel_opts = {k: v for k, v in opts.items()
                          if k in ("sheet_name", "skiprows", "dtype", "usecols",
                                   "header", "skipfooter")}
            books = pd.read_excel(path, index_col=None, sheet_name=None, **excel_opts)
            for df in books.values():
                if 0 <= source_row < len(df):
                    row = df.iloc[source_row]
                    return _mask_pii({str(k): _jsonable(v) for k, v in row.items()})
            return None
        csv_opts = {k: v for k, v in opts.items()
                    if k in ("encoding", "skiprows", "sep", "header", "index_col")}
        csv_opts.setdefault("encoding", "utf-8")
        try:
            df = pd.read_csv(path, **csv_opts)
        except UnicodeDecodeError:
            csv_opts["encoding"] = "gb18030"
            df = pd.read_csv(path, **csv_opts)
        if 0 <= source_row < len(df):
            row = df.iloc[source_row]
            return _mask_pii({str(k): _jsonable(v) for k, v in row.items()})
    except Exception:
        return None
    return None


#: PII 列名关键词（2026-11-20 安全终审 P1）：原始账单行全字段贴出问题表前，
#: 命中列的**值**置 [已脱敏]（列名保留便于定类）。当前 11 平台资金流水无 PII 列，
#: 这是防格式漂移/用户 source_dirs 指到含买家信息文件的防线。
_PII_COL_KEYWORDS = ("收货人", "收件人", "买家姓名", "联系人", "手机", "电话",
                     "联系方式", "收货地址", "收件地址", "详细地址", "身份证")


def _mask_pii(row: dict[str, Any]) -> dict[str, Any]:
    out = {}
    for k, v in row.items():
        if any(kw in str(k) for kw in _PII_COL_KEYWORDS):
            out[k] = "[已脱敏]" if v not in (None, "") else v
        else:
            out[k] = v
    return out


def _jsonable(v: Any) -> Any:
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(v, (int, float, str, bool)):
        return v
    return str(v)


# ------------------------------------------------------------------ ① 未匹配映射问题表

def unmatched_issues(*, period: str, platform: str = "", shop_code: str = "",
                     batch_id: str = "", categories: str = "未匹配,其他,其它,未知",
                     sample_n: int = 5, source_dirs: list[str] | None = None,
                     progress=None) -> dict:
    """扫账单底稿未匹配行 → 问题汇总/未匹配映射问题表.xlsx（固定名覆盖）。

    三 sheet：按店铺类别汇总 / 问题明细(含原始账单字段) / 处理指引。
    原始字段回查是尽力而为：找不到原始文件时保留 source_file+source_row
    定位信息并标注「原始文件未找到」，不阻断报告。
    """
    t0 = time.time()
    period = str(period or "").strip()
    if not period:
        from .errors import ReconError
        raise ReconError("问题汇总必须指定账期 period（YYYY-MM）")
    plat = parse_platform(platform) if str(platform or "").strip() else ""
    cats = {c.strip() for c in str(categories or "").replace("，", ",").split(",") if c.strip()}
    n_sample = max(1, int(sample_n or 5))
    src_dirs = [str(p) for p in (source_dirs or [])]

    batches = _expand_bill_batches(period, plat, str(shop_code or ""), str(batch_id or ""))
    agg: list[dict] = []
    details: list[dict] = []
    raw_cache: dict[str, Path | None] = {}
    total_rows = total_rec = total_ref = 0
    n = len(batches)
    for i, b in enumerate(batches):
        df = artifacts.read_detail(batch=b)
        if df.empty or "biz_category" not in df.columns:
            continue
        hit = df[df["biz_category"].astype(str).isin(cats)]
        if hit.empty:
            continue
        bplat = str(b.platform or "")
        hint = PLATFORM_HINTS.get(bplat, _DEFAULT_HINT)
        for cat, g in hit.groupby("biz_category", sort=True):
            rec = int(g["receipt_fen"].sum())
            ref = int(g["refund_fen"].sum())
            total_rows += len(g)
            total_rec += rec
            total_ref += ref
            agg.append({
                "平台": bplat, "店铺编码": b.shop_code, "店铺名称": b.shop_name,
                "账期": b.period, "批次": b.batch_id, "业务类别": str(cat),
                "行数": int(len(g)),
                "收款(元)": round(rec / 100, 2), "退款(元)": round(ref / 100, 2),
                "净额(元)": round((rec - ref) / 100, 2),
                "映射机制提示": hint,
            })
            for r in g.head(n_sample).to_dict(orient="records"):
                sf = str(r.get("source_file") or "")
                sr = r.get("source_row")
                raw: dict | None = None
                raw_path = ""
                if sf and sr is not None:
                    if sf not in raw_cache:
                        raw_cache[sf] = _find_source_file(sf, src_dirs)
                    p = raw_cache[sf]
                    if p is not None:
                        raw_path = str(p)
                        try:
                            raw = _read_raw_row(p, int(sr), bplat)
                        except (TypeError, ValueError):
                            raw = None
                details.append({
                    "平台": bplat, "店铺编码": b.shop_code, "店铺名称": b.shop_name,
                    "业务类别": str(cat),
                    "订单编号": str(r.get("order_no") or ""),
                    "资金日期": str(r.get("fund_date") or ""),
                    "收款(元)": round(int(r.get("receipt_fen") or 0) / 100, 2),
                    "退款(元)": round(int(r.get("refund_fen") or 0) / 100, 2),
                    "原始文件": sf, "原始行号(0基)": sr,
                    "原始文件路径": raw_path or "（未找到——请给 --source_dirs 指向原始账单根目录）",
                    "原始账单字段(JSON)": json.dumps(raw, ensure_ascii=False) if raw else "",
                })
        if progress:
            progress(int((i + 1) * 80 / max(1, n)), f"未匹配问题扫描 {i + 1}/{n}")

    guide = pd.DataFrame([
        {"步骤": 1, "说明": "看「问题明细」的原始账单字段：编码类平台找新业务编码；"
                            "天猫/淘宝等组合规则平台重点看 业务类型/业务描述/备注 三字段的话术规律。"},
        {"步骤": 2, "说明": "财务定类：每个新编码/话术归哪个业务类别？是否货款？"
                            "可选：归既有类别 / 新建类别 / 挂未匹配待下期。"},
        {"步骤": 3, "说明": "编码类→upsert_rule biz_code 热修（整表覆盖语义，淘系微信用 wx_id:/wx_type: 前缀）；"
                            "话术类→改 NOTE_RULES（顺序敏感，特异关键字在前）+回归；xhs 分类在代码内必须改码。"},
        {"步骤": 4, "说明": "重跑该平台该店账单 → 复查本表金额清零或仅剩财务确认挂账部分。"},
        {"步骤": "隐私", "说明": "原始账单字段中命中个人信息列名（收货人/手机/电话/地址等）的值已置[已脱敏]，"
                              "列名保留便于定类；业务类型/业务描述/备注/编码等定类字段不受影响。"},
    ])
    out = _fixed_issues_path(period, "未匹配映射问题表")
    exporters.export_native_book(
        out.parent, file_name=out.name,
        sheets=[
            {"name": "按店铺类别汇总", "df": pd.DataFrame(agg), "kind": "yuan"},
            {"name": "问题明细(含原始字段)", "df": pd.DataFrame(details), "kind": "yuan"},
            {"name": "处理指引", "df": guide, "kind": "yuan"},
        ])
    dl = summaries._copy_download(out)
    status = "success" if not agg else "partial"
    msg = (f"未匹配映射问题表：{len(agg)} 组 / {total_rows} 行"
           f"（收款 {round(total_rec / 100, 2)} / 退款 {round(total_ref / 100, 2)} 元），"
           f"样例 {len(details)} 条" if agg else
           "未匹配映射问题表：该范围内没有未匹配/其他/未知行（映射全覆盖）")
    if progress:
        progress(100, msg)
    return {
        "status": status, "message": msg, "file": str(out),
        "downloads": [dl] if dl else [],
        "groups": len(agg), "rows": total_rows, "samples": len(details),
        "receipt_yuan": round(total_rec / 100, 2),
        "refund_yuan": round(total_ref / 100, 2),
        "raw_found": sum(1 for d in details if d["原始账单字段(JSON)"]),
        "duration_sec": round(time.time() - t0, 2),
    }


def issues_report(*, period: str, platform: str = "", shop_code: str = "",
                  batch_id: str = "", categories: str = "未匹配,其他,其它,未知",
                  sample_n: int = 5, source_dirs: list[str] | None = None,
                  progress=None) -> dict:
    """生成未匹配映射问题表（CLI issues_report 入口；bill-organizer 只有这一张表）。"""
    r1 = unmatched_issues(period=period, platform=platform, shop_code=shop_code,
                          batch_id=batch_id, categories=categories,
                          sample_n=sample_n, source_dirs=source_dirs, progress=progress)
    return {
        "status": "partial" if r1["groups"] else "success",
        "message": r1["message"],
        "files": [r1["file"]],
        "downloads": r1["downloads"],
        "unmatched": r1,
    }
