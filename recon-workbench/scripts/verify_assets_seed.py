# -*- coding: utf-8 -*-
"""Verify assets seed bootstrap in a fresh temp runtime (no real data touched)."""
import json
import os
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent  # 分发可移植：解压任意目录可跑
sys.path.insert(0, str(SKILL))

tmp = Path(tempfile.mkdtemp(prefix="seed_verify_"))
os.environ["RECON_DATA_DIR"] = str(tmp)

from core import config as cfg, shop_store  # noqa: E402

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[OK] {name}")
    else:
        FAIL += 1
        print(f"[FAIL] {name} {detail}")


check("assets seed file exists", (SKILL / "assets" / "OMS店铺.xlsx").is_file())
check("fresh runtime has no shops.json", not shop_store.shops_path().exists())
# block legacy db migration so seed path is exercised
_orig = shop_store._migrate_legacy_db
shop_store._migrate_legacy_db = lambda: []
try:
    rows = shop_store.query_shops(limit=5000)
    check("seed bootstrap rows>0", len(rows) > 0, str(len(rows)))
    check("seed version=assets-seed", all(r["version"] == "assets-seed" for r in rows))
    check("shops.json materialized", shop_store.shops_path().is_file())
    data = json.loads(shop_store.shops_path().read_text(encoding="utf-8"))
    check("shops.json rows match", len(data["rows"]) == len(rows))
    # second read must not re-seed / duplicate
    rows2 = shop_store.query_shops(limit=5000)
    check("second read stable", len(rows2) == len(rows))
    # new version import overrides by (version, shop_code); seed rows kept as history
    n = shop_store.save_shops([{"shop_code": rows[0]["shop_code"], "shop_name": "X_新店名",
                                "version": "v-test", "source_file": "t.xlsx"}])
    check("save_shops new version ok", n == 1)
    vers = {v["version"] for v in shop_store.shop_versions()}
    check("versions keep seed + new", {"assets-seed", "v-test"} <= vers, str(vers))
finally:
    shop_store._migrate_legacy_db = _orig
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)
    os.environ.pop("RECON_DATA_DIR", None)

print(f"\n==== verify_assets_seed: PASS={PASS} FAIL={FAIL} ====")
sys.exit(1 if FAIL else 0)
