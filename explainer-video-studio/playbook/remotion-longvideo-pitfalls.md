---
title: Remotion 长视频工程避坑速查（文明九级 v1→v5 实证）
tags: [remotion, 长视频, 分集, 音画同步, 渲染, 避坑]
updated: 2026-11-24T11:33:10Z
---

# Remotion 长视频工程避坑速查

实证：《文明九级》v1→v5（2026-11-24，8 集×~1 分钟，1080p30）。口播/TTS/配乐全管线见 explainer-video-studio 技能 playbook `remotion-civ-documentary`；本篇只管 Remotion 工程侧。

## 工程搭建
- 不必 create-video：手写 package.json（remotion + @remotion/cli 4.0.546 + react/react-dom 19.0.0），`npm i --registry=https://registry.npmmirror.com` ~17s 装完。template-blank 仓库曾 404，别依赖 git clone 模板。
- 目录约定：video/src/{index,Root,组件}.jsx；资产 Copy-Item 进 video/public/（音频/图）与 video/src/data/（timeline/script json）。**每次改音频或时间轴必须 -Force 重拷工程内副本**，否则渲染用旧数据（高频坑）。
- staticFile() 引用 public 资产；json 直接 import 进组件。

## 长视频必须分集
- 每集一个 `<Composition id="EPn" component={Episode} defaultProps={{epId}} …>`，时长从各自 timeline json 读。
- 整片 13778 帧渲染 ~15min，一处瑕疵全片重渲；分集 ~1800 帧/集 2-4min，独立质检独立重渲。用户明确要求分集时更是如此。
- 渲染：`npx remotion render src/index.jsx EPn out.mp4 --codec=h264 --concurrency=8`。5 集连渲超 600s 软预算→tool_runtime_budget extend（进程没死，别当失败重跑）。

## 音画同步（工程侧）
- timeline 由 Python 按实测 wav 帧数生成：scenes[{fromFrame,durationFrames,sentences:[{text,start,dur}]}]，start/dur 是**场景内相对秒**。
- `<Sequence from={fromFrame} durationInFrames={…} layout="none">` 包场景；`<Audio src={staticFile('audio/EPn.wav')}/>` 放 AbsoluteFill 顶层（全片一条混好的音轨，不要逐句 Audio 拼接）。
- 字幕组件用 useCurrentFrame()/fps 对照 sentences 实测窗口，**禁止按字数比例估时**（v4 三级文明错位根因）。
- 元素入场时机绑定口播：delay = sentences[i].start * fps（卡片 stagger、推导步骤高亮、片尾大标题都这样）。

## 确定性动画
- 一切 = f(frame)：Ken Burns scale/translate 线性插值；颗粒 feTurbulence seed=floor(frame/2)（stepped on twos）；循环动画用 frame % (fps*N)。禁 Date.now()/Math.random() 无 seed。
- 入场统一弹性 overshoot（cubic back-out），全片一种运动语言。
- SVG 图解注意物理逻辑与画面运动方向一致（曲率压缩方向 vs 飞船箭头曾被打回）。

## 抽帧质检（remotion still）
- 全量渲染前先 `npx remotion still src/index.jsx EPn out.png --frame=N` 抽关键帧 multimodal_upload 目检。
- **两类误判**：a) 设计内口播字幕被目检模型当「压字残留」——prompt 先声明底部白字是字幕；b) 按口播进度入场的元素抽帧太早被判「缺失」——先查 timeline 入场帧号，抽全部显现后的帧。
- 真缺陷模式：HUD 数值换行（whiteSpace:'nowrap'）、公式超宽（按长度降字号）、一卡多主题未分行、中英混杂文案。
- 成片验收：ffprobe 逐集 video/audio duration 差应 <0.02s + ffmpeg select='eq(n\,X)' 抽帧复检。

## Windows 注意
- Bash FC 是 pwsh：多命令用 `;`，循环 `foreach ($e in 1..8) {…}`；npm/npx 由 sidecar cli_contract 重写，正常。
- run_py 写路径门禁：输出路径必须静态字面量（字典映射），变量拼接被拒。
