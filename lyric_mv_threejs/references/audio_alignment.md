# 阶段 1：音频分离与词级对齐

目标产物：`timing.json`（词级时间轴 + 拍网格 + 鼓点 + 段落）。
**硬门**：音画时长差 < 0.05s；低置信词必须进 `uncertain` 列表交人核对。

## 1.1 人声分离（htdemucs）

歌词动画必须对齐**人声**，不能对齐全混。全混里鼓与贝斯会污染 ASR 的词边界。

```powershell
# demucs 输出四轨：vocals / drums / bass / other
demucs --two-stems=vocals -n htdemucs audio/full.wav
# → audio/separated/htdemucs/full/{vocals.mp3, drums.mp3, bass.mp3, other.mp3}
```

`--two-stems=vocals` 只要人声+伴奏两轨，快得多；但**鼓点分带仍需 drums 轨**，所以本项目用的是四轨模式。

## 1.2 词级时间戳（faster-whisper）

见 `whisper_align.py`（本会话实测可用）。关键点：

```python
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")   # 国内下载模型
model = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=8)

segments, info = model.transcribe(
    VOCALS,
    language="en",
    word_timestamps=True,
    vad_filter=False,                    # ← 唱歌必须关！VAD 会切断长音
    condition_on_previous_text=False,    # ← 防错误累积传播
    temperature=0.0,                     # ← 确定性
)
```

**三个参数为什么这样设**：

| 参数 | 值 | 原因 |
|------|-----|------|
| `vad_filter` | **False** | VAD 为语音设计，会把拖长的唱腔判为静音并**切掉词尾**。歌词里长音极多 |
| `condition_on_previous_text` | False | 歌词有重复副歌，开启后模型会把上文当条件，导致重复段落抄错 |
| `temperature` | 0.0 | 保证两次跑结果一致，便于对比修正 |

模型选择：`small.en` 是速度/准确度折中。英文歌且预算够可上 `medium.en`；有中文歌词**不能用 `.en` 模型**。

输出保留每词 `probability`，这是后面标 `uncertain` 的依据。

## 1.3 拍网格与鼓点分带（librosa）

见 `beat_analysis.py`。四个产物：

### BPM 与 beat_times

```python
tempo, beat_frames = librosa.beat.beat_track(y=y_full, sr=SR, units="frames")
```

**用全混而不是 drums-only**——全混的节拍线索更丰富，实测更稳。

### downbeat 相位（4/4 假设）

librosa 不直接给 downbeat。做法：对 4 个候选相位，算「该相位上的 kick 能量均值」，取最大者。

```python
scores = [kick_at_beat[p::4].mean() for p in range(4)]
phase = int(np.argmax(scores))
downbeat_times = beat_times[phase::4]
```

这一步决定 `grid_origin`，错了会导致所有「按小节对齐」的运镜错位半拍。

### 鼓点三带

STFT 后按频段切，再各自 `onset_detect`：

| 带 | 频段 | 用途 |
|----|------|------|
| kick | 20–150 Hz | 镜头冲击、缩放脉冲 |
| snare | 150–400 **+ 1500–4000** Hz | 甩镜、roll、碎屑爆发 |
| hat | 6000–16000 Hz | 高频闪烁、粒子密度 |

snare 取**两个频段的和**——军鼓的能量同时在中低频（鼓身）和高频（响弦），只取一段会漏检。

```python
S = np.abs(librosa.stft(y_drums, n_fft=2048, hop_length=512))
freqs = librosa.fft_frequencies(sr=SR, n_fft=2048)
def band(lo, hi):
    return S[(freqs >= lo) & (freqs < hi), :].sum(axis=0)
```

`onset_detect` 参数：`delta=0.05, wait=2`。`wait` 太小会把一次击打拆成多个 onset。

### 段落边界（人声空隙）

用人声轨 RMS 找 > 0.8s 的静音空隙，这些空隙就是段落分界候选：

```python
voc_active = voc_rms > (np.percentile(voc_rms, 30) * 1.6)
# 扫描连续 False 区间，长度 > 0.8s → 记为 gap
```

**不要用 RMS novelty 峰**——那会在副歌内部也切出边界。人声空隙是音乐结构最可靠的信号。

空隙随后**人工/LLM 标注**为 intro / verse / chorus / bridge / outro，写进 `storyboard.json` 的 scenes。

## 1.4 合并成 timing.json

把词、拍、鼓、段落合并，并为每词补充：

| 字段 | 含义 |
|------|------|
| `w / s / e / dur` | 词文本、起止、时长 |
| `p` | whisper probability |
| `sus` | 是否长音（`dur > 0.45s` 或跨拍）→ 触发拖尾/形变而非瞬时闪 |
| `beat_pos` | 在拍网格中的位置（0..1）→ 决定落字是否卡在拍上 |
| `grid` | 所属小节/拍标记，如 `"bar12.beat3"` |
| `sec` | 所属段落 |

行级聚合：`lines[] = {idx, text, start, end, section, words[], conf}`。
`conf` 由行内词 probability 与空隙邻近度综合判定（`high/mid/low`）。

## 1.5 低置信歌词必须交人核对

**这是硬门，不是可选项。** 本项目有 6 行存疑（L00/L05/L14/L15/L27/L38）。

判定为存疑的条件（任一即算）：
- 行内最低 `probability < 0.6`
- 该行紧邻人声空隙（首/尾词边界不可靠）
- whisper 输出含明显非词典词或与官方歌词不符

做法：
1. 用 ffmpeg 把每个存疑行切成音频片段（`-ss <start> -to <end>`），交付到 `inbox/`
2. 同时给出 whisper 原文 + 官方歌词（若有）对照
3. 请用户听片段核对

**核对后只需改 `data/mv.json` 与 `data/storyboard.json` 里的词文本，动画逻辑完全不必重做**——因为动画是由时间轴与词索引驱动的，词文本只是显示内容。这是个重要的解耦收益：歌词改错字不用重导动画逻辑，但仍需重导帧。

## 1.6 音画时长核验

导出前必查：

```powershell
ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 audio/full.wav
# 对比 帧数 / fps
```

本项目：音频 167.100998s，帧数 5014 / 30fps = 167.13s，差 0.03s（`-shortest` 覆盖）。
**若差 > 0.05s，不要用 `-shortest` 硬截**，回去查阶段 1 的时长读取。
