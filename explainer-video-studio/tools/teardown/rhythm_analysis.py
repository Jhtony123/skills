# -*- coding: utf-8 -*-
"""Rhythm & music analysis: cut rate over time, speech gaps, BGM bed, transient hits."""
import os, json, wave
import numpy as np

OUT = 'analysis'
keys = ['fractal', 'hydra', 'rainpole', 'reincarnation']
res = {}
for k in keys:
    d = os.path.join(OUT, k)
    sc = json.load(open(os.path.join(d, 'scenes.json')))
    cuts = np.array(sc['cuts_0.2'])
    with wave.open(os.path.join(d, 'audio16k.wav'), 'rb') as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)/32768.0
    sr = 16000
    dur = len(x)/sr
    db = np.load(os.path.join(d, 'rms_db.npy'))  # 100ms hop
    active = db > -40
    gaps = []
    run = 0
    for a in active:
        if not a: run += 1
        else:
            if run >= 3: gaps.append(run*0.1)
            run = 0
    buckets = np.histogram(cuts, bins=np.arange(0, dur+60, 60))[0]
    jumps = np.diff(db)
    hits = int((jumps > 8).sum())
    win = sr//2
    nw = len(x)//win
    lows = []
    for i in range(nw):
        seg = x[i*win:(i+1)*win]
        sp = np.abs(np.fft.rfft(seg))**2
        f = np.fft.rfftfreq(win, 1/sr)
        lows.append(float(sp[(f>=40)&(f<150)].sum()))
    lows = np.array(lows)
    low_cv = float(lows.std()/(lows.mean()+1e-9))
    res[k] = {
        'duration_s': round(dur,1),
        'speech_active_frac': round(float(active.mean()),3),
        'n_gaps_ge_0.3s': len(gaps),
        'gap_median_s': round(float(np.median(gaps)),2) if gaps else None,
        'gap_p90_s': round(float(np.percentile(gaps,90)),2) if gaps else None,
        'gaps_per_min': round(len(gaps)/(dur/60),1),
        'cuts_per_min_by_minute': buckets.tolist(),
        'rms_jumps_gt8db': hits,
        'jumps_per_min': round(hits/(dur/60),1),
        'lowband_cv_beat': round(low_cv,2),
    }
    print(k, json.dumps(res[k], ensure_ascii=False), flush=True)
json.dump(res, open(os.path.join(OUT,'rhythm.json'),'w'), ensure_ascii=False, indent=1)
print('[OK] rhythm done')