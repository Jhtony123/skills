# -*- coding: utf-8 -*-
"""单批次一键体检（verify_batch，2026-11-19 专家审核 P0 落地）。

定位：分发用户在**没有影刀基准、没有数据库连接**的机器上，对任一账单/SKU
批次做文件态自洽体检。纯读底稿+交付 Excel，秒级同步返回（不是长任务）。
承接原不随包分发的 verify_match_totals 三项金额校验（货款守恒/分摊守恒/秒退相等），
并覆盖专家 C 六项核对门中可文件态计算的部分。

检查项（verdict: pass/warn/fail/skip）：
  bill  B1 行数自洽（manifest.detail_rows == len(bill_detail)）
        B2 合计自洽（Σreceipt/refund_fen == manifest.totals.bill_*_fen；goods 同理）
        B3 货款层勾稽（单源平台 Σdetail(货款) == Σgoods；京东等多源平台 skip 标注）
        B5 未匹配/其他/其它/未知 占比+金额（>0 → warn 附样例）
        B6 交付 Excel 透视 sheet 合计 == bill_detail 合计（防导出接线错，100倍探针）
  match M1 货款守恒（Σ货款金额按订单去重分侧 == bill_goods 收/退合计）
        M2 分摊守恒（Σ分摊 == Σ货款，分侧各验）
        M3 秒退一致性（两侧订单集合 + 逐单收=退金额复验）
        M4 处理意见分布（数据来源×处理意见 行数/分摊/数量；空/未知标签 → fail）
        M5 透视勾稽（店铺透视Σ分摊 == 明细分侧净额；匹配透视结算合计 == 明细Σ结算
           带符号；毛利率列非全空——假绿探针）
  cost  C1 五列守恒复验（货款/分摊/结算/数量/标准成本 vs match 底稿）
        C2 缺失统计+敞口金额（缺失行Σ分摊/1.13 ≈ 毛利高估上界）
        C3 特殊情况说明列与成本缺失原因一致性

输出契约：{status: pass|warn|fail, checks:[{id, verdict, detail}], summary}。
任一 fail → status=fail。AI 汇报义务：体检结果必须随批次交付一起汇报，fail 禁止静默。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from . import artifacts, exporters
from .config import ADVICE_CARRY, ADVICE_NO_ACTION, ADVICE_OFFSET_COST, ADVICE_OFFSET_SHIP
from .money import from_fen, sum_fen

_KNOWN_ADVICE = {ADVICE_CARRY, ADVICE_NO_ACTION, ADVICE_OFFSET_COST, ADVICE_OFFSET_SHIP}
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


def _side_net(df: pd.DataFrame, col: str) -> dict[str, int]:
    out: dict[str, int] = {}
    if df.empty or col not in df.columns or "数据来源" not in df.columns:
        return out
    for src, sub in df.groupby("数据来源", sort=False, dropna=False):
        out[str(src)] = int(sum_fen(sub[col].tolist()))
    return out


def _match_checks(batch: artifacts.BillBatch, units: list[dict]) -> list[dict]:
    out: list[dict] = []
    if not units:
        return [_check("M0", "skip", reason="无 match_detail 底稿单元")]
    # 账单侧输入（bill_goods）：按 manifest.bill_batch_id 或同店最新账单批次
    bill_batch = None
    man0 = units[0].get("manifest") or {}
    bb_id = str(man0.get("bill_batch_id") or "")
    if bb_id:
        bill_batch = artifacts.resolve_batch(batch_id=bb_id)
    if bill_batch is None:
        bill_batch = artifacts.resolve_batch(period=batch.period, platform=batch.platform,
                                             shop_code=batch.shop_code)
    goods = artifacts.read_goods(bill_batch) if bill_batch else pd.DataFrame()

    for u in units:
        label = u.get("label") or batch.dir.name
        detail = artifacts.read_match_draft(u["drafts_dir"])
        if detail.empty:
            out.append(_check(f"M0:{label}", "skip", reason="空明细"))
            continue
        pfx = f"{label}:" if u.get("label") else ""
        # M1 货款守恒第一段：明细Σ货款（分摊后重复行已 mask，直接 sum）== bill_goods
        if goods.empty:
            out.append(_check(pfx + "M1", "skip", reason="未找到对应账单批次 bill_goods"))
        else:
            sides = _side_net(detail, "货款金额")
            exp = {"收款匹配": int(sum_fen(goods["receipt_fen"].tolist())),
                   "退款匹配": int(sum_fen(goods["refund_fen"].tolist()))}
            diffs = {k: sides.get(k, 0) - v for k, v in exp.items()}
            bad = {k: v for k, v in diffs.items() if v}
            out.append(_check(pfx + "M1", "fail" if bad else "pass", side_diff_fen=diffs))
        # M2 分摊守恒（分侧）
        gross = _side_net(detail, "货款金额")
        alloc = _side_net(detail, "货款分摊金额")
        diffs = {k: alloc.get(k, 0) - gross.get(k, 0) for k in set(gross) | set(alloc)}
        bad = {k: v for k, v in diffs.items() if v}
        out.append(_check(pfx + "M2", "fail" if bad else "pass", side_diff_fen=diffs))
        # M3 秒退一致性
        if "是否秒退判断" not in detail.columns:
            out.append(_check(pfx + "M3", "skip", reason="无秒退列"))
        else:
            inst = detail[detail["是否秒退判断"].astype("string").fillna("") == "是"]
            if inst.empty:
                out.append(_check(pfx + "M3", "pass", instant_orders=0))
            else:
                rec = inst[inst.get("数据来源", pd.Series(index=inst.index, dtype="object"))
                           .astype("string").fillna("") == "收款匹配"]
                ref = inst[inst.get("数据来源", pd.Series(index=inst.index, dtype="object"))
                           .astype("string").fillna("") == "退款匹配"]
                ro = set(rec["订单编号"].astype("string").fillna(""))
                fo = set(ref["订单编号"].astype("string").fillna(""))
                sym = ro.symmetric_difference(fo)
                # 逐单金额复验（收款侧货款 vs 退款侧货款，按订单汇总）
                rg = rec.groupby("订单编号")["货款金额"].apply(lambda s: sum_fen(s.tolist()))
                fg = ref.groupby("订单编号")["货款金额"].apply(lambda s: sum_fen(s.tolist()))
                amt_bad = [str(o) for o in ro & fo if int(rg.get(o, 0)) != int(fg.get(o, 0))]
                verdict = "warn" if (sym or amt_bad) else "pass"
                out.append(_check(pfx + "M3", verdict,
                                  instant_orders=len(ro | fo),
                                  side_mismatch_orders=sorted(sym)[:10],
                                  amount_mismatch_orders=amt_bad[:10]))
        # M4 处理意见分布
        if "处理意见" not in detail.columns:
            out.append(_check(pfx + "M4", "fail", reason="明细缺处理意见列"))
        else:
            adv = detail["处理意见"].astype("string").fillna("")
            unknown = sorted(set(adv) - _KNOWN_ADVICE - {""})
            empty_n = int((adv == "").sum())
            src_col = (detail["数据来源"].astype("string").fillna("")
                       if "数据来源" in detail.columns
                       else pd.Series("", index=detail.index))
            dist = (detail.assign(_a=adv, _src=src_col)
                    .groupby(["_src", "_a"])
                    .agg(rows=("订单编号", "size"),
                         alloc_fen=("货款分摊金额", lambda s: int(sum_fen(s.tolist()))))
                    .reset_index().to_dict(orient="records"))
            verdict = "fail" if (unknown or empty_n) else "pass"
            out.append(_check(pfx + "M4", verdict, distribution=dist,
                              empty_advice_rows=empty_n, unknown_labels=unknown,
                              hint="店铺/款号透视的处理意见是写死展示标签，统计分布必须用明细"))
        # M5 透视勾稽（交付 Excel）
        out.extend(_match_pivot_checks(u, detail, pfx))
    return out


def _match_pivot_checks(u: dict, detail: pd.DataFrame, pfx: str) -> list[dict]:
    man = u.get("manifest") or {}
    fp = (man.get("files") or {}).get("excel") or ""
    if not fp or not Path(fp).is_file():
        return [_check(pfx + "M5", "skip", reason="无交付 Excel")]
    try:
        shop = pd.read_excel(fp, sheet_name=exporters.SHEET_SHOP)
        match = pd.read_excel(fp, sheet_name=exporters.SHEET_MATCH)
    except Exception as exc:
        return [_check(pfx + "M5", "skip", reason=f"读交付件失败：{exc}")]
    res: list[dict] = []
    # 店铺透视Σ分摊（退款侧为负）== 明细 收−退 净额
    got = _num_sum(shop, "货款分摊金额")
    sides = _side_net(detail, "货款分摊金额")
    exp = (sides.get("收款匹配", 0) - sides.get("退款匹配", 0)) / 100.0
    res.append(_check(pfx + "M5a", "pass" if abs(got - exp) <= _TOL_YUAN else "fail",
                      shop_pivot_total=round(got, 2), detail_net=round(exp, 2)))
    # 匹配透视结算合计（退款侧取负）== 明细Σ结算带符号（100倍探针）
    got_s = _num_sum(match, "结算金额")
    ss = _side_net(detail, "结算金额")
    exp_s = (ss.get("收款匹配", 0) - ss.get("退款匹配", 0)) / 100.0
    res.append(_check(pfx + "M5b", "pass" if abs(got_s - exp_s) <= _TOL_YUAN else "fail",
                      match_pivot_settle=round(got_s, 2), detail_settle_net=round(exp_s, 2)))
    # 毛利率列非全空（假绿探针）
    rate_cols = [c for c in shop.columns if "毛利率" in str(c)]
    if not rate_cols:
        res.append(_check(pfx + "M5c", "fail", reason="店铺透视缺毛利率列"))
    else:
        nonempty = int(pd.to_numeric(shop[rate_cols[0]], errors="coerce").notna().sum())
        res.append(_check(pfx + "M5c", "pass" if nonempty > 0 or shop.empty else "fail",
                          rate_col=rate_cols[0], nonempty_rows=nonempty, total_rows=len(shop)))
    return res


def _cost_checks(batch: artifacts.BillBatch, units: list[dict]) -> list[dict]:
    out: list[dict] = []
    for u in units:
        drafts = u["drafts_dir"]
        label = u.get("label") or batch.dir.name
        pfx = f"{label}:" if u.get("label") else ""
        cp = artifacts.resolve_table_path(drafts, "cost_detail")
        if not cp.is_file():
            out.append(_check(pfx + "C0", "skip", reason="无 cost_detail（尚未成本匹配）"))
            continue
        cost_df = artifacts._read_table(cp, int_cols=("货款分摊金额", "结算金额", "数量",
                                                      "标准成本", "采购单价", "发货成本"))
        match_df = artifacts.read_match_draft(drafts)
        # C1 五列守恒
        diffs = {}
        for c in ("货款金额", "货款分摊金额", "结算金额", "数量", "标准成本"):
            if c in cost_df.columns and c in match_df.columns:
                b = int(round(_num_sum(match_df, c)))
                a = int(round(_num_sum(cost_df, c)))
                if a != b:
                    diffs[c] = {"match": b, "cost": a}
        out.append(_check(pfx + "C1", "fail" if diffs else "pass", column_diffs=diffs))
        # C2 缺失统计+敞口
        note_col = "特殊情况说明"
        if note_col not in cost_df.columns:
            out.append(_check(pfx + "C2", "skip", reason="无特殊情况说明列"))
        else:
            notes = cost_df[note_col].astype("string").fillna("")
            miss = cost_df[notes != ""]
            if miss.empty:
                out.append(_check(pfx + "C2", "pass", missing_rows=0))
            else:
                alloc_fen = int(sum_fen(miss["货款分摊金额"].tolist())) if "货款分摊金额" in miss.columns else 0
                styles = sorted(set(miss.get("款号", pd.Series(dtype="object"))
                                    .astype("string").fillna("")) - {""})
                out.append(_check(pfx + "C2", "warn",
                                  missing_rows=int(len(miss)),
                                  by_reason=notes[notes != ""].value_counts().to_dict(),
                                  missing_styles=styles[:50],
                                  exposure_alloc_yuan=_yuan(alloc_fen),
                                  est_margin_overstate_yuan=round(alloc_fen / 100.0 / 1.13, 2),
                                  hint="缺失行成本按 0 计 → 毛利被高估；清单未清零前不要向财务出毛利结论"))
        # C3 说明列与诊断列一致性
        if "成本缺失原因" in cost_df.columns and note_col in cost_df.columns:
            reason = cost_df["成本缺失原因"].astype("string").fillna("")
            note = cost_df[note_col].astype("string").fillna("")
            bad = int(((reason != "") != (note != "")).sum())
            out.append(_check(pfx + "C3", "fail" if bad else "pass", inconsistent_rows=bad))
    return out


def verify_batch(*, batch_id: str = "", period: str = "", platform: str = "",
                 shop_code: str = "", stage: str = "all") -> dict:
    """单批次/账期一键体检。返回 {status, checks, batches, summary}。"""
    stage = str(stage or "all").strip().lower()
    targets: list[tuple[str, artifacts.BillBatch]] = []
    if batch_id:
        b = artifacts.resolve_batch(batch_id=batch_id)
        if b is not None:
            targets.append(("bill", b))
        scan_period = period or (b.period if b is not None else "")
        for st in artifacts.SKU_STATES:
            for sb in artifacts.list_sku_batches(scan_period, states=(st,)):
                if batch_id in (sb.batch_id, sb.dir.name):
                    targets.append(("sku", sb))
        if not targets:
            raise ValueError(f"找不到批次：{batch_id}")
    else:
        if not period:
            raise ValueError("period 或 batch_id 必填")
        for b in artifacts.list_batches(period=period, platform=platform,
                                        shop_code=shop_code, limit=500,
                                        include_hidden=True):
            targets.append(("bill", b))
        for sb in artifacts.list_sku_batches(period, states=artifacts.SKU_STATES,
                                             platform=platform, shop_code=shop_code):
            targets.append(("sku", sb))
        if not targets:
            raise ValueError(f"账期 {period} 没有可体检的批次")

    checks: list[dict] = []
    for kind, b in targets:
        if kind == "bill":
            if stage in ("all", "bill"):
                checks.extend({"batch": b.dir.name, **c} for c in _bill_checks(b))
        else:
            units = artifacts.sku_batch_units(b.dir)
            if stage in ("all", "match"):
                checks.extend({"batch": b.dir.name, **c} for c in _match_checks(b, units))
            if stage in ("all", "cost"):
                checks.extend({"batch": b.dir.name, **c} for c in _cost_checks(b, units))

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
