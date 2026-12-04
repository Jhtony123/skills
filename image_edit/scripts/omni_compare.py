#!/usr/bin/env python
"""omni_compare - garment fidelity compare via omni (multi-image, rate-limited).

Main agent supplies a JSON plan (result + garment/material refs per look).
This script calls `bl omni` with repeatable --image, returns FIXED JSON:
scores 1-5, disposition enum, diffs with 0-1 boxes on the RESULT image.

Batch: unique refs are scaled once; looks run with --max-inflight overlapping
calls whose *starts* are spaced by --gap. No cartesian product — pairs must
be listed (or expanded from recognize.json looks + a results list).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_backend as ob  # noqa: E402
import omni_recognize as rec  # noqa: E402

COMPARE_PROMPT = (
    "你是服装还原度对照器。只输出一个 JSON 对象。禁止 Markdown 围栏，禁止前后解释。\n"
    "图1 是成品（上面有 10x10 浅色网格，格号 0-10；框坐标相对图1，原点左上，x/y/w/h 都是 0-1）。\n"
    "图2 起是参考：衣物本体和/或材质/五金特写。只描述图1 相对这些参考的可见差异，禁止推测未见细节。\n"
    "分数 1-5 整数，换算百分制：5=100，4=80，3=60，2=40，1=20。\n"
    "garment_structure / fabric / hardware 每一项都 >= 4（80 分，高于 70 分通过线）时，disposition 必须是 pass。\n"
    "织纹略糊、光泽差一点、扣子不够锐，给 4，不要给 local_refine。\n"
    "只有某一项 <= 3，并且是看得见的结构错误（件数、颜色、版型、孔数排列、面料种类）才 local_refine。\n"
    "disposition 只能是：pass / local_refine / skip_resolution / skip_occlusion / skip_model_weak。\n"
    "  pass = 上面三项都在 70 分以上。\n"
    "  local_refine = 上面某一项不足 70，值得局部重绘。\n"
    "  skip_resolution = 亚毫米刻字/孔内缝线，输出分辨率不够。\n"
    "  skip_occlusion = 被外层挡住的内层工艺。\n"
    "  skip_model_weak = 左右镜像、微表情。\n"
    "diffs 最多 8 条。每条必须点名 ref（参考图序号，如 图2 / 图3）。\n"
    "local_refine 的 fail 条必须带 box。box 只标在图1 成品上，原点左上，x/y/w/h 都是 0-1，"
    "与生成图同一坐标系，可直接当作标注框。最小边 0.05。没有把握就不要编坐标。\n"
    "字段（键名照抄）：\n"
    "{\n"
    '  "look_id": "look1",\n'
    '  "disposition": "local_refine",\n'
    '  "scores": {\n'
    '    "identity": 5, "pose_framing": 4, "garment_structure": 2,\n'
    '    "fabric": 2, "hardware": 1, "color_bleed": 4\n'
    "  },\n"
    '  "diffs": [\n'
    "    {\n"
    '      "dim": "hardware",\n'
    '      "severity": "fail",\n'
    '      "ref": "图3",\n'
    '      "box": {"x": 0.38, "y": 0.42, "w": 0.18, "h": 0.16},\n'
    '      "note_zh": "成品扣无孔；图3 为四孔 2x2"\n'
    "    }\n"
    "  ]\n"
    "}\n"
    "dim 只能是 identity / pose_framing / garment_structure / fabric / hardware / color_bleed。\n"
    "severity 只能是 fail / warn / skip。不可见填 not visible，禁止按常见大衣补扣。\n"
)

VERIFY_BOX_PROMPT = (
    "This crop is from a try-on result. Answer JSON only: "
    '{"match": true or false, "what": "one short Chinese phrase of what is in the crop"}.'
)

REF_BUDGET_DEFAULT = 4


def load_json(path: str) -> dict:
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8"))


def resolve_tok(tok, pdir) -> str | None:
    if tok is None or tok == "":
        return None
    return rec.resolve_target(str(tok), pdir)


_CACHE_LOCK = threading.Lock()


def cache_key(src: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.basename(src))[:40]


def scale_cached(src: str, out: Path, tag: str, max_edge: int, quality: int,
                 cache: dict) -> dict | None:
    if not src:
        return None
    k = os.path.normcase(os.path.abspath(src))
    with _CACHE_LOCK:
        hit = cache.get(k)
    if hit:
        return hit
    dst = out / "scaled" / ("%s.jpg" % tag)
    try:
        w0, h0, w1, h1 = ob.scale_to(src, dst, max_edge, quality)
    except Exception as e:
        print("[ERR] scale %s: %s" % (tag, e))
        return None
    info = {"src": src, "scaled": str(dst), "tag": tag,
            "src_wh": [w0, h0], "sent_wh": [w1, h1]}
    with _CACHE_LOCK:
        cache[k] = info
    print("[OK] scaled %s %sx%s -> %sx%s" % (tag, w0, h0, w1, h1))
    return info


def pick_refs(garment_infos: list[dict], material_infos: list[dict],
              budget: int) -> list[dict]:
    """Prefer garment bodies, then material macros. Truncate with WARN."""
    seq = list(garment_infos) + list(material_infos)
    if len(seq) <= budget:
        return seq
    print("[WARN] ref budget %d, dropping %d extra refs (kept garments first)"
          % (budget, len(seq) - budget))
    return seq[:budget]


def expand_pairs(plan: dict, pdir) -> list[dict]:
    """Build pair dicts. Explicit pairs, or from_recognize + results (aligned).

    Never cartesian-expands models x outfits — that list must already exist
    in recognize.json looks or in plan.pairs.
    """
    pairs_in = plan.get("pairs")
    if isinstance(pairs_in, list) and pairs_in:
        out = []
        shared_g = plan.get("shared", {}).get("garments") if isinstance(plan.get("shared"), dict) else None
        shared_m = plan.get("shared", {}).get("materials") if isinstance(plan.get("shared"), dict) else None
        for i, raw in enumerate(pairs_in):
            if not isinstance(raw, dict):
                continue
            g = raw.get("garments")
            m = raw.get("materials")
            if not g and shared_g:
                g = shared_g
            if not m and shared_m:
                m = shared_m
            out.append({
                "look_id": str(raw.get("look") or raw.get("look_id") or ("look%d" % (i + 1))),
                "result": raw.get("result"),
                "garments": list(g or []),
                "materials": list(m or []),
                "focus": list(raw.get("focus") or plan.get("focus") or []),
                "model_tag": raw.get("model_tag"),
                "outfit": raw.get("outfit"),
            })
        return out

    rec_path = plan.get("from_recognize")
    results = plan.get("results") or []
    if not rec_path:
        return []
    man = load_json(str(rec_path))
    by_tag = {str(img.get("tag")): img for img in (man.get("images") or []) if img.get("tag")}
    looks = man.get("looks") or []
    if not looks:
        members = man.get("image_order") or []
        looks = [{"look": 1, "model_tag": None, "outfit": None, "members": members}]
    if results and len(results) != len(looks):
        print("[WARN] results count %d != looks %d; extra looks skipped / extra results ignored"
              % (len(results), len(looks)))
    out = []
    for i, lk in enumerate(looks):
        if i >= len(results):
            print("[WARN] look %s has no result token; skipped" % lk.get("look"))
            continue
        members = lk.get("members") or []
        garments, materials = [], []
        for mem in members:
            role = mem.get("role")
            tok = mem.get("aid")
            if tok is None:
                img = by_tag.get(str(mem.get("tag") or ""))
                tok = (img or {}).get("src") or mem.get("filename") or mem.get("tag")
            if role == "garment_item":
                garments.append(tok)
            elif role == "material_macro":
                materials.append(tok)
        out.append({
            "look_id": "look%d" % int(lk.get("look") or (i + 1)),
            "result": results[i],
            "garments": garments,
            "materials": materials,
            "focus": list(plan.get("focus") or []),
            "model_tag": lk.get("model_tag"),
            "outfit": lk.get("outfit"),
        })
    return out


def pair_prompt(look_id: str, n_images: int, focus: list[str]) -> str:
    extra = ""
    if focus:
        extra = "本次只重点评估这些维度（其它维度给中性分 4）：%s。\n" % ",".join(focus)
    return (
        COMPARE_PROMPT
        + extra
        + "本条 look_id 必须填 %s。共 %d 张图：图1=成品，图2起=参考。\n" % (look_id, n_images)
    )


def attach_ref_assets(data: dict, refs: list[dict], result_tok) -> dict:
    """Copy result/ref asset ids onto the compare row. Boxes stay 0-1 on the result image."""
    by_slot: dict[str, int] = {}
    for ref in refs:
        slot = str(ref.get("slot") or "").strip()
        aid = ref.get("asset_id")
        if isinstance(aid, bool) or not isinstance(aid, (int, str)):
            continue
        try:
            n = int(aid)
        except ValueError:
            continue
        if slot and n > 0:
            by_slot[slot] = n
    for diff in data.get("diffs") or []:
        if not isinstance(diff, dict):
            continue
        aid = by_slot.get(str(diff.get("ref") or "").strip())
        if aid:
            diff["ref_asset_id"] = aid
        if diff.get("severity") == "fail" and not diff.get("box"):
            diff["box_missing"] = True
    tok = str(result_tok or "").strip()
    if tok.isdigit():
        data["result_asset_id"] = int(tok)
    data["box_space"] = "result_image_0_1"
    return data


def normalize_result(look_id: str, data: dict) -> dict:
    scores: dict[str, int] = {}
    maybe_scores = data.get("scores")
    raw_scores = maybe_scores if isinstance(maybe_scores, dict) else {}
    for k in ob.SCORE_KEYS:
        scores[k] = ob.clamp_score(raw_scores.get(k))
    diffs = ob.sanitize_diffs(data.get("diffs"))
    disp = ob.derive_disposition(scores, diffs, data.get("disposition"))
    return {
        "look_id": str(data.get("look_id") or look_id),
        "disposition": disp,
        "scores": scores,
        "diffs": diffs,
    }


def crop_box(src: str, dst: Path, box: dict) -> Path | None:
    try:
        from PIL import Image as PImage
        im = PImage.open(src).convert("RGB")
    except Exception as e:
        print("[WARN] verify-box open failed: %s" % e)
        return None
    w, h = im.size
    x0 = int(box["x"] * w)
    y0 = int(box["y"] * h)
    x1 = int((box["x"] + box["w"]) * w)
    y1 = int((box["y"] + box["h"]) * h)
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(w, max(x0 + 1, x1)), min(h, max(y0 + 1, y1))
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.crop((x0, y0, x1, y1)).save(dst, quality=93)
    return dst


def run_one_pair(pair: dict, *, backend, out: Path, cache: dict, limiter: ob.RateLimiter,
                 args, pdir) -> dict:
    look_id = pair["look_id"]
    rec_info = scale_cached(
        resolve_tok(pair.get("result"), pdir) or "",
        out, "result_%s" % look_id, args.max_edge, args.quality, cache,
    ) if pair.get("result") else None
    if not rec_info:
        return {"look_id": look_id, "status": "failed", "error": "result unresolved"}

    g_infos: list[dict] = []
    m_infos: list[dict] = []
    for i, tok in enumerate(pair.get("garments") or []):
        src = resolve_tok(tok, pdir)
        if not src:
            print("[WARN] %s skip unresolved garment %s" % (look_id, tok))
            continue
        info = scale_cached(src, out, "g_%s_%d" % (look_id, i + 1),
                            args.max_edge, args.quality, cache)
        if info:
            info = dict(info)
            info["slot"] = "图%d" % (len(g_infos) + len(m_infos) + 2)
            info["kind"] = "garment"
            info["asset_id"] = int(tok) if str(tok).strip().isdigit() else None
            g_infos.append(info)
    for i, tok in enumerate(pair.get("materials") or []):
        src = resolve_tok(tok, pdir)
        if not src:
            print("[WARN] %s skip unresolved material %s" % (look_id, tok))
            continue
        info = scale_cached(src, out, "m_%s_%d" % (look_id, i + 1),
                            args.max_edge, args.quality, cache)
        if info:
            info = dict(info)
            info["kind"] = "material"
            info["asset_id"] = int(tok) if str(tok).strip().isdigit() else None
            m_infos.append(info)

    refs = pick_refs(g_infos, m_infos, args.ref_budget)
    for i, info in enumerate(refs):
        info["slot"] = "图%d" % (i + 2)

    grid_path = out / "scaled" / ("grid_%s.jpg" % look_id)
    try:
        ob.stamp_grid(rec_info["scaled"], grid_path, cells=10, quality=args.quality)
    except Exception as e:
        print("[WARN] %s grid stamp failed (%s); sending ungridded result" % (look_id, e))
        grid_path = Path(rec_info["scaled"])

    images = [str(grid_path)] + [r["scaled"] for r in refs]
    prompt = pair_prompt(look_id, len(images), pair.get("focus") or [])
    data, attempts = None, 0
    last_err = ""
    for attempt in range(args.retry + 1):
        attempts = attempt + 1
        limiter.wait()
        ok, text, err = ob.call_omni(backend, images, prompt, args.model, args.timeout)
        (out / "raw" / ("%s.raw.json" % look_id)).write_text(text or "", encoding="utf-8")
        if not ok:
            last_err = err
            print("[WARN] %s attempt %d failed: %s" % (look_id, attempts, err[:160]))
            continue
        parsed = ob.parse_json(text)
        if parsed is None:
            last_err = "unparsable JSON"
            print("[WARN] %s attempt %d: unparsable JSON" % (look_id, attempts))
            continue
        data = normalize_result(look_id, parsed)
        break
    if data is None:
        print("[ERR] %s: no valid JSON after %d attempt(s)" % (look_id, attempts))
        return {"look_id": look_id, "status": "failed", "error": last_err or "no json",
                "attempts": attempts}

    if args.verify_box:
        kept = []
        for i, diff in enumerate(data.get("diffs") or []):
            box = diff.get("box")
            if not box or diff.get("severity") != "fail":
                kept.append(diff)
                continue
            crop_dst = out / "scaled" / ("vbox_%s_%d.jpg" % (look_id, i))
            cropped = crop_box(rec_info["scaled"], crop_dst, box)
            if not cropped:
                kept.append(diff)
                continue
            limiter.wait()
            ok, text, err = ob.call_omni(
                backend, [str(cropped)], VERIFY_BOX_PROMPT, args.model, args.timeout,
            )
            parsed = ob.parse_json(text) if ok else None
            match = True if not isinstance(parsed, dict) else bool(parsed.get("match", True))
            if match:
                kept.append(diff)
            else:
                print("[WARN] %s box %d rejected by verify-box" % (look_id, i))
                nd = dict(diff)
                nd.pop("box", None)
                nd["box_rejected"] = True
                kept.append(nd)
        data["diffs"] = kept
        data["disposition"] = ob.derive_disposition(
            data["scores"], kept, data.get("disposition"),
        )

    data["status"] = "ok"
    data["attempts"] = attempts
    data["n_images"] = len(images)
    data["refs"] = [{"slot": r.get("slot"), "kind": r.get("kind"), "tag": r.get("tag"),
                     "src": r.get("src"), "asset_id": r.get("asset_id")} for r in refs]
    attach_ref_assets(data, data["refs"], pair.get("result"))
    data["result_src"] = rec_info["src"]
    data["model_tag"] = pair.get("model_tag")
    data["outfit"] = pair.get("outfit")
    (out / ("%s.json" % look_id)).write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[OK] %s disposition=%s hardware=%s fabric=%s diffs=%d"
          % (look_id, data["disposition"], data["scores"]["hardware"],
             data["scores"]["fabric"], len(data["diffs"])))
    return data


def write_manifest(out: Path, pairs: list[dict], rows: list[dict], args, *,
                   dry_run: bool, elapsed: float = 0.0, backend_missing: bool = False) -> None:
    payload = {
        "kind": "omni_compare",
        "dry_run": dry_run,
        "backend_missing": backend_missing,
        "model": args.model,
        "gap_sec": args.gap,
        "max_inflight": args.max_inflight,
        "ref_budget": args.ref_budget,
        "elapsed_sec": elapsed,
        "counts": {
            "pairs": len(pairs),
            "ok": sum(1 for r in rows if r.get("status") == "ok"),
            "failed": sum(1 for r in rows if r.get("status") == "failed"),
            "local_refine": sum(1 for r in rows if r.get("disposition") == "local_refine"),
            "pass": sum(1 for r in rows if r.get("disposition") == "pass"),
        },
        "pairs_plan": pairs,
        "results": rows,
        "next": (
            "Main agent: consume results[].disposition / diffs[].box. "
            "Write the refine prompt only after the box is burned, via omni_compose local_refine. "
            "local_refine -> annotateDsl on the result node (boxes are 0-1 on the result). "
            "Do not re-score with host vision. skip_* do not get a refine node."
        ),
    }
    (out / "compare.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(
        prog="omni_compare",
        description="compare try-on results against garment/material refs via omni",
    )
    ap.add_argument("--args-file", "--plan-json", dest="args_file", default=None,
                    help="JSON plan. Preferred on Windows (CJK/space paths stay inside JSON).")
    ap.add_argument("--plugin-dir", default=None)
    ap.add_argument("--out", default=None, help="output dir (default output/files/omni_compare)")
    ap.add_argument("--max-edge", type=int, default=2048)
    ap.add_argument("--quality", type=int, default=90)
    ap.add_argument("--gap", type=float, default=2.0,
                    help="min seconds between call STARTS (QPS). In-flight overlap is allowed.")
    ap.add_argument("--max-inflight", type=int, default=2,
                    help="max concurrent omni calls (batch looks). Default 2. Use 1 to serialize.")
    ap.add_argument("--ref-budget", type=int, default=REF_BUDGET_DEFAULT,
                    help="max reference images per look besides the result (garments first)")
    ap.add_argument("--retry", type=int, default=2)
    ap.add_argument("--model", default="qwen3-omni-flash")
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--verify-box", action="store_true",
                    help="crop each fail box and ask omni if the crop matches the note")
    args = ap.parse_args(argv)

    plan: dict = {}
    if args.args_file:
        try:
            plan = load_json(args.args_file)
        except Exception as e:
            print("[ERR] --args-file: %s" % e)
            return 2
        # CLI overrides file
        for key in ("out", "gap", "max_inflight", "ref_budget", "retry", "model",
                    "timeout", "max_edge", "quality", "plugin_dir"):
            if getattr(args, key, None) is None:
                continue
        file_over = {
            "out": plan.get("out"),
            "gap": plan.get("gap"),
            "max_inflight": plan.get("max_inflight"),
            "ref_budget": plan.get("ref_budget"),
            "retry": plan.get("retry"),
            "model": plan.get("model"),
            "timeout": plan.get("timeout"),
            "max_edge": plan.get("max_edge"),
            "quality": plan.get("quality"),
            "plugin_dir": plan.get("plugin_dir"),
            "dry_run": plan.get("dry_run"),
            "verify_box": plan.get("verify_box"),
        }
        cli_set = set()
        i = 0
        while i < len(argv):
            a = argv[i]
            if a in ("--dry-run", "--verify-box"):
                cli_set.add(a.lstrip("-").replace("-", "_"))
            elif a.startswith("--") and i + 1 < len(argv) and not argv[i + 1].startswith("--"):
                cli_set.add(a.lstrip("-").replace("-", "_").replace("args_file", ""))
            i += 1
        if "dry_run" not in cli_set and file_over["dry_run"]:
            args.dry_run = bool(file_over["dry_run"])
        if "verify_box" not in cli_set and file_over["verify_box"]:
            args.verify_box = bool(file_over["verify_box"])
        for k, v in file_over.items():
            if k in ("dry_run", "verify_box"):
                continue
            if v is None:
                continue
            dest = "plugin_dir" if k == "plugin_dir" else k
            # CLI wins when the flag was present
            if dest in cli_set or k in cli_set:
                continue
            setattr(args, dest, v)

    pdir = rec.find_plugin_dir(args.plugin_dir)
    pairs = expand_pairs(plan, pdir)
    if not pairs:
        print("[ERR] nothing to compare: pass --args-file with pairs[] or "
              "from_recognize + results[]")
        return 2

    out = Path(args.out) if args.out else Path("output") / "files" / "omni_compare"
    (out / "scaled").mkdir(parents=True, exist_ok=True)
    (out / "raw").mkdir(parents=True, exist_ok=True)

    print("[OK] compare plan: %d look(s)  gap=%.1fs inflight=%d ref_budget=%d model=%s"
          % (len(pairs), args.gap, args.max_inflight, args.ref_budget, args.model))
    for p in pairs:
        print("     %s result=%s garments=%d materials=%d outfit=%s"
              % (p["look_id"], p.get("result"), len(p.get("garments") or []),
                 len(p.get("materials") or []), p.get("outfit") or "-"))

    if args.dry_run:
        # still scale to prove files exist
        cache: dict = {}
        for p in pairs:
            src = resolve_tok(p.get("result"), pdir)
            if src:
                scale_cached(src, out, "result_%s" % p["look_id"],
                             args.max_edge, args.quality, cache)
            for i, tok in enumerate((p.get("garments") or []) + (p.get("materials") or [])):
                s = resolve_tok(tok, pdir)
                if s:
                    scale_cached(s, out, "ref_%s_%d" % (p["look_id"], i),
                                 args.max_edge, args.quality, cache)
        write_manifest(out, pairs, [], args, dry_run=True)
        print("[OK] dry-run only, no model call")
        return 0

    backend = ob.find_backend()
    if backend is None:
        print("[ERR] bailian CLI backend not found")
        write_manifest(out, pairs, [], args, dry_run=False, backend_missing=True)
        return 3

    limiter = ob.RateLimiter(args.gap)
    cache = {}
    workers = max(1, int(args.max_inflight))
    t0 = time.time()
    rows: list[dict] = []
    if workers == 1:
        for p in pairs:
            rows.append(run_one_pair(p, backend=backend, out=out, cache=cache,
                                     limiter=limiter, args=args, pdir=pdir))
    else:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = {
                ex.submit(run_one_pair, p, backend=backend, out=out, cache=cache,
                          limiter=limiter, args=args, pdir=pdir): p["look_id"]
                for p in pairs
            }
            by_id = {}
            for fut in as_completed(futs):
                by_id[futs[fut]] = fut.result()
            rows = [by_id[p["look_id"]] for p in pairs]

    elapsed = round(time.time() - t0, 1)
    write_manifest(out, pairs, rows, args, dry_run=False, elapsed=elapsed)
    ok_n = sum(1 for r in rows if r.get("status") == "ok")
    print("[OK] compare.json  ok=%d/%d  elapsed=%ss  local_refine=%d"
          % (ok_n, len(rows), elapsed,
             sum(1 for r in rows if r.get("disposition") == "local_refine")))
    return 0 if ok_n == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
