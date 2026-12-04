# -*- coding: utf-8 -*-
"""店铺编码核验验证（2026-11-20）。

对象：core/db.fetch_shop_by_orders + core/pipeline._verify_shop_code。

纪律：全 mock，不连真实 ADB、不碰真实结果目录。覆盖场景：
  1. 编码正确 → verified，不改码；
  2. 文件夹缺编码 → filled 自动补；
  3. 编码写错 → corrected 自动纠正（用户口径：以数据库为准）；
  4. 订单号全查不到 → not_found ⚠️ 报警保留原值；
  5. 反查出多个店铺 → conflict_multi ⚠️ 不自动改码；
  6. ADB 凭据未配置 → adb_unavailable ⚠️；
  7. 查询抛异常 → query_failed ⚠️ 不中断；
  8. 全部「无订单号」→ no_orders ⚠️；
  9. vip/akc（is_b2b）→ skipped_b2b 直接跳过；
 10. fetch_shop_by_orders：同 trade_no 多行取最新 order_date、空编码行忽略、
     空入参返回 {}、去重。

用法：python scripts/verify_shop_code.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

PLUGIN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN))

from core import db, pipeline  # noqa: E402
from core.config import BIZ_GOODS  # noqa: E402
from core.errors import ReconError  # noqa: E402
from core.platforms.base import NO_ORDER, BillRow  # noqa: E402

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


def rows_of(nos, cat=BIZ_GOODS):
    return [BillRow(order_no=n, fund_date="2026-10-15", biz_category=cat,
                    receipt_fen=100, refund_fen=0) for n in nos]


ADAPTER = SimpleNamespace(is_b2b=False)
B2B = SimpleNamespace(is_b2b=True)
READY = {"ready": True}
NOT_READY = {"ready": False}


def hits_for(code, sample_nos):
    return {n: {"shop_code": code, "shop_name": f"{code}_店"} for n in sample_nos}


NOS = [f"2610{i:02d}-1234567890{i:04d}" for i in range(1, 13)]
ROWS = rows_of(NOS)

# ---- 1. 编码正确 ----
with mock.patch("core.config.adb_config_status", return_value=READY), \
     mock.patch.object(db, "fetch_shop_by_orders",
                       side_effect=lambda s: hits_for("DY007", s)):
    code, info = pipeline._verify_shop_code("douyin", ADAPTER, "DY007", ROWS)
check("verified: 编码一致不改", code == "DY007" and info["status"] == "verified"
      and not info["note"], f"{code} {info['status']}")

# ---- 2. 缺编码自动补 ----
with mock.patch("core.config.adb_config_status", return_value=READY), \
     mock.patch.object(db, "fetch_shop_by_orders",
                       side_effect=lambda s: hits_for("DY016", s)):
    code, info = pipeline._verify_shop_code("douyin", ADAPTER, "", ROWS)
check("filled: 缺编码自动补", code == "DY016" and info["status"] == "filled"
      and "DY016" in info["note"], f"{code} {info['status']}")

# ---- 3. 编码写错自动纠正 ----
with mock.patch("core.config.adb_config_status", return_value=READY), \
     mock.patch.object(db, "fetch_shop_by_orders",
                       side_effect=lambda s: hits_for("DY016", s)):
    code, info = pipeline._verify_shop_code("douyin", ADAPTER, "DY007", ROWS)
check("corrected: 冲突以库为准", code == "DY016" and info["status"] == "corrected"
      and "DY007" in info["note"] and "DY016" in info["note"], f"{code} {info}")

# ---- 4. 全查不到 ----
with mock.patch("core.config.adb_config_status", return_value=READY), \
     mock.patch.object(db, "fetch_shop_by_orders", return_value={}):
    code, info = pipeline._verify_shop_code("douyin", ADAPTER, "DY007", ROWS)
check("not_found: 报警保留原值", code == "DY007" and info["status"] == "not_found"
      and info["note"].startswith("⚠️"), f"{code} {info['status']}")

# ---- 5. 多店铺冲突 ----
def mixed(s):
    out = hits_for("DY007", s)
    k = list(out)[0]
    out[k] = {"shop_code": "DY016", "shop_name": "别家"}
    return out

with mock.patch("core.config.adb_config_status", return_value=READY), \
     mock.patch.object(db, "fetch_shop_by_orders", side_effect=mixed):
    code, info = pipeline._verify_shop_code("douyin", ADAPTER, "DY007", ROWS)
check("conflict_multi: 不自动改码", code == "DY007"
      and info["status"] == "conflict_multi" and "多个店铺" in info["note"],
      f"{code} {info['status']}")

# ---- 6. ADB 未配置 ----
with mock.patch("core.config.adb_config_status", return_value=NOT_READY):
    code, info = pipeline._verify_shop_code("douyin", ADAPTER, "DY007", ROWS)
check("adb_unavailable: 报警不中断", code == "DY007"
      and info["status"] == "adb_unavailable" and info["note"].startswith("⚠️"))

# ---- 7. 查询异常 ----
with mock.patch("core.config.adb_config_status", return_value=READY), \
     mock.patch.object(db, "fetch_shop_by_orders",
                       side_effect=ReconError("boom")):
    code, info = pipeline._verify_shop_code("douyin", ADAPTER, "DY007", ROWS)
check("query_failed: 异常吞掉转报警", code == "DY007"
      and info["status"] == "query_failed" and "boom" in info["note"])

# ---- 8. 无订单号 ----
with mock.patch("core.config.adb_config_status", return_value=READY):
    code, info = pipeline._verify_shop_code("douyin", ADAPTER, "DY007",
                                            rows_of([NO_ORDER, ""]))
check("no_orders: 占位行不反查", code == "DY007" and info["status"] == "no_orders"
      and info["note"].startswith("⚠️"))

# ---- 9. B2B 跳过 ----
code, info = pipeline._verify_shop_code("vip", B2B, "VIP00101", ROWS)
check("skipped_b2b: vip/akc 跳过", code == "VIP00101"
      and info["status"] == "skipped_b2b" and not info["note"])

# ---- 10. 抽样上限与货款优先 ----
captured = {}

def cap(s):
    captured["sample"] = list(s)
    return hits_for("DY007", s)

many = rows_of([f"o{i}" for i in range(50)])
fee = rows_of(["fee1", "fee2"], cat="平台费用")
with mock.patch("core.config.adb_config_status", return_value=READY), \
     mock.patch.object(db, "fetch_shop_by_orders", side_effect=cap):
    pipeline._verify_shop_code("douyin", ADAPTER, "DY007", fee + many)
check("抽样≤8且只用货款行", len(captured["sample"]) <= 8
      and all(not x.startswith("fee") for x in captured["sample"]),
      str(captured.get("sample")))

# ---- 11. fetch_shop_by_orders SQL 层（mock 游标）----
class FakeCursor:
    def __init__(self, rows):
        self._rows = rows
        self.sql = ""
        self.params = ()

    def execute(self, sql, params):
        self.sql = sql
        self.params = params

    def fetchall(self):
        return self._rows


from contextlib import contextmanager  # noqa: E402


def fake_cursor(rows):
    @contextmanager
    def _cm():
        yield FakeCursor(rows)
    return _cm


# 同 trade_no 两行：取最新 order_date 的店铺；空 shop_code 行忽略
db_rows = [
    ("A1", "DY007", "旧名", "2026-10-01"),
    ("A1", "DY016", "新名", "2026-10-05"),
    ("A2", None, "无编码", "2026-10-02"),
    ("A3", "TM001", "天猫", "2026-10-03"),
]
with mock.patch.object(db, "adb_cursor", fake_cursor(db_rows)):
    out = db.fetch_shop_by_orders(["A1", "A2", "A3", "A1", " "])
check("db: 同号取最新+空码忽略+去重",
      out == {"A1": {"shop_code": "DY016", "shop_name": "新名"},
              "A3": {"shop_code": "TM001", "shop_name": "天猫"}}, str(out))

check("db: 空入参返回 {}", db.fetch_shop_by_orders([]) == {})

with mock.patch.object(db, "adb_cursor", fake_cursor([])):
    check("db: 无数据返回 {} 不抛", db.fetch_shop_by_orders(["X"]) == {})


def boom_cm():
    @contextmanager
    def _cm():
        raise RuntimeError("conn refused")
        yield  # pragma: no cover
    return _cm


try:
    with mock.patch.object(db, "adb_cursor", boom_cm()):
        db.fetch_shop_by_orders(["X"])
    check("db: 连接失败抛 ReconError", False, "未抛异常")
except ReconError as e:
    check("db: 连接失败抛 ReconError", "反查店铺编码失败" in str(e))

print(f"\n== verify_shop_code: {PASS} passed, {FAIL} failed ==")
sys.exit(1 if FAIL else 0)