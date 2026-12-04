# -*- coding: utf-8 -*-
"""workbuddy 分发反馈修复回归（2026-11-20）。

对象（2026-11-19 接收方修复报告移植 + 检查器口径修复 + 同步模式）：
  1. 淘系微信单行「提现」：全 None map → null dtype .where 崩溃（TB002）；
  2. 快手订单流水 xlsx 无 trace 列：组件展开 int(NaN) 崩溃（KS001）；
  3. base.bill_rows source_row 字符串 nan/NaT/<NA> 判空加固；
  4. B6 京东双簿：只取京东钱包透视，不叠加结算单透视；
  5. B6 好衣库/小红书：退款净额abs vs 毛额，差=2×冲正（非负偶数分）即对平；
     100 倍接线探针仍必须 fail；
  6. start_recon --sync 1：同步直跑返回终态，不起分离 worker。

纪律：临时 results 根 + 伪造数据/mock，不碰真实结果目录、不连库。
用法：python scripts/verify_feedback_fixes.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL))

import pandas as pd  # noqa: E402

from core import artifacts, checks  # noqa: E402
from core.platforms.base import BillAdapter, ParseContext  # noqa: E402
from core.platforms.taobao import TaobaoAdapter, WECHAT_COLUMNS  # noqa: E402
from core.platforms.kuaishou import KuaishouAdapter, ORDER_COMPONENTS  # noqa: E402

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[OK] {name}")
    else:
        FAIL += 1
        print(f"[FAIL] {name} {detail}")


tmp = Path(tempfile.mkdtemp(prefix="fbfix_verify_"))
artifacts.output_dir = lambda: tmp

# ---- 1. 淘系微信单行「提现」（TB002 小样本边界）----
row = {c: "" for c in WECHAT_COLUMNS}
row.update({"入帐时间": "2026-10-15 10:00:00", "主订单id": "", "支付流水号": "P1",
            "入帐类型": "提现", "备注": "提现", "收入金额(元)": "0",
            "支出金额(元)": "100.00", "业务描述": "提现"})
tb = TaobaoAdapter()
try:
    out = tb._clean_wechat(pd.DataFrame([row]))
    check("淘系微信单行提现不崩", len(out) == 1 and "业务类别" in out.columns,
          str(out.get("业务类别")))
except Exception as e:
    check("淘系微信单行提现不崩", False, f"{type(e).__name__}: {e}")

# ---- 2. 快手订单流水 xlsx 无 trace 列（KS001）----
ks = KuaishouAdapter()
ctx = ParseContext(platform="kuaishou", shop_code="KS001", period="2026-10",
                   s_date="2026-10-01", e_date="2026-10-31")
bill = pd.DataFrame([{ "线上订单号": "K1", "资金发生日期": "2026-10-05",
                       "业务类别": "交易货款", "收款": 100.0, "退款": 0.0,
                       "__source_file__": "账单.csv", "__source_row__": 0}])
order = pd.DataFrame([{"线上订单号": "K1", "资金发生日期": "2026-10-05",
                       **{comp: (100.0 if comp == "货款" else 0.0)
                          for _raw, comp, _d in ORDER_COMPONENTS}}])
# order 刻意不带 __source_file__/__source_row__（xlsx 读取形态）
with mock.patch.object(ks, "_bill_frame", return_value=bill), \
     mock.patch.object(ks, "_order_frame", return_value=order):
    try:
        rows = ks.parse(ctx)
        goods = [r for r in rows if r.biz_category == "货款"]
        check("快手 xlsx 订单流水组件行不崩", len(goods) == 1
              and goods[0].source_row is None and goods[0].receipt_fen == 10000,
              f"goods={len(goods)}")
    except Exception as e:
        check("快手 xlsx 订单流水组件行不崩", False, f"{type(e).__name__}: {e}")

# ---- 3. base source_row 判空加固 ----
ba = BillAdapter()
df = pd.DataFrame([{"订单编号": f"O{i}", "资金日期": "2026-10-05", "业务类别": "货款",
                    "收款": 1.0, "退款": 0.0, "__source_file__": "a.csv",
                    "__source_row__": v}
                   for i, v in enumerate([float("nan"), "nan", "NaT", "None", "", 5])])
try:
    rows = ba.bill_rows(ctx, df)
    check("source_row 脏值降级 None 不崩",
          all(r.source_row is None for r in rows[:5]) and rows[5].source_row == 5,
          str([r.source_row for r in rows]))
except Exception as e:
    check("source_row 脏值降级 None 不崩", False, f"{type(e).__name__}: {e}")

# ---- 4/5. B6 口径 ----
BILL_COLS = list(artifacts.DETAIL_COLUMNS)


def bill_row(order, cat, rec, ref, plat):
    return {"batch_id": "b", "platform": plat, "shop_code": "S1", "shop_name": "店",
            "period": "2026-10", "s_date": "2026-10-01", "e_date": "2026-10-31",
            "order_no": order, "fund_date": "2026-10-05", "biz_category": cat,
            "receipt_fen": rec, "refund_fen": ref, "net_fen": rec - ref,
            "source_file": "a.csv", "source_row": 0}


def make_batch(name, plat, rows, books):
    """books: [(文件名, [(sheet名, 收款元, 退款元)])]"""
    d = artifacts.bill_root("2026-10") / name
    (d / "底稿").mkdir(parents=True, exist_ok=True)
    det = pd.DataFrame(rows, columns=BILL_COLS)
    artifacts.write_table(d / "底稿", "bill_detail", det, BILL_COLS,
                          int_cols=("receipt_fen", "refund_fen", "net_fen", "source_row"))
    artifacts.write_table(d / "底稿", "bill_goods", det, BILL_COLS,
                          int_cols=("receipt_fen", "refund_fen", "net_fen", "source_row"))
    files = []
    for fname, sheets in books:
        fp = d / fname
        with pd.ExcelWriter(fp, engine="openpyxl") as w:
            for sname, r_y, f_y in sheets:
                pd.DataFrame([{"店铺名称": "店", "店铺编码": "S1",
                               "账单周期": "2026年10月-2026年10月", "账单类型": plat,
                               "业务类别": "货款", "收款": r_y, "退款": f_y,
                               "现金流": r_y - f_y}]).to_excel(w, sheet_name=sname, index=False)
        files.append(str(fp))
    man = {"batch_id": f"bill-{name}", "platform": plat, "shop_code": "S1",
           "shop_name": "店", "period": "2026-10", "status": "success",
           "detail_rows": len(rows),
           "totals": {"bill_receipt_fen": sum(r["receipt_fen"] for r in rows),
                      "bill_refund_fen": sum(r["refund_fen"] for r in rows)},
           "files": {"excel": files[0], "excel_list": json.dumps(files, ensure_ascii=False)}}
    (d / "底稿" / "manifest.json").write_text(json.dumps(man, ensure_ascii=False), encoding="utf-8")
    return artifacts.BillBatch(batch_id=man["batch_id"], dir=d, platform=plat,
                               shop_code="S1", shop_name="店", period="2026-10")


def b6(batch):
    for c in checks._bill_checks(batch):
        if c["id"] == "B6":
            return c
    return {}


# 京东双簿：detail=钱包层 100/20 元；钱包透视一致 + 结算单透视 50/10（不叠加）
jd_rows = [bill_row("J1", "货款", 10000, 2000, "jd")]
jd_ok = make_batch("jd-ok", "jd", jd_rows, [
    ("钱包.xlsx", [("京东钱包透视", 100.0, 20.0)]),
    ("账单.xlsx", [("京东结算单透视", 50.0, 10.0)])])
c = b6(jd_ok)
check("B6 京东双簿不叠加=pass", c.get("verdict") == "pass"
      and c.get("basis") == "wallet_pivot_only", str(c))

jd_bad = make_batch("jd-bad", "jd", jd_rows, [
    ("钱包.xlsx", [("京东钱包透视", 10000.0, 20.0)]),
    ("账单.xlsx", [("京东结算单透视", 50.0, 10.0)])])
check("B6 京东钱包透视×100=fail", b6(jd_bad).get("verdict") == "fail", str(b6(jd_bad)))

# 小红书净额abs：毛额 30 元（20+10 冲正），净额 10 元 → 差 2000 分（偶数）= pass
xhs_rows = [bill_row("X1", "货款", 10000, 2000, "xhs"),
            bill_row("X2", "货款", 0, 1000, "xhs")]
xhs_ok = make_batch("xhs-ok", "xhs", xhs_rows, [
    ("小红书.xlsx", [("小红书账单透视", 100.0, 10.0)])])
c = b6(xhs_ok)
check("B6 小红书净额vs毛额=pass", c.get("verdict") == "pass"
      and c.get("gross_minus_net_fen") == 2000, str(c))

xhs_bad = make_batch("xhs-bad", "xhs", xhs_rows, [
    ("小红书.xlsx", [("小红书账单透视", 100.0, 1000.0)])])
check("B6 小红书退款×100=fail", b6(xhs_bad).get("verdict") == "fail", str(b6(xhs_bad)))

# 好衣库同口径
hyk_ok = make_batch("hyk-ok", "hyk", xhs_rows, [
    ("好衣库.xlsx", [("好衣库账单透视", 100.0, 10.0)])])
check("B6 好衣库净额vs毛额=pass", b6(hyk_ok).get("verdict") == "pass", str(b6(hyk_ok)))

# 抖音等普通平台口径不变：透视=毛额才 pass
dy_ok = make_batch("dy-ok", "douyin", xhs_rows, [
    ("抖音.xlsx", [("抖音账单透视", 100.0, 30.0)])])
check("B6 普通平台毛额口径不变=pass", b6(dy_ok).get("verdict") == "pass", str(b6(dy_ok)))
dy_net = make_batch("dy-net", "douyin", xhs_rows, [
    ("抖音.xlsx", [("抖音账单透视", 100.0, 10.0)])])
check("B6 普通平台净额≠毛额仍=fail", b6(dy_net).get("verdict") == "fail", str(b6(dy_net)))

# ---- 6. sync 同步模式 ----
import actions  # noqa: E402
import run as engine  # noqa: E402

fake = {"ok": True, "status": "success", "summary": "done", "data": {"bill_rows": 1}}
with mock.patch.object(engine, "run", return_value=fake) as mrun, \
     mock.patch("core.localjobs.start_job",
                side_effect=AssertionError("sync 模式不应起 worker")) as mjob:
    res = actions.start_recon(stage="bill", platform="douyin", period="2026-10",
                              file_paths="a.csv", sync="1")
check("sync=1 同步直跑返回终态", res.get("status") == "success"
      and res.get("data", {}).get("sync") is True and mrun.called and not mjob.called,
      str(res)[:200])

with mock.patch.object(engine, "run", side_effect=RuntimeError("boom")):
    res = actions.start_recon(stage="bill", platform="douyin", period="2026-10",
                              file_paths="a.csv", sync="1")
check("sync=1 异常转可读失败", res.get("ok") is False and "boom" in str(res.get("data")),
      str(res)[:200])

print(f"\n== verify_feedback_fixes: {PASS} passed, {FAIL} failed ==")
sys.exit(1 if FAIL else 0)