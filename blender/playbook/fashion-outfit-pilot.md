---
title: 服装穿搭 3D 大片试点管线（RH背景+参数化人体+Cycles）
tags: [blender, fashion, runninghub, cycles, pilot, feasibility]
updated: 2026-12-02T04:33:10Z
---

# 服装穿搭 3D 大片试点管线

适用：参考图（人台服装+模特照）→ 3D 静帧试点 → 质感决策。参考实现：workspace cc9812b4… `scripts/pilot_build.py` + `pilot_v2.py` + `rh_submit_bg.py`。

## 流程
1. multimodal_upload 侧看全部参考图，评估款式/材质/重建难点（蕾丝镂空、毛呢绒感、单视角人体是三大坑）。
2. RH 背景图：CN 节点 `rhart-image-n-g31-flash`（Nano Banana 2）已下线（errorCode 40310），改用 `alibaba/qwen-image-2.0-pro/text-to-image`（size=1080*1920，约0.33元/张）。taskId → async_job_submit。
3. Blender 无头 CLI（-P 铁律）：skin modifier 骨架人体 + loft 环截面服装（arc 参数做敞开前襟）+ 程序化 Noise/Voronoi PBR 织物 + 三点暖光 + 85mm 相机。
4. RH 背景图做 emissive/diffuse 背景板（plane 9:16 比例），地面另建 plane 承接阴影。
5. Cycles 96-128 采样 1080x1920 约 4-6 分钟/帧（CPU）。渲染后必须 multimodal_upload 视觉评审再交付。

## 实测结论（质感上限）
- 程序化人体+程序化服装：评审 45→55/100，硬上限约 60。低模人偶感是最大短板，大衣毛呢绒感不可见。
- 要 80+ 分：换真实人体资产（MakeHuman/扫描级）+ 布料模拟 + 真实面料贴图（天级工作量）；或转 AI 试穿+图生视频混合路线（照片级更快）。
- three.js 出视频画质低于 Blender 直渲；其价值在网页交互展示，建议双交付。

## 坑
- RH 模型选择菜单（image-models.md 5模型）里 Nano Banana 系 CN 节点可能下线，先小任务探路再批量。
- loft 服装 arc=(25,335) 前开襟时 n-1 段不闭合；solidify 给厚度。
- AgX view transform 下暖光要加 energy（key 620W 级）否则偏灰。
