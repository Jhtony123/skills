# -*- coding: utf-8 -*-
"""单批次一键体检（verify_batch，2026-11-19 专家审核 P0 落地）。

定位：分发用户在**没有基准、没有外部系统连接**的机器上，对任一账单批次做文件态自洽体检。纯读底稿+交付 Excel，秒级同步返回（不是长任务）。
承接原不随包分发的 verify_match_totals 三项金额校验（货款守恒/分摊守恒/秒退相等），
并覆盖专家 C 六项核对门中可文件态计算的部分。

检查项（verdict: pass/warn/fail/skip）：
  bill  B1 行数自洽（manifest.detail_rows == len(bill_detail)）
        B2 合计自洽（Σreceipt/refund_fen == manifest.totals.bill_*_fen；goods 同理）
        B3 货款层勾稽（单源平台 Σdetail(货款) == Σgoods；京东等多源平台 skip 标注）
        B5 未匹配/其他/其它/未知 占比+金额（>0 → warn 附样例）
        B6 交付 Excel 透视 sheet 合计 == bill_detail 合计（防导出接线错，100倍探针）
输出契约：{status: pass|warn|fail, checks:[{id, verdict, detail}], summary}。
任一 fail → status=fail。AI 汇报义务：体检结果必须随批次交付一起汇报，fail 禁止静默。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from . import artifacts, exporters
from .money import from_fen, sum_fen

_UNMATCHED_CATS = ("未匹配", "其他", "其它", "未知")
_TOL_YUAN = 0.011


def _check(cid: str, verdict: str, **detail: Any) -> dict:
    return {"id": cid, "verdict": verdict, **detail}


def _yuan(fen: int | float) -> float:
    return round(float(from_fen(int(fen or 0))), 2)


def _num_sum(df: pd.DataFrame, col: str) -> float:
    if df.empty or col not in df.columns:
        return 0.0
    return float(pd.to_numeric(df[col], errors="coerce").fillna(0).sum())


def _bill_checks(batch: artifacts.BillBatch) -> list[dict]:
    out: list[dict] = []
    detail = artifacts.read_detail(batch)
    goods = artifacts.read_goods(batch)
    man = artifacts.read_manifest(artifacts.manifest_path_for(batch.dir))
    totals = dict(man.get("totals") or batch.totals or {})

    # B1 行数自洽
    exp_rows = man.get("detail_rows")
    if exp_rows is None:
        out.append(_check("B1", "skip", reason="manifest 无 detail_rows"))
    else:
        ok = int(exp_rows) == len(detail)
        out.append(_check("B1", "pass" if ok else "fail",
                          manifest_rows=int(exp_rows), detail_rows=len(detail)))
    # B2 合计自洽（分位精确）
    if not totals or detail.empty:
        out.append(_check("B2", "skip", reason="无 manifest totals 或空明细"))
    else:
        diffs = {}
        for key, col in (("bill_receipt_fen", "receipt_fen"), ("bill_refund_fen", "refund_fen")):
            if key in totals and col in detail.columns:
                d = int(sum_fen(detail[col].tolist())) - int(totals[key])
                if d:
                    diffs[key] = d
        for key, col in (("goods_receipt_fen", "receipt_fen"), ("goods_refund_fen", "refund_fen")):
            if key in totals and not goods.empty and col in goods.columns:
                d = int(sum_fen(goods[col].tolist())) - int(totals[key])
                if d:
                    diffs[key] = d
        out.append(_check("B2", "fail" if diffs else "pass", diff_fen=diffs))
    # B3 货款层勾稽（多源平台口径刻意不同 → skip）
    multi_source = str(batch.platform or "") in ("jd",)
    if multi_source:
        out.append(_check("B3", "skip", reason="多源平台账单层≠货款层（京东专属口径），用 M1 对 bill_goods 验"))
    elif detail.empty or goods.empty or "biz_category" not in detail.columns:
        out.append(_check("B3", "skip", reason="缺底稿或列"))
    else:
        g = detail[detail["biz_category"].astype("string").fillna("") == "货款"]
        dr = int(sum_fen(g["receipt_fen"].tolist())) - int(sum_fen(goods["receipt_fen"].tolist()))
        df_ = int(sum_fen(g["refund_fen"].tolist())) - int(sum_fen(goods["refund_fen"].tolist()))
        out.append(_check("B3", "fail" if (dr or df_) else "pass",
                          receipt_diff_fen=dr, refund_diff_fen=df_))
    # B5 未匹配探查
    if detail.empty or "biz_category" not in detail.columns:
        out.append(_check("B5", "skip", reason="空明细"))
    else:
        cats = detail["biz_category"].astype("string").fillna("")
        sub = detail[cats.isin(_UNMATCHED_CATS)]
        if sub.empty:
            out.append(_check("B5", "pass", unmatched_rows=0))
        else:
            agg = (sub.assign(_c=cats[sub.index])
                   .groupby("_c")
                   .agg(rows=("order_no", "size"),
                        receipt_fen=("receipt_fen", lambda s: int(sum_fen(s.tolist()))),
                        refund_fen=("refund_fen", lambda s: int(sum_fen(s.tolist()))))
                   .reset_index())
            samples = sub.head(5).to_dict(orient="records")
            out.append(_check("B5", "warn", unmatched_rows=int(len(sub)),
                              by_category=agg.to_dict(orient="records"),
                              samples=[{k: s.get(k) for k in
                                        ("order_no", "fund_date", "biz_category",
                                         "source_file", "source_row")} for s in samples],
                              hint="走 unmatched_report→财务定类→upsert_rule 闭环，不许静默交付"))
    # B6 交付透视 vs 底稿（100倍接线探针）
    excels = artifacts._json_list((man.get("files") or {}).get("excel_list")) or (
        [(man.get("files") or {}).get("excel")] if (man.get("files") or {}).get("excel") else [])
    excels = [e for e in excels if e]
    if not excels:
        excels = [str(p) for p in Path(batch.dir).glob("*.xlsx")
                  if not p.name.startswith("~$")]
    if not excels or detail.empty:
        out.append(_check("B6", "skip", reason="无交付 Excel 或空明细"))
    else:
        from .summaries import BILL_PIVOT_COLUMNS
        plat = str(batch.platform or "")
        # 京东双簿（2026-11-20 workbuddy 反馈归因修复）：一个批次出 钱包整理+账单整理
        # 两本簿各有透视；bill_detail 是钱包层口径，只取「京东钱包透视」对账，
        # 结算单透视是匹配层参考簿，加总必然双倍（差额恰=结算单透视金额）。
        jd_wallet_only = plat == "jd"
        # 好衣库/小红书（同上反馈）：透视退款=「净额取 abs」（与原始动账金额一致），
        # 明细退款=「逐行取 abs」毛额（冲正行加大总额）。口径差非丢钱：
        # 毛额-净额 = 2×Σ冲正行金额（分位必为非负偶数）。退款侧改验该不变量，
        # 100 倍接线探针仍有效（透视×100 → 净额>毛额 → fail）。
        net_abs_refund = plat in ("hyk", "xhs")
        got_r = got_f = 0.0
        hit = False
        for fp in excels:
            try:
                xl = pd.ExcelFile(fp)
            except Exception:
                continue
            for name in xl.sheet_names:
                if jd_wallet_only and name != "京东钱包透视":
                    continue
                try:
                    df = xl.parse(name)
                except Exception:
                    continue
                if all(c in df.columns for c in BILL_PIVOT_COLUMNS):
                    hit = True
                    got_r += _num_sum(df, "收款")
                    got_f += _num_sum(df, "退款")
        if not hit:
            out.append(_check("B6", "skip", reason="交付件无 8 列透视 sheet"))
        else:
            exp_r = _yuan(sum_fen(detail["receipt_fen"].tolist()))
            exp_f = _yuan(sum_fen(detail["refund_fen"].tolist()))
            ok_r = abs(got_r - exp_r) <= _TOL_YUAN
            extra: dict[str, Any] = {}
            if net_abs_refund:
                gross_fen = int(sum_fen(detail["refund_fen"].tolist()))
                net_fen = int(round(got_f * 100))
                diff_fen = gross_fen - net_fen
                # 元→分浮点换算容差 ±2 分；口径不变量=非负偶数（2×冲正金额）
                ok_f = (diff_fen >= -2) and (diff_fen % 2 == 0 or abs(diff_fen) <= 2)
                extra = {"refund_basis": "net_abs_vs_gross",
                         "gross_minus_net_fen": diff_fen,
                         "note": "透视退款=净额abs（原始动账口径），明细=逐行abs毛额；"
                                 "差=2×冲正行金额（非负偶数分）即对平，非丢钱"}
            else:
                ok_f = abs(got_f - exp_f) <= _TOL_YUAN
            if jd_wallet_only:
                extra["basis"] = "wallet_pivot_only"
                extra["note"] = "京东双簿：只取京东钱包透视对 bill_detail（钱包层）；结算单透视不叠加"
            out.append(_check("B6", "pass" if (ok_r and ok_f) else "fail",
                              pivot_receipt=round(got_r, 2), detail_receipt=exp_r,
                              pivot_refund=round(got_f, 2), detail_refund=exp_f,
                              **extra))
    return out


def verify_batch(*, batch_id: str = "", period: str = "", platform: str = "",
                 shop_code: str = "", stage: str = "all") -> dict:
    """单批次/账期一键体检（仅账单整理）。返回 {status, checks, batches, summary}。"""
    targets: list[artifacts.BillBatch] = []
    if batch_id:
        b = artifacts.resolve_batch(batch_id=batch_id)
        if b is None:
            raise ValueError(f"找不到批次：{batch_id}")
        targets.append(b)
    else:
        if not period:
            raise ValueError("period 或 batch_id 必填")
        targets = artifacts.list_batches(period=period, platform=platform,
                                         shop_code=shop_code, limit=500,
                                         include_hidden=True)
        if not targets:
            raise ValueError(f"账期 {period} 没有可体检的批次")

    checks: list[dict] = []
    for b in targets:
        checks.extend({"batch": b.dir.name, **c} for c in _bill_checks(b))

    n_fail = sum(1 for c in checks if c["verdict"] == "fail")
    n_warn = sum(1 for c in checks if c["verdict"] == "warn")
    n_skip = sum(1 for c in checks if c["verdict"] == "skip")
    status = "fail" if n_fail else ("warn" if n_warn else "pass")
    summary = (f"体检 {len(targets)} 批次 / {len(checks)} 项："
               f"{'❌ ' + str(n_fail) + ' 项 FAIL' if n_fail else '无 FAIL'}"
               f"{'，⚠️ ' + str(n_warn) + ' 项 WARN' if n_warn else ''}"
               f"{'，' + str(n_skip) + ' 项跳过（绿的范围不含这些项）' if n_skip else ''}")
    return {"status": status, "checks": checks, "batches": len(targets),
            "fail": n_fail, "warn": n_warn, "skip": n_skip, "summary": summary}
