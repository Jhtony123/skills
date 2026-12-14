# -*- coding: utf-8 -*-
"""Quantitative re-analysis of the original video.

White studio background -> per-frame non-white subject mask gives us
bbox / area / centroid curves at 8 fps. These are MEASURED camera &
scale facts, not vision guesses. Also writes per-segment timestamped
contact sheets for qualitative vision confirmation.
"""
import json
import subprocess
import sys
from pathlib import Path

import os
_AGENT_ROOT = os.environ.get('DESKTOP_AGENT_ROOT', '')
if _AGENT_ROOT:
    sys.path.insert(0, _AGENT_ROOT)

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from agent.utils.ffmpeg_path import resolve_ffmpeg_executable  # noqa: E402

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ.get("WM_SOURCE_VIDEO", "source.mp4"))
OUT = Path(os.environ.get("WM_WORKSPACE", str(Path.cwd()))) / "output" / "files" / "reanalysis"
OUT.mkdir(parents=True, exist_ok=True)
FF = resolve_ffmpeg_executable()
W, H, FPS = 480, 864, 8  # portrait, keep native aspect (4K 9:16)
try:
    FONT = ImageFont.truetype(os.path.join(os.environ.get('WINDIR', ''), 'Fonts', 'arial.ttf'), 20)
except OSError:
    FONT = ImageFont.load_default()

# 1) decode all frames at 8fps into memory as numpy
cmd = [FF, "-hide_banner", "-loglevel", "error", "-i", str(SRC),
       "-vf", f"fps={FPS},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24",
       "-an", "pipe:1"]
raw = subprocess.run(cmd, capture_output=True, check=True).stdout
n = len(raw) // (W * H * 3)
frames = np.frombuffer(raw[: n * W * H * 3], dtype=np.uint8).reshape(n, H, W, 3)
print("[decode] frames", n, "duration", n / FPS)

# 2) per-frame subject metrics (non-white mask)
rows = []
for i, fr in enumerate(frames):
    mask = fr.min(axis=2) < 235  # anything not near-white
    area = int(mask.sum())
    if area > 30:
        ys, xs = np.nonzero(mask)
        x0, x1, y0, y1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
        cx, cy = float(xs.mean()) / W, float(ys.mean()) / H
        bw, bh = (x1 - x0) / W, (y1 - y0) / H
    else:
        x0 = x1 = y0 = y1 = 0
        cx = cy = bw = bh = 0.0
    rows.append({"t": round(i / FPS, 3), "area_pct": round(100 * area / (W * H), 2),
                 "bbox_w": round(bw, 3), "bbox_h": round(bh, 3),
                 "cx": round(cx, 3), "cy": round(cy, 3),
                 "x0": x0, "x1": x1, "y0": y0, "y1": y1})

# 3) cut detection: big jumps in area or bbox between adjacent frames
cuts = []
for i in range(1, n):
    a, b = rows[i - 1], rows[i]
    d_area = abs(a["area_pct"] - b["area_pct"])
    d_cx = abs(a["cx"] - b["cx"])
    if d_area > 8 or (d_cx > 0.25 and a["area_pct"] > 2 and b["area_pct"] > 2):
        cuts.append({"t": b["t"], "d_area": round(d_area, 2), "d_cx": round(d_cx, 3)})
print("[cuts]", json.dumps(cuts))

# 4) save full-resolution frames for sheet building (jpeg q85)
fdir = OUT / "frames"
fdir.mkdir(exist_ok=True)
for i, fr in enumerate(frames):
    Image.fromarray(fr).save(fdir / f"f{i:03d}.jpg", quality=88)

# 5) per-segment contact sheets: every frame of each ~2s window, 8 cols
SEGMENTS = [("s1_swing", 0.0, 2.0), ("s2_transition", 2.0, 4.0),
            ("s3_baseball", 4.0, 6.0), ("s4_bowling", 6.0, 8.0),
            ("s5_golf", 8.0, 10.0), ("s6_tennis", 10.0, 12.3)]
CW, CH, COLS = 160, 288, 8
for name, t0, t1 in SEGMENTS:
    idxs = [i for i in range(n) if t0 <= i / FPS < t1]
    rows_n = (len(idxs) + COLS - 1) // COLS
    canvas = Image.new("RGB", (COLS * CW, rows_n * CH), (0, 0, 0))
    d = ImageDraw.Draw(canvas)
    for k, i in enumerate(idxs):
        im = Image.fromarray(frames[i]).resize((CW, CH))
        x, y = (k % COLS) * CW, (k // COLS) * CH
        canvas.paste(im, (x, y))
        d.rectangle([x + 2, y + 2, x + 78, y + 26], fill=(0, 0, 0))
        d.text((x + 5, y + 3), f"{i / FPS:.2f}s", font=FONT, fill=(255, 255, 0))
    canvas.save(OUT / f"seg_{name}.jpg", quality=90)
    print("[sheet]", name, len(idxs), "frames")

(OUT / "metrics.json").write_text(json.dumps(
    {"fps": FPS, "w": W, "h": H, "frames": rows, "cuts": cuts},
    ensure_ascii=False, indent=1), encoding="utf-8")

# 6) compact curve summary every 0.25s for quick reading
print("[curve] t area% bbox_w bbox_h cx cy")
for r in rows[::2]:
    print(f"  {r['t']:5.2f} {r['area_pct']:6.2f} {r['bbox_w']:5.2f} {r['bbox_h']:5.2f} {r['cx']:5.2f} {r['cy']:5.2f}")
print("[OK]")
