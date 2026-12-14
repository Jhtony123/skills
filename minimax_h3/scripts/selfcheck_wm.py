# -*- coding: utf-8 -*-
"""White-model self-check gate: numeric masks + left/right & top/bottom pairs.

For each giant-ball segment:
  1. measure original frame and wm2 frame with the SAME mask method
     (fig_h / ball_diam / ball_top);
  2. gate: fig_h within +/-5%, ball_diam within +/-3%W, ball_top within
     +/-0.02H;
  3. build LEFT(original)/RIGHT(wm2) single-frame pair and TOP(original
     timeline)/BOTTOM(wm2 timeline) sheet;
  4. write selfcheck_report.json (per-gate pass/fail + overall).

Usage: python selfcheck_wm.py   (env WM_WORKSPACE / DESKTOP_AGENT_ROOT)
Original frames expected at output/files/reanalysis/frames/fNNN.jpg
(8fps decode of source); wm2 videos at output/videos/whitemodel_v2/.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

_AGENT_ROOT = os.environ.get('DESKTOP_AGENT_ROOT', '')
if _AGENT_ROOT:
    sys.path.insert(0, _AGENT_ROOT)
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from agent.utils.ffmpeg_path import resolve_ffmpeg_executable  # noqa: E402

FF = resolve_ffmpeg_executable()
ROOT = Path(os.environ.get("WM_WORKSPACE", str(Path.cwd())))
RA = ROOT / "output/files/reanalysis"
WM = ROOT / "output/videos/whitemodel_v2"
OUT = RA / "verify"
OUT.mkdir(parents=True, exist_ok=True)
W, H = 480, 864
try:
    FONT = ImageFont.truetype(os.path.join(os.environ.get('WINDIR', ''), 'Fonts', 'arial.ttf'), 22)
except OSError:
    FONT = ImageFont.load_default()

# segment -> (original 8fps frame index, wm2 video, sample t in wm2)
SEGS = [("bowling", 56, "wm2_d_bowling", 1.0),
        ("golf", 72, "wm2_e_golf", 1.0),
        ("tennis", 88, "wm2_f_tennis", 1.0)]
CW, CH = 120, 216


def frame_vid(video, t):
    raw = subprocess.run(
        [FF, "-hide_banner", "-loglevel", "error", "-ss", str(t), "-i", str(video),
         "-frames:v", "1", "-vf", f"scale={W}:{H}", "-f", "rawvideo",
         "-pix_fmt", "rgb24", "pipe:1"], capture_output=True, check=True).stdout
    return np.frombuffer(raw[: W * H * 3], dtype=np.uint8).reshape(H, W, 3)


def measure(fr):
    mask = fr.min(axis=2) < 235
    widths = mask.sum(axis=1)
    y_max = H // 2 + int(np.argmax(widths[H // 2:]))
    ball_top = y_max
    while ball_top > 0 and widths[ball_top - 1] > 0.35 * W:
        ball_top -= 1
    band = mask[:ball_top, int(0.38 * W):int(0.62 * W)]
    rowhas = band.any(axis=1)
    y, gap, fig_top = ball_top - 1, 0, ball_top
    while y >= 0:
        if rowhas[y]:
            fig_top, gap = y, 0
        else:
            gap += 1
            if gap > 12:
                break
        y -= 1
    return {"fig_h": round((ball_top - fig_top) / H, 3),
            "ball_diam_w": round(int(widths[y_max]) / W, 3),
            "ball_top": round(ball_top / H, 3)}


def lr_pair(oframe, wframe, name):
    canvas = Image.new("RGB", (2 * W, H + 40), (20, 20, 20))
    d = ImageDraw.Draw(canvas)
    d.text((8, 6), "LEFT: original", font=FONT, fill=(255, 255, 0))
    d.text((W + 8, 6), "RIGHT: whitemodel", font=FONT, fill=(0, 255, 255))
    canvas.paste(Image.fromarray(oframe), (0, 40))
    canvas.paste(Image.fromarray(wframe), (W, 40))
    p = OUT / f"selfcheck_lr_{name}.jpg"
    canvas.save(p, quality=92)
    return p


def tb_sheet(seg_idx, wm_name, dur, name):
    # top: original 8 frames across the segment window; bottom: wm2 8 frames
    t0 = seg_idx * 2.0
    canvas = Image.new("RGB", (8 * CW, 2 * CH + 48), (30, 30, 30))
    d = ImageDraw.Draw(canvas)
    d.text((4, 2), "TOP: original timeline", font=FONT, fill=(255, 255, 0))
    d.text((4, CH + 26), "BOTTOM: whitemodel timeline", font=FONT, fill=(0, 255, 255))
    for k in range(8):
        t = t0 + (k + 0.5) * dur / 8
        fp = RA / "frames" / f"f{int(round(t * 8)):03d}.jpg"
        if fp.exists():
            canvas.paste(Image.open(fp).convert("RGB").resize((CW, CH)), (k * CW, 24))
            d.text((k * CW + 3, 26), f"{t:.2f}s", font=FONT, fill=(255, 255, 0))
    tmp = OUT / f"tmp_tb_{name}"
    tmp.mkdir(exist_ok=True)
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", str(WM / f"{wm_name}.mp4"),
                    "-vf", f"fps={8 / dur:.4f},scale={CW}:{CH}", "-frames:v", "8",
                    str(tmp / "f%02d.jpg")], check=True, capture_output=True)
    for k, f in enumerate(sorted(tmp.glob("f*.jpg"))[:8]):
        canvas.paste(Image.open(f).convert("RGB"), (k * CW, CH + 48))
        d.text((k * CW + 3, CH + 50), f"{k * dur / 8:.2f}s", font=FONT, fill=(0, 255, 255))
        f.unlink()
    tmp.rmdir()
    p = OUT / f"selfcheck_tb_{name}.jpg"
    canvas.save(p, quality=90)
    return p


report = {"gates": {"fig_h": "+/-5% relative", "ball_diam_w": "+/-0.03 absolute",
                    "ball_top": "+/-0.02H absolute"}, "segments": []}
all_pass = True
for i, (name, fi, wm_name, t) in enumerate(SEGS):
    of = np.asarray(Image.open(RA / "frames" / f"f{fi:03d}.jpg").convert("RGB").resize((W, H)))
    wf = frame_vid(WM / f"{wm_name}.mp4", t)
    mo, mw = measure(of), measure(wf)
    checks = {
        "fig_h": abs(mw["fig_h"] - mo["fig_h"]) <= 0.05 * mo["fig_h"],
        "ball_diam_w": abs(mw["ball_diam_w"] - mo["ball_diam_w"]) <= 0.03,
        "ball_top": abs(mw["ball_top"] - mo["ball_top"]) <= 0.02,
    }
    ok = all(checks.values())
    all_pass &= ok
    lr = lr_pair(of, wf, name)
    tb = tb_sheet(i + 3, wm_name, 2.0 if name != "tennis" else 2.27, name)
    report["segments"].append({"segment": name, "original": mo, "whitemodel": mw,
                               "checks": checks, "pass": ok,
                               "lr_pair": str(lr), "tb_sheet": str(tb)})
    print(f"[{name}] orig={mo} wm={mw} checks={checks} -> {'PASS' if ok else 'FAIL'}")

report["overall"] = "PASS" if all_pass else "FAIL"
(OUT / "selfcheck_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
print("[OVERALL]", report["overall"])
print("[OK] report:", OUT / "selfcheck_report.json")
