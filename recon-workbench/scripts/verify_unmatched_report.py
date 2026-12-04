# -*- coding: utf-8 -*-
"""unmatched_report + cost assets 样例兜底验证（2026-11-19，临时目录零碰真实数据）。

对象：actions.unmatched_report（聚合/样例/导出/空态）
     + pipeline.run_cost 的 assets 样例三级查找（只验证查找与降级标记，
       不跑真实成本匹配——那需要 SKU 底稿，属插件仓库侧 verify_cost_match 范畴，不随包）。

用法：python scripts/verify_unmatched_report.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN))

import pandas as pd  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix="um_verify_"))
os.environ["RECON_DATA_DIR"] = str(tmp / "runtime")

from core import artifacts  # noqa: E402

_orig_output_dir = artifacts.output_dir
artifacts.output_dir = lambda: tmp / "results"

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[OK] {name}")
    else:
        FAIL += 1
        print(f"[FAIL] {name} {detail}")


def make_batch(name, rows, *, platform="taobao", shop="TM001", period="2026-10"):
    d = artifacts.bill_root(period) / name
    (d / "底稿").mkdir(parents=True, exist_ok=True)
    fp = d / f"{name}_账单整理.xlsx"
    with pd.ExcelWriter(fp, engine="openpyxl") as w:
        pd.DataFrame({"x": [1]}).to_excel(w, sheet_name="汇总", index=False)
    df = pd.DataFrame(rows)
    artifacts.write_table(d / "底稿", "bill_detail", df, list(artifacts.DETAIL_COLUMNS),
                          int_cols=("receipt_fen", "refund_fen", "net_fen", "source_row"))
    man = {"batch_id": f"bill-{name}", "platform": platform, "shop_code": shop,
           "shop_name": f"{platform}_测试店", "period": period, "status": "success",
           "created_at": "2026-11-19 12:00:00", "detail_rows": len(df),
           "files": {"excel": str(fp)}}
    (d / "底稿" / "manifest.json").write_text(json.dumps(man, ensure_ascii=False), encoding="utf-8")
    return d


def row(cat, rec, ref, i, order="T123"):
    return {"batch_id": "b", "platform": "taobao", "shop_code": "TM001",
            "shop_name": "淘系_测试店", "period": "2026-10", "s_date": "2026-10-01",
            "e_date": "2026-10-31", "order_no": order, "fund_date": "2026-10-15",
            "biz_category": cat, "receipt_fen": rec, "refund_fen": ref,
            "net_fen": rec - ref, "source_file": "zfb.csv", "source_row": i}


try:
    import actions  # noqa: E402

    # period 必填门
    r = actions.unmatched_report()
    check("period 必填拒绝", not r["ok"])

    # 空态
    r = actions.unmatched_report(period="2026-10")
    check("无批次空态 ok", r["ok"] and r["data"]["batches"] == 0)

    # 造两个批次：一个含未匹配/其他，一个全已定类
    make_batch("2026-10-淘系店铺-店A-TM001", [
        row("货款", 100000, 0, 0),
        row("未匹配", 5000, 0, 1, "N001"),
        row("未匹配", 0, 3000, 2, "N002"),
        row("其他", 2000, 0, 3, "O001"),
    ])
    make_batch("2026-10-淘系店铺-店B-TM003", [row("货款", 80000, 0, 0)], shop="TM003")

    r = actions.unmatched_report(period="2026-10")
    check("报告 ok", r["ok"], r.get("summary", ""))
    d = r["data"]
    check("命中 2 个批次×类别组合", len(d["rows"]) == 2, str(d["rows"]))
    check("总行数 3", d["totals"]["rows"] == 3)
    check("收款合计 70 元", d["totals"]["receipt_yuan"] == 70.0, str(d["totals"]))
    check("退款合计 30 元", d["totals"]["refund_yuan"] == 30.0)
    um = next(x for x in d["rows"] if x["biz_category"] == "未匹配")
    check("未匹配 2 行 收50/退30", um["rows"] == 2 and um["receipt_yuan"] == 50.0
          and um["refund_yuan"] == 30.0, str(um))
    check("样例带溯源", all(s.get("source_file") and s.get("source_row") is not None
                            for s in d["samples"]))
    check("Excel 已导出", d["file"] and Path(d["file"]).is_file(), d["file"])
    check("v1.7.4 固定名+问题汇总目录", Path(d["file"]).name == "未匹配类型报告.xlsx"
          and Path(d["file"]).parent.name == "问题汇总", d["file"])
    xl = pd.ExcelFile(d["file"])
    check("Excel 两 sheet", len(xl.sheet_names) == 2, str(xl.sheet_names))
    xl.close()
    # 重跑覆盖不累积（固定名口径）
    r2 = actions.unmatched_report(period="2026-10")
    check("重跑固定名覆盖", r2["data"]["file"] == d["file"]
          and len(list(Path(d["file"]).parent.glob("未匹配类型报告*.xlsx"))) == 1,
          r2["data"]["file"])

    # 平台/店铺过滤 + 自定义类别 + 不导出
    r = actions.unmatched_report(period="2026-10", shop_code="TM003", export="0")
    check("全定类店铺→清零空态", r["ok"] and not r["data"]["rows"])
    r = actions.unmatched_report(period="2026-10", categories="其他", export="0")
    check("自定义类别只命中其他", len(r["data"]["rows"]) == 1
          and r["data"]["rows"][0]["biz_category"] == "其他")

    # CLI 接线
    cli = (PLUGIN / "recon_cli.py").read_text(encoding="utf-8")
    check("CLI 暴露 unmatched_report", '"unmatched_report"' in cli)

    # ---- cost assets 样例兜底（只验证查找层，不跑真实成本匹配）----
    from core import pipeline, shop_store  # noqa: E402

    check("assets 成本样例随包", (shop_store.assets_dir() / "物料成本_202610.xlsx").is_file())
    src = (PLUGIN / "core" / "pipeline.py").read_text(encoding="utf-8")
    check("run_cost 三级查找接线", "assets_sample" in src and "cost_source" in src)
    check("样例兜底强制降级+提示", 'status = "partial" if status == "success"' in src
          and "不是" in src and "真实成本" in src)
    # 缺省查找函数仍指向账期文件（第一优先级不被样例抢占）
    p = pipeline._default_cost_file("2026-10")
    check("账期缺省路径优先", p.name == "物料成本_202610.xlsx"
          and "assets" not in str(p), str(p))
finally:
    artifacts.output_dir = _orig_output_dir
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)
    os.environ.pop("RECON_DATA_DIR", None)

print(f"\n==== verify_unmatched_report: PASS={PASS} FAIL={FAIL} ====")
sys.exit(1 if FAIL else 0)
