---
title: 高斯泼溅单元：来源提炼与整合记录
tags: [gaussian-splatting, 3dgs, blender-5.3, feishu-public-doc, product-video]
updated: 2026-12-02T10:04:14Z
---

# 高斯泼溅（3DGS）单元整合记录

## 成果
- 新子技能 `skills/gaussian-splatting/`（SKILL.md + references/lighting-and-camera.md + references/source-and-packs.md + assets/ 三个 CC0 原版文件）。
- 伞形 `skills/user/blender/SKILL.md` 已加路由段「高斯泼溅单元」与 description 触发词（高斯泼溅/3DGS/splat）。
- 验证方式：`skill_find load blender ref=gaussian-splatting/SKILL.md` 可正常加载。

## 来源
- 公开飞书文档（无需登录）：https://jis9vinf2br.feishu.cn/docx/WbIrdZZMMoqa7vxSOWKcNmENnCc （B站 up 主 小天fotos）。
- 抓取技巧：requests 直取只有壳；playwright 打开后滚动 `.bear-web-x-container`，逐屏收集 `[data-block-id]` innerText（约 14.5k 字全文）。lark-cli 路径会撞过期登录态，公开文档直接走浏览器更快。
- 用户提供 product-studio-lighting-v1.zip（四套灯位脚本），已原样内置 assets/。另两个包（product-splat-studio-v2 / light-gallery-v1）未下载，SHA-256 与用途记录在 references/source-and-packs.md。

## 关键坑
1. **版本门禁**：原生 GAUSSIAN_SPLAT 仅 Blender 5.3；studio_shots.py 硬校验 (5,3)。2026-12-02 已升级本机为 `D:\Blender\blender-5.3.0-windows-x64\blender.exe`（南大镜像下载，SHA-256 对官方值校验通过；无头验证 pointcloud type 枚举含 GAUSSIAN_SPLAT、Cycles 可用）。4.5.14 目录已入回收站，用户 PATH 已改指 5.3。勿改脚本绕过版本检查。安装经验：download.blender.org 有 Cloudflare 403，清华/中科大镜像对大文件 403，阿里镜像限速 ~20KB/s，**南大镜像 mirror.nju.edu.cn 实测 ~9MB/s 最快**；大文件下载写可续传脚本（Range 断点 + sha256），别用单条 python -c 硬扛预算。
2. **sidecar 铁律**：调 Blender 用 `-P` 不用 `--python`（token 会被误改写）；`--python-exit-code 37` 可保留。原文档命令是 bash 风格，本机要转 pwsh。
3. studio_shots.py 建场会删除源工程原有场景 → 必须输出到新 .blend 路径。
4. 重打光核心 = radiance Attribute → Emission∥Diffuse → Mix（fac 0.25–0.45 起步）；验收必须同机位同曝光开关灯 A/B，亮度只变墙地=没照到产品。

## 复用入口
用户再提高斯泼溅/splat 产品视频 → skill_find load blender gaussian-splatting/SKILL.md，按五阶段流水线执行。
