#!/usr/bin/env python
"""pose_toolkit - reusable helpers for the image_edit / pose_framing_keepface scene.

Why this exists
---------------
Pose / framing recognition is done by omni_recognize (not this script).
Scripts do deterministic work: resolve assets, tile sheets, measure ratios,
compare ref vs result grids, probe resize semantics. Feed PNGs to
multimodal_upload only as a fallback when omni is unavailable.


Subcommands
-----------
  resolve       asset ids -> local copies + manifest.json
  sheet         labelled contact sheet (human review; omni-fallback only)
  band          bottom-band strip (framing evidence)
  measure       aspect ratio table
  accept        ref | result side-by-side (does not score; omni_compare scores)
  resize-check  probe resize semantics (sizePreset / edge / fit)

Examples
--------
  python pose_toolkit.py resolve  --assets 153,152,151 --out output/files/tk
  python pose_toolkit.py sheet    --assets 153,152,151,150 --out output/files/tk
  python pose_toolkit.py band     --assets 152,151,150,121 --out output/files/tk
  python pose_toolkit.py measure  --assets 153,152,150 --out output/files/tk
  python pose_toolkit.py accept   --pairs "152=look1.png,150=153" --out output/files/tk
  python pose_toolkit.py resize-check --out output/files/tk

Conventions
-----------
* Prints are ASCII only ([OK] / [WARN] / [ERR]).
* Assets resolve through the fashion_studio plugin DB (link/ dir, then origin_path).
* Output defaults to output/files/pose_toolkit under the CURRENT directory
  (the session workspace), override with --out.
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw
except Exception:  # pragma: no cover
    print("[ERR] Pillow required: pip install pillow")
    raise SystemExit(2)

COMMON_RATIOS = {
    "1:1": 1.0, "2:3": 2 / 3, "3:2": 3 / 2, "4:5": 4 / 5, "5:4": 5 / 4,
    "4:3": 4 / 3, "3:4": 3 / 4, "16:9": 16 / 9, "9:16": 9 / 16,
    "21:9": 21 / 9, "9:21": 9 / 21, "2:1": 2.0, "1:2": 1 / 2,
    "3:1": 3.0, "1:3": 1 / 3,
}
IMG_EXT = (".jpg", ".jpeg", ".png", ".webp", ".bmp")


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def find_plugin_dir(explicit: str | None = None) -> Path | None:
    """Locate data/extensions/fashion_studio.

    Order: explicit arg -> env FASHION_STUDIO_DIR -> walk up from CWD ->
    walk up from THIS SCRIPT's own location. The script-relative probe matters:
    the toolkit lives in the skill package (outside the session workspace), so a
    cold start must not depend on the shell's current directory.
    """
    if explicit:
        p = Path(explicit)
        return p if p.is_dir() else None
    env = os.environ.get("FASHION_STUDIO_DIR")
    if env and Path(env).is_dir():
        return Path(env)

    def probe(base: Path) -> Path | None:
        cand = base / "data" / "extensions" / "fashion_studio"
        if cand.is_dir() and (cand / "plugin.db").exists():
            return cand
        return None

    here = Path.cwd()
    for base in [here, *here.parents]:
        hit = probe(base)
        if hit:
            return hit
    # script-relative (works from any CWD)
    try:
        script_dir = Path(__file__).resolve()
        for base in [script_dir, *script_dir.parents][:8]:
            hit = probe(base)
            if hit:
                return hit
    except Exception:
        pass
    return None


def plugin_db(plugin_dir: Path) -> sqlite3.Connection:
    con = sqlite3.connect(str(plugin_dir / "plugin.db"))
    con.row_factory = sqlite3.Row
    return con


def asset_row(con: sqlite3.Connection, aid: int):
    return con.execute("select * from ext_fs_assets where id=?", (aid,)).fetchone()


def asset_path(plugin_dir: Path, row) -> str | None:
    """Resolve a real file for an asset row: abs file_path, plugin-relative, then origin_path."""
    cands: list[str] = []
    fp = str(row["file_path"] or "")
    if fp:
        if os.path.isabs(fp):
            cands.append(fp)
        cands.append(str(plugin_dir / fp))
        cands.append(fp)
    if row["origin_path"]:
        cands.append(str(row["origin_path"]))
    for c in cands:
        try:
            if c and os.path.isfile(c):
                return c
        except OSError:
            continue
    return None


def nearest_ratio(ar: float) -> tuple[str, float]:
    """Nearest named ratio + relative error."""
    best, best_err = "?", 9.9
    for name, val in COMMON_RATIOS.items():
        err = abs(ar - val) / val
        if err < best_err:
            best, best_err = name, err
    return best, best_err


def parse_ids(raw: str) -> list[int]:
    out: list[int] = []
    for part in str(raw or "").replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            out.append(int(part))
        except ValueError:
            print("[WARN] not an asset id, skipped: %s" % part)
    return out


def ensure_out(out: str | None, sub: str = "") -> Path:
    base = Path(out) if out else Path("output") / "files" / "pose_toolkit"
    if sub:
        base = base / sub
    base.mkdir(parents=True, exist_ok=True)
    return base


def load_items(args) -> list[dict]:
    """Build [{aid,title,path,w,h}] from --assets (plugin DB) or --dir (folder)."""
    items: list[dict] = []
    if getattr(args, "assets", None):
        pdir = find_plugin_dir(getattr(args, "plugin_dir", None))
        if pdir is None:
            print("[ERR] fashion_studio plugin dir not found; pass --plugin-dir")
            raise SystemExit(3)
        con = plugin_db(pdir)
        for aid in parse_ids(args.assets):
            row = asset_row(con, aid)
            if row is None:
                print("[WARN] asset %s not in library" % aid)
                continue
            p = asset_path(pdir, row)
            if p is None:
                print("[WARN] asset %s has no readable file (source_missing?)" % aid)
                continue
            items.append({"aid": aid, "title": str(row["title"] or ""), "path": p})
    if getattr(args, "dir", None):
        d = Path(args.dir)
        for f in sorted(d.iterdir()):
            if f.suffix.lower() in IMG_EXT:
                items.append({"aid": None, "title": f.name, "path": str(f)})
    for it in items:
        try:
            with Image.open(it["path"]) as im:
                it["w"], it["h"] = im.size
        except Exception as e:
            it["w"] = it["h"] = 0
            print("[WARN] cannot open %s (%s)" % (it["path"], e))
        ar = (it["w"] / it["h"]) if it["h"] else 0.0
        it["ar"] = round(ar, 4) if ar else None
        if ar:
            name, err = nearest_ratio(ar)
            it["ratio_name"] = name
            it["ratio_err"] = round(err, 4)
    return items


def write_manifest(out_dir: Path, name: str, payload: dict) -> Path:
    p = out_dir / name
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[OK] manifest %s" % p.as_posix())
    return p


def fit_tile(im: Image.Image, tile_h: int, tile_w: int) -> Image.Image:
    """Scale image to fit inside (tile_w, tile_h) keeping its ratio."""
    w, h = im.size
    if not w or not h:
        return im
    r = min(tile_w / float(w), tile_h / float(h))
    return im.resize((max(1, int(w * r)), max(1, int(h * r))))


def build_grid(items: list[dict], out_path: Path, *, cols: int = 4, tile_h: int = 620,
               max_width: int = 1700, label_h: int = 30, band: float | None = None,
               tag_key: str = "tag", extra: str = "") -> tuple[int, int]:
    """Lay labelled panels in a wrapped grid. band=crop bottom fraction first."""
    if not items:
        raise ValueError("no items")
    cols = max(1, int(cols))
    base_tile_w = max(1, (max_width - 12 * (cols + 1)) // cols)
    rows = (len(items) + cols - 1) // cols
    cell_w = base_tile_w
    cell_h = tile_h
    W = 12 + cols * (cell_w + 12)
    H = 12 + rows * (label_h + cell_h + 12)
    sheet = Image.new("RGB", (W, H), (248, 248, 248))
    d = ImageDraw.Draw(sheet)
    for i, it in enumerate(items):
        r, c = divmod(i, cols)
        x = 12 + c * (cell_w + 12)
        y = 12 + r * (label_h + cell_h + 12)
        label = str(it.get(tag_key) or it.get("title") or "")
        meta = "%sx%s ar=%s" % (it.get("w"), it.get("h"), it.get("ar"))
        d.text((x + 4, y + 7), ("%s  %s" % (label, meta))[:110], fill=(12, 12, 12))
        try:
            im = Image.open(it["path"]).convert("RGB")
        except Exception as e:
            print("[WARN] skip %s (%s)" % (it["path"], e))
            continue
        if band:
            w0, h0 = im.size
            im = im.crop((0, int(h0 * (1 - band)), w0, h0))
        tile = fit_tile(im, cell_h, cell_w)
        px = x + (cell_w - tile.size[0]) // 2
        py = y + label_h
        sheet.paste(tile, (px, py))
        d.rectangle([px, py, px + tile.size[0], py + tile.size[1]], outline=(190, 40, 40))
    if extra:
        d.text((12, H - 22), extra[:200], fill=(90, 90, 90))
    sheet.save(out_path)
    return sheet.size


# --------------------------------------------------------------------------
# resolve
# --------------------------------------------------------------------------
def cmd_resolve(args) -> int:
    out = ensure_out(args.out, "refs")
    items = load_items(args)
    if not items:
        print("[ERR] no readable assets")
        return 1
    rows = []
    for it in items:
        ext = Path(it["path"]).suffix.lower() or ".jpg"
        stem = "ref_%s" % (it["aid"] if it["aid"] is not None else Path(it["path"]).stem)
        dst = out / (stem + ext)
        try:
            Image.open(it["path"]).convert("RGB").save(dst, quality=92)
        except Exception as e:
            print("[WARN] copy failed %s (%s)" % (it["path"], e))
            continue
        small = out / (stem + "_small.jpg")
        im = Image.open(dst).convert("RGB")
        w, h = im.size
        if max(w, h) > (args.long_edge or 1400):
            r = (args.long_edge or 1400) / float(max(w, h))
            im = im.resize((max(1, int(w * r)), max(1, int(h * r))))
        im.save(small, quality=88)
        row = dict(it)
        row["local"] = dst.as_posix()
        row["local_small"] = small.as_posix()
        rows.append(row)
        print("[OK] asset=%s %sx%s ar=%s -> %s" % (it["aid"], it["w"], it["h"], it["ar"], dst.as_posix()))
    write_manifest(out, "resolve.json", {
        "kind": "resolve", "count": len(rows), "items": rows,
        "next": "feed local_small paths to multimodal_upload (or run `sheet` for one combined call)",
    })
    return 0


# --------------------------------------------------------------------------
# sheet
# --------------------------------------------------------------------------
def cmd_sheet(args) -> int:
    out = ensure_out(args.out, "sheets")
    items = load_items(args)
    if not items:
        print("[ERR] no readable images")
        return 1
    for it in items:
        it["tag"] = ("asset%s" % it["aid"]) if it["aid"] is not None else Path(it["path"]).stem
    dst = out / (args.name or "contact_sheet.png")
    size = build_grid(items, dst, cols=args.cols, tile_h=args.tile_h, band=args.band)
    print("[OK] sheet %s %sx%s" % (dst.as_posix(), size[0], size[1]))
    write_manifest(out, "sheet.json", {
        "kind": "sheet", "image": dst.as_posix(), "size": list(size),
        "items": [{"tag": it["tag"], "aid": it["aid"], "w": it["w"], "h": it["h"],
                   "ar": it["ar"], "ratio_name": it.get("ratio_name")} for it in items],
        "vision_prompt": args.question or (
            "逐面板回答：① 画面下缘落在身体哪个部位（大腿中段/膝/小腿/脚踝/脚/地面）；"
            "② 是否拍到脚与地面；③ 是否全身；④ 人物在画面中的高度占比。只答取景，不要描述姿态。"),
        "next": "call multimodal_upload on the image above with vision_prompt",
    })
    return 0# --------------------------------------------------------------------------
# band  (bottom band = framing tier evidence)
# --------------------------------------------------------------------------
def cmd_band(args) -> int:
    out = ensure_out(args.out, "bands")
    items = load_items(args)
    if not items:
        print("[ERR] no readable images")
        return 1
    for it in items:
        it["tag"] = ("asset%s" % it["aid"]) if it["aid"] is not None else Path(it["path"]).stem
    dst = out / (args.name or "bottom_band.png")
    size = build_grid(items, dst, cols=args.cols, tile_h=args.tile_h, band=args.band)
    print("[OK] band sheet %s %sx%s (crop=bottom %s)" % (dst.as_posix(), size[0], size[1], args.band))
    write_manifest(out, "band.json", {
        "kind": "band", "image": dst.as_posix(), "size": list(size), "band": args.band,
        "items": [{"tag": it["tag"], "aid": it["aid"], "w": it["w"], "h": it["h"]} for it in items],
        "vision_prompt": args.question or (
            "这些是各参考图画面下缘的底部条带。对每张回答：下缘切在身体/环境哪个部位，"
            "以及是否出现脚或地面。只答取景，不要描述姿态。"),
    })
    return 0


# --------------------------------------------------------------------------
# measure  (ratio + tier table; flags when auto-measure fails)
# --------------------------------------------------------------------------
def dummy_measure(items: list[dict], band: float) -> dict:
    return {"band": band, "note": "auto-measure is optional; see MANUAL_TIER_PROMPT"}


def cmd_measure(args) -> int:
    out = ensure_out(args.out, "measure")
    items = load_items(args)
    if not items:
        print("[ERR] no readable images")
        return 1
    rows = []
    for it in items:
        name, err = (it.get("ratio_name", "?"), it.get("ratio_err"))
        if it.get("ar") is None:
            flag = "NO_SIGNAL"
        elif err is not None and err > 0.06:
            flag = "OFF_STANDARD"
        else:
            flag = "OK"
        rows.append({"aid": it["aid"], "title": it["title"], "w": it["w"], "h": it["h"],
                     "ar": it.get("ar"), "ratio_name": name, "ratio_err": err, "flag": flag})
        print("[%s] asset=%s %sx%s ar=%s ~ %s" % (
            "WARN" if flag != "OK" else "OK", it["aid"], it["w"], it["h"], it.get("ar"), name))
    write_manifest(out, "measure.json", {
        "kind": "measure", "items": rows,
        "tier_bands_hint": {  # bottom band fraction to crop per tier (approach from ref)
            "extreme_closeup": 0.55, "closeup": 0.45, "medium": 0.38,
            "medium_full": 0.28, "full": 0.18, "wide": 0.12,
        },
        "MANUAL_TIER_PROMPT": (
            "像素比例不能判定取景层级（景深/焦距/远近都会改变比例）。层级必须由视觉模型看画面判定："
            "把 sheet.png 交给 multimodal_upload，问下缘落在身体哪个部位、是否见脚与地面。"),
        "fallback": "if any flag=NO_SIGNAL/OFF_STANDARD, still run `sheet` and let the vision model decide",
    })
    return 0


# --------------------------------------------------------------------------
# accept  (ref | result grid, one row per look)
# --------------------------------------------------------------------------
def parse_pairs(raw: str) -> list[tuple[str, str]]:
    """'152=look1.png,150=153' -> [('152','look1.png'), ('150','153')]."""
    pairs: list[tuple[str, str]] = []
    for chunk in str(raw or "").replace(";", ",").split(","):
        if "=" not in chunk:
            continue
        a, b = chunk.split("=", 1)
        pairs.append((a.strip(), b.strip()))
    return pairs


_GLOBAL_OPTS = ("--out", "--plugin-dir")


def normalize_toolkit_argv(argv: list[str]) -> list[str]:
    """Pull global flags forward and join repeated accept pair tokens.

    ``accept --pairs "338=345" "339=344" --out dir`` used to die in argparse:
    ``--pairs`` takes one value, and ``--out`` belongs to the parent parser.
    """
    hoisted: list[str] = []
    rest: list[str] = []
    i = 0
    while i < len(argv):
        tok = argv[i]
        if tok in _GLOBAL_OPTS and i + 1 < len(argv):
            hoisted.extend((tok, argv[i + 1]))
            i += 2
            continue
        if any(tok.startswith(flag + "=") for flag in _GLOBAL_OPTS):
            hoisted.append(tok)
            i += 1
            continue
        rest.append(tok)
        i += 1
    if "accept" not in rest:
        return hoisted + rest
    cleaned: list[str] = []
    extra_pairs: list[str] = []
    i = 0
    while i < len(rest):
        tok = rest[i]
        if tok == "--pairs" and i + 1 < len(rest):
            cleaned.extend((tok, rest[i + 1]))
            i += 2
            while i < len(rest) and not rest[i].startswith("-") and "=" in rest[i]:
                extra_pairs.append(rest[i])
                i += 1
            continue
        cleaned.append(tok)
        i += 1
    if extra_pairs:
        for j, tok in enumerate(cleaned):
            if tok == "--pairs" and j + 1 < len(cleaned):
                cleaned[j + 1] = cleaned[j + 1] + "," + ",".join(extra_pairs)
                break
    return hoisted + cleaned


def _fill_image_meta(row: dict) -> None:
    row["w"] = 0
    row["h"] = 0
    row["ar"] = None
    path = str(row.get("path") or "")
    if not path or not os.path.isfile(path):
        return
    try:
        with Image.open(path) as im:
            row["w"], row["h"] = im.size
    except Exception:
        return
    ar = (row["w"] / row["h"]) if row["h"] else 0.0
    row["ar"] = round(ar, 4) if ar else None


def _pair_side(token: str, *, con, pdir, prefix: str) -> dict:
    """Each side of ``accept --pairs`` is an asset id or a file path.

    Canvas results are asset ids. Resolving only the left side made
    ``338=345`` look up the model and then crash on the missing file ``345``.
    """
    tok = str(token or "").strip()
    row: dict = {
        "tag": "%s_%s" % (prefix, tok),
        "aid": None,
        "path": "",
        "w": 0,
        "h": 0,
        "ar": None,
        "title": "",
    }
    if tok.isdigit() and con is not None and pdir is not None:
        rec = asset_row(con, int(tok))
        if rec is not None:
            path = asset_path(pdir, rec)
            if path:
                row.update({
                    "aid": int(tok),
                    "path": path,
                    "title": str(rec["title"] or ""),
                    "tag": "%s_%s" % (prefix, tok),
                })
                _fill_image_meta(row)
                return row
            print("[WARN] asset %s has no readable file" % tok)
        else:
            print("[WARN] asset %s not in library" % tok)
        return row
    path = tok if os.path.isabs(tok) else str(Path(tok))
    row["path"] = path
    row["tag"] = "%s_%s" % (prefix, Path(tok).stem or tok)
    if not os.path.isfile(path):
        print("[WARN] result not found: %s" % path)
    _fill_image_meta(row)
    return row


def cmd_accept(args) -> int:
    out = ensure_out(args.out, "accept")
    pairs = parse_pairs(args.pairs)
    if not pairs:
        print("[ERR] --pairs required, e.g. \"152=look1.png,150=153\"")
        return 2
    pdir = find_plugin_dir(args.plugin_dir)
    con = plugin_db(pdir) if pdir else None
    items: list[dict] = []
    rows: list[dict] = []
    for left, right in pairs:
        lrow = _pair_side(left, con=con, pdir=pdir, prefix="REF")
        rrow = _pair_side(right, con=con, pdir=pdir, prefix="OUT")
        items.extend([lrow, rrow])
        rows.append({
            "ref": lrow.get("aid") or left,
            "result": rrow.get("aid") or right,
            "ref_wh": [lrow["w"], lrow["h"]],
            "out_wh": [rrow["w"], rrow["h"]],
        })
    readable = [it for it in items if it.get("path") and os.path.isfile(str(it["path"]))]
    if not readable:
        print("[ERR] accept: no readable image. Each side of --pairs is an asset id or a file path.")
        return 2
    dst = out / (args.name or "accept_grid.png")
    size = build_grid(items, dst, cols=2, tile_h=args.tile_h,
                      extra="left=ref  right=result; check same tier / camera height / bottom edge")
    print("[OK] accept grid %s %sx%s" % (dst.as_posix(), size[0], size[1]))
    write_manifest(out, "accept.json", {
        "kind": "accept", "image": dst.as_posix(), "size": list(size), "pairs": rows,
        "vision_prompt": args.question or (
            "每行左=参考、右=成品。回答：① 取景层级是否一致；② 下缘落点是否一致；"
            "③ 相机高度/俯仰是否一致；④ 人物在画面中的占比差多少。只答取景差异。"),
    })
    return 0


# --------------------------------------------------------------------------
# resize-check  (probe resize semantics; keeps verification out of chat)
# --------------------------------------------------------------------------
def cmd_resize_check(args) -> int:
    out = ensure_out(args.out, "resize")
    probe = {
        "kind": "resize_check",
        "what_to_verify": [
            "sizePreset vs explicit width/height vs long-edge: which field actually drives output",
            "does the node preserve aspect ratio or letterbox/crop",
            "what happens when only one edge is given",
            "upscale vs downscale limit (max long edge)",
        ],
        "method": [
            "1) snapshot the canvas before touching resize nodes",
            "2) run one node with a known input, download the result, read Image.size",
            "3) change exactly one field, re-run, compare size deltas",
            "4) record the field that moves the output; revert snapshot if needed",
        ],
        "outputs_expected": ["<name>_w<W>_h<H>.png", "<name>_small.jpg"],
        "fail_fast": "if two runs give identical size although the field changed -> that field is ignored",
    }
    write_manifest(out, "resize_check.json", probe)
    print("[OK] resize probe written; run it against the canvas, then read Image.size of the downloaded files")
    return 0


# --------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pose_toolkit", description="pose/framing reusable helpers")
    p.add_argument("--out", default=None, help="output dir (default output/files/pose_toolkit)")
    p.add_argument("--plugin-dir", default=None, help="data/extensions/fashion_studio")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, need_assets=True):
        g = sp.add_mutually_exclusive_group(required=need_assets)
        g.add_argument("--assets", help="comma separated asset ids (library)")
        g.add_argument("--dir", help="a local folder of images instead of the library")
        sp.add_argument("--cols", type=int, default=4)
        sp.add_argument("--tile-h", type=int, default=620)
        sp.add_argument("--question", default=None, help="override the vision prompt")

    sp = sub.add_parser("resolve", help="assets -> local copies + manifest")
    common(sp)
    sp.add_argument("--long-edge", type=int, default=1400)
    sp.set_defaults(func=cmd_resolve)

    sp = sub.add_parser("sheet", help="labelled contact sheet (one vision call)")
    common(sp)
    sp.add_argument("--name", default="contact_sheet.png")
    sp.add_argument("--band", type=float, default=None, help="crop bottom fraction before tiling")
    sp.set_defaults(func=cmd_sheet)

    sp = sub.add_parser("band", help="bottom-band strip")
    common(sp)
    sp.add_argument("--name", default="bottom_band.png")
    sp.add_argument("--band", type=float, default=0.30)
    sp.set_defaults(func=cmd_band)

    sp = sub.add_parser("measure", help="ratio + tier table")
    common(sp)
    sp.set_defaults(func=cmd_measure)

    sp = sub.add_parser("accept", help="ref|result grid")
    sp.add_argument("--pairs", required=True, help='"152=look1.png,150=153" asset id or file, either side')
    sp.add_argument("--tile-h", type=int, default=700)
    sp.add_argument("--name", default="accept_grid.png")
    sp.add_argument("--question", default=None)
    sp.set_defaults(func=cmd_accept, assets=None, dir=None, cols=2)

    sp = sub.add_parser("resize-check", help="probe resize semantics")
    sp.set_defaults(func=cmd_resize_check)

    return p


def main(argv=None) -> int:
    if argv is not None:
        argv = normalize_toolkit_argv(list(argv))
    args = build_parser().parse_args(argv)
    print("[OK] pose_toolkit cmd=%s" % args.cmd)
    try:
        return args.func(args)
    except SystemExit:
        raise
    except Exception as e:  # keep the CLI honest instead of a traceback wall
        print("[ERR] %s: %s" % (type(e).__name__, e))
        return 1


if __name__ == "__main__":
    sys.exit(main())