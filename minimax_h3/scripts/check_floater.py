# -*- coding: utf-8 -*-
"""Resolve the conflicting vision verdicts numerically:
1) right-edge floater: non-white pixels touching the last columns above ball top?
2) figure height: contiguous central block touching ball top (same method as original).
"""
import subprocess
import sys
from pathlib import Path

import os
_AGENT_ROOT = os.environ.get('DESKTOP_AGENT_ROOT', '')
if _AGENT_ROOT:
    sys.path.insert(0, _AGENT_ROOT)

import numpy as np  # noqa: E402
from agent.utils.ffmpeg_path import resolve_ffmpeg_executable  # noqa: E402

FF = resolve_ffmpeg_executable()
ROOT = Path(os.environ.get("WM_WORKSPACE", str(Path.cwd())))
W, H = 480, 864


def frame_vid(video, t):
    raw = subprocess.run(
        [FF, "-hide_banner", "-loglevel", "error", "-ss", str(t), "-i", str(video),
         "-frames:v", "1", "-vf", f"scale={W}:{H}", "-f", "rawvideo",
         "-pix_fmt", "rgb24", "pipe:1"], capture_output=True, check=True).stdout
    return np.frombuffer(raw[: W * H * 3], dtype=np.uint8).reshape(H, W, 3)


for name in ("wm2_d_bowling", "wm2_f_tennis"):
    fr = frame_vid(ROOT / "output/videos/whitemodel_v2" / f"{name}.mp4", 1.0)
    mask = fr.min(axis=2) < 235
    widths = mask.sum(axis=1)
    y_max = H // 2 + int(np.argmax(widths[H // 2:]))
    ball_top = y_max
    while ball_top > 0 and widths[ball_top - 1] > 0.35 * W:
        ball_top -= 1
    # right-edge strip above ball top
    strip = mask[:ball_top, W - 12:]
    ys, xs = np.nonzero(strip)
    if len(ys):
        print(f"{name}: right-edge floater PRESENT rows {ys.min()}..{ys.max()} "
              f"({ys.min()/H:.3f}H..{ys.max()/H:.3f}H), touches last col: "
              f"{bool(mask[:ball_top, W-1].any())}")
    else:
        print(f"{name}: right-edge strip EMPTY above ball top {ball_top}")
    # central figure block
    band = mask[:ball_top, int(0.2 * W):int(0.8 * W)]
    rowhas = band.any(axis=1)
    y = ball_top - 1
    while y >= 0 and rowhas[y]:
        y -= 1
    fig_top = y + 1
    print(f"   fig_h={(ball_top-fig_top)/H:.3f}H ball_top={ball_top/H:.3f}H "
          f"ball_diam={widths[y_max]/W:.3f}W")
print("[OK]")
