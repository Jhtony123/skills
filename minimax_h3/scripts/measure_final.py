# -*- coding: utf-8 -*-
"""Final clean figure measurement: narrow central band (0.38..0.62 W) so
edge/top floaters cannot merge into the figure block. Same method applied
to original frames and wm2 renders -> apples-to-apples numbers.
"""
import subprocess
import sys
from pathlib import Path

import os
_AGENT_ROOT = os.environ.get('DESKTOP_AGENT_ROOT', '')
if _AGENT_ROOT:
    sys.path.insert(0, _AGENT_ROOT)

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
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


def measure(fr, label):
    mask = fr.min(axis=2) < 235
    widths = mask.sum(axis=1)
    y_max = H // 2 + int(np.argmax(widths[H // 2:]))
    ball_top = y_max
    while ball_top > 0 and widths[ball_top - 1] > 0.35 * W:
        ball_top -= 1
    band = mask[:ball_top, int(0.38 * W):int(0.62 * W)]
    rowhas = band.any(axis=1)
    # gap-tolerant walk: feet may hover a few px above the ball silhouette
    # top (sink reduced to 0.05r); allow <=12px gaps, stop at larger ones
    # so detached top floaters never merge into the figure block.
    y = ball_top - 1
    gap = 0
    fig_top = ball_top
    while y >= 0:
        if rowhas[y]:
            fig_top = y
            gap = 0
        else:
            gap += 1
            if gap > 12:
                break
        y -= 1
    fh = (ball_top - fig_top) / H
    print(f"{label}: fig_h={fh:.3f}H fig_top={fig_top/H:.3f}H "
          f"ball_top={ball_top/H:.3f}H ball_diam={widths[y_max]/W:.3f}W")


print("== ORIGINAL ==")
for name, fi in (("bowling", 56), ("golf", 72), ("tennis", 88)):
    im = Image.open(ROOT / "output/files/reanalysis/frames" / f"f{fi:03d}.jpg").convert("RGB").resize((W, H))
    measure(np.asarray(im), name)

print("== WM2 FINAL ==")
for name in ("wm2_c_baseball", "wm2_d_bowling", "wm2_e_golf", "wm2_f_tennis"):
    measure(frame_vid(ROOT / "output/videos/whitemodel_v2" / f"{name}.mp4", 1.0), name)
print("[OK]")
