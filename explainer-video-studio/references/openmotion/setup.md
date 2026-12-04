# OpenMotion 安装与启动（Windows 实测 2026-11-27）

上游仓库有 4 处缺失/不兼容，直接 `npm install && npm run dev` 会失败。以下为验证过的完整流程。

## 1. 克隆与依赖

```powershell
git clone --depth 1 https://github.com/Yuan-ManX/open-motion.git <OPENMOTION_HOME>
cd <OPENMOTION_HOME>
npm install --no-audit --no-fund --ignore-scripts --no-bin-links
```

关键点（缺一即失败）：
- `--ignore-scripts`：ffmpeg-static / puppeteer-core 的 postinstall 下载在国内网络会挂死（>10min），跳过后服务照常起（health 里 ffmpeg 用系统 PATH 的也行）。
- `--no-bin-links`：npm 对 workspace bin（`@openmotion/server` → `bin/mcp-stdio.ts`）做 lstat 在部分 Windows 环境报 `UNKNOWN errno -4094`。加此参数绕开。
- 若之前安装中断：先杀掉残留 node 进程（`Get-CimInstance Win32_Process -Filter "Name='node.exe'"` 找 `install.js`/npm），再 `cmd /c "rmdir /s /q node_modules"` 清干净重装。
- Node 要求 >=22.5（node:sqlite）。本机 `D:\DesktopAgent\runtime\node\node.exe` v24 可用。

## 2. 上游缺失文件补丁（4 处）

### 2.1 `open-motion/bin/mcp-stdio.ts`（package.json 声明了 bin 但文件不存在）

```ts
import { createMcpServer } from "../src/mcp/server.js";
import { startStdio } from "../src/mcp/transport-stdio.js";
const server = createMcpServer();
await startStdio(server);
```

### 2.2 `open-motion/src/server/routes/batch.ts`（app.ts import 但文件不存在）

最小实现：`Router({mergeParams:true})`，PATCH `/`（updates: [{componentId, patch}] → `batchUpdateComponents(req.params.id, updates)`）、DELETE `/`（componentIds → `batchDeleteProjectComponents`），`export default batchRouter`。参照 `routes/components.ts` 的 /batch 端点写法，从 `../services/componentService.js` 导入两个函数。

### 2.3 `open-motion/src/motion/templates/crystalCascade.ts`（templates/index.ts import 但文件不存在）

按 `helper.ts` 的 `TemplateDef`/`draft`/`kf` 写一个 `crystalCascadeTemplate`（id: `tpl-crystal-cascade`, category: entrance）。参照同目录 `crystalShard.ts` 结构即可，内容任意合法动效。

### 2.4 `open-motion/tsconfig.json` 加 paths（tsx 运行时解析 @openmotion/shared）

shared 包 package.json exports 指向 `./index.js` 但源码只有 `.ts`，tsx 直跑报 ERR_MODULE_NOT_FOUND。在 compilerOptions 加：

```json
"baseUrl": ".",
"paths": {
  "@openmotion/shared": ["./src/shared/index.ts"],
  "@openmotion/shared/*": ["./src/shared/*"]
}
```

> 通用排查法：扫描 src 下全部相对 import 找缺失模块（参考脚本 `data/workspaces/cc9812b469e44f9dbd90077e949870d7/scripts/scan_missing_imports.py`，取用前 Test-Path；核心思路：正则 `from ['"](\.[^'"]+)['"]`，检查 .js→.ts / index.ts 候选是否存在，丢失可按此思路重写）。上游更新后可能还有新缺失，同法补齐。

## 3. 启动与探活

```powershell
cd <OPENMOTION_HOME>/open-motion
$env:PORT='7010'   # 默认 7000
Start-Process -FilePath "D:\DesktopAgent\runtime\node\node.exe" `
  -ArgumentList "../node_modules/tsx/dist/cli.mjs","src/index.ts" `
  -RedirectStandardOutput "$env:TEMP\om-server.log" -RedirectStandardError "$env:TEMP\om-server-err.log"
Start-Sleep 12
Invoke-RestMethod http://localhost:7010/api/health
```

注意：tsx 在**根** node_modules（workspace hoist），子包里没有；路径必须 `../node_modules/tsx/dist/cli.mjs`。

health 返回 `{status:"ok", db:true, provider:..., puppeteer:false, ffmpeg:true}` 即成功。LLM key 自动从环境变量取（DEEPSEEK_API_KEY 等），无 key 则 mock，工具 API 不受影响。

Web UI（可选）：另开 `npm -w @openmotion/web run dev`（Vite，需先补 web 侧同样的 tsconfig paths 若报错）。纯 Agent 用 HTTP/MCP 即可，不必起 UI。

## 4. MP4 导出（可选，默认不可用）

`export_video` 需要 puppeteer-core + Chrome + ffmpeg：
1. `npm install puppeteer-core --no-save`（已有）；设 `PUPPETEER_EXECUTABLE_PATH` 指向本机 Chrome/Edge msedge.exe。
2. ffmpeg：系统 PATH 有 ffmpeg 即可（health ffmpeg:true）。
3. 重启服务后 health puppeteer:true → `POST /api/projects/:id/export/video` → 202 jobId → `GET /api/exports/jobs/:jobId` 轮询到 done，产物在 data/exports。

未装 puppeteer 时用 `export_html_composition`（seek HTML）交给 Remotion 渲染，效果等价且帧精确。

## 5. 实例记录（历史快照，用前必探活）

- 最近记录（2026-11-28 重装）：`D:\DesktopAgent\data\workspaces\765982be2b4f434fa33299e14d6acf09\repo\open-motion`，PORT=7010；冒烟项目 `p_mwzsz0nnaz9zzsq2`。**2026-11-30 复核该 workspace 已不存在**——实例随 workspace 清理消失属常态，使用前 Test-Path + /api/health 探活，不在即按本篇重装（GitHub 直连 TLS 失败走 playbook `openmotion-reinstall-proxy`）。
- 首装实例（2026-11-27）：`…\cc9812b469e44f9dbd90077e949870d7\repo\open-motion`——源码已被清理，可能残留 node_modules；残留时可走 reinstall-proxy 的「保留 node_modules 只 fetch 源码」流程。
- 冒烟基线：health OK；141 模板；MCP `set_template` OK；`export_html_composition` 含 `window.__om.seek`（当前版收帧号）。
