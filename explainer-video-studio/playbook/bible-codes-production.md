---
title: 《圣经的密码》三谜合集制片实证（制片小组并行 + RH批量出图 + 分段渲染）
tags: [制片小组, runninghub, remotion, 分段渲染, edge-tts, minimax-music, 实证基线]
updated: 2026-11-30T15:53:36Z
---

# 《圣经的密码》制片实证（2026-11-30，v1→v3 返工全记录）

会话工作区 cc9812b469e44f9dbd90077e949870d7；终版 output/videos/bible-codes-v3.mp4（17.95min，QA 全项 PASS）。

## 管线（全走通）
选题评估 Canvas → 用户定结构 → facts.md 红线 → 制片小组 3 子代理并行（结构评审/口播编剧/视觉指导）→ 主编汇总 → 分镜师子代理（storyboard/rh_batch 去重）→ RH qwen-image-3.0 批量出图（0.18元/张，121张≈22元，零失败）→ 联系表+单图复检（6张FAIL重出）→ TTS 逐句 → build_audio 拼轨+timeline → MiniMax Music 2.6 三曲BGM → mix → Remotion 分段渲染+concat+抽帧QA。

## v1 被判 50 分的六问题与 v3 修复（全部实测验收）
1. **开场突兀** → timeline 头部加 4s 冷开场（纯画面+BGM 先入）；QA：0-3.5s RMS<0.02 无人声。
2. **切图闪烁** → 根因=交叉淡化窗口只有 XFADE/2 且起始 opacity 0.5，两层都不满→底色透出。修复：真双向淡化以句边界为中心（start±XFADE/2），fadeIn×fadeOut 取 min，窗口内 3 镜常驻挂载 + Remotion `<Img>`（delayRender 等解码）。QA 判据：**真 V 形凹陷**（min(左,右)-中>8 才算闪烁；单调亮度变化=内容切换，勿误判）。
3. **字幕重复** → 根因=上句字幕延续 dur+0.45s 与下句淡入重叠。修复：字幕严格限制本句窗口 [start, start+dur]。
4. **语速快没感情** → 换 Qwen-TTS Ethan（情感起伏最强，REST input.text+voice 参数）；**Ethan 原生实测 291 字/分仍偏快**，ffmpeg atempo=0.85 变速不变调→248 字/分。**时长超限先砍文案再动语速**（v3 165句/3902字）。
5. **BGM 听不见** → 根因=混音按**峰值**缩放 BGM（实际低 25dB）。修复：按 **RMS** 归一，目标=人声 RMS×0.28（≈-11dB）；逐曲先归一（生成曲目 intro 音量不齐）；冷开场/卡片窗口 swell 1.6-3.2×。QA：volumedetect 多窗口 mean>-45dB。
6. **动效太少/没用 OpenMotion** → 重装 open-motion（setup.md 4 补丁+代理）+ DustLayer 尘埃粒子层覆盖全部静图镜头 + OM 卡片 5 张接入。

## OpenMotion 集成四坑（全部实证修复）
- **SSE 中文乱码**：MCP 响应无 charset，requests r.text 猜 latin-1 → 必须 `r.content.decode("utf-8")` 再解析 data: 行。
- **导出器丢关键帧值**：width/opacity/transform 等值被丢成空 keyframes `[{offset:0,},{offset:1,}]` → finalize 脚本按组件名回填（gold-rule=width draw-in，subtitle=translateY fade）；delay 也被膨胀（2800/4900→1400/2100）。
- **组件名泄漏为文本**：style._content="" 时导出器把组件 name 当文本渲染 → _content 用 " "（空格）。
- **iframe 字体 404**：Remotion public 不在站点根 → OmScene 里用 staticFile('fonts/x') 推导 base 重写 url('/fonts/…。
- easing 参数是对象 `{type:"preset",name:"ease-out"}` 非字符串；REST PATCH /api/projects/:id/components/:cid 可改 style/_content。
- seek 协议：`data-om-frames` 属性读总帧数；__om.seek(帧号)。

## 其他实证数值
- Edge 云健 -4% ≈231字/分、+8% ≈259字/分；4并发429，串行+0.8s间隔+断点续传稳定。
- Suno CN 端点下架（40310，runninghub.ai 同 key 不通）→ minimax/music-2.6 isInstrumental=true。
- RH FAIL 模式：布盖浮雕易出露脸人（COMPLETELY COVERED+NO exposed skin）；学者围桌易出侧脸（ONLY from behind）；楔形压痕易出三角箭头（ONLY round dots+负面词，两轮不行改纯圆点计数板）。
- Remotion delayRender timeout≥180000（8并发121图+字体）；分段切点取 gap/silence 中点脚本断言。
- run_py/run_inline 写路径必须静态字面量；批量循环写文件走 Write scripts/*.py + Bash python。
- 子代理长任务（>1h）可能卡死：status 看 last_tool 长时间不变即 cancel 自己接管，勿无限等。

## 交付验收清单（qa_v3.py 可复用）
时长差<0.5s / 音画差<0.05s / 冷开场无人声 / BGM 多窗口可听 / 句边界真V凹陷≤8 / 字幕边界帧单句 / 语速≤260 / OM 资产≥1 + 代码镜头数。
