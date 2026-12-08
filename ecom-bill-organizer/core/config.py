"""配置与路径（bill-organizer：纯本地账单整理，无任何外部系统凭据）。

与 上游工程 的差异：无 外部订单库/外部财务系统凭据、无店铺映射、无外部系统表名。
"""
from __future__ import annotations

import os
from pathlib import Path

PLUGIN_NAME = "bill_organizer"

# 业务类别
BIZ_GOODS = "货款"


def plugin_dir() -> Path:
    return Path(__file__).resolve().parent.parent


def period_label(period: str, *, s_date: str = "", e_date: str = "") -> str:
    """账期中文标签：'2026年10月-2026年10月'（与历史基准同口径）。"""
    p = str(period or "").strip()
    s = str(s_date or "").strip()
    e = str(e_date or "").strip()

    if s and e and len(s) >= 7 and len(e) >= 7:
        sy, sm = s[:4], s[5:7]
        ey, em = e[:4], e[5:7]
        return f"{sy}年{sm}月-{ey}年{em}月"

    if p:
        head = p.replace("/", "-")[:7]
        parts = head.split("-")
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            y, m = parts[0], parts[1].zfill(2)
            return f"{y}年{m}月-{y}年{m}月"
        return p
    return ""


def runtime_dir() -> Path:
    """运行时落盘区（settings/logs/downloads；结果根另由设置决定）。

    优先级：
      1. BILL_DATA_DIR 环境变量（分发用户自定义数据目录）
      2. DESKTOP_AGENT_HOME/data/skills/bill-organizer（本机 Desktop 环境）
      3. ~/.bill-organizer（独立机器缺省）
    """
    custom = os.environ.get("BILL_DATA_DIR", "").strip()
    if custom:
        return Path(custom)
    home = os.environ.get("DESKTOP_AGENT_HOME", "").strip()
    if home:
        return Path(home) / "data" / "skills" / "bill-organizer"
    return Path.home() / ".bill-organizer"


def settings_path() -> Path:
    return runtime_dir() / "settings.json"


def load_settings() -> dict:
    import json

    p = settings_path()
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(patch: dict) -> dict:
    import json
    import tempfile

    data = load_settings()
    data.update({k: v for k, v in (patch or {}).items()})
    p = settings_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".settings-", suffix=".tmp", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, p)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return data


def history_mark_path() -> Path:
    return runtime_dir() / "history_cleared.json"


def read_history_mark() -> dict:
    import json

    p = history_mark_path()
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def results_root() -> Path:
    custom = str(load_settings().get("results_dir") or "").strip()
    if custom:
        return Path(custom)
    return runtime_dir() / "results"


def default_results_dir() -> Path:
    return runtime_dir() / "results"


def output_dir() -> Path:
    d = results_root()
    d.mkdir(parents=True, exist_ok=True)
    return d
