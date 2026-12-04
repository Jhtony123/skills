---
title: 代理环境下 Remotion 项目脚手架（create-video 不认 HTTP_PROXY 的等价路径）
tags: [remotion, create-video, proxy, windows, scaffold]
updated: 2026-11-24T03:49:07Z
---

# 实证（2026-11-24，本机代理 127.0.0.1:7897）

## 坑
`npx create-video@latest --yes --blank ...` 内部用 Node 原生 https 拉 GitHub 模板，**不认 HTTP_PROXY/HTTPS_PROXY 环境变量**，代理开着也报 `Error: read ECONNRESET / Error with template cloning`。git 命令行则认环境变量。

## 等价路径（已跑通）
1. 给 git 配 GitHub 专用代理（不污染其他 host）：
   `git config --global http.https://github.com.proxy http://127.0.0.1:7897`
2. 空白模板真名是 **template-empty**（不是 template-blank）：
   `git clone --depth 1 https://github.com/remotion-dev/template-empty.git remotion-demo`
3. `cd remotion-demo && npm install --proxy=http://127.0.0.1:7897 --https-proxy=http://127.0.0.1:7897`（337 包，约 1 分钟）
4. `npx remotion compositions` 探活；首次自动从 remotion.media 下载 Chrome Headless Shell（131MB，该域名直连可达，无需代理）。
5. `npx remotion render MyComp out/demo.mp4` 端到端验证（60 帧 1280x720 成功）。

## 其他
- 官方模板清单可经 api.github.com 搜索 `template in:name user:remotion-dev`（helloworld/three/still/tiktok/audiogram/tailwind 等 20+）。
- 预览：`npm run dev`（remotion studio）。
- 本机已就绪：Node v24.15 / npm 11.12 / git 2.56；实证项目 workspace `remotion-demo/`。
