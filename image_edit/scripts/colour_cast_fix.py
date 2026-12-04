# -*- coding: utf-8 -*-
"""colour_cast_fix.py - post-refine colour cast removal (additive, anchor on neutral region).

WHEN TO USE
    Mandatory step AFTER a local refine pass succeeds on structure/hardware but the
    output drifted in global colour (background / white balance / skin). Generation
    models cannot do a lossless colour pass - they repaint the frame and introduce a
    NEW drift. Fix colour in pixels instead. Evidence: image_edit A/B test 2026-09-22
    (canvas 29): nano refine = pink cast (bg delta +4.4R/+2.9B); IMAGE 2.5 repainted
    cool+bright and lightened the hair; Qwen2.1 blew the studio backdrop to flat white
    and downgraded 1792x2400 -> 1312x1760.

OPERATOR
    out = clip(src + offset), offset = mean(ref[anchor]) - mean(src[anchor])
    Pure additive shift: std (contrast) is untouched by construction. DO NOT use
    Reinhard mean+std transfer here - it compresses shadows and over-corrects
    (measured: bg delta +4.4 -> -8.6, worse than the defect).

PER-IMAGE PARAMETERS - WHAT IS AND IS NOT LOAD-BEARING (validation 2026-09-22,
5 images, 8 anchor candidates, knee sweep; see playbook post-refine-colour-match §8)

  * ANCHOR POSITION: NOT sensitive. 8 neutral-background boxes on the same pair
    implied offsets with a spread of only (1.49, 2.41, 2.23) and std (0.42, 0.85,
    0.71) - all inside the default tol of 2.0. The default two corners are fine;
    do not tune this per image unless the frame has no clean background.
  * ANCHOR-MODE=frame: UNUSABLE as a fallback. On the same pair it produced
    offset (-12.58, +1.19, -6.11) and anchor worst 8.15 (FAIL) because the subject
    occupies most of the frame and pollutes the neutral estimate. Kept for frames
    that genuinely have no background; expect it to fail the gate and then supply
    --offset by hand.
  * KNEE / --protect-shadows: HARMFUL, do not enable. Anchor accuracy was 0.660 at
    EVERY knee (off/16/32/64/96/128/192) while head std_delta grew 0.013 -> 1.269
    -> 1.481. The luminance ramp perturbs dark pixels by design; it protects nothing
    because a small offset never clips them (hair ~50-70, offset ~-4.7). The earlier
    "std not preserved" reading was a measurement artefact of an atol=0.01 gate, not
    clipping. Flag retained only for backward compatibility; it now warns.
  * OFFSET: this IS the per-image parameter. Different renders drift by different
    amounts (measured offsets: 325 (-2.2,0,-0.5), 327 (-4.6,+0.6,-3.2),
    328 (-26.7,-28.4,-28.8), 329 (-9.8,-13.8,-15.0)). Auto-estimation from the
    anchor handles all of them (anchor worst 0.12-0.66), so normally you do NOT set
    it by hand - use --offset only to override a bad estimate, or --offset-scale to
    deliberately under/over-correct.
  * RESIDUAL: a single global offset CANNOT land every region on the baseline. The
    per-region offsets required differ by up to (2.81, 5.03, 4.97) - head and coat
    keep a residual by construction. That is `local_residual`, not a failure; fix it
    with a per-region curve if it matters, never by enlarging the global offset.

USAGE
    python colour_cast_fix.py --src <refined.png> --ref <pre-drift-baseline.png> \
        --out <fixed.png> [--anchor x0,y0,x1,y1 ...] [--tol 2.0] [--report out.json] \
        [--diagnose] [--offset R,G,B] [--offset-scale 1.0]

    Coordinates are NORMALISED 0-1 (x0,y0,x1,y1), repeatable. Defaults to two
    background corners (top-left + top-right) which suit a centred studio portrait.
    Run --diagnose first on a new image type: it prints the per-region required
    offsets so you can see what a global operator can and cannot reach.

EXIT CODES
    0 = anchor region on baseline and contrast preserved (residual elsewhere is
    reported informationally), 2 = anchor gate failed or residual above --tol-soft
    (needs a per-region curve, NOT another model run), 3 = bad input (missing file /
    unreadable anchor; size mismatch is warned, not fatal).

NOTES
    src and ref must be the SAME composition (same crop, same framing). If the refine
    changed the crop, align first - a global offset over mismatched content is wrong.
    Prints ASCII only ([OK]/[WARN]/[RESULT]) so Windows consoles do not false-fail.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys

import numpy as np
from PIL import Image

DEFAULT_ANCHORS = [(0.005, 0.004, 0.112, 0.083), (0.888, 0.004, 0.989, 0.083)]

DEFAULT_PROBES = {
    "bgTL": (0.005, 0.004, 0.112, 0.083),
    "bgTR": (0.888, 0.004, 0.989, 0.083),
    "head": (0.44, 0.06, 0.56, 0.11),
    "torso": (0.30, 0.55, 0.45, 0.70),
}


def load_rgb(path: str) -> np.ndarray:
    if not os.path.exists(path):
        raise SystemExit("[FAIL] missing file: %s" % path)
    try:
        return np.asarray(Image.open(path).convert("RGB"), dtype=np.float32)
    except Exception as exc:  # unreadable image
        raise SystemExit("[FAIL] cannot read %s: %s" % (path, exc))


def box_of(w: int, h: int, rel) -> tuple:
    x0 = max(0, min(w - 1, int(w * rel[0])))
    y0 = max(0, min(h - 1, int(h * rel[1])))
    x1 = max(x0 + 1, min(w, int(w * rel[2])))
    y1 = max(y0 + 1, min(h, int(h * rel[3])))
    return x0, y0, x1, y1


def region_mean(arr: np.ndarray, rel) -> np.ndarray:
    h, w = arr.shape[:2]
    x0, y0, x1, y1 = box_of(w, h, rel)
    return arr[y0:y1, x0:x1].reshape(-1, 3).mean(axis=0)


def region_std(arr: np.ndarray, rel) -> np.ndarray:
    h, w = arr.shape[:2]
    x0, y0, x1, y1 = box_of(w, h, rel)
    return arr[y0:y1, x0:x1].reshape(-1, 3).std(axis=0)


def parse_anchors(items):
    out = []
    for it in items or []:
        parts = [float(x) for x in str(it).replace(" ", "").split(",")]
        if len(parts) != 4:
            raise SystemExit("[FAIL] anchor must be x0,y0,x1,y1 (normalised): %s" % it)
        if not all(0.0 <= v <= 1.0 for v in parts):
            raise SystemExit("[FAIL] anchor coords must be within 0-1: %s" % it)
        if parts[2] <= parts[0] or parts[3] <= parts[1]:
            raise SystemExit("[FAIL] anchor must be x0<x1 and y0<y1: %s" % it)
        out.append(tuple(parts))
    return out or list(DEFAULT_ANCHORS)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Additive colour-cast removal: align a drifted render back to its baseline."
    )
    ap.add_argument("--src", required=True, help="image to fix (post-refine, colour drifted)")
    ap.add_argument("--ref", required=True, help="colour baseline (same composition, pre-drift)")
    ap.add_argument("--out", required=True, help="output png path")
    ap.add_argument("--anchor", action="append", default=None,
                    help="normalised x0,y0,x1,y1 neutral region; repeatable. "
                         "Default = two background corners.")
    ap.add_argument("--anchor-mode", choices=("region", "frame"), default="region",
                    help="region = use --anchor boxes; frame = whole-image mean (approximate)")
    ap.add_argument("--probe", action="append", default=None,
                    help="name=x0,y0,x1,y1 extra acceptance probe; repeatable")
    ap.add_argument("--tol", type=float, default=2.0,
                    help="max allowed abs per-channel delta vs baseline ON THE ANCHOR region "
                         "(default 2.0). This is the contract: the neutral area must land on the "
                         "baseline. Non-anchor probes are reported informationally with --tol-soft.")
    ap.add_argument("--tol-soft", type=float, default=6.0,
                    help="informational threshold for non-anchor probes (default 6.0). Exceeding it "
                         "means the drift is LOCAL (garment hue), not a global cast - a single "
                         "additive offset cannot fix that; use a per-region curve, not another model run.")
    ap.add_argument("--offset", default=None,
                    help="manual R,G,B override of the auto-estimated offset. Use only when the anchor "
                         "estimate is known to be wrong (e.g. no clean neutral region). Auto estimation "
                         "already handles drifts from -2 to -28 per channel.")
    ap.add_argument("--offset-scale", type=float, default=1.0,
                    help="scale the offset (default 1.0). <1 under-corrects on purpose, e.g. 0.8 to keep "
                         "some of the render's look while removing most of the cast.")
    ap.add_argument("--diagnose", action="store_true",
                    help="print the per-region offset each probe would need, i.e. what a single global "
                         "operator can and cannot reach. Run this first on a new image type.")
    ap.add_argument("--protect-shadows", action="store_true",
                    help="DEPRECATED / HARMFUL: luminance ramp on dark pixels. Measured to leave anchor "
                         "accuracy unchanged (0.660 at every knee) while inflating dark-region std "
                         "0.013 -> 1.481. Kept for compatibility; enabling it prints a warning.")
    ap.add_argument("--knee", type=float, default=64.0,
                    help="knee for the deprecated --protect-shadows ramp (0-255, default 64).")
    ap.add_argument("--allow-size-mismatch", action="store_true",
                    help="proceed even when src and ref have different pixel sizes. Default is a hard "
                         "stop: with different geometry the normalised probes sample different content "
                         "and every delta is meaningless.")
    ap.add_argument("--clip-budget", type=float, default=0.5,
                    help="max allowed fraction (percent) of pixels driven into 0/255 clipping "
                         "(default 0.5%%). Above it the offset is too large for this image and the "
                         "verdict becomes over_correction - the cast is not uniform, so a global "
                         "shift destroys shadows/highlights instead of fixing colour.")
    ap.add_argument("--sweep", action="store_true",
                    help="always scan offset-scale 1.0..0.2 and pick the first setting that passes the "
                         "anchor + clip gates. Also runs automatically on over_correction, or when the "
                         "anchor gate fails while clipping is over budget - both are ambiguous: they mean "
                         "either a bad anchor box or a drift too large for one global offset. If no scale "
                         "works the verdict becomes beyond_global_operator instead of recommending a scale "
                         "that has just been measured to fail.")
    ap.add_argument("--report", default=None, help="optional json report path")
    ap.add_argument("--dry-run", action="store_true", help="measure and report, do not write --out")
    args = ap.parse_args(argv)

    ref = load_rgb(args.ref)
    src = load_rgb(args.src)
    if ref.shape != src.shape:
        # Different canvas => the normalised probe boxes do NOT point at the same content,
        # so every delta below is meaningless. Measured: 328 (1312x1760) vs baseline
        # (1792x2400) reported anchor pass 0.51 while head went to -22.2. Hard stop.
        print("[FAIL] size differs ref=%s src=%s. Normalised probe boxes would sample different "
              "content, so the measurement is invalid. Resize/crop src to the baseline geometry "
              "first (or pass --allow-size-mismatch only if the framing is genuinely identical)."
              % (ref.shape[:2], src.shape[:2]))
        if not args.allow_size_mismatch:
            return 3
        print("[WARN] --allow-size-mismatch given; numbers below are NOT comparable across regions")

    anchors = parse_anchors(args.anchor)
    probes = dict(DEFAULT_PROBES)
    for p in args.probe or []:
        if "=" not in p:
            raise SystemExit("[FAIL] --probe must be name=x0,y0,x1,y1: %s" % p)
        name, coords = p.split("=", 1)
        vals = tuple(float(x) for x in coords.replace(" ", "").split(","))
        if len(vals) != 4:
            raise SystemExit("[FAIL] --probe needs 4 coords: %s" % p)
        probes[name.strip()] = vals

    if args.anchor_mode == "frame":
        offset = ref.reshape(-1, 3).mean(axis=0) - src.reshape(-1, 3).mean(axis=0)
        print("[WARN] anchor-mode=frame: whole-image mean is polluted by the subject. Measured to "
              "FAIL the anchor gate (worst 8.15 on a pair that region-anchors fix to 0.66). "
              "Prefer --anchor on a real neutral patch, or pass --offset by hand.")
    else:
        r_acc = np.mean([region_mean(ref, a) for a in anchors], axis=0)
        s_acc = np.mean([region_mean(src, a) for a in anchors], axis=0)
        offset = r_acc - s_acc
        print("[INFO] anchors=%d ref_mean=%s src_mean=%s"
              % (len(anchors), np.round(r_acc, 2), np.round(s_acc, 2)))

    if args.offset:
        try:
            manual = np.array([float(x) for x in str(args.offset).replace(" ", "").split(",")],
                              dtype=np.float32)
        except ValueError:
            raise SystemExit("[FAIL] --offset must be R,G,B floats: %s" % args.offset)
        if manual.shape != (3,):
            raise SystemExit("[FAIL] --offset needs exactly 3 values: %s" % args.offset)
        print("[INFO] offset overridden by hand: auto=%s -> manual=%s"
              % (np.round(offset, 2), np.round(manual, 2)))
        offset = manual
    if args.offset_scale != 1.0:
        offset = offset * float(args.offset_scale)
        print("[INFO] offset-scale=%.2f applied" % args.offset_scale)
    print("[INFO] offset (R,G,B) = %s" % np.round(offset, 2))

    if args.diagnose:
        print("[DIAG] offset each probe would need to land exactly on baseline "
              "(if these differ a lot, a single global offset cannot fix all regions):")
        for name, rel in probes.items():
            need = offset - (region_mean(src, rel) - region_mean(ref, rel))
            print("       %-8s needs %s" % (name, np.round(need, 2)))
        print("[DIAG] anchor candidates implied offsets (spread tells you if the anchor box matters):")
        for name, rel in probes.items():
            o = region_mean(ref, rel) - region_mean(src, rel)
            print("       %-8s -> %s" % (name, np.round(o, 2)))

    if args.protect_shadows:
        print("[WARN] --protect-shadows is deprecated and measured HARMFUL: it leaves anchor "
              "accuracy unchanged but inflates dark-region std (0.013 -> ~1.3). Remove the flag; "
              "if the offset is large enough to clip, use --offset-scale or a per-region curve.")

    # an anchor probe is the one we actually guarantee (neutral region -> baseline)
    anchor_keys = set(probes.keys()) & {"bgTL", "bgTR", "anchor"}
    if args.anchor_mode == "frame":
        anchor_keys = set(probes.keys())

    def measure(off):
        """Apply one candidate offset and score it against every gate."""
        if args.protect_shadows:
            knee = max(1.0, float(args.knee))
            lum = src.mean(axis=2, keepdims=True)
            shifted = src + off * np.clip(lum / knee, 0.0, 1.0)
        else:
            shifted = src + off
        arr = np.clip(shifted, 0, 255)
        n = float(shifted.size) or 1.0
        lo = int(np.count_nonzero(shifted < 0))
        hi = int(np.count_nonzero(shifted > 255))
        rows_local = []
        wa = wo = 0.0
        for name, rel in probes.items():
            a = region_mean(ref, rel)
            b = region_mean(arr, rel)
            c = region_mean(src, rel)
            delta = b - a
            is_a = name in anchor_keys
            if is_a:
                wa = max(wa, float(np.abs(delta).max()))
            else:
                wo = max(wo, float(np.abs(delta).max()))
            rows_local.append({
                "probe": name,
                "is_anchor": is_a,
                "baseline": [round(float(x), 2) for x in a],
                "corrected": [round(float(x), 2) for x in b],
                "delta": [round(float(x), 2) for x in delta],
                "src_delta_before": [round(float(x), 2) for x in (c - a)],
                "std_delta_max": round(float(np.abs(region_std(arr, rel) - region_std(src, rel)).max()), 3),
            })
        arows = [r for r in rows_local if r["is_anchor"]] or rows_local
        return {
            "offset": off, "out": arr, "rows": rows_local,
            "clip_pct": 100.0 * (lo + hi) / n, "clip_lo": lo, "clip_hi": hi,
            "worst_anchor": wa, "worst_other": wo,
            "std_ok": all(r["std_delta_max"] <= 0.5 for r in arows),
            "std_worst": max((r["std_delta_max"] for r in rows_local), default=0.0),
        }

    def gates(m):
        if m["worst_anchor"] > args.tol or not m["std_ok"]:
            return "needs_anchor_fix"
        if m["clip_pct"] > args.clip_budget:
            return "over_correction"
        if m["worst_other"] > args.tol_soft:
            return "local_residual"
        return "pass"

    m = measure(offset)
    verdict = gates(m)
    sweep_rows = []
    sweep_ruled = False

    # Two verdicts are ambiguous without a sweep, and in both cases recommending
    # "--offset-scale 0.5..0.8" can be advice we already know is false:
    #   * needs_anchor_fix + clipping over budget -> either a bad anchor box or a drift
    #     too large for one global offset;
    #   * over_correction -> measured on 328: scales 0.8/0.6/0.4/0.2 pushed anchor worst
    #     to 6.27/12.00/17.77/23.49 and never got clip under budget, i.e. NO scale works.
    # Sweep and report the trade-off curve instead of guessing.
    ambiguous = (verdict in ("over_correction",)
                 or (verdict == "needs_anchor_fix" and m["clip_pct"] > args.clip_budget)
                 or args.sweep)
    if ambiguous:
        print("[SWEEP] scanning offset-scale for a setting that passes every gate:")
        print("%-7s %-22s %-13s %-13s %s" % ("scale", "offset", "anchor", "clip%", "verdict"))
        best = None
        for k in [1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2]:
            mk = measure(offset * k)
            vk = gates(mk)
            sweep_rows.append({"scale": k, "offset_rgb": [round(float(x), 2) for x in (offset * k)],
                               "anchor_worst": round(mk["worst_anchor"], 3),
                               "clip_pct": round(mk["clip_pct"], 4), "verdict": vk})
            print("%-7.1f %-22s %-13.2f %-13.4f %s"
                  % (k, np.round(offset * k, 1), mk["worst_anchor"], mk["clip_pct"], vk))
            if vk in ("pass", "local_residual") and best is None:
                best = (k, mk, vk)
        if best is not None:
            k, m, verdict = best
            offset = offset * k
            print("[SWEEP] best usable scale=%.1f -> verdict=%s" % (k, verdict))
        else:
            verdict = "beyond_global_operator"
            print("[SWEEP] no scale passes. The drift is NOT a uniform cast; a single global "
                  "offset cannot fix this image.")
        # the sweep is the authority now; do not let the scale=1.0 recompute override it
        sweep_ruled = True

    out = m["out"]
    out_u8 = out.astype(np.uint8)
    clip_pct = m["clip_pct"]
    rows = m["rows"]
    worst_anchor = m["worst_anchor"]
    worst_other = m["worst_other"]
    std_ok = m["std_ok"]
    std_worst = m["std_worst"]
    print("[INFO] clipping: %.4f%% of channel samples (low %d / high %d), budget %.2f%%"
          % (clip_pct, m["clip_lo"], m["clip_hi"], args.clip_budget))
    clip_ok = clip_pct <= args.clip_budget

    if not args.dry_run:
        d = os.path.dirname(os.path.abspath(args.out))
        if d:
            os.makedirs(d, exist_ok=True)
        Image.fromarray(out_u8).save(args.out)
        print("[OK] wrote %s %sx%s" % (args.out, out_u8.shape[1], out_u8.shape[0]))
    else:
        print("[OK] dry-run, nothing written")

    # an anchor probe is the one we actually guarantee (neutral region -> baseline)
    anchor_keys = set(probes.keys()) & {"bgTL", "bgTR", "anchor"}
    if args.anchor_mode == "frame":
        anchor_keys = set(probes.keys())

    rows = []
    worst_anchor = 0.0
    worst_other = 0.0
    print("%-8s %-22s %-22s %-18s %-16s %s" % ("probe", "baseline", "corrected", "delta", "src was", "kind"))
    for name, rel in probes.items():
        a = region_mean(ref, rel)
        b = region_mean(out, rel)
        c = region_mean(src, rel)
        delta = b - a
        before = c - a
        is_anchor = name in anchor_keys
        if is_anchor:
            worst_anchor = max(worst_anchor, float(np.abs(delta).max()))
        else:
            worst_other = max(worst_other, float(np.abs(delta).max()))
        std_delta = float(np.abs(region_std(out, rel) - region_std(src, rel)).max())
        rows.append({
            "probe": name,
            "is_anchor": is_anchor,
            "baseline": [round(float(x), 2) for x in a],
            "corrected": [round(float(x), 2) for x in b],
            "delta": [round(float(x), 2) for x in delta],
            "src_delta_before": [round(float(x), 2) for x in before],
            "std_delta_max": round(std_delta, 3),
        })
        print("%-8s %-22s %-22s %-18s %-16s %s"
              % (name, np.round(a, 1), np.round(b, 1), np.round(delta, 1), np.round(before, 1),
                 "anchor" if is_anchor else "info"))

    # Contrast gate applies to the ANCHOR region only (dark regions may legitimately
    # move when a large offset is applied). A large std change OUTSIDE the anchor is
    # reported as clipping damage instead of being silently tolerated.
    anchor_rows = [r for r in rows if r["is_anchor"]] or rows
    std_ok = all(r["std_delta_max"] <= 0.5 for r in anchor_rows)
    std_worst = max((r["std_delta_max"] for r in rows), default=0.0)
    print("[RESULT] anchor worst=%.2f (tol=%.2f) | other worst=%.2f (tol-soft=%.2f) | "
          "anchor std_ok=%s | clip=%.4f%% (budget %.2f%%) | worst std_delta=%.3f"
          % (worst_anchor, args.tol, worst_other, args.tol_soft, std_ok, clip_pct,
             args.clip_budget, std_worst))

    # Do NOT recompute the verdict here when the sweep already ruled: the sweep proves
    # no offset-scale can pass, and recomputing from the scale=1.0 numbers silently
    # downgraded beyond_global_operator back to over_correction, which then recommended
    # "--offset-scale 0.5..0.8" - a path the sweep had just measured as failing on all
    # nine steps (328: anchor worst 0.51 -> 3.33 -> 6.27 ... -> 23.49, clip never < 0.8%).
    if not sweep_ruled:
        anchor_pass = worst_anchor <= args.tol and std_ok
        if not anchor_pass:
            verdict = "needs_anchor_fix"
        elif not clip_ok:
            # The offset is bigger than this image can absorb: the cast is not a uniform
            # shift, so forcing the anchor onto the baseline destroys shadows/highlights.
            verdict = "over_correction"
        elif worst_other > args.tol_soft:
            # additive offset cannot fix a local hue shift; say so instead of looping
            verdict = "local_residual"
        else:
            verdict = "pass"
    worst = max(worst_anchor, worst_other)
    report = {
        "kind": "colour_cast_fix",
        "src": os.path.abspath(args.src),
        "ref": os.path.abspath(args.ref),
        "out": None if args.dry_run else os.path.abspath(args.out),
        "offset_rgb": [round(float(x), 3) for x in offset],
        "anchor_mode": args.anchor_mode,
        "anchors": [list(a) for a in anchors],
        "tol": args.tol,
        "tol_soft": args.tol_soft,
        "worst_abs_delta": round(worst, 3),
        "anchor_worst": round(worst_anchor, 3),
        "other_worst": round(worst_other, 3),
        "std_preserved": std_ok,
        "clip_pct": round(clip_pct, 4),
        "clip_budget": args.clip_budget,
        "clip_ok": clip_ok,
        "offset_scale": args.offset_scale,
        "sweep": sweep_rows,
        "verdict": verdict,
        "probes": rows,
    }
    if args.report:
        rd = os.path.dirname(os.path.abspath(args.report))
        if rd:
            os.makedirs(rd, exist_ok=True)
        with io.open(args.report, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=1)
        print("[OK] report -> %s" % args.report)

    if verdict == "beyond_global_operator":
        print("[WARN] NO offset-scale passes both gates (anchor tol %.2f, clip budget %.2f%%). The drift "
              "in this image is not a uniform colour cast, so a global additive shift cannot fix it - "
              "shrinking the offset only trades anchor accuracy for less clipping. Do NOT keep tuning "
              "--offset-scale and do NOT re-run a generation model. Options: (1) per-region curve / "
              "selective colour edit, (2) --offset by hand for the single value that matters (usually "
              "the background) and accept the subject residual, (3) fall back to the pre-drift baseline "
              "and redo the structural fix another way." % (args.tol, args.clip_budget))
        return 2
    if verdict == "needs_anchor_fix":
        print("[WARN] anchor region did not land on the baseline (worst=%.2f > tol=%.2f, or anchor "
              "std moved) and clipping is within budget, so this is an ANCHOR problem, not a drift-size "
              "problem. Check the anchor box really is neutral in BOTH images (not garment, not shadow, "
              "not gradient), then re-run. Do NOT re-run a generation model for this."
              % (worst_anchor, args.tol))
        return 2
    if verdict == "over_correction":
        print("[WARN] offset %s clipped %.4f%% of samples (budget %.2f%%). This image's drift is NOT "
              "a uniform cast: forcing the anchor onto the baseline destroys shadows/highlights "
              "(measured on 328: head delta went to -22 and dark-region std to 5.6). Options, in "
              "order: (1) --offset-scale 0.5..0.8 to remove part of the cast without clipping "
              "(or --sweep to have the tool pick), (2) --offset by hand for the value that matters "
              "(usually the background), (3) per-region curve. Do NOT re-run a generation model."
              % (np.round(offset, 1), clip_pct, args.clip_budget))
        return 2
    if verdict == "local_residual":
        print("[WARN] anchor is neutral but a non-anchor probe still deviates by %.2f (> tol-soft "
              "%.2f). That residual is a LOCAL hue shift in the garment, not a global cast - a "
              "single additive offset cannot remove it. Next step is a per-region curve / selective "
              "colour edit, NOT another model run and NOT a bigger global offset."
              % (worst_other, args.tol_soft))
        return 2
    print("[OK] verdict=pass - neutral region aligned to baseline, contrast preserved")
    return 0


if __name__ == "__main__":
    sys.exit(main())
