"""账单整理结果 Excel 导出（bill-organizer：仅账单整理，仅账单整理出口）。"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .money import from_fen


def _excel_engine() -> str:
    """Excel 写引擎按可用性回落：xlsxwriter → openpyxl。"""
    import importlib.util

    for engine in ("xlsxwriter", "openpyxl"):
        if importlib.util.find_spec(engine):
            return engine
    raise ImportError(
        "缺少 Excel 写引擎：请安装 openpyxl 或 xlsxwriter（pip install openpyxl）"
    )


def _fen_to_yuan(df: pd.DataFrame, cols) -> pd.DataFrame:
    if df is None or df.empty:
        return df if df is not None else pd.DataFrame()
    out = df.copy()

    def _conv(v):
        if v is None:
            return None
        try:
            if pd.isna(v):
                return None
        except (TypeError, ValueError):
            pass
        if isinstance(v, str) and v.strip().lower() in ("", "nan", "none", "nat"):
            return None
        return float(from_fen(v))

    for c in cols:
        if c in out.columns:
            out[c] = out[c].map(_conv)
    return out


def export_native_book(save_dir: Path | str, *, file_name: str, sheets: list[dict]) -> Path:
    """按基准格式写一簿多 sheet。

    sheets: [{name, df, kind}]；kind='yuan' 原样写出（基准明细/透视，单位元），
    kind='fen' 时对收款/退款/净额等分列转元（统一口径 sheet）。
    sheet 名超 31 字符截断、重名加 '~'。
    """
    save_dir = Path(save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)
    path = save_dir / file_name
    used: set[str] = set()
    with pd.ExcelWriter(str(path), engine=_excel_engine()) as writer:
        for spec in sheets or []:
            df = spec.get("df")
            name = str(spec.get("name") or "Sheet")[:31]
            while name in used:
                name = name[:-1] + "~"
            used.add(name)
            if df is None or df.empty:
                cols = list(df.columns) if df is not None else [name]
                pd.DataFrame(columns=cols).to_excel(writer, sheet_name=name, index=False)
                continue
            if spec.get("kind") == "fen":
                df = _fen_to_yuan(df, ("收款", "退款", "净额", "金额"))
            df = df.drop(columns=["__source_file__", "__source_row__"], errors="ignore")
            df.to_excel(writer, sheet_name=name, index=False)
    return path


def export_bill_summary(
    save_dir: Path | str,
    *,
    file_name: str,
    bill_pivot: pd.DataFrame,
    bill_detail: pd.DataFrame | None = None,
) -> Path:
    """导出统一账单整理结果（无基准格式平台的回落簿：透视 + 明细）。"""
    save_dir = Path(save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)
    path = save_dir / file_name
    with pd.ExcelWriter(str(path), engine=_excel_engine()) as writer:
        _write(writer, bill_pivot, "账单透视", ("收款", "退款", "现金流"))
        if bill_detail is not None:
            _write(writer, bill_detail, "账单明细", ("收款", "退款"))
    return path


def _write(writer, df: pd.DataFrame, sheet: str, money_cols, columns=None) -> None:
    """写一个 sheet；columns 给定时严格裁列并重排。"""
    if df is None or df.empty:
        cols = list(columns) if columns else (list(df.columns) if df is not None and len(df.columns) else [sheet])
        pd.DataFrame(columns=cols).to_excel(writer, sheet_name=sheet[:31], index=False)
        return
    out = _fen_to_yuan(df, money_cols) if money_cols else df.copy()
    if columns:
        for c in columns:
            if c not in out.columns:
                out[c] = ""
        out = out.loc[:, list(columns)]
    out.to_excel(writer, sheet_name=sheet[:31], index=False)
