# -*- coding: utf-8 -*-
"""问题汇总回归（全 mock，零连库零网络）：
① 汇总表固定文件名覆盖 + 旧时间戳版本清理（用户手工文件不动）
② 未匹配映射问题表：店铺聚合/原始账单字段回查（source_dirs 命中/未命中）/组合规则提示
③ 缺成本产品清单：产品信息聚合/含税标准成本/除税参考列/DB无标准成本标注
④ issues_report 一次两表 + CLI 注册
"""
import json
import os
import sys
import tempfile
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN))

import pandas as pd  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix="issues_verify_"))
os.environ["RECON_DATA_DIR"] = str(tmp / "runtime")

from core import artifacts, issues, summaries  # noqa: E402

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[OK] {name}")
    else:
        FAIL += 1
        print(f"[FAIL] {name} {detail}")


def make_bill_batch(name, platform, shop, rows, period="2026-10"):
    d = artifacts.output_dir() / period / "账单整理" / name
    (d / "底稿").mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    artifacts.write_table(d / "底稿", "bill_detail", df, list(df.columns),
                          int_cols=("receipt_fen", "refund_fen", "net_fen", "source_row"))
    man = {"batch_id": f"bill-{name}", "platform": platform, "shop_code": shop,
           "shop_name": f"{platform}_测试店", "period": period, "status": "success",
           "created_at": "2026-11-20 12:00:00", "detail_rows": len(df), "files": {}}
    (d / "底稿" / "manifest.json").write_text(json.dumps(man, ensure_ascii=False), encoding="utf-8")
    return d


def bill_row(i, cat, rec=0, ref=0, sf="zfb.csv", order="O1"):
    return {"batch_id": "b", "platform": "taobao", "shop_code": "TM001",
            "shop_name": "淘系_测试店", "period": "2026-10", "s_date": "2026-10-01",
            "e_date": "2026-10-31", "order_no": order, "fund_date": "2026-10-15",
            "biz_category": cat, "receipt_fen": rec, "refund_fen": ref,
            "net_fen": rec - ref, "source_file": sf, "source_row": i}


try:
    # ---- ① 固定文件名覆盖 ----
    root = summaries.summary_root("2026-10")
    (root / "账单整理透视汇总表_20261119_120000.xlsx").write_bytes(b"old")
    (root / "账单整理透视汇总表_20261120_130000.xlsx").write_bytes(b"old2")
    (root / "账单整理透视汇总表_手工备份.xlsx").write_bytes(b"user")
    p = summaries._fixed_summary_path("2026-10", "账单整理透视汇总表")
    check("固定文件名", p.name == "账单整理透视汇总表.xlsx", p.name)
    check("旧时间戳版本清理", not list(root.glob("账单整理透视汇总表_2*.xlsx")))
    check("用户手工文件不动", (root / "账单整理透视汇总表_手工备份.xlsx").is_file())

    # ---- ② 未匹配映射问题表 ----
    # 原始账单 csv：淘系支付宝真实格式 = 前 4 行账单头 + gb18030 编码
    # （taobao.default_read_options: skiprows=4/encoding=gb18030），
    # 表头后第 0/1 行供 source_row 回查。mock 必须带真实头部，否则行错位。
    src_dir = tmp / "raw" / "天猫-OK" / "店"
    src_dir.mkdir(parents=True)
    (src_dir / "zfb.csv").write_text(
        "#支付宝账务明细查询\n#账号:[test@example.com]\n#起始日期:[2026-10-01]\n#------\n"
        "商户订单号,发生时间,业务类型,备注,业务描述,收入金额（+元）,支出金额（-元）\n"
        "O1,2026-10-15,9999999,新科目话术ABC,某某服务费,0,12.34\n"
        "O2,2026-10-16,8888888,另一新话术,其他费用,56.78,0\n",
        encoding="gb18030")
    make_bill_batch("2026-10-淘系店铺-测试店-TM001", "taobao", "TM001", [
        bill_row(0, "未匹配", ref=1234),
        bill_row(1, "未匹配", rec=5678, order="O2"),
        bill_row(0, "货款", rec=100),
    ])
    res = issues.unmatched_issues(period="2026-10", source_dirs=[str(tmp / "raw")])
    check("未匹配 2 行聚合", res["rows"] == 2 and res["groups"] == 1, str(res))
    check("收退金额", res["receipt_yuan"] == 56.78 and res["refund_yuan"] == 12.34, str(res))
    check("原始字段回查命中 2/2", res["raw_found"] == 2, str(res["raw_found"]))
    check("问题表落盘固定名", Path(res["file"]).name == "未匹配映射问题表.xlsx")
    xl = pd.ExcelFile(res["file"])
    check("三 sheet", xl.sheet_names == ["按店铺类别汇总", "问题明细(含原始字段)", "处理指引"],
          str(xl.sheet_names))
    det = xl.parse("问题明细(含原始字段)")
    raw0 = json.loads(det.iloc[0]["原始账单字段(JSON)"])
    check("原始行全字段", raw0.get("业务类型") == "9999999" and raw0.get("备注") == "新科目话术ABC",
          str(raw0))
    agg = xl.parse("按店铺类别汇总")
    check("店铺标明", agg.iloc[0]["店铺编码"] == "TM001" and "测试店" in str(agg.iloc[0]["店铺名称"]))
    check("淘系组合规则提示", "组合规则" in str(agg.iloc[0]["映射机制提示"])
          and "备注" in str(agg.iloc[0]["映射机制提示"]))
    xl.close()
    # 不给 source_dirs → 找不到原始文件也不阻断，保留定位信息
    res2 = issues.unmatched_issues(period="2026-10", source_dirs=[])
    check("无原始目录不阻断", res2["rows"] == 2 and res2["raw_found"] == 0, str(res2))
    # 覆盖：重跑不产生第二份
    check("问题表覆盖不累积", len(list(issues.issues_root("2026-10").glob("未匹配映射问题表*.xlsx"))) == 1)

    # ---- ③ 缺成本产品清单 ----
    sd = artifacts.output_dir() / "2026-10" / "sku匹配" / "已匹配成本" / "2026-10-淘系店铺-测试店-TM001"
    (sd / "底稿").mkdir(parents=True, exist_ok=True)
    cd = pd.DataFrame([
        {"款号": "24101AF072026", "sku": "24101AF07202601", "商品名称": "连衣裙A",
         "品牌": "QS", "品类": "连衣裙", "年份": "2024", "季节": "秋",
         "吊牌价": 59900, "标准成本单价": 4788, "数量": 2, "货款分摊金额": 30000,
         "成本缺失原因": "成本表无此款", "店铺名称": "淘系_测试店", "数据来源": "收款"},
        {"款号": "24101AF072026", "sku": "24101AF07202602", "商品名称": "连衣裙A",
         "品牌": "QS", "品类": "连衣裙", "年份": "2024", "季节": "秋",
         "吊牌价": 59900, "标准成本单价": 4788, "数量": 1, "货款分摊金额": 15000,
         "成本缺失原因": "成本表无此款", "店铺名称": "淘系_测试店", "数据来源": "收款"},
        {"款号": "", "sku": "X999", "商品名称": "无商品名称", "品牌": "", "品类": "",
         "年份": "", "季节": "", "吊牌价": 0, "标准成本单价": 0, "数量": 1,
         "货款分摊金额": 500, "成本缺失原因": "款号缺失", "店铺名称": "淘系_测试店",
         "数据来源": "收款"},
        {"款号": "OK1", "sku": "OK101", "商品名称": "正常款", "品牌": "QS", "品类": "",
         "年份": "", "季节": "", "吊牌价": 0, "标准成本单价": 100, "数量": 1,
         "货款分摊金额": 100, "成本缺失原因": "", "店铺名称": "淘系_测试店",
         "数据来源": "收款"},
    ])
    artifacts.write_table(sd / "底稿", "cost_detail", cd, list(cd.columns))
    (sd / "底稿" / "manifest.json").write_text(json.dumps(
        {"batch_id": "match-x", "platform": "taobao", "shop_code": "TM001",
         "shop_name": "淘系_测试店", "period": "2026-10"}, ensure_ascii=False), encoding="utf-8")
    # match_detail 占位（sku_batch_units 只认含 match_detail 的单元）
    artifacts.write_table(sd / "底稿", "match_detail", cd.head(1), list(cd.columns))
    r3 = issues.missing_cost_products(period="2026-10")
    check("缺成本 2 产品（正常款不進）", r3["products"] == 2, str(r3))
    check("有标准成本 1 个", r3["with_std_cost"] == 1, str(r3))
    xl = pd.ExcelFile(r3["file"])
    df = xl.parse("缺成本产品清单")
    row = df[df["款号"] == "24101AF072026"].iloc[0]
    check("按款号聚合数量", int(row["数量合计"]) == 3, str(row["数量合计"]))
    check("sku 聚合", int(row["sku数"]) == 2)
    check("分摊合计", abs(float(row["货款分摊金额合计(元)"]) - 450.0) < 0.011)
    check("含税标准成本(元)", abs(float(row["标准成本单价(含税,元)"]) - 47.88) < 0.011)
    check("除税参考=÷1.13", abs(float(row["参考除税单价(÷1.13)"]) - round(47.88 / 1.13, 2)) < 0.011,
          str(row["参考除税单价(÷1.13)"]))
    check("产品信息贴出", row["商品名称"] == "连衣裙A" and row["品牌"] == "QS"
          and abs(float(row["吊牌价(元)"]) - 599.0) < 0.011)
    row2 = df[df["缺失原因"] == "款号缺失"].iloc[0]
    check("DB无标准成本标注", "需财务直接给实际成本" in str(row2["标准成本可用性"]))
    check("处理指引含方案B", any("除税" in str(v) for v in xl.parse("处理指引")["说明"]))
    xl.close()

    # ---- ③b PII 脱敏防线（v1.7.4 安全终审）----
    masked = issues._mask_pii({"业务类型": "9999999", "备注": "新科目话术",
                               "收货人手机号": "13800000000", "收货地址": "某市某路1号",
                               "买家姓名": "张三", "收入金额（+元）": 12.34})
    check("PII 列值脱敏", masked["收货人手机号"] == "[已脱敏]"
          and masked["收货地址"] == "[已脱敏]" and masked["买家姓名"] == "[已脱敏]", str(masked))
    check("定类字段不受影响", masked["业务类型"] == "9999999"
          and masked["备注"] == "新科目话术" and masked["收入金额（+元）"] == 12.34)

    # ---- ④ issues_report + CLI 注册 ----
    r4 = issues.issues_report(period="2026-10", source_dirs=[str(tmp / "raw")])
    check("一次两表", len(r4["files"]) == 2 and all(Path(f).is_file() for f in r4["files"]))
    cli = (PLUGIN / "recon_cli.py").read_text(encoding="utf-8")
    check("CLI 注册 issues_report", '"issues_report"' in cli and "--source_dirs" in cli.replace('"source_dirs"', "--source_dirs"))
    acts = (PLUGIN / "actions.py").read_text(encoding="utf-8")
    check("actions 入口", "def issues_report(" in acts)
finally:
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n==== verify_issues: PASS={PASS} FAIL={FAIL} ====")
sys.exit(1 if FAIL else 0)