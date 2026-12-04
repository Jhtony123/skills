"""店铺映射的**文件化**存储（2026-11-19 skill 化：彻底去 SQLite）。

【skill 化改版】原插件版数据库唯一保留表 ext_recon_workbench_shop_map
迁到运行时目录 shops.json。整个对账流程从此零本地数据库：
  · 店铺映射   -> {runtime}/shops.json          （本模块）
  · 平台规则   -> {skill}/rules/{platform}.json （core/rules_store.py）
  · 作业留痕   -> {runtime}/logs/jobs.jsonl     （core/joblog.py）
  · 对账产物   -> {results_root}/…              （core/artifacts.py）
巨益 ADB / 氚云是**外部系统**（取数/回传/推送），不属于本地落库，凭据仍走环境变量。

文件格式（version=1）：
{
  "version": 1,
  "updated_at": "2026-11-19 12:00:00",
  "rows": [
    {"shop_code": "DY001", "shop_id": "", "shop_name": "DY001_某某店",
     "platform": "douyin", "chuanyun_name": "…", "active": 1,
     "source_file": "店铺信息表.xlsx", "version": "v20261101",
     "imported_at": "2026-11-01 09:00:00"}
  ]
}

自然键 (version, shop_code)：同版本同编码覆盖（与旧表 UNIQUE 约束同语义），
不同版本并存留痕（shop_versions 按版本聚合）。写入用临时文件 + os.replace
原子替换（与 rules_store 同纪律）；读损坏回落空表，不让辅助数据打不开页面。

首次使用的数据来源（按优先级，只在 shops.json 不存在时触发一次）：
  1. 宿主旧 plugin.db 的 shop_map 表（只读迁移，不写不删旧库）；
  2. 随包种子 assets/OMS店铺.xlsx（2026-11-19 用户决策：店铺表随 skill 分发，
     接收方开箱即有店铺映射，不必先要 Excel）；
  3. 都没有 → 空表起步，用 load_shop_file 导入。
种子导入后 version="assets-seed"，用户后续 load_shop_file 新版本正常覆盖；
shops.json 一旦存在就不再读种子（改店铺表请重新 load_shop_file，不是改 assets）。
"""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any, Iterable

_FIELDS = ("shop_code", "shop_id", "shop_name", "platform", "chuanyun_name",
           "active", "source_file", "version", "imported_at")


def shops_path() -> Path:
    from .config import runtime_dir

    return runtime_dir() / "shops.json"


def _now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _clean_row(row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for f in _FIELDS:
        v = row.get(f, "")
        if f == "active":
            try:
                out[f] = int(v) if str(v).strip() != "" else 1
            except (TypeError, ValueError):
                out[f] = 1
        else:
            out[f] = "" if v is None else str(v)
    if not out["imported_at"]:
        out["imported_at"] = _now()
    return out


def _legacy_db_candidates() -> list[Path]:
    """宿主旧 plugin.db 的可能位置（只读迁移用；独立分发环境通常都不存在）。"""
    cands: list[Path] = []
    env_home = os.environ.get("DESKTOP_AGENT_HOME", "").strip()
    if env_home:
        cands.append(Path(env_home) / "data" / "extensions" / "recon_workbench" / "plugin.db")
    cands.append(Path.home() / "DesktopAgent" / "data" / "extensions" / "recon_workbench" / "plugin.db")
    cands.append(Path(r"D:\DesktopAgent\data\extensions\recon_workbench\plugin.db"))
    return cands


def _migrate_legacy_db() -> list[dict[str, Any]]:
    """从旧 SQLite 单表读店铺映射（只读；失败静默回落空表）。"""
    import sqlite3

    for db in _legacy_db_candidates():
        if not db.is_file():
            continue
        try:
            conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5.0)
            try:
                cur = conn.execute(
                    "SELECT shop_code, shop_id, shop_name, platform, chuanyun_name,"
                    " active, source_file, version, imported_at"
                    " FROM ext_recon_workbench_shop_map ORDER BY shop_code")
                cols = [d[0] for d in cur.description]
                rows = [_clean_row(dict(zip(cols, r))) for r in cur.fetchall()]
            finally:
                conn.close()
            if rows:
                return rows
        except Exception:
            continue
    return []


def assets_dir() -> Path:
    """随包静态数据目录（店铺表种子等；只读，运行时数据不落这里）。"""
    return Path(__file__).resolve().parent.parent / "assets"


def _seed_from_assets() -> list[dict[str, Any]]:
    """从随包 assets/OMS店铺.xlsx 读店铺种子（缺文件/缺列/读失败→空表）。"""
    p = assets_dir() / "OMS店铺.xlsx"
    if not p.is_file():
        return []
    try:
        import pandas as pd

        df = pd.read_excel(p, index_col=None, dtype={"shopId": "str", "shopCode": "str"})
        if df.empty or "shopCode" not in df.columns:
            return []
        rows: list[dict[str, Any]] = []
        for rec in df.to_dict(orient="records"):
            code = str(rec.get("shopCode") or "").strip()
            if not code:
                continue
            name = str(rec.get("shopName") or "").strip()
            rows.append(_clean_row({
                "shop_code": code,
                "shop_id": str(rec.get("shopId") or "").strip(),
                "shop_name": f"{code}_{name}" if name else code,
                "platform": str(rec.get("platform") or rec.get("平台") or "").strip(),
                "chuanyun_name": str(rec.get("氚云名称") or "").strip(),
                "active": 1,
                "source_file": p.name,
                "version": "assets-seed",
            }))
        return rows
    except Exception:
        return []


def _load_all() -> list[dict[str, Any]]:
    p = shops_path()
    if p.is_file():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            rows = data.get("rows") if isinstance(data, dict) else None
            if isinstance(rows, list):
                return [_clean_row(r) for r in rows if isinstance(r, dict) and r.get("shop_code")]
        except (OSError, ValueError):
            return []
        return []
    # 首次使用：旧库只读迁移 → 随包种子 → 空表起步
    rows = _migrate_legacy_db() or _seed_from_assets()
    if rows:
        _save_all(rows)
    return rows


def _save_all(rows: list[dict[str, Any]]) -> None:
    p = shops_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps({"version": 1, "updated_at": _now(), "rows": rows},
                      ensure_ascii=False, indent=1)
    fd, tmp = tempfile.mkstemp(prefix=".shops-", suffix=".tmp", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(body)
        os.replace(tmp, p)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def query_shops(*, keyword: str = "", limit: int = 500, active_only: bool = True) -> list[dict]:
    """店铺清单（按编码/名称/氚云名称模糊筛选，shop_code 升序）。"""
    kw = str(keyword or "").strip().lower()
    out: list[dict] = []
    for r in sorted(_load_all(), key=lambda x: x.get("shop_code") or ""):
        if active_only and int(r.get("active") or 0) != 1:
            continue
        if kw and not any(kw in str(r.get(f) or "").lower()
                          for f in ("shop_code", "shop_name", "chuanyun_name")):
            continue
        out.append(dict(r))
        if limit and len(out) >= int(limit):
            break
    return out


def save_shops(rows: Iterable[dict[str, Any]]) -> int:
    """写店铺映射（按 version+shop_code 覆盖，其余保留）。返回写入行数。"""
    existing = {(r.get("version"), r.get("shop_code")): r for r in _load_all()}
    n = 0
    for raw in rows:
        if not isinstance(raw, dict) or not str(raw.get("shop_code") or "").strip():
            continue
        r = _clean_row(raw)
        existing[(r["version"], r["shop_code"])] = r
        n += 1
    if n:
        _save_all(list(existing.values()))
    return n


def shop_versions() -> list[dict]:
    """店铺表导入版本留痕（新→旧，最多 20 个版本）。"""
    by_ver: dict[str, dict[str, Any]] = {}
    for r in _load_all():
        v = str(r.get("version") or "")
        q = by_ver.setdefault(v, {"version": v, "n": 0, "imported_at": "",
                                  "active_n": 0, "source_file": ""})
        q["n"] += 1
        q["active_n"] += int(r.get("active") or 0)
        ts = str(r.get("imported_at") or "")
        if ts > q["imported_at"]:
            q["imported_at"] = ts
            q["source_file"] = str(r.get("source_file") or "")
    return sorted(by_ver.values(), key=lambda x: x["version"], reverse=True)[:20]
