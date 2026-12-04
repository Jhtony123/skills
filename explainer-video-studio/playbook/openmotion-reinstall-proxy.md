---
title: OpenMotion 重装：GitHub 直连 TLS 失败走代理 fetch（保留 node_modules）
tags: [openmotion, reinstall, windows, proxy, github-tls]
updated: 2026-11-28T02:40:39Z
---

# OpenMotion 重装实证（2026-11-28，Windows）

场景：实例被清理需重装；`git clone https://github.com/...` 直连报 TLS `unexpected eof`（本机 GitHub 直连不通）。

## 验证过的流程
1. 本机代理 127.0.0.1:7897（`Test-NetConnection` 先探活）。
2. 若首次 clone 已成功但源码文件后来丢失（只剩 node_modules/package-lock）：不必重装依赖，直接在该目录 `git init` → `git remote add origin <url>` → `git -c http.proxy=http://127.0.0.1:7897 fetch --depth 1 origin main` → `git checkout -f -B main FETCH_HEAD`。node_modules 完整保留。
3. 全新安装则 `git -c http.proxy=http://127.0.0.1:7897 clone --depth 1 <url>`，再按 setup.md `npm install --no-audit --no-fund --ignore-scripts --no-bin-links`（约 9 分钟，382 包）。
4. 4 处补丁照 setup.md：bin/mcp-stdio.ts、routes/batch.ts（default export，挂 /api/projects/:id/batch）、templates/crystalCascade.ts（参照 crystalShard.ts）、tsconfig paths。补丁前用「扫描 src 全部相对 import」脚本确认缺失清单，上游更新后缺失项可能变化。
5. 启动：cd open-motion 子包；PORT=7010；node ../node_modules/tsx/dist/cli.mjs src/index.ts（Start-Process 后台）。
6. 冒烟：/api/health（db/ffmpeg true）；/api/templates=141；POST /api/mcp tools/list（Accept 含 text/event-stream）；REST POST /api/projects 建项目 → MCP set_template(tpl-crystal-cascade) → export_html_composition 含 __om.seek。

## 当次实例（2026-11-28 历史快照）
- 路径：D:\DesktopAgent\data\workspaces\765982be2b4f434fa33299e14d6acf09\repo\open-motion，PORT=7010。**2026-11-30 复核该 workspace 已被清理**——本篇是重装流程而非实例清单，下次重装落在当次会话 workspace 即可，勿把此路径当现行实例。
- 冒烟项目：p_mwzsz0nnaz9zzsq2（smoke-test-reinstall）。

## 坑
- Bash 里 `cd repo/open-motion` 后 shell 工作目录会停留，后续相对路径全部失效——每条命令先 Set-Location 工作区根。
- 启动+Start-Sleep+探活塞一条 Bash 可能超 120s 软预算被杀，但 Start-Process 的服务进程不受影响；下一条单独探活即可。
- puppeteer:false 属预期（未装 Chrome 驱动），走 seek-HTML → Remotion 路线等价。
