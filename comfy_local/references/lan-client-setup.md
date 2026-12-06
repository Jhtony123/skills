# 局域网客户端配置（其他 PC 的 Desktop Agent 对接本机 ComfyUI）

> 独立参考单元。适用场景：本机（RTX 3090 这台）作为 ComfyUI 算力服务端，局域网内其他安装了 Desktop Agent 的 PC 作为客户端远程出图/出视频。
> 本文事实已于 2026-12-06 实测核验（服务端配置完成、LAN API 连通验证通过）。

## 1. 服务端事实（本机，已配置完成）

| 项 | 值 |
|---|---|
| 局域网地址 | `http://<服务端局域网IP>:8188`（以太网，/24，DHCP 分配） |
| 监听 | `0.0.0.0:8188`（`--listen 0.0.0.0` 已写入启动脚本） |
| 启动脚本 | `<ComfyUI安装根目录>\run_nvidia_gpu.bat` 与 `run_nvidia_gpu_fast_fp16_accumulation.bat` 均含 `--listen 0.0.0.0` |
| 防火墙 | 入站规则「ComfyUI LAN 8188」：TCP 8188，仅 `LocalSubnet`，Profile=Private/Domain |
| ComfyUI 版本 | 0.47.0（Python 3.13，便携版） |
| 鉴权 | **无**。API 对局域网内所有设备开放，仅限可信内网 |

注意：
- IP 是 DHCP 分配，建议在路由器做 IP 保留；IP 变更后所有客户端需同步改 `COMFYUI_URL`。
- 服务启停仍在本机：双击启动脚本或本机 agent 操作。冷启动加载 custom_nodes 约需 2~4 分钟，客户端连不上先确认服务端是否还在启动中。
- 不要把 8188 做端口映射暴露到公网；如需公网访问，走反向代理 + Basic Auth 或 SSH 隧道，须用户明确同意。

## 2. 客户端配置步骤（在其他 PC 上执行）

### 2.1 前置检查
在客户端 PC 浏览器打开 `http://<服务端局域网IP>:8188`：
- 能打开 ComfyUI 界面 → 网络通，继续。
- 打不开 → 依次排查：服务端 ComfyUI 是否在跑（本机 `Get-NetTCPConnection -LocalPort 8188 -State Listen` 应显示 `0.0.0.0`）；服务端防火墙规则是否存在且网络 Profile 为 Private；两台机是否同一子网；服务端 IP 是否已变。

### 2.2 注册 comfy-mcp 用户 MCP
客户端 Desktop Agent 需有 `comfy-mcp`（Comfy-Org/comfy-mcp，stdio）用户 MCP，与本机同款；区别只在环境变量把服务地址指向本机 LAN IP：

```json
{
  "comfy-mcp": {
    "env": {
      "COMFYUI_URL": "http://<服务端局域网IP>:8188"
    }
  }
}
```

- 客户端 agent 内操作：activate `mcps` → `mcp_registry_set` 更新 comfy-mcp 的 env（或让用户在 MCP 设置界面改 `COMFYUI_URL`）。
- 不需要在客户端安装 ComfyUI 本体或模型；但 comfy-mcp 依赖 comfy-cli，客户端需有 comfy-cli 运行环境（随 comfy-mcp 部署方式自带/安装）。

### 2.3 验证
客户端 agent 依次调：
1. `mcp__comfy-mcp__server_info` — 应读到**服务端**的 GPU（RTX 3090）与 workspace 路径（F 盘），以此确认连的是远程而非本地。
2. `mcp__comfy-mcp__system_stats` — 看 `vram_free`。
3. 跑一个小模板（如 SD1.5 文生图 512x512）→ `fetch_outputs` 取回，确认全链路。

## 3. 远程模式的能力边界（客户端 agent 必读）

**可用（走 HTTP，天然远程）**：
- `search_templates` / `get_template` / `fetch_template` / `run_template` / `run_workflow` / `vary_workflow`
- `validate_workflow` / `list_workflow_slots` / `set_workflow_slot`
- `job(status|error|wait|watch)` / `fetch_outputs`（输出经 HTTP 复制到客户端本地）
- `nodes(search|get|list|...)` / `search_models` — 读的是**服务端**活的 object_info 与模型目录
- `system_stats` / `free_memory`

**不可用 / 语义变化（管的是客户端自己的机器）**：
- `launch_comfyui` / `stop_comfyui` / `restart_comfyui` / `get_logs` — 管理的是客户端本地 comfy-cli 记录，**管不到服务端进程与日志**。服务端启停/看日志要在服务端本机做（日志：`<ComfyUI安装根目录>\ComfyUI\user\comfyui.log`）。
- `install_node` / `download_model` — 装到的是客户端本地安装；服务端缺节点/模型需服务端本机处理。`workflow_deps` 的校验结果对远程服务端**仅供参考**。
- `upload_file` — 路径必须客户端本机存在，内容经 API 上传到服务端；img2img/inpaint 素材先上传再引用返回的文件名，**不能**把服务端 F 盘路径当本地路径用。
- 工作流 JSON 里引用的模型/节点是否可用，以远程 `nodes` / `search_models` 查询结果为准，不是客户端目录。

**并发与显存**：
- 服务端单 GPU（3090 24GB），多台客户端同时提交会**排队**执行，不并行。
- OOM 表现为连接丢失/超时；客户端无法 `get_logs`，应联系服务端排查后再重跑。

## 4. 快速核对清单

- [ ] 服务端：8188 监听 `0.0.0.0`（不是 127.0.0.1）
- [ ] 服务端：防火墙「ComfyUI LAN 8188」Enabled，网络 Profile=Private
- [ ] 客户端：浏览器能开 `http://<服务端局域网IP>:8188`
- [ ] 客户端：comfy-mcp env `COMFYUI_URL=http://<服务端局域网IP>:8188`
- [ ] 客户端：`server_info` 返回 RTX 3090（证明连的是服务端）
- [ ] 小模板试跑 + `fetch_outputs` 成功
- [ ] 路由器已做 IP 保留（建议项）
