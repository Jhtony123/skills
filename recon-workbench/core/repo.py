"""本机持久化门面（2026-11-19 skill 化：**零本地数据库**）。

【skill 化改版】原插件版唯一保留的 SQLite 表（店铺映射）也迁到文件
（core/shop_store.py → {runtime}/shops.json）。本模块只做同名转发，
pipeline / actions 调用点不变：

  · 店铺映射      -> core/shop_store.py    （{runtime}/shops.json）
  · 平台解析规则  -> core/rules_store.py   （{skill}/rules/{platform}.json）
  · 作业留痕      -> core/joblog.py        （{runtime}/logs/jobs.jsonl）
  · 账单整理结果  -> core/artifacts.py     （{results_root}/{批次}/*.parquet + xlsx）
  · SKU对账/成本/回传结果 -> core/artifacts.py（sku匹配/{状态}/，文件态）

insert_rows/_query 保留为**硬闸门**：任何试图走旧库表路径的代码显式报错，
而不是静默建库——「整个流程不落本地库」是运行时约束，不只是文档约定。
巨益 ADB / 氚云是外部系统（取数/回传/推送），不属于本地落库。

金额口径：店铺映射只有编码与名称，无金额列。
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Iterable, Sequence

import pandas as pd

from . import artifacts, joblog, rules_store, shop_store
from .config import PLUGIN_NAME
from .money import fen_to_float

P = "ext_recon_workbench_"

#: 历史表名（仅兼容引用；skill 版已无本地库，店铺映射在 shops.json）
T_SHOP = P + "shop_map"

# 店铺映射的自然键（与旧表 UNIQUE 约束同语义，shop_store 按此覆盖）。
NATURAL_KEYS: dict[str, list[str]] = {
    T_SHOP: ["version", "shop_code"],
}


def new_batch_id(prefix: str = "batch") -> str:
    """批次号：{prefix}-{YYYYMMDDHHMMSS}-{短uuid}。"""
    return f"{prefix}-{time.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"


# ---------------------------------------------------------------- 通用写入


def _clean(value: Any) -> Any:
    """SQLite 可接受的标量：NaN/NaT → None，numpy 标量 → python。"""
    if value is None:
        return None
    if isinstance(value, float):
        if value != value:  # NaN
            return None
        return value
    if isinstance(value, (pd.Timestamp,)):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(value, "item"):
        try:
            return value.item()
        except (ValueError, TypeError):
            return str(value)
    return value


def insert_rows(
    table: str,
    rows: Iterable[dict[str, Any]],
    *,
    unique_keys: Sequence[str] | None = None,
    replace: bool = True,
) -> int:
    """旧库表写入入口 —— skill 版硬闸门：一律拒绝（零本地数据库）。

    店铺映射请走 save_shops（文件态）；其余表早已退役。
    """
    raise ValueError(
        f"skill 版无本地数据库，禁止库表写入: {table!r}；"
        "店铺映射用 repo.save_shops（shops.json），其余产物走 core/artifacts 文件态")


def _query(sql: str, params: Sequence[Any] = ()) -> list[dict]:
    """旧 SQL 查询入口 —— skill 版硬闸门：一律拒绝。"""
    raise ValueError("skill 版无本地数据库，禁止 SQL 查询；读数走文件态工具（artifacts/shop_store/joblog）")


# ---------------------------------------------------------------- 店铺映射


def query_shops(*, keyword: str = "", limit: int = 500, active_only: bool = True) -> list[dict]:
    """店铺清单（按编码或名称模糊筛选）—— 文件态 shops.json。"""
    return shop_store.query_shops(keyword=keyword, limit=limit, active_only=active_only)


def save_shops(rows: Iterable[dict[str, Any]]) -> int:
    """写店铺映射（按 version+shop_code 覆盖）—— 文件态 shops.json。"""
    return shop_store.save_shops(rows)


def shop_versions() -> list[dict]:
    """店铺表导入版本留痕 —— 文件态 shops.json 聚合。"""
    return shop_store.shop_versions()


# ---------------------------------------------------------------- 规则（转发到文件）


def load_rules_map(platform: str) -> dict[str, dict[str, str]]:
    """{rule_kind: {rule_key: rule_value}} —— 数据源为 rules/{platform}.json。"""
    return rules_store.load_rules_map(platform)


def query_rules(platform: str = "", *, active_only: bool = True, limit: int = 500) -> list[dict]:
    return rules_store.query_rules(platform, active_only=active_only, limit=limit)


def upsert_rule(
    platform: str,
    rule_kind: str,
    rule_key: str,
    rule_value: str,
    *,
    note: str = "",
    active: bool = True,
) -> None:
    rules_store.upsert_rule(platform, rule_kind, rule_key, rule_value, note=note, active=active)


def delete_rule(platform: str, rule_kind: str, rule_key: str) -> None:
    rules_store.delete_rule(platform, rule_kind, rule_key)


# ---------------------------------------------------------------- 作业留痕（转发到 JSONL）


def save_job_log(
    batch_id: str,
    *,
    stage: str = "",
    status: str = "",
    message: str = "",
    platform: str = "",
    shop_code: str = "",
    period: str = "",
    bill_rows: int = 0,
    matched_rows: int = 0,
    unmatched_rows: int = 0,
    diff_fen: int = 0,
    duration_sec: float | None = None,
) -> None:
    """作业留痕 —— 写 data/extensions/recon_workbench/logs/jobs.jsonl（不入数据库）。"""
    joblog.save_job_log(
        batch_id, stage=stage, status=status, message=message, platform=platform,
        shop_code=shop_code, period=period, bill_rows=bill_rows,
        matched_rows=matched_rows, unmatched_rows=unmatched_rows,
        diff_fen=diff_fen, duration_sec=duration_sec,
    )


def query_job_log(limit: int = 60) -> list[dict]:
    return joblog.read_records(limit)


# ---------------------------------------------------------------- 账单批次（转发到 artifacts）


def query_bill_batches(
    *,
    period: str = "",
    platform: str = "",
    shop_code: str = "",
    limit: int = 50,
) -> list[dict]:
    """账单整理批次清单（扫 results/ 目录，新→旧）。"""
    return [
        artifacts.batch_rows(b)
        for b in artifacts.list_batches(
            period=period, platform=platform, shop_code=shop_code, limit=limit)
    ]


def query_bill_rows(
    *,
    batch_id: str = "",
    period: str = "",
    platform: str = "",
    shop_code: str = "",
    limit: int = 200,
) -> list[dict]:
    """账单标准行（读 parquet，金额转元视图）。

    **只返回单个批次**：未指定 batch_id 时取该范围内最新一次运行。
    每次整理都新建批次目录，不收敛会把历次结果叠在一起 —— 这是旧库版本踩过的坑
    （DY014 重跑十余次后管理页成本卡片显示 131,014.52 元、真值 1,800.26 元）。
    """
    df = artifacts.read_detail(
        batch_id=batch_id, period=period, platform=platform, shop_code=shop_code)
    if df.empty:
        return []
    n = int(limit or 200)
    out = df.head(n) if n > 0 else df
    rows = out.to_dict(orient="records")
    for r in rows:
        for c in ("receipt_fen", "refund_fen", "net_fen"):
            if c in r:
                r[c.replace("_fen", "_yuan")] = fen_to_float(r.get(c))
    return rows


def bill_batch_detail(batch_id: str = "", **kw: Any) -> dict[str, Any]:
    """单个批次的完整摘要（含产物路径与合计）。"""
    b = artifacts.resolve_batch(batch_id=batch_id, **kw)
    if not b:
        return {}
    return artifacts.batch_rows(b)


# ---------------------------------------------------------------- 总览与数据态


def overview(days: int = 90) -> dict[str, Any]:
    """CLI overview 总览。

    总览不展示「匹配率 / 未匹配差异」聚合指标——跨批次聚合会把重跑结果叠在一起
    （批次收敛纪律），恒 0 或虚高都会被误读。这里如实给出**账单整理覆盖**与
    **能力开放状态**；SKU/成本明细按批次下钻（sku_batches + 底稿）。
    """
    from .pipeline import capability_status

    jobs = joblog.read_records(20)
    st = joblog.stats()
    cov = artifacts.coverage(limit=200)

    return {
        "latest_job": jobs[0] if jobs else None,
        "job_count": int(st.get("records") or 0),
        "totals": {
            "bill_rows": int(cov.get("detail_rows") or 0),
            "bill_batches": int(cov.get("batch_count") or 0),
            "goods_rows": int(cov.get("goods_rows") or 0),
            "shop_map": len(query_shops(limit=5000)),
            "rules": rules_store.count_rules(),
            "matched_rows": 0,
            "unmatched_rows": 0,
            "match_rate_pct": None,
        },
        "deferred": {
            "enabled": False,
            "reason": "数据库回传 / 氚云对接按方案改版暂缓开放（账单整理/SKU对账/成本匹配已启用）",
            "note": "总览不做跨批次匹配率聚合（防重跑叠加误读）；SKU/成本结果按批次下钻。",
        },
        "capabilities": capability_status(),
        "platforms": cov.get("platforms") or [],
        "periods": cov.get("periods") or [],
        "recent_batches": [artifacts.batch_rows(b) for b in
                           artifacts.list_batches(limit=10)],
        "results_dir": cov.get("results_dir") or "",
        "job_log_file": st.get("log_file") or "",
        "days": days,
    }


def data_status() -> dict[str, Any]:
    """数据态：skill 版零本地数据库，全部文件态（shops.json/rules/results/logs）。"""
    shops = query_shops(limit=5000)
    cov = artifacts.coverage(limit=500)
    st = joblog.read_records(limit=0)

    bill_platforms = sorted({str(r.get("platform")) for r in cov.get("platforms") or []
                             if r.get("platform")})
    periods = [p.get("period") for p in cov.get("periods") or [] if p.get("period")]

    return {
        "counts": {
            # 店铺映射 = shops.json 行数（文件态）
            "shop_map": len(shops),
            "bill_batches": int(cov.get("batch_count") or 0),
            "bill_rows": int(cov.get("detail_rows") or 0),
            "goods_rows": int(cov.get("goods_rows") or 0),
            "rules": rules_store.count_rules(),
            "job_log": len(st),
            # 已退役：恒为 0，保留键名只为让老 UI/老提示不炸
            "oms_rows": 0, "match_detail": 0, "pivot_shop": 0,
            "pivot_product": 0, "writeback_log": 0, "cost_base": 0,
        },
        "db_tables": [],
        "retired_tables_note": (
            "skill 版零本地数据库：店铺映射落 shops.json，结果落 results/ 目录"
            "（xlsx+parquet），规则落 rules/*.json，作业留痕落 logs/jobs.jsonl。"
            "巨益 ADB / 氚云为外部系统（取数/回传/推送），不属于本地落库。"
        ),
        "periods": periods,
        "platforms": bill_platforms,
        "shop_count": len(shops),
        "shop_versions": shop_versions(),
        "cost_versions": [],
        "rule_files": rules_store.list_rule_platforms(),
        "results_dir": cov.get("results_dir") or "",
        "job_log_file": joblog.stats().get("log_file") or "",
    }
