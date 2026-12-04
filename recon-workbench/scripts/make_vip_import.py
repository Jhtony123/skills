# -*- coding: utf-8 -*-
"""唯品会人工导入氚云表生成器（2026-11-20 用户实操经验沉淀）。

背景知识点：
  唯品会经 API 推送氚云一般不成功，需人工在氚云页面导入 Excel。
  三旬账单结果表很大（数十万行），但氚云导入只需要每个文件的 **sheet1
  （氚云导入模板：店铺名称/业务类别/资金方向/金额）**。人工做法是新建一个
  「唯品会导入氚云」Excel，把三旬 sheet1 各复制为一个 sheet、按旬周期命名，
  导入氚云时分三次选择不同 sheet。本脚本把这一步自动化。

用法（复制即用，占位符 <...>）：
  python scripts/make_vip_import.py --dir "<唯品会账单整理批次目录>"
  python scripts/make_vip_import.py --files "<旬1.xlsx>" "<旬2.xlsx>" "<旬3.xlsx>"
  可选 --out "<输出路径.xlsx>"（缺省落在第一个输入文件同目录：
       唯品会导入氚云_<年份>.xlsx，年份取自文件名）；--sheet <名称或序号>（缺省第一个 sheet）。

口径：
  · 只读每个输入文件的第一个 sheet（read_only 流式，不加载数十万行明细）；
  · sheet 名取文件名中的旬周期（如 2026年0921-2026年0930 → 0921-0930），
    取不到时用文件名兜底（31 字符截断，重名加 ~2）；
  · 表头校验：店铺名称/业务类别/资金方向/金额，不符即报错不静默；
  · 逐 sheet 打印行数与金额合计（收款/付款分列），供人工与透视勾稽；
  · 零网络零凭据：纯本地 Excel → Excel，不向氚云发送任何请求。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

EXPECTED_HEADER = ["店铺名称", "业务类别", "资金方向", "金额"]


def _die(msg: str) -> None:
    print(f"[FAIL] {msg}")
    sys.exit(1)


def _xun_label(path: Path) -> str:
    """从文件名提取旬周期标签：2026年0921-2026年0930 → 0921-0930。"""
    m = re.search(r"(\d{4})年(\d{4})-\d{4}年(\d{4})", path.stem)
    if m:
        return f"{m.group(2)}-{m.group(3)}"
    m = re.search(r"(\d{4})-(\d{4})", path.stem)
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    return path.stem[:31]


def _pick_sheet(wb, sheet_arg: str):
    if sheet_arg.isdigit():
        idx = int(sheet_arg)
        if idx < 0 or idx >= len(wb.worksheets):
            _die(f"sheet 序号越界：{idx}（共 {len(wb.worksheets)} 个）")
        return wb.worksheets[idx]
    if sheet_arg in wb.sheetnames:
        return wb[sheet_arg]
    _die(f"找不到 sheet：{sheet_arg!r}（可选：{wb.sheetnames}）")


def _read_first_sheet(path: Path, sheet_arg: str):
    import openpyxl

    wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
    try:
        ws = wb.worksheets[0] if sheet_arg in ("", "0") else _pick_sheet(wb, sheet_arg)
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
    finally:
        wb.close()
    # 去掉尾部全空行
    while rows and all(v is None or v == "" for v in rows[-1]):
        rows.pop()
    if not rows:
        _die(f"{path.name}：目标 sheet 为空")
    header = [str(v).strip() if v is not None else "" for v in rows[0][:4]]
    if header != EXPECTED_HEADER:
        _die(f"{path.name}：sheet1 表头 {header} 不符合氚云导入模板 {EXPECTED_HEADER}；"
             f"如目标不是第一个 sheet，请用 --sheet 指定")
    return rows


def _unique_name(name: str, used: set) -> str:
    name = name[:31] or "Sheet"
    base, n = name, 2
    while name in used:
        suffix = f"~{n}"
        name = base[: 31 - len(suffix)] + suffix
        n += 1
    used.add(name)
    return name


def main() -> None:
    ap = argparse.ArgumentParser(description="唯品会三旬 sheet1 → 一个多 sheet 人工导入氚云表")
    ap.add_argument("--dir", default="", help="唯品会账单整理批次目录（自动取目录下 *.xlsx，排除底稿）")
    ap.add_argument("--files", nargs="*", default=[], help="显式指定旬结果 Excel（顺序即 sheet 顺序）")
    ap.add_argument("--out", default="", help="输出 xlsx 路径（缺省：输入目录下 唯品会导入氚云_<账期>.xlsx）")
    ap.add_argument("--sheet", default="0", help="要提取的 sheet 名称或序号（缺省 0=第一个）")
    args = ap.parse_args()

    files: list[Path] = [Path(f) for f in args.files]
    if args.dir:
        d = Path(args.dir)
        if not d.is_dir():
            _die(f"目录不存在：{d}")
        files.extend(sorted(p for p in d.glob("*.xlsx") if not p.name.startswith("~$")))
    files = [p for p in dict.fromkeys(files)]  # 去重保序
    if not files:
        _die("没有输入文件：请给 --dir 或 --files")
    for p in files:
        if not p.is_file():
            _die(f"文件不存在：{p}")

    import openpyxl

    out_wb = openpyxl.Workbook()
    out_wb.remove(out_wb.active)
    used: set = set()
    report = []
    for p in files:
        rows = _read_first_sheet(p, args.sheet)
        name = _unique_name(_xun_label(p), used)
        ws = out_wb.create_sheet(name)
        for r in rows:
            ws.append(r)
        recv = pay = 0.0
        for r in rows[1:]:
            try:
                amt = float(r[3] or 0)
            except (TypeError, ValueError):
                _die(f"{p.name}：金额列非数值：{r!r}")
            direction = str(r[2] or "")
            if "收" in direction:
                recv += amt
            else:
                pay += amt
        report.append((name, p.name, len(rows) - 1, recv, pay))

    period = ""
    m = re.search(r"(20\d{2})年", files[0].stem)
    if m:
        period = m.group(1)
    out = Path(args.out) if args.out else files[0].parent / f"唯品会导入氚云_{period or '合并'}.xlsx"
    out.parent.mkdir(parents=True, exist_ok=True)
    out_wb.save(str(out))

    print(f"[OK] 已生成人工导入表：{out}")
    tot_r = tot_p = 0.0
    for name, src, n, recv, pay in report:
        tot_r += recv
        tot_p += pay
        print(f"  sheet[{name}]  {n} 行  收款 {recv:,.2f}  付款 {pay:,.2f}  <- {src}")
    print(f"  合计：收款 {tot_r:,.2f}  付款 {tot_p:,.2f}  净额 {tot_r - tot_p:,.2f}")
    print("  氚云导入：分三次选择对应旬 sheet（表头=店铺名称/业务类别/资金方向/金额）。")


if __name__ == "__main__":
    main()