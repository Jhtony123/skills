---
title: 长视频配图丰富度专项手册（一句一景 + 连续运镜 + FAIL模式库）
tags: [配图丰富度, 一句一景, 连续运镜, 交叉淡化, FAIL模式, 千问3.0-Pro, 长视频]
updated: 2026-11-28T09:14:01Z
---

# 长视频配图丰富度专项手册

实证：《地球未解之谜》v1→v2（2026-11-25，91句口播/10分钟/7段）。v1用21张图（每段2-3张循环）被用户判「配图大多同一张、动画在不同口播分段上抖动」；v2按句配图79张+连续运镜修复。全管线手册见同技能 playbook `remotion-civ-documentary`，本篇专管配图丰富度。

> ⚠️ 2026-11-28 后室复盘修订：§2 的「0.7s交叉淡化、前图垫底、新图fade in」为当时实现——**单层fade-in且新图在句边界帧才首次mount会闪黑**。新基线：图片预加载/常驻挂载+双向交叉淡化（ease-in-out，0.6-0.8s），窗口对齐句首静音，见 `video-route-local-h3` §复盘A。出图引擎默认已改本机 MOSS（`image-route-local-comfyui`），千问3.0-Pro降为备选。

## 1. 丰富度及格线：一句一景
- 预算公式：插图数 ≈ 句数 × 0.8~1.0（91句→79张）。立项时就按此预算，别等反馈再补——v1省的26元换来一轮全片重渲（~40分钟）。
- 按句拆景方法：数字句→实物特写（石刻数字/树轮/土芯）；过程句→动作场景（钻探/浇铸/发掘/雷达扫描）；论断句→氛围图（空档案厅/无字简帛/神秘书典）；收束句→回段落主图（首尾呼应，合理复用）。
- 争议主题给正反双方各一张图（规整结构vs泥石流、人工道路vs海滩岩），信息量远大于重复地标图。
- 抽象句用抽象图：「消息传遍网络」→点阵地图+涟漪扩散（别画设备，UI必乱码）；「精度从何而来」→星轨/观星者剪影。

## 2. 运镜SSOT（比图少更致命的坑）
- zoom/pan 必须是**全段全局时间**的函数：zoom=1.05+0.11*(t/total)，pan=16*sin(g*π)。绝不按句内local时间算——否则每换句缩放跳回起点=抖动，加再多图也救不了。
- 换图只动opacity做交叉淡化，两层共用同一camera transform；实现须防mount闪黑（见顶部⚠️）。
- 实现位置：video/src/scenes.jsx 的 BG 组件（v2版可参考，但需按新基线补预加载+双向淡化）。

## 3. 出图FAIL模式库（千问3.0-Pro实测，提示词级修法；MOSS 同样适用）
| 模式 | 修法 |
|---|---|
| 文物结构畸变（面具不对称/神树裁切） | BOTH eyes identical cylindrical tubes, perfectly symmetric；full-body on pedestal, nothing cropped |
| 古代符号像现代字母 | only round dots and horizontal bars, no letters, no alphabet |
| 人群混入石像质感 | all figures real humans with natural skin, no statues among the people |
| 书籍/期刊封面乱码 | completely blank cover, only embossed geometric pattern |
| 屏幕UI文字顽固残留 | 失焦/背对镜头都可能FAIL（实测连败2版）→彻底换构图去掉设备，改抽象数据可视化 |
| split mood产生分割线 | single continuous scene without any split screen or dividing lines |
- 重出流程：改提示词+换seed → Delete旧png → 跑缓存批量脚本只补缺。首轮FAIL率实测8.6%（5/58），预算留10%重出余量。

## 4. QA防误判三条（multimodal_upload prompt先声明）
1. 底部白字=设计内口播字幕，非压字。
2. overlay按口播进度入场，抽帧早缺失属正常——先查timeline入场帧。
3. 验证按句换图必须抽**真正跨句边界**的帧：先从timeline.json查句子start帧（v2曾抽340帧误判FAIL，实际句2区间221-396，同图正确）。

## 5. 成本与复用
- 千问3.0-Pro 0.45元/张（2048×1152，seed复现，promptExtend=false）；79张全片≈36元。本机 MOSS 免费（~12s/张加速档）。
- 统一style_suffix锁风格：cinematic documentary concept art + 深炭/考古金/青蓝色板 + film grain + no text no watermark。
- 复用资产（锚定 workspace `data/workspaces/cc9812b469e44f9dbd90077e949870d7/`，取用前先 Test-Path，会话工作区可能被清理）：scripts/gen_images_earth_v2.py（58张按句提示词库，可改题材套用）；scripts/earth_data.py SHOT_IMAGES（句→图映射表结构）。丢失时按本篇方法论重写，不依赖旧文件。
