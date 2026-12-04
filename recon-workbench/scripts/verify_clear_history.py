# -*- coding: utf-8 -*-
"""清空历史验证（skill 版：只清运行时记录+水位隐藏展示，不删输出目录文件）。

对象：core/artifacts.clear_history + core/joblog.clear_records（条件过滤）
     + actions.clear_history（confirm 门）+ skill 包结构静态检查。

纪律：临时 results 根 + 临时 runtime 目录 + 伪造批次/留痕/下载副本，
不碰真实结果目录、不连数据库、不发 HTTP。

用法：python scripts/verify_clear_history.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN))

import pandas as pd  # noqa: E402

from core import artifacts, config as cfg, joblog  # noqa: E402

PASS = 0
FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[OK] {name}")
    else:
        FAIL += 1
        print(f"[FAIL] {name} {detail}")


tmp = Path(tempfile.mkdtemp(prefix="clear_verify_"))
results = tmp / "results"
runtime = tmp / "runtime"
results.mkdir(parents=True)
runtime.mkdir(parents=True)

_orig_output_dir = artifacts.output_dir
_orig_runtime_dir = cfg.runtime_dir
artifacts.output_dir = lambda: results
cfg.runtime_dir = lambda: runtime


def make_bill_batch(name, period="2026-10", platform="douyin", shop="DY001"):
    d = artifacts.bill_root(period) / name
    (d / "底稿").mkdir(parents=True, exist_ok=True)
    fp = d / f"{name}_账单整理.xlsx"
    with pd.ExcelWriter(fp, engine="openpyxl") as w:
        pd.DataFrame({"店铺名称": ["店A"], "业务类别": ["货款"], "资金方向": ["收款"],
                      "金额": [100.0]}).to_excel(w, sheet_name="氚云导入模板", index=False)
        pd.DataFrame({"x": [1]}).to_excel(w, sheet_name="账单透视", index=False)
    pd.DataFrame({"order_no": ["1"], "receipt_fen": [10000]}).to_csv(
        d / "底稿" / "bill_detail.csv", index=False, encoding="utf-8-sig")
    man = {"batch_id": f"bill-{name}", "platform": platform, "shop_code": shop,
           "shop_name": "测试店", "period": period, "status": "success",
           "detail_rows": 1, "goods_rows": 1,
           "files": {"excel": str(fp), "excel_list": json.dumps([str(fp)], ensure_ascii=False)}}
    (d / "底稿" / "manifest.json").write_text(json.dumps(man, ensure_ascii=False), encoding="utf-8")
    return d, fp


def snapshot(root: Path) -> dict:
    """目录内全部文件的 (相对路径, 大小, mtime_ns) 快照。"""
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            st = p.stat()
            out[str(p.relative_to(root))] = (st.st_size, st.st_mtime_ns)
    return out


try:
    d1, fp1 = make_bill_batch("2026-10-抖音-测试店-DY001")
    d2, fp2 = make_bill_batch("2026-09-抖音-测试店2-DY002", period="2026-09", shop="DY002")
    # sku匹配/ 与 汇总/ 产物
    sku_dir = artifacts.sku_root("2026-10", artifacts.SKU_STATE_COSTED) / "2026-10-抖音-测试店-DY001"
    (sku_dir / "底稿").mkdir(parents=True, exist_ok=True)
    (sku_dir / "sku.xlsx").write_bytes(b"fake")
    sum_dir = results / "2026-10" / "汇总"
    sum_dir.mkdir(parents=True, exist_ok=True)
    (sum_dir / "账单整理透视汇总表_x.xlsx").write_bytes(b"fake")
    # 用户手工目录（非批次）。放在年月层下、账单整理/ 之外——
    # iter_batch_dirs 只下钻 账单整理/，不会把它当批次候选
    # （results 根目录直挂是旧布局批次位置，list_batches 按既有兼容行为会列出，不属本次改版范围）
    manual = results / "2026-10" / "我的手工笔记"
    manual.mkdir(parents=True)
    (manual / "note.txt").write_text("user file", encoding="utf-8")

    before = snapshot(results)

    # 留痕：3 条（10月DY001 / 9月DY002 / 10月writeback全平台）
    joblog.save_job_log("bill-1", stage="bill", status="success", platform="douyin",
                        shop_code="DY001", period="2026-10", bill_rows=1)
    joblog.save_job_log("bill-2", stage="bill", status="success", platform="douyin",
                        shop_code="DY002", period="2026-09", bill_rows=2)
    joblog.save_job_log("wb-1", stage="writeback", status="success", platform="all",
                        shop_code="", period="2026-10", matched_rows=303)
    # downloads 副本 2 个
    dl = runtime / "downloads"
    dl.mkdir(parents=True, exist_ok=True)
    (dl / "a.xlsx").write_bytes(b"x")
    (dl / "b.xlsx").write_bytes(b"y")

    # ---------------- 条件清理：只删命中留痕 ----------------
    r = artifacts.clear_history(period="2026-09")
    check("条件清理 scoped=True", r["scoped"] is True)
    check("条件清理只删1条留痕", r["joblog_removed"] == 1, str(r))
    check("条件清理 batches_deleted=0", r["batches_deleted"] == 0)
    check("条件清理 output_files_kept=True", r["output_files_kept"] is True)
    check("条件清理 downloads 保留", r["downloads_removed"] == 0 and len(list(dl.iterdir())) == 2)
    recs = joblog.read_records()
    check("条件清理后剩2条（10月两条）", len(recs) == 2
          and all(x["period"] == "2026-10" for x in recs))
    check("条件清理 输出目录零变化", snapshot(results) == before)

    # 平台+店铺组合条件
    r = artifacts.clear_history(platform="douyin", shop_code="DY001")
    check("组合条件只删 bill-1", r["joblog_removed"] == 1
          and [x["batch_id"] for x in joblog.read_records()] == ["wb-1"])

    # ---------------- 全清：留痕+downloads+水位隐藏，输出目录仍零变化 ----------------
    r = artifacts.clear_history()
    check("全清留痕1条", r["joblog_removed"] == 1 and joblog.read_records() == [])
    check("全清 downloads 2个", r["downloads_removed"] == 2 and not list(dl.iterdir()))
    check("全清 batches_deleted=0（不删批次）", r["batches_deleted"] == 0 and r["batches"] == [])
    check("全清 输出目录逐文件零变化（含mtime）", snapshot(results) == before)
    check("交付Excel仍在", fp1.is_file() and fp2.is_file())
    check("底稿仍在", (d1 / "底稿" / "bill_detail.csv").is_file()
          and (d1 / "底稿" / "manifest.json").is_file())
    check("sku匹配/汇总/手工目录仍在", sku_dir.is_dir() and sum_dir.is_dir() and manual.is_dir())

    # 2026-11-19 bugfix：全清记水位 → 展示层隐藏历史批次（页面清干净），文件不删
    check("全清记水位 batches_hidden=2", r.get("batches_hidden") == 2, str(r))
    check("水位文件已落盘", cfg.history_mark_path().is_file())
    batches = artifacts.list_batches(limit=50)
    check("清后展示层批次清空（0个）", len(batches) == 0, str([b.dir.name for b in batches]))
    cov = artifacts.coverage(limit=50)
    check("清后覆盖统计归零", cov["batch_count"] == 0 and cov["detail_rows"] == 0)
    # 执行链路不受水位影响：include_hidden / resolve_batch 仍能找到批次
    all_b = artifacts.list_batches(limit=50, include_hidden=True)
    check("执行链路仍见全部批次（2个）", len(all_b) == 2)
    rb = artifacts.resolve_batch(period="2026-10", platform="douyin", shop_code="DY001")
    check("resolve_batch 不受水位影响", rb is not None and rb.shop_code == "DY001")
    # 水位之后新整理的批次重新可见
    d3, fp3 = make_bill_batch("2026-10-抖音-新店-DY003", shop="DY003")
    vis = artifacts.list_batches(limit=50)
    check("水位后新批次可见（1个）", len(vis) == 1 and vis[0].shop_code == "DY003",
          str([b.dir.name for b in vis]))
    # 恢复历史展示 = 删水位文件
    cfg.history_mark_path().unlink()
    check("删水位后历史展示恢复（3个）", len(artifacts.list_batches(limit=50)) == 3)

    # ---------------- actions 层：confirm 门 + 归一出口 ----------------
    # 上面新增了 d3 批次，快照基线随之刷新（零变化断言针对 actions 执行本身）
    before = snapshot(results)
    import actions  # noqa: E402
    joblog.save_job_log("bill-3", stage="bill", status="success", platform="douyin",
                        shop_code="DY001", period="2026-10")
    r = actions.clear_history(confirm="")
    check("无confirm拒绝执行", r["ok"] is False and "confirm=yes" in r["summary"])
    check("拒绝后留痕未动", len(joblog.read_records()) == 1)
    r = actions.clear_history(confirm="yes")
    check("confirm=yes 执行成功", r["ok"] is True and r["data"]["joblog_removed"] == 1, r["summary"])
    check("summary 明示输出目录保留", "保留" in r["summary"], r["summary"])
    check("执行后输出目录仍零变化", snapshot(results) == before)
    r = actions.clear_history(confirm="yes", period="2026-10")
    check("条件清理归一 ok（0条也成功）", r["ok"] is True and r["data"]["scoped"] is True)

    # ---------------- skill 包结构静态检查（零宿主依赖 / 零本地库） ----------------
    check("无 ui/ 管理页（skill 形态）", not (PLUGIN / "ui").exists())
    check("无 storage.py / schema.sql（零 SQLite）",
          not (PLUGIN / "storage.py").exists() and not (PLUGIN / "schema.sql").exists())
    check("CLI 入口与契约在包内",
          (PLUGIN / "recon_cli.py").is_file() and (PLUGIN / "cli_contract.yaml").is_file())
    check("SKILL.md 在包根", (PLUGIN / "SKILL.md").is_file())
    repo_src = (PLUGIN / "core" / "repo.py").read_text(encoding="utf-8")
    check("repo 不再 import storage", "from storage import" not in repo_src)
    acts_src = (PLUGIN / "actions.py").read_text(encoding="utf-8")
    check("actions 不再依赖宿主 Job 管理器", "extensions.jobs" not in acts_src)
    check("店铺映射走 shop_store 文件态", (PLUGIN / "core" / "shop_store.py").is_file())
    # 硬闸门：旧库表写入/SQL 查询一律拒绝
    try:
        from core import repo as _repo
        _repo.insert_rows("ext_recon_workbench_shop_map", [{"shop_code": "X"}])
        check("insert_rows 硬闸门拒绝", False)
    except ValueError:
        check("insert_rows 硬闸门拒绝", True)
    try:
        _repo._query("SELECT 1")
        check("_query 硬闸门拒绝", False)
    except ValueError:
        check("_query 硬闸门拒绝", True)
finally:
    artifacts.output_dir = _orig_output_dir
    cfg.runtime_dir = _orig_runtime_dir
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n==== verify_clear_history: PASS={PASS} FAIL={FAIL} ====")
sys.exit(1 if FAIL else 0)