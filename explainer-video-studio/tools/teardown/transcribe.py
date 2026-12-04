# -*- coding: utf-8 -*-
"""Transcribe 4 videos with faster-whisper small (CPU int8), save segments json + srt-like txt."""
import os, json, time
from faster_whisper import WhisperModel

OUT = os.path.join(os.getcwd(), 'analysis')
keys = ['fractal', 'hydra', 'rainpole', 'reincarnation']
model = WhisperModel('small', device='cpu', compute_type='int8', cpu_threads=os.cpu_count())
for key in keys:
    wav = os.path.join(OUT, key, 'audio16k.wav')
    dst = os.path.join(OUT, key, 'transcript.json')
    if os.path.exists(dst):
        print('[SKIP]', key, flush=True); continue
    t0 = time.time()
    segs, info = model.transcribe(wav, language='zh', vad_filter=True,
                                  vad_parameters={'min_silence_duration_ms': 300},
                                  beam_size=1, best_of=1, condition_on_previous_text=False,
                                  initial_prompt='以下是普通话科普口播视频，请使用简体中文。')
    out = []
    for s in segs:
        out.append({'start': round(s.start, 2), 'end': round(s.end, 2), 'text': s.text.strip()})
        if len(out) % 50 == 0:
            print(key, len(out), f'{s.end:.0f}s', flush=True)
    json.dump(out, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    with open(os.path.join(OUT, key, 'transcript.txt'), 'w', encoding='utf-8') as f:
        for s in out:
            f.write(f"[{int(s['start'])//60:02d}:{int(s['start'])%60:02d}] {s['text']}\n")
    print(f'[OK] {key}: {len(out)} segs, {time.time()-t0:.0f}s', flush=True)
print('[OK] all transcribed')