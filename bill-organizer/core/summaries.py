"""独立透视汇总工具（承接历史基准 final_bill_pivot 口径）。

两个纯本地聚合服务（纯本地聚合、不修改任何批次产物）：
  · bill_pivot_summary  店铺账单整理透视汇总：
      扫账单整理批次交付 Excel 里的 8 列透视 sheet（各平台 sheet 名不同，
      按列结构识别而非「第 2 个 sheet」位置假设），concat 成
      「账单整理透视汇总表.xlsx」（单 sheet，8 列，元）。
  
      扫 下游批次交付 Excel 的 5 个 sheet（店铺数据透视/款号数据透视/匹配透视/
      收款匹配/退款匹配），三张透视 concat；收退款明细按 店铺名称×订单年月
      汇总货款分摊金额后 outer merge（原 final_pivot 口径），输出
      「下游对账数据透视汇总表.xlsx」4 sheet（固定名覆盖，v1.7.3）。

相对原脚本的优化适配：
  · 原平铺目录 glob → 按文件态布局发现批次
    （账单整理/{批次}、下游分区（本技能不创建）/{状态}/{批次}），period 必填防跨账期叠加；
    
    唯品会多旬交付件逐份计入；排除 ~$ 临时文件与 汇总/ 输出目录防自吞
  · 原 final_bill_pivot 读 sheet_name=1（位置假设，平台 sheet 序一变就错）
    → 按 8 列结构识别透视 sheet；缺列文件记入 skipped 清单而非整体抛错
  · 原读失败 print 吞掉 → 逐文件聚合 errors/skipped，汇总终态如实报
  · 输出落 {results}/{YYYY-MM}/汇总/（2026-11-20 v1.7.3 用户口径：固定文件名
    直接覆盖不留历史版本；写前清本工具旧时间戳版本，用户手工文件不动），
    同步 downloads 副本供聊天下载
"""
from __future__ import annotations

import re
import shutil
import time
from pathlib import Path

import pandas as pd

from . import artifacts, exporters
from .config import runtime_dir
from .errors import DataSourceEmpty, ReconError

#: 账单透视 8 列（原 final_bill_pivot required_columns，逐字一致）
BILL_PIVOT_COLUMNS = ("店铺名称", "店铺编码", "账单周期", "账单类型", "业务类别", "收款", "退款", "现金流")

#:
SUMMARY_DIRNAME = "汇总"


def summary_root(period: str) -> Path:
    d = artifacts.output_dir() / artifacts.period_month(period) / SUMMARY_DIRNAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def _fixed_summary_path(period: str, stem: str) -> Path:
    """汇总表固定文件名（2026-11-20 用户需求：不保留历史版本，直接覆盖原表）。

    写前清掉同 stem 的旧时间戳版本（{stem}_YYYYMMDD_HHMMSS.xlsx）——只删本工具
    生成的带时间戳命名，用户手工文件（无时间戳后缀模式）不动。
    """
    root = summary_root(period)
    for old in root.glob(f"{stem}_*.xlsx"):
        if re.fullmatch(rf"{re.escape(stem)}_\d{{8}}_\d{{6}}\.xlsx", old.name):
            try:
                old.unlink()
            except OSError:
                pass
    return root / f"{stem}.xlsx"


def _deliver_excels(batch_dir: Path) -> list[Path]:
    """批次根目录交付 xlsx（不递归：底稿/汇总/下载副本都不算交付件）。"""
    return sorted(
        p for p in Path(batch_dir).glob("*.xlsx")
        if p.is_file() and not p.name.startswith("~$") and ".cost-tmp" not in p.name
    )


def _copy_download(path: Path) -> dict | None:
    try:
        dl_dir = runtime_dir() / "downloads"
        dl_dir.mkdir(parents=True, exist_ok=True)
        dl_name = f"{time.strftime('%Y%m%d_%H%M%S')}_{path.name}"
        shutil.copy2(path, dl_dir / dl_name)
        return {"name": path.name, "path": str(dl_dir / dl_name)}
    except OSError:
        return None


def _num(df: pd.DataFrame, cols, warnings: list | None = None, ctx: str = "") -> pd.DataFrame:
    """金额列转数值。coerce 失败且原值非空的单元格计数进 warnings——
    文本型金额静默归 0 是「假绿」温床（2026-11-19 专家审核），必须显式暴露。"""
    for c in cols:
        if c in df.columns:
            raw = df[c]
            num = pd.to_numeric(raw, errors="coerce")
            if warnings is not None:
                bad = num.isna() & raw.notna() & (raw.astype("string").str.strip() != "")
                n_bad = int(bad.sum())
                if n_bad:
                    warnings.append({"file": ctx, "column": c, "coerced_cells": n_bad,
                                     "hint": "文本型金额被按 0 计，先查导出列格式漂移"})
            df[c] = num.fillna(0.0)
    return df


def _dup_shop_dirs(batches: list) -> list[dict]:
    """同店多目录检测（VIP/AKC 目录名不含店铺/不清目录，旧布局残留会双计——
    DY00Y 重跑叠加同款坑换了入口）。只警告不自动收敛，由 AI 向用户确认。"""
    groups: dict[tuple, list] = {}
    for b in batches:
        plat = str(getattr(b, "platform", "") or "")
        code = str(getattr(b, "shop_code", "") or "")
        # 爱库存/唯品会一渠道多店共用目录（目录名不含店铺段），同平台多目录属正常
        if not code or plat in ("akc", "vip"):
            continue
        groups.setdefault((plat, code), []).append(b.dir.name)
    return [{"platform": k[0], "shop_code": k[1], "dirs": v}
            for k, v in groups.items() if len(v) > 1]


# ------------------------------------------------------------------ 账单整理透视汇总

def bill_pivot_summary(
    *,
    period: str,
    platform: str = "",
    shop_code: str = "",
    bill_batch_id: str = "",
    progress=None,
) -> dict:
    """店铺账单整理透视汇总（历史基准 final_bill_pivot 口径）。

    返回 {status, message, file, downloads, rows, totals, batches, files, skipped, errors}。
    """
    t0 = time.time()
    period = str(period or "").strip()
    if not period:
        raise ReconError("账单透视汇总必须指定账期 period（YYYY-MM）")

    batches = artifacts.list_batches(period=period, platform=platform,
                                     shop_code=shop_code, limit=500,
                                     include_hidden=True)
    # 唯品会多旬共用批次目录（2026-11-20 修复）：manifest_path_for 只取最新旬，
    # 其 excel_list 只含最新旬交付件 → 汇总漏前两旬（2026-10 实测漏约 5232 万收款）。
    # 底稿/ 下有多份旬 manifest 时展开为逐旬子批次：各旬透视对各自旬底稿对平。
    from dataclasses import replace as _dc_replace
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
                    b,
                    batch_id=str(man.get("batch_id") or b.batch_id),
                    files=dict(man.get("files") or {}),
                    drafts_subdir=str(man.get("drafts_subdir")
                                      or f"{artifacts.DRAFTS_DIRNAME}/{mp.parent.name}"),
                    s_date=str(man.get("s_date") or b.s_date),
                    e_date=str(man.get("e_date") or b.e_date),
                    totals=dict(man.get("totals") or {}),
                ))
        else:
            expanded.append(b)
    batches = expanded
    if bill_batch_id:
        target = str(bill_batch_id).strip()
        batches = [b for b in batches if target in (b.batch_id, b.dir.name)]
    if not batches:
        raise DataSourceEmpty("没有可汇总的账单整理批次，请先执行「账单整理」",
                              detail={"period": period, "platform": platform,
                                      "shop_code": shop_code})

    parts: list[pd.DataFrame] = []
    skipped: list[dict] = []
    errors: list[dict] = []
    warnings: list[dict] = []
    mismatch: list[dict] = []
    unchecked: list[dict] = []
    dup_dirs = _dup_shop_dirs(batches)
    if dup_dirs:
        warnings.append({"kind": "duplicate_shop_dirs", "dirs": dup_dirs,
                         "hint": "同店多目录并存（VIP/AKC/旧布局残留），汇总可能双计——先与用户确认保留哪个"})
    n_files = 0
    n = len(batches)
    for i, b in enumerate(batches):
        excels = artifacts._json_list(b.files.get("excel_list")) or (
            [b.files["excel"]] if b.files.get("excel") else [])
        if not excels:
            excels = [str(p) for p in _deliver_excels(b.dir)]
        if not excels:
            skipped.append({"batch": b.dir.name, "reason": "批次无交付 Excel"})
            continue
        batch_parts: list[pd.DataFrame] = []
        # 对平门口径与 checks.B6 对齐（2026-11-20：v1.6 B6 修复只落 checks.py，
        # 汇总对平门仍用旧口径把京东双簿/hyk/xhs 净额vs毛额误报不平）。
        # 只改「对平比较的取数口径」，汇总交付 parts 与容差 ±0.01 不动。
        plat = str(b.platform or "")
        jd_wallet_only = plat == "jd"
        net_abs_refund = plat in ("hyk", "xhs")
        for fp in excels:
            p = Path(fp)
            n_files += 1
            try:
                xl = pd.ExcelFile(p)
            except Exception as exc:
                errors.append({"file": p.name, "error": f"{type(exc).__name__}: {str(exc)[:160]}"})
                continue
            hit = False
            for name in xl.sheet_names:
                try:
                    df = xl.parse(name)
                except Exception:
                    continue
                if not all(c in df.columns for c in BILL_PIVOT_COLUMNS):
                    continue
                # 京东双簿（2026-11-25 用户口径）：结算单整理簿仅作参考，
                # 完全不纳入汇总交付与对平门——只取「京东钱包透视」
                # （替换机制下已含结算单货款口径，叠加结算单透视会双计）。
                if jd_wallet_only and name != "京东钱包透视":
                    continue
                hit = True
                sub = df.loc[:, list(BILL_PIVOT_COLUMNS)].copy()
                sub = _num(sub, ("收款", "退款", "现金流"), warnings, ctx=p.name)
                parts.append(sub)
                batch_parts.append(sub)
            if not hit:
                if jd_wallet_only and "_京东账单整理" in p.name:
                    # 京东结算单整理簿 = 参考簿（2026-11-25 用户口径），
                    # 设计上不纳入汇总，记 informational 不降级。
                    unchecked.append({"batch": b.dir.name, "file": p.name,
                                      "reason": "京东结算单整理簿仅作参考，不纳入汇总（正常）"})
                elif "账单分类明细" in p.name:
                    # 淘系明细簿设计上无透视 sheet（platform-taobao.md 已注明属正常），
                    # 记 informational 不降级；汇总数不受影响。
                    unchecked.append({"batch": b.dir.name, "file": p.name,
                                      "reason": "账单分类明细簿本无透视 sheet（正常，不计入对平）"})
                else:
                    skipped.append({"batch": b.dir.name, "file": p.name,
                                    "reason": "未找到 8 列账单透视 sheet"})
        # 对平门（2026-11-19 专家审核 P0）：本批次透视合计 vs bill_detail 底稿合计。
        # 汇总此前是纯 concat——上游导出缺陷（如 100 倍接线事故）会被忠实继承且全绿。
        # 无底稿的批次记 unchecked（不降级，但汇报必须说明绿的范围）。
        if batch_parts:
            try:
                detail = artifacts.read_detail(b)
            except Exception:
                detail = pd.DataFrame()
            if detail.empty or "receipt_fen" not in detail.columns:
                unchecked.append({"batch": b.dir.name, "reason": "无 bill_detail 底稿，跳过对平"})
            else:
                bp = pd.concat(batch_parts, ignore_index=True)
                exp_rec = round(float(detail["receipt_fen"].sum()) / 100.0, 2)
                exp_ref = round(float(detail["refund_fen"].sum()) / 100.0, 2)
                got_rec = round(float(bp["收款"].sum()), 2)
                got_ref = round(float(bp["退款"].sum()), 2)
                ok_rec = abs(got_rec - exp_rec) <= 0.011
                if net_abs_refund:
                    # hyk/xhs：透视退款=净额abs，明细=逐行abs毛额；
                    # 不变量=毛额-净额为非负偶数分（2×冲正金额），与 checks.B6 同口径。
                    gross_fen = int(detail["refund_fen"].sum())
                    net_fen = int(round(got_ref * 100))
                    diff_fen = gross_fen - net_fen
                    ok_ref = (diff_fen >= -2) and (diff_fen % 2 == 0 or abs(diff_fen) <= 2)
                else:
                    ok_ref = abs(got_ref - exp_ref) <= 0.011
                if not ok_rec or not ok_ref:
                    mismatch.append({
                        "batch": b.dir.name,
                        "pivot_receipt": got_rec, "detail_receipt": exp_rec,
                        "pivot_refund": got_ref, "detail_refund": exp_ref,
                        "hint": "透视与底稿不平——先查导出金额列接线/类别漏行，禁止调容差放行",
                    })
        if progress:
            progress(int((i + 1) * 90 / n), f"账单透视汇总 {i + 1}/{n} 批次")

    if not parts:
        return {
            "status": "skipped",
            "message": f"没有可汇总的账单透视（{n_files} 个文件，{len(skipped)} 跳过 / {len(errors)} 读失败）",
            "file": "", "downloads": [], "rows": 0, "totals": {},
            "batches": len(batches), "files": n_files,
            "skipped": skipped, "errors": errors,
            "mismatch": mismatch, "unchecked": unchecked, "warnings": warnings,
            "duration_sec": round(time.time() - t0, 2),
        }

    merged = pd.concat(parts, ignore_index=True).loc[:, list(BILL_PIVOT_COLUMNS)]
    out = _fixed_summary_path(period, "账单整理透视汇总表")
    with pd.ExcelWriter(str(out), engine=exporters._excel_engine()) as writer:
        merged.to_excel(writer, sheet_name="账单整理透视汇总表", index=False)
    dl = _copy_download(out)
    totals = {
        "收款": round(float(merged["收款"].sum()), 2),
        "退款": round(float(merged["退款"].sum()), 2),
        "现金流": round(float(merged["现金流"].sum()), 2),
        "店铺数": int(merged["店铺名称"].nunique()),
    }
    # 终态诚实（2026-11-19 专家审核 P1）：对平不平/有批次未纳入/读失败/文本金额被吞
    # 一律降 partial 并在 message 首句明示——「汇总完成」不等于「全月数据都在且对平」。
    degraded = bool(mismatch or skipped or errors or warnings)
    status = "partial" if degraded else "success"
    issues = []
    if mismatch:
        issues.append(f"{len(mismatch)} 批次透视与底稿不平（{mismatch[0]['batch']} 等）")
    if skipped or errors:
        issues.append(f"{len(skipped)} 批次跳过 / {len(errors)} 文件读失败")
    if warnings:
        issues.append(f"{len(warnings)} 项警告（文本金额/同店多目录）")
    msg = (f"账单整理透视汇总完成：{len(batches)} 批次 / {n_files} 文件 → "
           f"{len(merged)} 行（收款 {totals['收款']} / 退款 {totals['退款']} / "
           f"现金流 {totals['现金流']} 元）")
    if issues:
        msg = "⚠️ " + "；".join(issues) + "。" + msg
    if unchecked:
        msg += f"（{len(unchecked)} 批次无底稿未对平，绿的范围不含这些批次）"
    if progress:
        progress(100, f"账单透视汇总完成：{len(merged)} 行")
    return {
        "status": status,
        "message": msg,
        "file": str(out), "downloads": [dl] if dl else [],
        "rows": len(merged), "totals": totals,
        "batches": len(batches), "files": n_files,
        "skipped": skipped, "errors": errors,
        "mismatch": mismatch, "unchecked": unchecked, "warnings": warnings,
        "duration_sec": round(time.time() - t0, 2),
    }


