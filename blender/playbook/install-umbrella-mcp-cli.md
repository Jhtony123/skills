---
title: Blender 伞形技能（MCP + 无头 CLI）重建/升级流程
tags: [blender, skill-install, umbrella, cli_contract, mcp, windows]
updated: 2026-10-08T09:23:22Z
---

# Blender 伞形技能重建 / 升级（含 MCP 注册）

## 上游源（唯一两个，均 MIT）

| 源 | 仓库 | 提供 |
|----|------|------|
| MCP 服务端 | `ahujasid/blender-mcp`（PyPI 现名 `mcp-for-blender`，v2.1.9） | `src/blender_mcp/`、Blender 插件 `addon.py`（端口 9876） |
| 子技能 + 知识库 | `RobLe3/cc-blender-skill`（84★） | `plugin/skills/`（30 个子技能）、`knowledge/`（16 域）、`docs/` |

⚠️ `pswanson/cc-blender-skill` **不存在**（404）。正确 owner 是 `RobLe3`——用 GitHub API 搜仓库名确认真实 full_name。

## A. 伞形技能落地

1. 代理克隆（国内直连 GitHub 会 connection reset）：
   ```powershell
   $env:HTTPS_PROXY="http://127.0.0.1:7897"; $env:HTTP_PROXY="http://127.0.0.1:7897"
   cd tmp_clone; git clone --depth 1 https://github.com/ahujasid/blender-mcp.git; cd ..
   cd tmp_clone; git clone --depth 1 https://github.com/RobLe3/cc-blender-skill.git; cd ..
   ```
   Bash 里 **不要** 用 `2>&1`（sidecar 会 strip）；`cd … ; git clone …` 可同行。
2. workspace 内 staging（`tmp_build/blender/`）：`skills/` ← cc 的 `plugin/skills`；`knowledge/` ← cc 的 `knowledge`；`vendor/blender-mcp/` ← mcp 的 `src/blender_mcp` + `addon.py` + `pyproject.toml`（**仅源码参考，非运行时**）；`docs/` ← `BLENDER_BEST_PRACTICES.md` / `BLENDER_INTEGRATION_GUIDE.md`。
3. 若本机已有旧 `text-to-blender` 用户技能：把它的 `references/`（assembly-order、blender-version-compat、common-object-dimensions）与 `evals/` 合并进 `skills/text-to-blender/`，**保留实战校准成果**，再 `uninstall_user_skill` 卸载旧技能避免路由冲突。
4. 写伞形 `SKILL.md`（双通道路由表 + 子技能分层索引 + Windows 铁律）、`cli_contract.yaml`（`resolve.kind: path` → `D:\Blender\blender-4.5.14-windows-x64\blender.exe`，`detect.argv_prefixes: [["blender"]]`，`policy.standalone_only: true`，`job_exempt.markers: ["blender"]`）、`references/cli-headless.md`、`references/mcp-setup.md`、`scripts/blender_headless.py`。
5. `install_user_skill(source="file:<staging 绝对路径>", force=true)` → `validate_user_skill` → `reload_skills`。
6. 冒烟：`Write tmp_build/smoke.py`（打印版本 + `[OK] DONE`）→ `blender --background --factory-startup -P <绝对路径>`。

## B. MCP 注册（**光 vendor 源码不算部署，必须做这步**）

关键前提：sidecar 自带 Python 是 **`mcp 2.0.0`**，而 blender-mcp v2.1.9 的 `server.py` 首行
`from mcp.server.fastmcp import FastMCP, Context` —— mcp 2.x **已移除 `mcp.server.fastmcp`**
（只剩 `lowlevel / mcpserver / session / stdio / streamable_http / …`），直接跑必
`ModuleNotFoundError: No module named 'mcp.server.fastmcp'`。所以必须独立 venv（registry 的 pip installer 会自动建，内含 `mcp 1.30.0`）。

```text
activate mcps
mcp_registry_upsert(
  server_id="blender",                     # ← 必须叫 blender
  transport="stdio",
  command="D:\\DesktopAgent\\mcp\\user\\blender\\.venv\\Scripts\\python.exe",
  args=["-m", "blender_mcp.server"],
  install={"manager":"pip","package":"mcp-for-blender","version":"2.1.9",
           "entry":"blender_mcp.server"},  # ← 必须是合法模块名
  install_now=true, is_stateful=true, enabled=true)
```

三条铁律：
- **`server_id` 固定 `blender`**：30 个子技能引用的工具名是 `mcp__blender__execute_blender_code`，叫 `blender-mcp` 会全部对不上。
- **`install.entry` 必须是模块名 `blender_mcp.server`**：pip 解析规则是 `<venv python> -m <entry>`（见 `agent/mcp_core/user_plugin.py::resolve_user_stdio`），写 `mcp-for-blender` 会启动失败。
- **`command` 别写 `uvx`**：本机没有 uv/uvx。写了也会被 resolver 用 venv python 覆盖，但 yaml 里留着 `uvx` 会误导。

验证：`mcp_registry_list` 看 `connected: true` → 调 `mcp__blender__get_addon_status`。
Blender 没开插件面板时返回 `Could not connect to Blender. Make sure the Blender addon is running.` —— **这是正常报错，不是部署失败**。

Blender 端插件位置（4.5）：`C:\Users\贺杰\AppData\Roaming\Blender Foundation\Blender\4.5\scripts\addons\addon.py`。

工具名版本差异：cc-blender-skill 文档写的是旧名 `get_object_info` / `get_viewport_screenshot`；v2.1.9 已整合为 **`get_scene_info(fields=…)`** 与 **`look(mode=viewport|camera|angles|frames)`**。

## 坑（CLI 侧）

- **`--python` 必失败**：sidecar python-token 替换把 `--python` 改写成宿主解释器路径 → Blender `unknown argument` / `Cannot read file`。一律 `-P`。
- **契约命中后 Bash 必须独立命令**：`blender …` 不可再与 `cd` / `;` / `|` / `>` 组合，会报 `must be a standalone Bash command`。先单独一步写文件，再单独一步跑 blender。
- 冒烟脚本要先 `Write` 落盘，`Set-Content` 与 blender 同一行会被 standalone 规则拒。
- **`pip list` 不能管道**（`Select-String` 会被拒）；查依赖写 `scripts/*.py` 用 `importlib.util.find_spec` / `importlib.metadata.version`，别 `python -m pip list | …`（会被改写成 `-m pip.exe list` 而失败）。
- vendor 里有 `exec()/eval()`（addon.py、safe_mode.py）→ install/validate 会给 security_warnings，**不阻断**（blocked=false），属上游正常设计。
- 长渲染只走 CLI（EEVEE Next 240 帧 32 采样 ≈ 8.3 分钟）；MCP 执行渲染会挂死。
