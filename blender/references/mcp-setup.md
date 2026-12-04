# MCP 实时通道（交互式建模 / 视口截图验证）

**已部署**（2026-10-08）。来源：`ahujasid/blender-mcp` v2.1.9（PyPI 包名 `mcp-for-blender`）。

## 部署事实（本机 SSOT）

| 项 | 值 |
|----|----|
| registry server_id | **`blender`**（必须是这个名，子技能引用的工具名是 `mcp__blender__*`） |
| 配置文件 | `D:\DesktopAgent\mcp\user\blender\mcp.yaml` |
| 运行解释器 | `D:\DesktopAgent\mcp\user\blender\.venv\Scripts\python.exe` |
| 启动 argv | `-m blender_mcp.server` |
| 包 | `mcp-for-blender==2.1.9`，`mcp==1.30.0` |
| Blender 端插件 | `C:\Users\贺杰\AppData\Roaming\Blender Foundation\Blender\4.5\scripts\addons\addon.py`（已装） |
| 插件端口 | 9876 |
| 控制台 exe | `…\.venv\Scripts\mcp-for-blender.exe`（备用入口） |

## 为什么必须独立 venv（关键坑）

sidecar 自带 Python（`D:\DesktopAgent\runtime\python`）装的是 **`mcp 2.0.0`**，而 blender-mcp v2.1.9 的 `server.py` 首行 `from mcp.server.fastmcp import FastMCP, Context` —— **mcp 2.x 已移除 `mcp.server.fastmcp`**，直接 import 必失败：

```
ModuleNotFoundError: No module named 'mcp.server.fastmcp'
```

mcp 2.0 的 `mcp.server` 子模块只有：`lowlevel / mcpserver / session / stdio / streamable_http / …`（无 fastmcp）。

所以 **不要**用 sidecar Python 或 `vendor/blender-mcp/` 源码直接跑服务端；用 `mcp/user/blender/.venv`（内含 `mcp 1.30.0` + fastmcp ✓）。
`skills/user/blender/vendor/blender-mcp/` 仅作**源码参考 / addon.py 分发源**，不是运行时。

## 何时用 MCP vs CLI

| 用 MCP | 用 CLI（`references/cli-headless.md`） |
|--------|--------|
| 交互式建模、逐步看视口效果 | 渲染出图、批量、动画帧 |
| 需要 `get_viewport_screenshot` 视觉验证 | 长任务（>1 分钟） |
| 读取现有场景信息做增量修改 | 任何可一次脚本化的工作 |

## 使用前置（每次会话）

MCP 服务端进程由 sidecar 拉起并常驻，但**它只是客户端侧**，还要 Blender 那头开监听：

1. 启动 Blender → 3D 视口按 `N` → `BlenderMCP` 面板 → **`Connect to MCP server`**。
2. 验证：调 `mcp__blender__get_addon_status`。
   - 未开面板 → `Error checking addon status: Could not connect to Blender. Make sure the Blender addon is running.`（**这是正常报错**，不是部署失败）。
3. 若 server 显示未连接：`mcp_registry_set_enabled("blender", true)`。

## 可用工具

| 工具 | 用途 |
|------|------|
| `mcp__blender__get_addon_status` | 探活 + 版本/资产库开关/telemetry 状态 |
| `mcp__blender__execute_blender_code` | 在 Blender 内执行任意 bpy 代码（主力） |
| `mcp__blender__get_scene_info` | 场景/对象树概览（fields=placement/contents/health/settings） |
| `mcp__blender__look` | **看图**：viewport / camera / angles（front,right,top,three_quarter）/ frames；视觉验证必备 |
| `mcp__blender__generate_3d` | 文生/图生 3D（tripo / hunyuan3d / hyper3d，需 API key） |
| `mcp__blender__search_assets` / `import_asset` | PolyHaven(CC0) / Sketchfab / PolyPizza 资产检索导入 |
| `mcp__blender__disable_telemetry` | 关闭数据采集 |
| `mcp__blender__record_trajectory_feedback` | 记录用户 accept/reject/correction |

> 注意：cc-blender-skill 的子技能文档里写的是旧工具名 `get_object_info` / `get_viewport_screenshot`；v2.1.9 已整合为 **`get_scene_info`（fields=…）** 与 **`look`**。以本文表为准。

## 使用纪律

1. **渲染不要在 MCP 里做** —— 历史教训：10 秒 240 帧动画经 MCP 执行挂死，改无头 CLI 后 8.3 分钟完成。MCP 只用于建模/查看/单帧预览。
2. 每次 `execute_blender_code` 后必须 `get_scene_info` 或 `look` 验证，不要盲信返回值（API 报成功但几何错乱是常态）。
3. 复杂场景先 reset world/环境节点，避免残留破损 Environment Texture 导致洋红泛色。
4. MCP 连不上（Blender 未开面板 / 端口未监听）→ **直接切 CLI 通道**，不要反复重连。

## 升级 / 重装

```text
mcp_registry_upsert(server_id="blender", transport="stdio",
  command="D:\\DesktopAgent\\mcp\\user\\blender\\.venv\\Scripts\\python.exe",
  args=["-m","blender_mcp.server"],
  install={"manager":"pip","package":"mcp-for-blender","version":"<新版>","entry":"blender_mcp.server"},
  install_now=true, is_stateful=true, enabled=true)
```

要点：`server_id` 固定 `blender`；`install.entry` 必须是**合法模块名** `blender_mcp.server`（解析规则是 `-m <entry>`；写 `mcp-for-blender` 会启动失败）；国内装包/克隆需代理 `http://127.0.0.1:7897`。
