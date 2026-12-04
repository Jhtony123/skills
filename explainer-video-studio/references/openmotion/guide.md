# OpenMotion — AI 原生动效运行时（配合 Remotion 出片）

> 本文件是 explainer-video-studio 的 OpenMotion 单元（原 open-motion 技能并入，非独立可安装技能）。
> 开源地址：https://github.com/Yuan-ManX/open-motion （MIT）

## 是什么

- **动效运行时**，不是设计工具：Express + SQLite(node:sqlite) + Web UI(React/Vite)，动效以 MotionSpec（JSON）存活，可对话修改、检查点回滚、FTS5 全文检索。
- **492 个 Agent 工具**（模板/关键帧/缓动/弹簧/节拍量化/变体引擎/Motion DNA/风格迁移/评审/自愈/合成…），全部经 REST 与 MCP 暴露。
- **141 个动效模板**（entrance/exit/emphasis/transition/load 五类）。
- **导出**：standalone HTML、`export_html_composition`（带 `window.__om.seek` 帧精确 seek 协议）、React 组件、CSS @keyframes、JSON spec、Lottie、MP4/GIF/WebM（需 puppeteer+ffmpeg）。

## 与 Remotion 的配合（核心价值）

详见 `references/openmotion/remotion-bridge.md`。三条路线：

1. **seek-HTML → Remotion `<IFrame>`**：`export_html_composition` 产出的 HTML 内建 `window.__om.seek()`，在 Remotion 组件里用 `useCurrentFrame()` 逐帧驱动 iframe → 帧精确、可 `npx remotion render` 出片。**首选**。⚠️ **seek 单位以导出物为准**：当前版收**帧号**（HTML 内有 `__om.totalFrames`；后室 2026-11-28 实证），旧文档写 timeMs 已过时。另：导出 HTML 的 keyframes 若出现无引号的 `letter-spacing` 键值会 JS 崩溃，需正则修复（见 playbook video-route-local-h3）。
2. **React/CSS 导出 → Remotion 组件**：`export_react`/`export_css` 产物是纯 CSS 动画，需改造为 `interpolate()`/frame 驱动才能帧精确（CSS 动画在 Remotion 渲染时不可 seek，直接嵌入会只播实时速度）。
3. **MP4 素材 → Remotion `<OffthreadVideo>`**：OpenMotion 直接出 MP4 动效素材，Remotion 只做剪辑合成（需装 puppeteer-core + Chrome）。

分工建议：OpenMotion 负责**单场景动效设计与打磨**（对话调缓动/节拍/DNA 评审），Remotion 负责**多场景时间线、TTS 音轨、批量渲染**（沿用本包相关 playbook）。

## 快速使用

```powershell
# 1. 起服务（默认 PORT=7000；实例位置见下节，先探活）
cd <OPENMOTION_HOME>/open-motion
node ../node_modules/tsx/dist/cli.mjs src/index.ts   # 后台 Start-Process

# 2. 探活
Invoke-RestMethod http://localhost:7000/api/health

# 3. MCP 工具调用（无状态 Streamable HTTP，POST /api/mcp）
#    Headers 必须: Accept: application/json, text/event-stream
$body = '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"set_template","arguments":{"projectId":"<pid>","templateId":"tpl-crystal-cascade"}}}'
Invoke-RestMethod -Method Post -Uri http://localhost:7000/api/mcp -ContentType 'application/json' -Headers @{Accept='application/json, text/event-stream'} -Body $body
```

- 建项目：`POST /api/projects {"name":"..."}` → 返回 id（MCP 工具默认取第一个项目）。
- 模板列表：`GET /api/templates`；导出：`GET /api/projects/:id/export/{css|json|react|lottie}`、`POST .../export/html`、`POST .../export/video`（202+jobId，`GET /api/exports/jobs/:jobId` 轮询）。
- LLM：自动读环境变量（OPENAI/DEEPSEEK/QWEN/ANTHROPIC… key），无 key 时 mock 模式仍可全程用工具 API。

## 实例定位（历史快照，用前必探活）

- **没有永久现行实例**——实例随会话 workspace 清理而消失。最近一次冒烟记录（2026-11-28）：`D:\DesktopAgent\data\workspaces\765982be2b4f434fa33299e14d6acf09\repo\open-motion`，PORT=7010；**该 workspace 可能已被清理**（2026-11-30 复核实测已不存在）。
- 使用顺序：① `Test-Path <实例路径>` + `Invoke-RestMethod http://localhost:<PORT>/api/health`；② 不在 → 按 `references/openmotion/setup.md` 重装（含 4 个上游缺失补丁），GitHub 直连 TLS 失败走 `playbook/openmotion-reinstall-proxy.md`；③ 重装后冒烟基线：health OK / 141 模板 / MCP set_template OK / export_html_composition 含 seek 协议。
- MCP `openmotion` 注册状态以当次会话环境为准（off≠missing，需 activate/探活），不要假设已注册。
- `export_video` 默认不可用（puppeteer 未装）；需要 MP4 时按 setup.md 补装，或走 seek-HTML → Remotion 等价路线。

## 纪律

- 先 `GET /api/health` 探活再起任务；服务不在就按 setup.md 启动/重装。
- MCP 响应是 SSE 包裹的 JSON（`event: message\ndata: {...}`），解析时取 `data:` 行。
- 工具全名单与参数 schema 在 `<repo>/open-motion/src/shared/tools.ts`（TOOL_INPUT_SCHEMAS / TOOL_DESCRIPTIONS），按需 Grep，不要整读（4500+ 行）。
- 修改动效前 `get_motion_spec` 先看现状；批量改组件用 `batch_update`。
- 输出交付物放 `output/videos|files/`，不要落在 repo 内。