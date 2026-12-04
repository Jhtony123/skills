# -*- coding: utf-8 -*-
"""verify_batch 一键体检查证（2026-11-19 专家审核 P0 配套回归）。

纪律：临时 results 根 + 伪造批次，注入已知缺陷断言逐项 FAIL/WARN——
全部行为断言，杜绝字符串存在性断言（假绿教训）。不碰真实数据、不连库。

用法：python scripts/verify_verify_batch.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL))

import pandas as pd  # noqa: E402

from core import artifacts, checks, exporters  # noqa: E402

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[OK] {name}")
    else:
        FAIL += 1
        print(f"[FAIL] {name} {detail}")


tmp = Path(tempfile.mkdtemp(prefix="vbatch_verify_"))
_orig_output = artifacts.output_dir
artifacts.output_dir = lambda: tmp

BILL_COLS = list(artifacts.DETAIL_COLUMNS)
GOODS_COLS = list(artifacts.GOODS_COLUMNS)


def bill_row(order, cat, rec, ref, src="a.csv", row=0):
    return {"batch_id": "b", "platform": "douyin", "shop_code": "DY001",
            "shop_name": "店A", "period": "2026-10", "s_date": "2026-10-01",
            "e_date": "2026-10-31", "order_no": order, "fund_date": "2026-10-05",
            "biz_category": cat, "receipt_fen": rec, "refund_fen": ref,
            "net_fen": rec - ref, "source_file": src, "source_row": row}


def make_bill_batch(name, rows, goods_rows, *, pivot_scale=1.0, shop="DY001"):
    d = artifacts.bill_root("2026-10") / name
    (d / "底稿").mkdir(parents=True, exist_ok=True)
    det = pd.DataFrame(rows, columns=BILL_COLS)
    gd = pd.DataFrame(goods_rows, columns=GOODS_COLS)
    artifacts.write_table(d / "底稿", "bill_detail", det, BILL_COLS,
                          int_cols=("receipt_fen", "refund_fen", "net_fen", "source_row"))
    artifacts.write_table(d / "底稿", "bill_goods", gd, GOODS_COLS,
                          int_cols=("receipt_fen", "refund_fen", "net_fen", "source_row"))
    rec_y = sum(r["receipt_fen"] for r in rows) / 100.0 * pivot_scale
    ref_y = sum(r["refund_fen"] for r in rows) / 100.0 * pivot_scale
    fp = d / f"{name}_账单整理.xlsx"
    pivot = pd.DataFrame([{"店铺名称": "店A", "店铺编码": shop,
                           "账单周期": "2026年10月-2026年10月", "账单类型": "抖音",
                           "业务类别": "货款", "收款": rec_y, "退款": ref_y,
                           "现金流": rec_y - ref_y}])
    with pd.ExcelWriter(fp, engine="openpyxl") as w:
        pivot.to_excel(w, sheet_name="抖音账单透视", index=False)
    man = {"batch_id": f"bill-{name}", "platform": "douyin", "shop_code": shop,
           "shop_name": "店A", "period": "2026-10", "status": "success",
           "detail_rows": len(rows),
           "totals": {"bill_receipt_fen": sum(r["receipt_fen"] for r in rows),
                      "bill_refund_fen": sum(r["refund_fen"] for r in rows),
                      "goods_receipt_fen": sum(r["receipt_fen"] for r in goods_rows),
                      "goods_refund_fen": sum(r["refund_fen"] for r in goods_rows)},
           "files": {"excel": str(fp),
                     "excel_list": json.dumps([str(fp)], ensure_ascii=False)}}
    (d / "底稿" / "manifest.json").write_text(json.dumps(man, ensure_ascii=False),
                                              encoding="utf-8")
    return d


def match_row(order, gross, alloc, settle, src, advice, instant=""):
    return {"账单周期": "2026年10月-2026年10月", "订单编号": order, "货款金额": gross,
            "货款分摊金额": alloc, "结算金额": settle, "数量": 1, "标准成本": 500,
            "数据来源": src, "处理意见": advice, "是否秒退判断": instant,
            "巨益单据匹配状态": "已匹配", "sku": "S1", "款号": "K1"}


def make_sku_batch(name, detail_rows, *, shop_total, settle_scale=1.0,
                   rate_empty=False, shop="DY001", cost_rows=None, state=None):
    state = state or artifacts.SKU_STATE_PENDING_COST
    d = artifacts.sku_root("2026-10", state) / name
    drafts = d / "底稿"
    drafts.mkdir(parents=True, exist_ok=True)
    det = pd.DataFrame(detail_rows)
    artifacts.write_table(drafts, "match_detail", det, list(det.columns))
    fp = d / f"{name}_账单匹配结果.xlsx"
    shop_df = pd.DataFrame([{"店铺名称": "店A", "处理意见": "结转成本",
                             "货款分摊金额": shop_total,
                             "账单结算口径毛利率": (None if rate_empty else 0.5),
                             "订单结算口径毛利率": (None if rate_empty else 0.4)}])
    settle_net = sum(r["结算金额"] for r in detail_rows if r["数据来源"] == "收款匹配") \
        - sum(r["结算金额"] for r in detail_rows if r["数据来源"] == "退款匹配")
    match_df = pd.DataFrame([{"店铺名称": "店A", "款号": "K1",
                              "结算金额": settle_net / 100.0 * settle_scale}])
    with pd.ExcelWriter(fp, engine="openpyxl") as w:
        shop_df.to_excel(w, sheet_name=exporters.SHEET_SHOP, index=False)
        pd.DataFrame([{"店铺名称": "店A", "款号": "K1"}]).to_excel(
            w, sheet_name=exporters.SHEET_PRODUCT, index=False)
        match_df.to_excel(w, sheet_name=exporters.SHEET_MATCH, index=False)
        det[det["数据来源"] == "收款匹配"].to_excel(
            w, sheet_name=exporters.SHEET_RECEIPT, index=False)
        det[det["数据来源"] == "退款匹配"].to_excel(
            w, sheet_name=exporters.SHEET_REFUND, index=False)
        pd.DataFrame({"id": ["1"]}).to_excel(w, sheet_name=exporters.SHEET_OMS, index=False)
    man = {"batch_id": f"match-{name}", "platform": "douyin", "shop_code": shop,
           "period": "2026-10", "status": "success",
           "files": {"excel": str(fp)}}
    (drafts / "manifest.json").write_text(json.dumps(man, ensure_ascii=False),
                                          encoding="utf-8")
    if cost_rows is not None:
        cdf = pd.DataFrame(cost_rows)
        artifacts.write_table(drafts, "cost_detail", cdf, list(cdf.columns))
    return d


def verdict(res, cid):
    for c in res["checks"]:
        if c["id"] == cid or c["id"].endswith(":" + cid):
            return c["verdict"]
    return None


try:
    # ---------- 健康批次：全 pass ----------
    rows_ok = [bill_row("O1", "货款", 10000, 0), bill_row("O2", "货款", 0, 2000)]
    goods_ok = [{"batch_id": "b", "platform": "douyin", "shop_code": "DY001",
                 "shop_name": "店A", "period": "2026-10", "s_date": "2026-10-01",
                 "e_date": "2026-10-31", "order_no": "O1", "fund_date": "2026-10-05",
                 "receipt_fen": 10000, "refund_fen": 2000, "net_fen": 8000,
                 "match_s_date": "2026-10-01", "match_e_date": "2026-10-31",
                 "source_file": "a.csv", "source_row": 0}]
    make_bill_batch("2026-10-抖音-店A-DY001", rows_ok, goods_ok)
    det_ok = [match_row("O1", 10000, 10000, 10000, "收款匹配", "结转成本"),
              match_row("O2", 2000, 2000, 2000, "退款匹配", "冲成本")]
    make_sku_batch("2026-10-抖音-店A-DY001", det_ok, shop_total=80.0)
    res = checks.verify_batch(period="2026-10", shop_code="DY001")
    check("健康批次 status=pass", res["status"] == "pass", res["summary"])
    for cid in ("B1", "B2", "B3", "B5", "B6", "M1", "M2", "M3", "M4", "M5a", "M5b", "M5c"):
        check(f"健康 {cid}=pass", verdict(res, cid) == "pass", str(verdict(res, cid)))

    # ---------- 缺陷批次：逐项注入 ----------
    rows_bad = [bill_row("O1", "货款", 10000, 0), bill_row("O2", "货款", 0, 2000),
                bill_row("O9", "未匹配", 777, 0, src="b.csv", row=3)]
    goods_bad = [dict(goods_ok[0])]
    make_bill_batch("2026-10-抖音-店B-DY002", rows_bad, goods_bad,
                    pivot_scale=100.0, shop="DY002")  # B6 透视×100
    det_bad = [match_row("O1", 10000, 10001, 10000, "收款匹配", "结转成本", instant="是"),
               match_row("O2", 2000, 2000, 2000, "退款匹配", "冲成本")]
    cost_bad = [dict(det_bad[0], **{"特殊情况说明": "成本表无此款", "成本缺失原因": "成本表无此款"}),
                dict(det_bad[1], **{"特殊情况说明": "", "成本缺失原因": ""})]
    make_sku_batch("2026-10-抖音-店B-DY002", det_bad, shop_total=80.0,
                   settle_scale=100.0, rate_empty=True, shop="DY002", cost_rows=cost_bad)
    res = checks.verify_batch(period="2026-10", shop_code="DY002")
    check("缺陷批次 status=fail", res["status"] == "fail", res["summary"])
    check("B5 未匹配 warn", verdict(res, "B5") == "warn")
    check("B6 透视×100 fail", verdict(res, "B6") == "fail")
    check("M2 分摊差1分 fail", verdict(res, "M2") == "fail")
    check("M3 秒退两侧不一致 warn", verdict(res, "M3") == "warn")
    check("M5b 结算×100 fail", verdict(res, "M5b") == "fail")
    check("M5c 毛利率全空 fail（假绿探针）", verdict(res, "M5c") == "fail")
    check("C1 五列守恒 pass", verdict(res, "C1") == "pass")
    check("C2 缺失敞口 warn", verdict(res, "C2") == "warn")
    c2 = next(c for c in res["checks"] if c["id"].endswith("C2"))
    check("C2 敞口金额=分摊/1.13", abs(c2.get("est_margin_overstate_yuan", 0)
                                        - round(10001 / 100.0 / 1.13, 2)) < 0.011, str(c2))
    check("C3 说明列一致 pass", verdict(res, "C3") == "pass")

    # ---------- stage 过滤与空态 ----------
    res_b = checks.verify_batch(period="2026-10", shop_code="DY001", stage="bill")
    check("stage=bill 只跑 bill 段", all(c["id"].startswith("B") for c in res_b["checks"]),
          str([c["id"] for c in res_b["checks"]]))
    try:
        checks.verify_batch(period="2099-01")
        check("空账期可读报错", False)
    except ValueError as exc:
        check("空账期可读报错", "没有可体检" in str(exc))
    try:
        checks.verify_batch()
        check("缺参报错", False)
    except ValueError as exc:
        check("缺参报错", "必填" in str(exc))

    # ---------- F1 回归锚：未匹配收款行处理意见必须是「成本不做处理」 ----------
    # （2026-11-19 P0：曾预置 ADVICE_CARRY 致未匹配行错标结转成本并进透视；
    #  影刀 10 月基准 20 份收款匹配 sheet 未匹配 30269 行全部=成本不做处理）
    from core import allocation, matching  # noqa: E402
    bill = pd.DataFrame({"订单编号": ["O1", "O2"], "资金日期": ["2026-10-01", "2026-10-02"],
                         "业务类别": ["货款", "货款"], "收款": [10000, 20000], "退款": [0, 0]})
    split = matching.split_bill(bill, period="2026年10月-2026年10月")
    oms_out = pd.DataFrame({"订单编号": ["O1"], "单号": ["D1"], "id": ["1"], "sku": ["S1"],
                            "数量": [1], "结算金额": [100.0], "单据类型": ["B2C配货单"],
                            "历史对账记录": ["未对账"], "对账周期": [""]})
    mres = matching.match_all(split, {"出库": oms_out, "入库": pd.DataFrame(),
                                      "退款": pd.DataFrame()},
                              period="2026年10月-2026年10月", s_date="2026-10-01",
                              e_date="2026-10-31", shop_name="T", shop_code="T01",
                              finalize=False)
    d = mres.detail.copy()
    d["货款金额"] = d["货款金额"].map(
        lambda v: None if v is None or (isinstance(v, float) and v != v)
        or (isinstance(v, str) and not str(v).strip()) else int(v))
    d["结算金额"] = pd.to_numeric(d.get("结算金额", 0), errors="coerce").fillna(0).astype("int64")
    ar = allocation.allocate(d)
    ar.verify_or_raise("f1-anchor")
    fin = matching.finalize_detail(ar.frame, period="2026年10月-2026年10月")
    check("F1 未匹配收款行=成本不做处理",
          fin.loc[fin["订单编号"] == "O2", "处理意见"].iloc[0] == "成本不做处理")
    check("F1 已匹配收款行=结转成本",
          fin.loc[fin["订单编号"] == "O1", "处理意见"].iloc[0] == "结转成本")
    check("F1 分侧守恒门接线（side_diffs 全0）",
          ar.side_diffs and all(v == 0 for v in ar.side_diffs.values()), str(ar.side_diffs))

    # ---------- actions 接线 ----------
    import actions  # noqa: E402
    r = actions.verify_batch(period="2026-10", shop_code="DY001")
    check("actions.verify_batch ok", r["ok"] and r["data"]["status"] == "pass", r["summary"])
    r = actions.verify_batch(period="2026-10", shop_code="DY002")
    check("actions 缺陷批次 ok=False", r["ok"] is False and r["status"] == "fail", r["summary"])
finally:
    artifacts.output_dir = _orig_output
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n==== verify_verify_batch: PASS={PASS} FAIL={FAIL} ====")
sys.exit(1 if FAIL else 0)
