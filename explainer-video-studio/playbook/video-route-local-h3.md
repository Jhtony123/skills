---
title: 口播视频动态镜头路径：本机 ComfyUI MiniMax H3 二采（r2v/t2v）+ minimax_h3 提示词纪律（后室全片实证）
tags: [视频路径, comfyui, minimax-h3, r2v, t2v, 二采, 口播视频, 提示词纪律, openmotion, ref2va]
updated: 2026-11-28T08:53:07Z
---

# 口播视频动态镜头路径（2026-11-28 用户定策 + 工作流实核 + 后室全片端到端实证）

**用户决策：未来口播/讲解视频的动态视频镜头，优先走本机 ComfyUI MiniMax H3 二采工作流；OpenMotion 负责动效/信息图层丰富内容，两者互补而非替代。** 提示词一律按 `minimax_h3` 官方技能规范生成，禁止自由文本模板。

## 工作流选型（2026-11-28 核实快照；⚠️ 用前必探活）

> **前置探活**：`Test-Path 'F:\ComfyUI_Mie_2026_V9.0_Base_cu130'` + comfy-mcp server_info 确认 running。2026-11-30 复核 F 盘不在本机盘符列表（可能为可移动盘未挂载）——盘不在时提示用户挂盘/启动 ComfyUI，或降级：动态镜头改 OpenMotion 动效+静图运镜替代，勿照旧路径硬撞。

目录：`F:\ComfyUI_Mie_2026_V9.0_Base_cu130\ComfyUI\user\default\workflows\个人工作流\Minimax_h3\`

| 场景 | 工作流文件 | 说明 |
|---|---|---|
| 有参考图（人物/场景/关键帧一致性） | `MiniMaxH3-r2v-二采.json` | 全能参考 Ref2VA；79 节点，含 LoadImage |
| 纯文本生成镜头 | `MiniMaxH3-t2v-二采.json` | 文生视频 T2VA；72 节点 |
| 视频编辑/动作迁移（备选） | `MiniMaxH3-视频编辑-二采 - viggle.json` / `…深度mask.json` | 同目录 |

## 端到端实证（后室 9m48s 全片，2026-11-28，5 个 T2VA 镜头全部成功）

**驱动方式：不走 UI JSON，直接展平为 API graph 经 HTTP /prompt 提交**。原脚本 `gen_h3.py` 存于 `C:\Users\nithe\Desktop\视频制作\后室\`——**2026-11-30 复核该目录与脚本均不可达（丢失）**；下次制作按下列展平要点重写（要点即脚本的全部关键逻辑），写成后收编进本包 `assets/` 防再丢。展平要点：
- 4 个 subgraph 手工展开：①模型补丁链（ModelAttentionBackend=comfy kitchen attention → MiniMaxChunkFeedForward(2,4096) → MiniMaxLowVRAMAttention(4) → MiniMaxH3SigmaShift(12,3)）；②一采（RandomNoise→BasicGuider→lcm→ManualSigmas "1.0,0.972973,0.923077,0.8"→SamplerCustomAdvanced）；③二采（LTXVSeparateAVLatent→MinimaxH3LatentUpscaler3D(megapixels=1)→LTXVConcatAVLatent + SemanticBridgeApplyT8→euler→ManualSigmas "0.8,0.571429,0.333333,0.0"）；④VAEDecode+VAEDecodeAudio→VHS_VideoCombine(frame_rate=24)。
- **关键坑1**：一采输出给 LTXVSeparateAVLatent 必须接 SamplerCustomAdvanced 的 **slot 1（denoised_output）**，slot 0 是带噪 output。
- **关键坑2**：UI 里的 Get_时长/Get_帧率 是悬空 GetNode（Set 端在别的画布），API 展平时直接写死数值（duration=镜头秒数、frame_rate=24）。
- **关键坑3**：DapaoLocalH3Prompt（GGUF 提示词重写）可整体绕过——提示词已按 base-en.txt 三段式写好时直连 MiniMaxH3ReferenceToVideo.prompt，省时且可控。
- 帧数公式（用户工作流自带）：`x=max(5,round(sec*24)); length=x+(5-(x%17))%17`（5s→124帧，6s→158帧）。
- 模型链：ref2va_int8 UNET + pika_h3_flex_turbo_8step LoRA(1.0)（UI 里还挂 character_swap 0.5/MysticXXX 0.4，纯空镜可省）+ qwen3vl_32b CLIP + T8 语义桥(alpha 0.1) + SageAttention/BlockSparse 省显存补丁。
- **实测耗时（RTX 3090 24G）**：5s 镜头 230-340s，6s 镜头 270-542s；含模型冷加载首镜最慢。输出 1344x768@24fps 带生成音轨（口播片当 B-roll 用 muted）。
- 空镜/氛围镜头（无人物动作）按 causality 规则 8 免 STEP-C，改写运镜动机；5 镜头提示词全文见 gen_h3.py SHOTS。

## 提示词纪律（硬约束）

1. r2v → Ref2VA 六段式（ref-en.txt）；t2v → base 三段式 integrated_multimodal_description / overall_soundscape / non_diegetic_music；禁旧自由文本模板。
2. 人物动作必过因果链 STEP-C（五环）；空镜豁免但运镜要有动机。
3. 时长匹配（3-10s 用户约束）；描述英文、对白原文 `<d>` 包裹；`<Picture N>` 标签全篇一致。

## 与 OpenMotion/Remotion 的分工（后室实证管线）

- H3 出写实动态 B-roll（坠落/笑脸/重力翻转/泳池/灰岛），Remotion `<OffthreadVideo muted playbackRate=native/span>` 拉伸铺满口播句窗，前后 12 帧 opacity 淡入淡出。
- OpenMotion 章节卡（tpl-text-scramble+kinetic-text）经 export_html_composition → Remotion IFrame 逐帧 seek。**两个实测坑**：①导出 HTML 的 keyframes `letter-spacing: 8px` 键和值都没引号=JS SyntaxError，需正则修复为 `"letter-spacing": "8px"`；②该导出 `__om.seek()` 收**帧号**不是毫秒。
- MOSS 按句配图直连 /prompt（绕过 GGUF 扩写，SaveImage 落盘），8步加速档 ~12s/张，149 张 ~30min。
- TTS edge-tts YunjianNeural：+0% 语速 149 句 638s 超 10min；**+18% 后 543s，全片 9m48s 达标**（中速偏快仍干练）。总长控制先算：句数×均长+间隙+每段章节卡 2s。
- 后台批产：**Start-Process 会被 Bash 软预算 kill 连带杀掉；run_inline 里 subprocess.Popen(DETACHED_PROCESS|NEW_PROCESS_GROUP) 也会随父退出被杀。可靠方案=Bash 直接 Start-Process 且立即返回（25s 内），或前台分段跑**。渲染驱动用 node 直调 remotion-cli.js（scripts/render_segs.py），别经 npx+powershell 包装。
- 全片 concat -c copy 秒级；逐段 ffprobe 音画差 ≤0.019s；16 帧抽帧目检全 PASS。

## 复盘优化点（2026-11-28 用户成片反馈，本次未重制，下次制作必须落实）

### A. 图片切换瞬间闪屏（转场硬伤）

**现象**：句与句之间配图切换有一瞬闪黑/闪屏。**根因（Segment.jsx 实现复盘）**：
1. 交叉淡化只挂两层 `<img>`：新句 img 在边界帧才**首次 mount**，浏览器解码大图（1080p PNG）需要 1-2 帧；此时新图 opacity 从 0 起步、旧图又只在 `fadeIn<1` 窗口渲染，解码未完成瞬间露出底色 `#0a0a08` → 闪黑。
2. XFADE=0.5s 线性淡入偏短偏硬，且无 ease，切换感明显。

**下次必做的修复方案**：
- **预加载/常驻挂载**：用 Remotion `<Img>`（内建 delayRender 等解码）替代裸 `<img>`；或把该段全部句图一次性 mount（`position:absolute` 叠放），每帧只算各自 opacity（当前句淡入 + 前句淡出），彻底消除 mount 解码空窗。段内 15 张图内存可接受。
- **真交叉淡化**：prev 层 opacity = 1→0 与 cur 层 0→1 同时进行（当前实现 prev 恒为 1，靠 cur 盖上来，一旦 cur 未就绪即露底）；淡化曲线用 ease-in-out（`Easing.inOut(Easing.quad)`）。
- XFADE 提到 **0.6-0.8s**；淡入窗口与句首静音间隙对齐（见 B），让"画面过渡发生在无人说话的间隙里"，观感最自然。
- 章节卡↔正片、H3 B-roll↔静图边界同样检查：H3 已有前后 12 帧 opacity 淡化，静图侧也要有对应淡入，避免单侧硬切。
- 验收方法：对每个句边界抽 boundary±1 帧（ffprobe 句起点×30fps），目检无纯黑帧/亮度突跳；可写脚本算相邻帧平均亮度差 >阈值 报警。

### B. TTS 太赶、逗号无停顿、段间无缝衔接

**现象**：+18% 语速偏赶；"，"处几乎不停顿；上一场景最后一句读完，下一场景 TTS 立刻开始，没有呼吸感。**根因**：
1. 为压 10min 上限把 rate 从 +0% 拉到 +18%，牺牲自然度——**时长预算不该靠语速硬压**。
2. edge-tts 不支持 SSML `<break>`，逗号停顿由引擎自决且随 rate 提高被进一步压缩；文案长句多逗号，听感就是"赶"。
3. 实测参数：`gap_sentence=0.22s`、`gap_segment=0.7s`（backrooms_data.py），段尾额外静音仅 0.5s——段间总空窗 ~1.2s 且下一段开头就是章节卡后立即出声，主观上"马上播报"。

**下次必做的修复方案**：
- **语速回到 +0%～+8%**（干练中速）；总长超限时优先：精简文案（砍冗句）> 减少句数/合并配图 > 缩章节卡 > 最后才微调 rate。先按 `句数×均长+间隙` 预算，写稿阶段就控制字数（中文 ~4.2字/秒 @+0%）。
- **逗号停顿**：①文案侧把关键长句在"，"处拆成两个 TTS 句（各自配图或用同图），拼接时插 0.25-0.35s 静音——这是 edge-tts 下唯一可控的逗号停顿方案；②非关键处改标点：把需要明显停顿的"，"改写为"。"或破折号/省略号，引擎天然停更长；③拼接纪律：单个 TTS 句 ≤25 字、少用连环逗号长句（这是 TTS 拆句上限，不是稿面句长上限——稿面 8–35 字自然起伏按 humanizer-zh 口播补充，长句在逗号处拆成多个 TTS 句即可）。
- **间隙参数基线（下次默认值）**：`gap_sentence=0.4-0.5s`；句末标点为"。/？/！"再 +0.15s；`gap_segment=1.5-2.0s`（上一段尾句读完 → 停 ≥1.5s → 章节卡淡入 → 卡停留 2s → 首句），给听众"换场景"的心理缓冲；全片尾句后留 2-3s 收尾静音再出结尾卡。
- 间隙全部在 build_timeline 拼接 wav 时插静音实现（现有管线已支持），**不要**试图让 edge-tts 自己停；timeline.json 的句窗 start 同步顺延，配图淡入窗口对齐句首静音（联动 A）。
- BGM 在 gap_segment 窗口可做 0.5s 轻微 swell（音量 +2dB 再回落），强化"章节呼吸感"（gen_bgm.py 已按 timeline 逐句排布，可加包络）。
- 验收方法：抽听每段边界前后 3s；ffprobe/silencedetect 确认段间静音 ≥1.4s、句间 ≥0.35s。

### C. 流程教训

- 10min 硬上限与朗读自然度冲突时，**先砍文案再动语速**；+18% 是本次为达标的一次性妥协，不是基线。
- 转场与停顿是"间隙设计"一体问题：句首静音 = 画面交叉淡化窗口，两者在 timeline 层统一编排，别分开调。

## 实证产物（后室）

`C:\Users\nithe\Desktop\视频制作\后室\`：facts.md/script.md/research/（30份原文）、data/{sentences,tts_durations,timeline}.json、output/{images×149, audio/{tts×149,segments×10,bgm.wav}, motion×10, videos/{h3×5, segments×10, 后室-没有出口的宇宙-FULL.mp4(588.9s/184MB)}}、scripts/（backrooms_data/gen_tts/gen_bgm/image_prompts/gen_images/gen_h3/gen_motion/fix_motion_html/build_timeline/sync_assets/render_segs/merge_full）。
