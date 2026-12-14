# -*- coding: utf-8 -*-
"""Large single-frame pairs: original vs wm2, for camera-angle diagnosis."""
import subprocess
import sys
from pathlib import Path

import os
_AGENT_ROOT = os.environ.get('DESKTOP_AGENT_ROOT', '')
if _AGENT_ROOT:
    sys.path.insert(0, _AGENT_ROOT)

from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from agent.utils.ffmpeg_path import resolve_ffmpeg_executable  # noqa: E402

FF = resolve_ffmpeg_executable()
ROOT = Path(os.environ.get("WM_WORKSPACE", str(Path.cwd())))
OUT = ROOT / "output/files/reanalysis/verify"
try:
    FONT = ImageFont.truetype(os.path.join(os.environ.get('WINDIR', ''), 'Fonts', 'arial.ttf'), 28)
except OSError:
    FONT = ImageFont.load_default()
CW, CH = 480, 864

PAIRS = [("seg_s4_bowling", 56, "wm2_d_bowling", 1.0),   # orig t=7.0s
         ("seg_s5_golf", 72, "wm2_e_golf", 1.0),         # orig t=9.0s
         ("seg_s6_tennis", 88, "wm2_f_tennis", 1.0)]     # orig t=11.0s

for orig_seg, fi, wm, wt in PAIRS:
    of = ROOT / "output/files/reanalysis/frames" / f"f{fi:03d}.jpg"
    tmp = OUT / f"tmp_{wm}.jpg"
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-ss", str(wt),
                    "-i", str(ROOT / "output/videos/whitemodel_v2" / f"{wm}.mp4"),
                    "-frames:v", "1", str(tmp)], check=True, capture_output=True)
    canvas = Image.new("RGB", (2 * CW, CH + 40), (20, 20, 20))
    d = ImageDraw.Draw(canvas)
    d.text((8, 6), "LEFT: original", font=FONT, fill=(255, 255, 0))
    d.text((CW + 8, 6), "RIGHT: whitemodel v2", font=FONT, fill=(0, 255, 255))
    canvas.paste(Image.open(of).resize((CW, CH)), (0, 40))
    canvas.paste(Image.open(tmp).convert("RGB").resize((CW, CH)), (CW, 40))
    canvas.save(OUT / f"angle_{wm}.jpg", quality=92)
    tmp.unlink()
    print("[OK]", wm)
print("[DONE]")
