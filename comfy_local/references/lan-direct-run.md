# 局域网直连出图（comfy run --host，绕过 MCP；2026-12-06 实证 SSOT）

> 适用：comfy-mcp 宿主连接失败、或只需提交/取图不需要 MCP 交互时，用 comfy-cli 直连远程 ComfyUI 出片。
> 实证环境：客户端 Windows（本机无 ComfyUI）→ 服务端 `http://<服务端局域网IP>:8188`（RTX 3090 24GB，ComfyUI 0.47.0，5234 节点类）。首测 MOSS 文生图 1024×1024，84.3s 完成（含首次模型加载），零 API 费。

## 0. 背景：MCP 宿主连接失败时的降级通道

- 症状：sidecar 启用 comfy-mcp 后同秒「Connection closed」；**完全相同的 command/env/cwd 手动 stdio 握手（原生/AgentScope/Proactor 三种路径）全部成功**。重启宿主无效 → 判定为宿主 spawn 路径问题（疑似 Job Object/anyio 层），不是配置问题。
- 纪律：不在宿主内部硬撞；改走本文件的 comfy-cli 直连通道，出图不受影响。MCP 问题另行排查。
- comfy-cli 位置（客户端）：`<DesktopAgent安装目录>\mcp\user\comfy-mcp\.venv\Scripts\comfy.exe`（随 comfy-mcp pip 安装，1.29.0）。

## 1. 直连命令

```powershell
# 提交并等待（--host/--port 显式指向服务端；run/job 类动词不受 nodes 检索类的 SSRF 护栏限制）
comfy --json run --workflow <绝对路径.json> --host <服务端局域网IP> --port 8188 --wait --timeout 600
```

- env 设 `COMFYUI_URL=http://<服务端局域网IP>:8188`（run 以 --host/--port 为准）。
- 成功 envelope：`data.status=completed` + `prompt_id` + `outputs`（服务端 /view URL 列表）+ `elapsed_seconds`。
- 长任务（视频）：去掉 --wait 拿 prompt_id，再 `comfy job status/error/wait --host ... --port ...`。
- **取图**：outputs 是服务端 URL，用 urllib/Invoke-WebRequest 下载到本地 `output/images/`，再 share_deliverable。
- `nodes/search_models` 等检索类动词对远程 host 有护栏（--where cloud 会打到 cloud.comfy.org 要鉴权）；**远程检索直接 HTTP GET `<base>/object_info`**（活的节点 schema+模型 combo 列表，一次拿全）。

## 2. 服务端模型清单（2026-12-06 object_info 实测）

| 用途 | 模型/节点 |
|---|---|
| MOSS 文生图 | UNET `moss\moss_image_sft_bf16.safetensors`（另有 base_bf16）+ CLIP `moss\Qwen3.5_9B_..._int8_convrot_gptq_bf16norms.safetensors`（CLIPLoader **type=moss_image**）+ VAE `moss\flux2-vae.safetensors` |
| MOSS 辅助节点 | ModelMergeMOSSImage / MOSSMergePreset / MOSSImageLayoutPrompt / MossImagePromptBuilderKJ / TextEncodeMOSSImageEdit |
| MiniMax H3 图 | UNET `minimax_image\minimax_h3_image_pruned_int8_convrot` + qwen3vl-32b CLIP（type=minimax）+ H3 image VAE；turbo 4/8step LoRA |
| H3 视频 | MiniMaxH3ImageToVideo / ReferenceToVideo + ref2va UNET + video VAE |
| 本地音乐 | MiniMaxMusic3TextEncode + EmptyMiniMaxMusic3LatentAudio（Music 3 本地可跑） |
| Qwen-Image 2.1 | turbo int8 UNET + qwen3vl_8b CLIP（type=qwen_image）+ 一致性/换脸 LoRA |

⚠️ CheckpointLoaderSimple 只有 sam3.1（非生图 checkpoint）——**这些模型全走 UNETLoader+CLIPLoader+VAELoader 分体加载**，别用 checkpoint 一体管线。

## 3. MOSS 文生图工作流模板（已验证）

模板文件：`references/workflows/moss_t2i_v1.json`（13 节点，API 格式）。接线：

```
UNETLoader(moss sft) ─┐
CLIPLoader(moss_image) ─→ CLIPTextEncode ×2（正/负）─→ CFGGuider(cfg=4.0)
VAELoader(flux2-vae) ──────────────────────────────────────┐        │
EmptyFlux2LatentImage(1024²) ─┐                            │        ↓
Flux2Scheduler(steps=20,w,h) ─┼→ SamplerCustomAdvanced → VAEDecode → SaveImage
RandomNoise(seed) + KSamplerSelect(euler) ─┘
```

- MOSS 走 **flux2 系管线**：EmptyFlux2LatentImage + Flux2Scheduler（steps/width/height）+ SamplerCustomAdvanced；不用 KSampler/EmptyLatentImage。
- 改提示词/尺寸/seed 即可复用；9:16 竖幅改 width/height（EmptyFlux2LatentImage 与 Flux2Scheduler 两处同步改）。
- 提交前校验：对 object_info 逐节点查 class 存在、必填齐全、链接类型匹配、combo 值合法（本模板已全过）。

## 4. 坑

1. **CLIPLoader type 必须匹配模型族**：moss→`moss_image`，H3→`minimax`，Qwen→`qwen_image`；选错加载即报错。
2. 首次加载大模型（9B 文本编码器+bf16 UNET）耗时计入 elapsed；第二次起有缓存会快很多。
3. run --wait 超时≠失败：拿 prompt_id 走 job wait/status 续查，别盲目重提交。
4. 客户端 comfy-cli 的 default workspace 指向本机不存在的目录——run 用 --host/--port 显式覆盖即可，无需本机装 ComfyUI。
5. 服务端单 GPU 排队执行；OOM 表现为连接丢失，需服务端本机看日志（客户端 get_logs 管不到服务端）。