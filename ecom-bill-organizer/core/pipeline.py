"""账单整理编排器（bill-organizer：仅 bill 阶段，零外部系统依赖）。

范围：平台账单解析归一 → 底稿/交付 Excel 落盘 → 汇总与体检。
不含下游逐单对账、成本核算与任何外部系统对接（客户专属场景另行定制）。

产物布局（core/artifacts.py）：
  results/{YYYY-MM}/账单整理/{批次名}/
    ├── *_账单整理.xlsx         财务交付件
    └── 底稿/                   manifest / bill_detail / bill_goods / 统一明细等

金额全程「分」的 int；只在导出 Excel 时转元。
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from . import artifacts, exporters, joblog, rules_store
from .config import BIZ_GOODS, period_label
from .errors import ReconError
from .money import fen_to_float, from_fen, sum_fen
from platforms import ParseContext, get_adapter
from platforms.registry import parse_platform

ProgressFn = Callable[[int, str], None]

ACTIVE_STAGES = ("bill",)


def new_batch_id(prefix: str = "batch") -> str:
    return f"{prefix}-{time.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"


def _join_name(*parts: Any) -> str:
    """文件名段拼接（公开发放口径，2026-12-07）：空段自动省略。

    shop_name/shop_code 未传时不再拼出空段与多余下划线，
    如 京东_2026年09月-2026年09月_京东钱包整理.xlsx（而非 京东___2026年…）。
    """
    return "_".join(str(p) for p in parts if str(p or "").strip())


def _noop_progress(pct: int, msg: str) -> None:
    return None


@dataclass
class StageResult:
    stage: str
    status: str                    # success / partial / skipped / failed
    message: str = ""
    batch_id: str = ""
    data: dict[str, Any] = field(default_factory=dict)


def capability_status() -> list[dict[str, Any]]:
    return [
        {
            "key": "bill",
            "name": "账单整理",
            "status": "active",
            "stage": "bill",
            "note": "11 平台账单 → 统一口径（订单编号/资金日期/业务类别/收款/退款），"
                    "导出 Excel + 底稿表格；纯本地，无外部系统依赖。",
        },
    ]


def _bill_df_from_rows(rows, ctx: ParseContext) -> pd.DataFrame:
    """BillRow 列表 → 标准五元 DataFrame（金额已是分）。"""
    if not rows:
        return pd.DataFrame(columns=["订单编号", "资金日期", "业务类别", "收款", "退款"])
    return pd.DataFrame(
        [
            {
                "订单编号": r.order_no,
                "资金日期": r.fund_date,
                "业务类别": r.biz_category,
                "收款": int(r.receipt_fen or 0),
                "退款": int(r.refund_fen or 0),
                "__source_file__": r.source_file,
                "__source_row__": r.source_row,
            }
            for r in rows
        ]
    )


def run_bill(
    *,
    platform: str,
    shop_code: str,
    shop_name: str = "",
    period: str,
    s_date: str,
    e_date: str,
    file_paths: list[str],
    extra_files: dict[str, list[str]] | None = None,
    batch_id: str = "",
    export: bool = True,
    progress: ProgressFn = _noop_progress,
) -> StageResult:
    """阶段 1：平台账单整理（承接历史基准口径）。

    唯品会特例（2026-11-16 用户需求）：一个账期平台给多份按旬账单
    （目录/zip 名如 2026.08.01-2026.08.10）。给父目录或整批 zip 时自动
    展开成多旬，逐旬跑 _run_bill_single，交付件累积在同一批次目录
    （YYYY-MM-唯品会-唯品中国），底稿按旬子目录隔离。
    """
    plat = parse_platform(platform)
    if plat == "vip":
        xuns = _vip_expand_xuns(file_paths)
        if len(xuns) >= 1 and not (len(xuns) == 1 and s_date and e_date):
            return _vip_run_xuns(xuns, platform=platform, shop_code=shop_code,
                                 shop_name=shop_name, period=period,
                                 extra_files=extra_files, export=export,
                                 progress=progress)
    return _run_bill_single(
        platform=platform, shop_code=shop_code, shop_name=shop_name,
        period=period, s_date=s_date, e_date=e_date, file_paths=file_paths,
        extra_files=extra_files, batch_id=batch_id, export=export, progress=progress,
    )


_XUN_DIR_RE = __import__("re").compile(
    r"^(\d{4})\.(\d{1,2})\.(\d{1,2})-(\d{4})\.(\d{1,2})\.(\d{1,2})$")


def _xun_dates(name: str) -> tuple[str, str] | None:
    m = _XUN_DIR_RE.match(str(name or "").strip())
    if not m:
        return None
    y1, m1, d1, y2, m2, d2 = m.groups()
    return (f"{y1}-{int(m1):02d}-{int(d1):02d}", f"{y2}-{int(m2):02d}-{int(d2):02d}")


def _vip_expand_xuns(file_paths: list[str]) -> list[tuple[str, str, list[str]]]:
    """把唯品会输入展开为 [(s_date, e_date, [paths])]。

    支持：旬目录本身 / 含多个旬目录的父目录 / 旬名 zip / 含旬目录或旬名 zip 的父目录。
    识别不出旬结构时返回 []（回落用户给的 s/e 单跑）。
    """
    import os
    import re as _re

    from platforms.base import BillAdapter

    out: list[tuple[str, str, list[str]]] = []
    for p in file_paths or []:
        p = str(p).strip().strip('"')
        if not p:
            continue
        if os.path.isfile(p) and p.lower().endswith(".zip"):
            stem = os.path.splitext(os.path.basename(p))[0]
            dates = _xun_dates(stem)
            root = BillAdapter._extract_zip(p)
            if dates:
                out.append((dates[0], dates[1], [root]))
            else:
                out.extend(_vip_expand_xuns([root]))
            continue
        if os.path.isdir(p):
            dates = _xun_dates(os.path.basename(p.rstrip("\\/")))
            if dates:
                out.append((dates[0], dates[1], [p]))
                continue
            subs = sorted(os.listdir(p))
            hit = False
            for name in subs:
                full = os.path.join(p, name)
                d = _xun_dates(name)
                if d and os.path.isdir(full):
                    out.append((d[0], d[1], [full]))
                    hit = True
                elif d and name.lower().endswith(".zip"):
                    root = BillAdapter._extract_zip(full)
                    out.append((d[0], d[1], [root]))
                    hit = True
            if not hit:
                # 父目录里可能是已解压但改了名的旬文件夹：递归一层找旬名
                for name in subs:
                    full = os.path.join(p, name)
                    if os.path.isdir(full):
                        out.extend(_vip_expand_xuns([full]))
    # 去重（同旬多路径合并）
    merged: dict[tuple[str, str], list[str]] = {}
    for s, e, paths in out:
        merged.setdefault((s, e), []).extend(paths)
    return [(s, e, paths) for (s, e), paths in sorted(merged.items())]


def _vip_run_xuns(xuns, *, platform, shop_code, shop_name, period,
                  extra_files, export, progress) -> StageResult:
    """逐旬跑唯品会并聚合终态（交付件同目录累积，底稿按旬隔离）。"""
    results: list[StageResult] = []
    n = len(xuns)
    for i, (s, e, paths) in enumerate(xuns):
        def prog(pct, msg, _i=i):
            progress(int((_i * 100 + pct) / n), f"[旬 {_i + 1}/{n} {s}~{e}] {msg}")
        results.append(_run_bill_single(
            platform=platform, shop_code=shop_code, shop_name=shop_name,
            period=period, s_date=s, e_date=e, file_paths=paths,
            extra_files=extra_files, export=export, progress=prog,
        ))
    ok = [r for r in results if r.status == "success"]
    bad = [r for r in results if r.status not in ("success", "skipped")]
    status = "success" if ok and not bad else ("failed" if bad else "skipped")
    exported: list[str] = []
    downloads: list[dict] = []
    rows = 0
    dirs: list[str] = []
    for r in results:
        exported.extend(r.data.get("exported_files") or [])
        downloads.extend(r.data.get("downloads") or [])
        rows += int(r.data.get("bill_rows") or 0)
        if r.data.get("batch_dir") and r.data["batch_dir"] not in dirs:
            dirs.append(r.data["batch_dir"])
    msg = "；".join(f"{r.data.get('bill_period_label') or ''}: {r.message}" for r in results)
    return StageResult(
        stage="bill", status=status, batch_id=results[0].batch_id if results else "",
        message=f"唯品会 {n} 旬整理{'完成' if status == 'success' else '存在失败'}：合计 {rows} 行。{msg}",
        data={"bill_rows": rows, "exported_files": exported, "downloads": downloads,
              "batch_dir": dirs[0] if dirs else "", "xun_count": n,
              "xun_results": [{"s": s, "e": e, "status": r.status, "message": r.message}
                              for (s, e, _), r in zip(xuns, results)]},
    )


def _run_bill_single(
    *,
    platform: str,
    shop_code: str,
    shop_name: str = "",
    period: str,
    s_date: str,
    e_date: str,
    file_paths: list[str],
    extra_files: dict[str, list[str]] | None = None,
    batch_id: str = "",
    export: bool = True,
    progress: ProgressFn = _noop_progress,
) -> StageResult:
    """单账期（唯品会为单旬）账单整理。纯本地，结果落文件。"""
    t0 = time.time()
    plat = parse_platform(platform)
    batch_id = batch_id or new_batch_id("bill")
    progress(5, f"整理 {plat} 账单：{shop_code} / {period}")

    # 京东日期窗口特例（2026-11-16 用户口径）：钱包/结算单有一天到账延迟，
    # 8 月账期实际取 7月31日~8月31日。只给 period 未给 s/e 时自动推「上月末~月末」；
    # 显式给了 s_date/e_date 则尊重用户（回归基准按显式日期跑）。
    if plat == "jd" and period and not s_date and not e_date:
        import calendar
        from datetime import date

        try:
            y, m = int(period[:4]), int(period[5:7])
            last = date(y, m, calendar.monthrange(y, m)[1])
            prev = date(y, m, 1) - __import__("datetime").timedelta(days=1)
            s_date, e_date = str(prev), str(last)
        except (ValueError, IndexError):
            pass

    rules = rules_store.load_rules_map(plat)
    adapter = get_adapter(plat, rules)

    # 店铺名称：用户显式传入优先；缺省回落 shop_code（纯标签，无店铺映射/外部系统）。
    resolved_name = str(shop_name or "").strip() or shop_code

    ctx = ParseContext(
        platform=plat,
        shop_code=shop_code,
        shop_name=resolved_name,
        period=period,
        s_date=s_date,
        e_date=e_date,
        batch_id=batch_id,
        file_paths=list(file_paths or []),
        extra_files=dict(extra_files or {}),
    )

    # 数据源预校验（2026-11-19）：错误账单（错路径/错平台/错报表/缺列）在正式解析前
    # 秒级显式暴露，带实际列头证据；error 级直接失败，warn 级进 notes 不阻断。
    progress(10, "预校验数据源（路径/文件/表头/账期）")
    pre = adapter.precheck(ctx)
    if not pre.get("ok", True):
        errs = [i for i in pre.get("issues", []) if i.get("level") == "error"]
        first = errs[0] if errs else {}
        raise ReconError(
            f"数据源预校验未通过：{first.get('message', '未知问题')}",
            detail={"precheck": pre,
                    "hint": first.get("hint") or "请核对账单来源（平台/账期/报表类型）后重跑"},
        )

    progress(15, "读取并清洗原始账单")
    rows = adapter.parse(ctx)

    out_dir = artifacts.build_batch_dir(period, plat, shop_code,
                                        shop_name=ctx.shop_name,
                                        display_name=adapter.display_name)
    # 唯品会多旬共用批次目录：底稿按旬子目录隔离（底稿/2026年0801-2026年0810/），
    # 交付 Excel 仍在目录根按旬文件名累积。
    drafts_subdir = ""
    if plat == "vip" and s_date and e_date:
        drafts_subdir = (f"{artifacts.DRAFTS_DIRNAME}/"
                         f"{s_date[:4]}年{s_date[5:7]}{s_date[8:10]}-"
                         f"{e_date[:4]}年{e_date[5:7]}{e_date[8:10]}")
    batch = artifacts.BillBatch(
        batch_id=batch_id,
        dir=out_dir,
        platform=plat,
        shop_code=shop_code,
        shop_name=ctx.shop_name,
        period=period,
        s_date=s_date,
        e_date=e_date,
        created_at=time.strftime("%Y-%m-%d %H:%M:%S"),
        drafts_subdir=drafts_subdir,
    )

    if not rows:
        # 部分平台（小红书）原脚本账期内无数据也导出全零透视簿（XHS002 8月基准实证）。
        # export_when_empty=True 的适配器走导出分支，其余保持 skipped。
        if getattr(adapter, "export_when_empty", False) and export:
            try:
                import json as _json
                import shutil

                safe = lambda s: "".join(ch for ch in str(s or "") if ch not in '\\/:*?"<>|')
                bill_type = getattr(adapter, "bill_type", "") or adapter.display_name or plat
                exported_files: list[str] = []
                for book in adapter.export_books(ctx):
                    fname = book.get("file_name") or (
                        _join_name(f"{safe(book.get('prefix') or bill_type)}{book.get('infix', '')}",
                                   safe(ctx.shop_name), safe(shop_code), safe(ctx.period_cn))
                        + f"{book.get('tail', '_账单整理')}.xlsx")
                    path = exporters.export_native_book(out_dir, file_name=fname,
                                                        sheets=book.get("sheets") or [])
                    exported_files.append(str(path))
                download_files: list[dict] = []
                from .config import runtime_dir
                dl_dir = runtime_dir() / "downloads"
                dl_dir.mkdir(parents=True, exist_ok=True)
                stamp = time.strftime("%Y%m%d_%H%M%S")
                for p in exported_files:
                    src = Path(p)
                    dl_name = f"{stamp}_{src.name}"
                    try:
                        shutil.copy2(src, dl_dir / dl_name)
                        download_files.append({
                            "name": src.name,
                            "path": str(dl_dir / dl_name),
                        })
                    except OSError:
                        pass
                batch.status = "success"
                batch.files = {"excel": exported_files[0] if exported_files else "",
                               "excel_list": _json.dumps(exported_files, ensure_ascii=False),
                               "downloads": _json.dumps(download_files, ensure_ascii=False)}
                batch.notes.append("账期内没有账单数据：按原脚本口径导出全零透视簿")
                artifacts.write_manifest(batch)
                joblog.save_job_log(
                    batch_id, stage="bill", status="success", platform=plat,
                    shop_code=shop_code, period=period, bill_rows=0,
                    message="账期内无数据，已导出全零透视簿", duration_sec=time.time() - t0,
                )
                return StageResult(
                    stage="bill", status="success", batch_id=batch_id,
                    message=f"{plat} 在 {period} 账期内没有账单数据（已按基准导出全零透视簿）",
                    data={"bill_rows": 0, "goods_rows": 0, "batch_dir": str(out_dir),
                          "exported_files": exported_files, "downloads": download_files},
                )
            except Exception as exc:
                batch.notes.append(f"空账期导出失败：{type(exc).__name__}: {str(exc)[:120]}")
        batch.status = "skipped"
        batch.files = {}
        artifacts.write_manifest(batch)
        joblog.save_job_log(
            batch_id, stage="bill", status="skipped", platform=plat,
            shop_code=shop_code, period=period,
            message="账期内没有账单数据", duration_sec=time.time() - t0,
        )
        return StageResult(
            stage="bill", status="skipped", batch_id=batch_id,
            message=f"{ctx.platform} 在 {period} 账期内没有账单数据",
            data={"bill_rows": 0, "batch_dir": str(out_dir)},
        )

    progress(45, f"整理 {len(rows)} 行账单（结果落文件，不入库）")
    bill_df = _bill_df_from_rows(rows, ctx)

    detail_records = [
        {
            "batch_id": batch_id,
            "platform": plat,
            "shop_code": ctx.shop_code,
            "shop_name": ctx.shop_name,
            "period": period,
            "s_date": s_date,
            "e_date": e_date,
            "order_no": r.order_no,
            "fund_date": r.fund_date,
            "biz_category": r.biz_category,
            "receipt_fen": int(r.receipt_fen or 0),
            "refund_fen": int(r.refund_fen or 0),
            "net_fen": int(r.net_fen or 0),
            "source_file": r.source_file,
            "source_row": r.source_row,
        }
        for r in rows
    ]
    detail_df = pd.DataFrame(detail_records)

    # 匹配层输入（货款）单独落一份 parquet。
    #
    # 为什么不复用账单明细筛「业务类别=货款」：多源平台两者不等价。
    # 京东 JD00X 实测（2026-11-14）——账单层是钱包流水(1097行/24类)+结算单(16604行)
    # 合并、且商家结算款已被结算单替换；而 下游对账的输入是另外三源子集：
    # 结算单货款 2295 行 + 钱包「货款退款」315 行（改判货款、订单号从备注正则提取）
    # + E卡 82 行（E卡根本不进账单层，只与钱包 E卡货款做交叉校验）。
    # 按账单层筛货款会错取「钱包货款」、漏掉 E卡与货款退款，货款金额与基准
    # 276,668.76 / 185,311.32 元对不上。详见 platforms/base.goods_input_matches_bill。
    goods_rows = adapter.goods_input_rows(ctx, rows)
    # 下游对账补录段的账期窗口：多源平台与账单账期不等价（京东用钱包备注资金日期
    # min~max）。必须在 parse/goods_input_rows 之后取 —— 京东靠解析时写入的
    # last_diag['inferred_period'] 才能给出推断值。
    match_s, match_e = adapter.match_window(ctx)

    goods_records = [
        {
            "batch_id": batch_id,
            "platform": plat,
            "shop_code": ctx.shop_code,
            "shop_name": ctx.shop_name,
            "period": period,
            "s_date": s_date,
            "e_date": e_date,
            "order_no": r.order_no,
            "fund_date": r.fund_date,
            "receipt_fen": int(r.receipt_fen or 0),
            "refund_fen": int(r.refund_fen or 0),
            "net_fen": int(r.net_fen or 0),
            "match_s_date": match_s,
            "match_e_date": match_e,
            "source_file": r.source_file,
            "source_row": r.source_row,
        }
        for r in goods_rows
    ]
    goods_df = pd.DataFrame(goods_records)

    progress(65, "写入账单明细 parquet")
    _, detail_n = artifacts.write_parquet(
        batch.detail_path, detail_df, artifacts.DETAIL_COLUMNS,
        int_cols=("receipt_fen", "refund_fen", "net_fen", "source_row"),
    )
    _, goods_n = artifacts.write_parquet(
        batch.goods_path, goods_df, artifacts.GOODS_COLUMNS,
        int_cols=("receipt_fen", "refund_fen", "net_fen", "source_row"),
    )

    goods_receipt_fen = sum_fen([r.receipt_fen for r in goods_rows])
    goods_refund_fen = sum_fen([r.refund_fen for r in goods_rows])
    bill_receipt_fen = sum_fen([r.receipt_fen for r in rows])
    bill_refund_fen = sum_fen([r.refund_fen for r in rows])

    batch.detail_rows = detail_n
    batch.goods_rows = goods_n
    batch.totals = {
        "bill_receipt_fen": bill_receipt_fen,
        "bill_refund_fen": bill_refund_fen,
        "bill_net_fen": bill_receipt_fen - bill_refund_fen,
        "goods_receipt_fen": goods_receipt_fen,
        "goods_refund_fen": goods_refund_fen,
        "goods_net_fen": goods_receipt_fen - goods_refund_fen,
        "biz_categories": int(bill_df["业务类别"].nunique()) if not bill_df.empty else 0,
        "match_s_date": match_s,
        "match_e_date": match_e,
        "bill_period_label": period_label(period, s_date=s_date, e_date=e_date),
    }

    exported = ""
    exported_files: list[str] = []
    download_files: list[dict] = []
    # 预校验 warn（如抽样日期范围与账期无交集）进 notes，不阻断但必须可见
    for _w in pre.get("issues", []):
        if _w.get("level") == "warn":
            batch.notes.append(f"⚠️ 数据源预校验：{_w.get('message', '')}")
    # F10（2026-11-19 专家审核）：抖音/小红书「金额差异」自检列此前只算不查，
    # 新组件列漂移会静默吞进账扣费用兜底桶。非零即醒目 note，AI 必须向用户汇报。
    _diag = getattr(adapter, "last_diag", None) or {}
    _diff_rows = int(_diag.get("amount_diff_rows") or 0)
    if _diff_rows > 0:
        batch.notes.append(
            f"⚠️ 金额差异自检列非零：{_diff_rows} 行、绝对值合计 "
            f"{_diag.get('amount_diff_abs_yuan')} 元——可能有新组件列未进公式，"
            "先查明细「金额差异」列非零行定位差额，禁止静默交付")
    if export:
        progress(80, "导出账单整理结果 Excel（基准格式）")
        try:
            import json as _json
            import shutil

            bill_type = getattr(adapter, "bill_type", "") or adapter.display_name or plat
            safe = lambda s: "".join(ch for ch in str(s or "") if ch not in '\\/:*?"<>|')
            # 批次根目录只放财务交付 Excel；过程底稿（统一明细/E卡/manifest/表格）
            # 一律进 底稿/ 子目录（唯品会多旬时按旬再分一层，见 batch.drafts_subdir）
            drafts_dir = batch.drafts_dir
            draft_files: list[str] = []
            books = adapter.export_books(ctx)
            if books:
                for book in books:
                    prefix = book.get("prefix") or bill_type
                    # file_name 特例：爱库存/唯品会等多店一簿平台，文件名不含店铺（原脚本口径）
                    fname = book.get("file_name") or (
                        _join_name(f"{safe(prefix)}{book.get('infix', '')}",
                                   safe(ctx.shop_name), safe(shop_code), safe(ctx.period_cn))
                        + f"{book.get('tail', '_账单整理')}.xlsx")
                    target = drafts_dir if book.get("draft") else out_dir
                    path = exporters.export_native_book(
                        target, file_name=fname, sheets=book.get("sheets") or [])
                    (draft_files if book.get("draft") else exported_files).append(str(path))
            else:
                # 未实现基准格式的平台（GenericAdapter 等）→ 回落统一三 sheet
                pivot = _bill_pivot(bill_df, ctx)
                excel_name = _join_name(plat, ctx.shop_name, shop_code, period, "账单整理") + ".xlsx"
                path = exporters.export_bill_summary(
                    out_dir, file_name=excel_name, bill_pivot=pivot,
                    bill_detail=bill_df.drop(
                        columns=["__source_file__", "__source_row__"], errors="ignore"))
                exported_files.append(str(path))

            # 统一五元明细附加簿：引擎统一口径（分→元），属过程底稿 → 底稿/
            uni_name = (_join_name(safe(bill_type), safe(ctx.shop_name),
                                   safe(shop_code), safe(ctx.period_cn), "统一明细")
                        + ".xlsx")
            uni_path = exporters.export_native_book(
                drafts_dir, file_name=uni_name,
                sheets=[{"name": "统一账单明细", "kind": "fen",
                         "df": bill_df.drop(columns=["__source_file__", "__source_row__"],
                                            errors="ignore")}])
            draft_files.append(str(uni_path))

            # 复制到 downloads/（宿主 /files/downloads/ 路由只认该目录），供 UI 一键下载。
            # 文件名带批次时间戳，避免不同批次同名互相覆盖。
            from .config import runtime_dir
            dl_dir = runtime_dir() / "downloads"
            dl_dir.mkdir(parents=True, exist_ok=True)
            stamp = time.strftime("%Y%m%d_%H%M%S")
            for p in exported_files:
                src = Path(p)
                dl_name = f"{stamp}_{src.name}"
                try:
                    shutil.copy2(src, dl_dir / dl_name)
                    download_files.append({
                        "name": src.name,
                        "path": str(dl_dir / dl_name),
                    })
                except OSError:
                    pass  # 下载副本失败不影响批次主产物

            exported = exported_files[0] if exported_files else (draft_files[0] if draft_files else "")
            batch.files["excel"] = exported
            batch.files["excel_list"] = _json.dumps(exported_files, ensure_ascii=False)
            batch.files["draft_files"] = _json.dumps(draft_files, ensure_ascii=False)
            batch.files["downloads"] = _json.dumps(download_files, ensure_ascii=False)
        except Exception as exc:
            exported = f"导出失败：{type(exc).__name__}: {str(exc)[:120]}"
            batch.notes.append(exported)

    batch.files["detail_parquet"] = str(batch.detail_path)
    batch.files["goods_parquet"] = str(batch.goods_path)
    batch.status = "success"
    artifacts.write_manifest(batch)

    progress(100, f"账单整理完成：{detail_n} 行")
    duration = time.time() - t0
    _vmsg = f"{detail_n} 行账单整理完成（货款 {goods_n} 行），结果已落文件"
    joblog.save_job_log(
        batch_id, stage="bill", status="success", platform=plat,
        shop_code=shop_code, period=period, bill_rows=detail_n,
        message=_vmsg,
        duration_sec=duration,
    )
    return StageResult(
        stage="bill", status="success", batch_id=batch_id,
        message=f"账单整理完成：{detail_n} 行（其中货款 {goods_n} 行）",
        data={
            "bill_rows": detail_n,
            "goods_rows": goods_n,
            "goods_receipt_yuan": fen_to_float(goods_receipt_fen),
            "goods_refund_yuan": fen_to_float(goods_refund_fen),
            "goods_net_yuan": fen_to_float(goods_receipt_fen - goods_refund_fen),
            "bill_receipt_yuan": fen_to_float(bill_receipt_fen),
            "bill_refund_yuan": fen_to_float(bill_refund_fen),
            "bill_period_label": batch.totals["bill_period_label"],
            "match_window": [match_s, match_e],
            "exported": exported,
            "exported_files": exported_files,
            "downloads": download_files,
            "batch_dir": str(out_dir),
            "detail_parquet": str(batch.detail_path),
            "goods_parquet": str(batch.goods_path),
            "duration_sec": round(duration, 2),
        },
    )


def _bill_pivot(bill_df: pd.DataFrame, ctx: ParseContext) -> pd.DataFrame:
    """账单透视：按业务类别汇总收款/退款/现金流（原 *_账单透视 sheet）。"""
    if bill_df.empty:
        return pd.DataFrame()
    df = bill_df.copy()
    if "业务类别" not in df.columns:
        df["业务类别"] = BIZ_GOODS
    g = df.groupby("业务类别", as_index=False).agg(收款=("收款", "sum"), 退款=("退款", "sum"))
    g["现金流"] = g["收款"] - g["退款"]
    g["店铺名称"] = ctx.shop_name
    g["账单周期"] = ctx.period_cn
    g["店铺编码"] = ctx.shop_code
    for c in ("收款", "退款", "现金流"):
        g[c] = g[c].map(lambda v: float(from_fen(v)))
    return g.loc[:, ["店铺名称", "店铺编码", "账单周期", "业务类别", "收款", "退款", "现金流"]]


def _as_list(value: Any) -> list[str]:
    """'a;b' / ['a','b'] / JSON 数组 → list[str]（去空、去首尾空白）。"""
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        return [str(v).strip() for v in value if str(v or "").strip()]
    s = str(value).strip()
    if not s:
        return []
    if s.startswith("["):
        import json

        try:
            parsed = json.loads(s)
            if isinstance(parsed, list):
                return [str(v).strip() for v in parsed if str(v or "").strip()]
        except ValueError:
            pass
    for sep in (";", "；", "\n", "|"):
        if sep in s:
            return [p.strip() for p in s.split(sep) if p.strip()]
    return [s]


def _as_file_map(value: Any) -> dict[str, list[str]]:
    """附加数据源：JSON 字符串或 dict → {kind: [paths]}。"""
    if not value:
        return {}
    if isinstance(value, dict):
        raw: Any = value
    else:
        import json

        s = str(value).strip()
        if not s:
            return {}
        try:
            raw = json.loads(s)
        except ValueError as exc:
            raise ReconError(
                "附加数据源不是合法 JSON",
                detail={"value": s[:200], "error": str(exc),
                        "hint": '形如 {"wechat":"D:\\\\微信账单","ecard":"D:\\\\京东E卡"}'},
            ) from exc
    if not isinstance(raw, dict):
        return {}
    return {str(k).strip(): _as_list(v) for k, v in raw.items() if str(k or "").strip()}


__all__ = [
    "ACTIVE_STAGES", "StageResult", "capability_status", "new_batch_id",
    "run_bill", "artifacts", "exporters", "joblog",
]
