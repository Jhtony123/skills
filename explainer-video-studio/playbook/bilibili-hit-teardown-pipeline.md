---
title: B站爆款口播视频拆解管线（四样本实证：转写/场景检测/抽帧/音频量化）
tags: [爆款拆解, bilibili, 口播, faster-whisper, 场景检测, 抽帧, 音频分析, 实证基线]
updated: 2026-11-30T05:51:34Z
---

# B站爆款口播视频拆解管线（2026-11-30 四样本端到端实证）

结论 SSOT：`references/bilibili-hit-teardown.md`（选题/钩子/文案/节奏/画面/声音基线）。本篇只存**复跑管线与避坑**。脚本在本技能 `tools/teardown/`（media_analysis.py / transcribe.py / rhythm_analysis.py），拷到会话 scripts/ 后按需改 SRC 路径与视频 key 映射再跑。

## 管线四步

1. **元数据**：ffprobe 逐条取时长/分辨率/fps/音频参数（ffmpeg 在 `D:\DesktopAgent\tools\ffmpeg\`）。
2. **画面**：media_analysis.py —— 16k 单声道 wav 提取 + ffmpeg `select='gte(scene,0)',metadata=print` 全片场景分数 + 每 15s 等间隔抽帧拼 5×6 联系表（带时间码）。**开场另做 30s 逐秒抽帧 6×5 联系表**（钩子分析必需，15s 间隔会漏掉前 5 秒设计）。
3. **转写**：transcribe.py —— faster-whisper small/int8/CPU + vad_filter。**必须 beam_size=1, best_of=1**（默认 beam=5 在 CPU 上约 0.5 倍实时，greedy 约 1.8 倍实时，25 分钟视频 14 分钟跑完）。专有名词错字率高（米诺地尔→敏诺蒂尔），引文以语义为准，关键数字需人工核对。
4. **量化+听感**：rhythm_analysis.py —— 双阈值切镜率/语音占比/≥0.3s 间隙分布/RMS 瞬态/低频节拍调制；再 ffmpeg 切开场+中段+片尾各 20s 拼 mp3，multimodal_upload 听感分析 BGM/音效/配音类型。

## 避坑（本次实录）

- **ffmpeg metadata=print:file= 的 Windows 绝对路径**：`file=D:\...` 冒号会被 filter 解析吃掉导致不产文件。改为 `cwd=输出目录` + 相对文件名 `metadata=print:file=scene_meta.txt`。
- **后台长任务**：FC Bash 里 `subprocess.Popen` 起的进程会随工具调用被 kill 连带清理；用 PowerShell `Start-Process -RedirectStandardOutput/-RedirectStandardError` 独立启动才存活。且转写依赖 wav，须等 media_analysis 产出 wav 后再启动（或脚本内自提 wav）。
- **切镜统计陷阱**：动画内部步进会产生大量 <0.3s 微切，单阈值 0.2 会高估换景率。**报双阈值（0.2/0.3）+ 镜头时长中位数**才是真实节奏。
- **RMS 瞬态≠音效数**：语音本身瞬态就有 48–65 次/分，音效判定必须靠听感采样，量化只做佐证。
- **抽帧目检走 multimodal_upload 联系表**（一次 2 张、带聚焦问题），比逐帧看省 token 且能拿到类型占比估计；占比是目检估计值，写入文档须标注。

## 产出物清单（会话 analysis/ 下）

每视频：audio16k.wav、scenes.json（双阈值统计+切点表）、audio_stats.json、rms_db.npy、frames/ + sheet_*.jpg、opening/ + opening_sheet.jpg、transcript.json/txt；汇总 summary.json、rhythm.json；audio_samples/*_montage.mp3。
