# -*- coding: utf-8 -*-
"""Scene detection + frame extraction + audio envelope for 4 bilibili videos."""
import os, re, json, subprocess, wave, sys
import numpy as np
from PIL import Image, ImageDraw

SRC = r'C:\Users\贺杰\Desktop\b站口播类视频'
OUT = os.path.join(os.getcwd(), 'analysis')
os.makedirs(OUT, exist_ok=True)
FFMPEG = r'D:\DesktopAgent\tools\ffmpeg\ffmpeg.EXE'

VIDEOS = {}
for f in sorted(os.listdir(SRC)):
    if '分形' in f: key = 'fractal'
    elif '六道轮回' in f: key = 'reincarnation'
    elif '乞拉朋齐' in f: key = 'rainpole'
    elif '九头蛇' in f: key = 'hydra'
    else: key = f[:8]
    VIDEOS[key] = os.path.join(SRC, f)

def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')

results = {}
for key, path in VIDEOS.items():
    vdir = os.path.join(OUT, key)
    os.makedirs(vdir, exist_ok=True)
    print(f'=== {key} ===', flush=True)

    # 1) audio wav 16k mono
    wav = os.path.join(vdir, 'audio16k.wav')
    if not os.path.exists(wav):
        run([FFMPEG, '-y', '-i', path, '-vn', '-ac', '1', '-ar', '16000', wav])

    # 2) scene detection (threshold sweep via metadata)
    scenefile = os.path.join(vdir, 'scene_meta.txt')
    if not os.path.exists(scenefile):
        r = subprocess.run([FFMPEG, '-i', path, '-vf', "select='gte(scene,0)',metadata=print:file=scene_meta.txt", '-an', '-f', 'null', '-'],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=vdir)
        if not os.path.exists(scenefile):
            print('FFMPEG FAIL:', r.stderr[-800:], flush=True); sys.exit(1)
    times, scores = [], []
    cur_t = None
    with open(scenefile, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            m = re.search(r'pts_time:([\d.]+)', line)
            if m: cur_t = float(m.group(1))
            m = re.search(r'lavfi\.scene_score=([\d.]+)', line)
            if m and cur_t is not None:
                times.append(cur_t); scores.append(float(m.group(1)))
    times = np.array(times); scores = np.array(scores)
    stats = {}
    dur = times[-1] if len(times) else 0
    for th in (0.1, 0.2, 0.3, 0.4):
        cuts = times[scores >= th]
        gaps = np.diff(cuts)
        stats[str(th)] = {
            'n_cuts': int(len(cuts)),
            'cuts_per_min': round(len(cuts) / (dur/60), 2) if dur else 0,
            'median_shot_s': round(float(np.median(gaps)), 2) if len(gaps) else None,
            'p25_shot_s': round(float(np.percentile(gaps, 25)), 2) if len(gaps) else None,
            'p75_shot_s': round(float(np.percentile(gaps, 75)), 2) if len(gaps) else None,
        }
    # save cut list at 0.2
    cuts02 = times[scores >= 0.2].tolist()
    json.dump({'cuts_0.2': cuts02, 'stats': stats}, open(os.path.join(vdir, 'scenes.json'), 'w'))
    print('scene stats:', json.dumps(stats), flush=True)

    # 3) frames: every 15s uniform + top scene cuts
    fdir = os.path.join(vdir, 'frames'); os.makedirs(fdir, exist_ok=True)
    if not os.listdir(fdir):
        run([FFMPEG, '-y', '-i', path, '-vf', 'fps=1/15,scale=426:240', os.path.join(fdir, 'u_%04d.jpg')])
    # contact sheets: 5 cols x 6 rows = 30 frames per sheet
    files = sorted(os.listdir(fdir))
    cols, rows = 5, 6
    tw, th_ = 426, 240
    for si in range(0, len(files), cols*rows):
        chunk = files[si:si+cols*rows]
        sheet = Image.new('RGB', (cols*tw, rows*(th_+18)), (20,20,20))
        d = ImageDraw.Draw(sheet)
        for i, fn in enumerate(chunk):
            im = Image.open(os.path.join(fdir, fn))
            x, y = (i % cols)*tw, (i//cols)*(th_+18)
            sheet.paste(im, (x, y))
            t = (si+i)*15
            d.text((x+4, y+th_+2), f'{t//60:02d}:{t%60:02d}', fill=(255,255,0))
        sheet.save(os.path.join(vdir, f'sheet_{si//(cols*rows):02d}.jpg'), quality=80)

    # 4) audio envelope from wav
    with wave.open(wav, 'rb') as w:
        n = w.getnframes()
        raw = w.readframes(n)
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    sr = 16000
    hop = sr // 10  # 100ms
    nf = len(x)//hop
    rms = np.sqrt((x[:nf*hop].reshape(nf, hop)**2).mean(axis=1))
    db = 20*np.log10(rms + 1e-9)
    # speech vs silence
    silence = db < -45
    # crude low-band energy ratio (BGM bed detection): FFT per 1s window
    win = sr
    nw = len(x)//win
    low_ratios = []
    for i in range(0, nw, 5):  # every 5s
        seg = x[i*win:(i+1)*win]
        sp = np.abs(np.fft.rfft(seg))**2
        freqs = np.fft.rfftfreq(win, 1/sr)
        low = sp[(freqs>=40)&(freqs<200)].sum()
        mid = sp[(freqs>=200)&(freqs<4000)].sum()
        low_ratios.append(float(low/(mid+1e-9)))
    # quiet-segment bed level: rms during silence gaps (music bed under no speech)
    quiet_db = float(np.median(db[silence])) if silence.any() else None
    audio_stats = {
        'duration_s': round(len(x)/sr, 1),
        'overall_db_median': round(float(np.median(db)), 1),
        'silence_frac_below_-45db': round(float(silence.mean()), 3),
        'quiet_seg_median_db': round(quiet_db, 1) if quiet_db is not None else None,
        'low_mid_ratio_median': round(float(np.median(low_ratios)), 3),
        'low_mid_ratio_p90': round(float(np.percentile(low_ratios, 90)), 3),
    }
    np.save(os.path.join(vdir, 'rms_db.npy'), db)
    json.dump(audio_stats, open(os.path.join(vdir, 'audio_stats.json'), 'w'))
    print('audio:', json.dumps(audio_stats), flush=True)
    results[key] = {'scenes': stats, 'audio': audio_stats}

json.dump(results, open(os.path.join(OUT, 'summary.json'), 'w'), ensure_ascii=False, indent=1)
print('[OK] media analysis done')