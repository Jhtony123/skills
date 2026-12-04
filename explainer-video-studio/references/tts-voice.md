# TTS 声线与无拖音纪律（2026-12-03 合并报表片 v1→v3 用户反馈实证）

> 本篇是口播视频的**配音 SSOT**：声线选型、无拖音硬规则、换声重渲管线。数值间隙基线仍以 `playbook/video-route-local-h3.md` §复盘为默认，本篇覆盖其中与「拉伸变速」冲突的旧做法。

## 入口前置门（HARD-GATE）

TTS 合成的输入稿必须是**过了 humanizer-zh 去 AI 感（31 条模式+口播补充+交付前核对）且用户确认的定稿**（SKILL.md 第 1b 步，`定稿_标题.txt`）。写稿篇刚产出的 `纯口播文案_标题.txt` 是候选稿，**禁止直接喂 TTS**——历史项目跳过此门，成片被判「文案 AI 感重」返工（见 `playbook/narration-deai-humanizer.md`）。3 候选试音样本也取自定稿开场段。

## 硬规则：禁止时间拉伸（拖音元凶）

1. **禁止对 TTS 输出做 `ffmpeg atempo<1` 拉伸来压语速。** 拉伸会拉长韵母尾音，用户直接判「拖音、不正式」（v1/v2 两轮实证被否）。v3 去掉拉伸后同一文案立即通过。
2. 语速调节只用**引擎原生参数**：edge-tts `rate="+8%"`（引擎内部变速，无拉伸伪影）；Qwen-TTS 无 rate 参数则接受原生语速。
3. 语速/时长不达标时**先砍文案再动语速**，不动拉伸；`atempo>1` 加速同样慎用（>1.15 明显发紧）。
4. 交付前抽听 3 处：开场句、数字密集句、片尾句——有拖尾感即回查是否混入了拉伸步骤。

## 声线选型（按题材正式度）

| 题材 | 首选 | 备选 | 说明 |
|---|---|---|---|
| 正式讲解/教学/财务/商务 | **edge-tts `zh-CN-XiaoxiaoNeural` +8%**（播音级女声，免费，256 字/分实证） | edge-tts 晓伊/云希（男声）；Qwen Serena（沉稳） | 用户实证：Qwen Cherry 偏活泼被判「不正式」 |
| 泛知识/故事/轻松科普 | Qwen-TTS Cherry/Ethan（情感声线） | edge-tts 晓晓 | 按 brief 受众定 |
| 纪录片/深沉叙事 | Qwen Ethan 或百炼长文本声线 | — | 参考 civ-documentary playbook |

**声线主观，必须试音 HITL**：全量合成前先出 **3 个候选试音**（同一段开场口播、同语速、同拼接参数），`share_deliverable` audio + 选项卡让用户亲听选定，避免选错后全片重渲（一轮 20–45min）。候选脚本范式：会话 `scripts/merge_voice_samples_v3.py`。

## 拼接与间隙（与 h3 §复盘一致，此处只列裁决）

- 拆句 ≤25 字（逗号/冒号/分号切），逐句合成实测时长，timeline 以实测为准。
- gap_comma 0.28s / gap_sent 0.55s（句末标点再 +0.15）/ gap_para 1.8s / 冷开场 4s / 尾部 2.5s。
- 混音：BGM 目标 RMS = 人声 RMS × 0.28 + 0.3s 窗 ducking 0.7；ducking 平滑用 **cumsum 滑动均值 O(N)**（np.convolve 全长卷积 8min@44100 会 >3min 被预算 kill）。

## 换声线不换稿的重渲管线（v2/v3 两次实证）

1. 备份首版 `shots.json` → `shots_v1.json`（含各镜头 start/end）。
2. 新 TTS（新输出目录，断点续传）→ build_audio → shots → bgm_mix。
3. **动画时钟缩放**：Film 里 `scale=(v1.end-v1.start)/(vN.end-vN.start)`，`t=(time-shot.start)*scale`——全部场景的 `ph(t,at,d)` 时间点零改动，动作与口播相对节奏自动保持。
4. 清段缓存全量重渲；视觉未变时 QA 只抽检 4 帧「字幕与画面语义匹配」即可，不必 35 帧全检。
5. 封装音画差 >0.05s 时：`-af apad -t <视频精确时长>` 补齐音频尾部（`-shortest` 会截短反而超差），实测 0.054→0.000s。

## 实证数值（2026-12-03）

- edge-tts 晓晓 +8%：256 字/分，115 单元零失败（串行 0.3s 间隔）。
- Qwen-TTS flash：Ethan 原生≈310 字/分、Cherry 原生≈268；atempo0.85 后 263/228（**该做法已废弃**）。
- 2000 字文案 + 上述间隙 ≈ 8.3min 成片。