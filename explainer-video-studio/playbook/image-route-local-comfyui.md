---
title: 口播视频图像路径选型：本机 ComfyUI MOSS 文生图优先（comfy-mcp 实证 + 提示词纪律）
tags: [图像路径, comfyui, moss, comfy-mcp, 口播视频, 文生图, 加速lora, previewimage, 提示词纪律]
updated: 2026-11-28T03:08:04Z
---

# 口播视频配图路径选型（2026-11-28 用户定策 + 两轮实测）

**用户决策：优先使用本机 ComfyUI 出图**（免费、RTX 3090 24G），经 `comfy-mcp` MCP 驱动；文生图指定工作流「YZ金鱼-MOSS-文生图」。云端千问3.0-Pro（0.45元/张）降为备选/补量。

## 路由表
| 场景 | 路径 |
|---|---|
| 默认文生图（按句配图/氛围图/概念插画） | 本机 MOSS 工作流 via comfy-mcp |
| 角色/文物跨镜头一致性 | 本机 ComfyUI（Qwen2.1 一致性 LoRA 等既有工作流） |
| 本机 GPU 被占/需大批量并行 | 千问3.0-Pro（rh CLI，见 remotion-civ-documentary） |
| 抽象数据可视化 | 程序化 canvas/three.js，不出图 |

## MOSS 工作流实证要点（v2：用户已加加速 LoRA + PreviewImage）

> **前置探活（2026-11-30 增）**：下文 F 盘路径为 2026-11-28 核实快照，复核时 F 盘不在盘符列表（可能为可移动盘未挂载）。先 `Test-Path 'F:\ComfyUI_Mie_2026_V9.0_Base_cu130'` + comfy-mcp server_info；盘/服务不在 → 提示用户挂盘启动，或走路由表云端备选（千问3.0-Pro），勿照旧路径硬撞。
- 源文件：`F:\ComfyUI_Mie_2026_V9.0_Base_cu130\ComfyUI\user\default\workflows\个人工作流\moss\YZ金鱼-MOSS-文生图.json`（UI 格式，**用户会改动此文件，每次任务前重新复制最新版**，勿用旧 scratch 副本）。
- v2 结构（23 节点，validate 17 节点全过）：MOSS SFT UNET + 观澜 LoRA + **MOSS-Image-SFT-4-steps 加速 LoRA（节点100）** + Qwen3.5-9B 文本编码 + flux2 VAE；KSampler 已被用户调成 **6 步 / cfg=1**（加速档，勿改回 30/3.5）；输出节点为 **PreviewImage（节点101）**。
- **PreviewImage 取回已验证**：job 输出 URL 为 `type=temp`（ComfyUI_temp_*.png），`fetch_outputs` 照常可下载，无需 SaveImage。注意 temp 文件会被 ComfyUI 重启/清理删除——**生成后必须立即 fetch 落盘到 output/images/**，不能只留 URL。
- 内置 QwenImagePromptOptimizer（GGUF）自动扩写中文提示词——直接写中文场景描述即可。
- 关键槽位（set_workflow_slot, stdout=false）：
  - `51.用户提示词` 与 `88.value` 两处写同一提示词（switch 87 走 51，88 为备用支路）
  - `8.aspect_ratio`="16:9 (Widescreen)"（口播视频）+ `8.megapixels`=1（≈1360x768）
  - `13.seed` 固定可复现；`49.filename_prefix` 若换回 SaveImage 才存在
- 流程：复制最新工作流到 scratch → set_workflow_slot → validate_workflow → run_workflow(wait=false) → job(wait, 240s) → fetch_outputs 到 output/images/ → multimodal_upload 质检 → share_deliverable。
- 速度/质量实测：v1（30步 cfg3.5）首图含冷加载约 3~4 分钟；v2（6步 cfg1 + 4-steps LoRA）明显更快，质检 5 项全 PASS——构图/光影/质感保持，仅高频纹理细节略涂抹，口播配图（视频里带运镜+颗粒后期）完全够用。批量按句配图默认用加速档。
- 批量注意：ComfyUI 队列天然串行，逐张提交；每张记录 seed 进句→图映射表；FAIL 改提示词+换 seed 重出，沿用 longvideo-image-richness 的 FAIL 模式库。
- 前置检查：comfy-mcp enabled → server_info 确认 running；未启动时提示用户或 launch。

## 提示词纪律（源自本机 MOSS 提示词技能库，2026-11-28 并入）
来源：`F:\ComfyUI_Mie_2026_V9.0_Base_cu130\ComfyUI\custom_nodes\ComfyUI-llama_Dapao\h3_local\custom_skills\`（llama_Dapao 节点的本地提示词技能，纯 Markdown；与本工作流的 GGUF 优化器是两套体系。主脑写按句提示词时直接遵循以下纪律，可与 GGUF 扩写叠加）。
相关技能：moss-image-prompt-local（单图）、moss-dual-image-prompt（双采中文）、moss-mj-art-direction（美术指导+保真核对）、moss-comic-director-local（漫画导演）、moss-manga-continuity-audit（跨页一致性校稿）。

1. **保真核对清单**（mj-art-direction）：交付提示词前逐项核对硬约束——主体数量、动作/手别、方位与景别、必须呈现的字、指定不出现的字或物。禁止项要**附着到具体对象**上写（如「店面和门楣素面无字」），不能只笼统一句 no text——这是 FAIL 模式库「屏幕UI残留」的提示词级根治法。
2. **禁质量标签堆叠**：不堆「大师/8K/电影感/masterpiece」；风格靠**具体媒介语言**落实（摄影写光源反射/焦点景深，插画写线条/平涂/纸纹，油画写色层/笔触方向）。与统一 style_suffix 互补：suffix 锁色板与颗粒，正文写媒介细节。
3. **按题材写关键细节**（dual-image-prompt）：人物先身形轮廓/重心再躯干朝向/四肢接触/视线；衣褶受力与姿势一致；半身只写可见范围不补造裁掉的腿脚。风景重地貌轮廓/近中远层次/光向；建筑重体量/透视/材料；静物重结构/表面质感/反光。
4. **事实纪律**（image-prompt-local）：不编造日期/地址/电话/价格/名称等具体事实，只用事实清单（facts.md）供给的信息；缺失字段整个省略，禁占位符（xxx/TBD/空白信息板）。与 vox 硬门 6 同源。
5. **跨镜头状态连续性**（continuity-audit）：系列配图中同一角色/道具的状态跨图追踪——前图持有的物件、已修复/已装载的状态，后图未明确改变就保持；每张图把关键状态写进正文，不能只留在总设定里。角色身份锚点（发型/服装类别/主色/标志配件）每次入镜重复必要项。
6. **参考图转译**（comic-director）：MOSS 只收文字看不到参考图——用参考时必须把可见特征（轮廓/占幅/光向/色块/材质）写成文字，禁写「按图1/保持参考」。构图沿用要写出主体左右边界约占画面几分之几、地平线高度等肉眼可辨近似值。
7. **修改指令写完成态**（dual-image-prompt）：重出/改图时直接描述修改完成后的可见状态（红花改绿花→正文写手持绿花保持握法背景），不复述旧状态、不让旧属性扩散到无关对象。
8. **单幅单方案**：输出确定的一个画面，不留「或/也可以」备选；以主体及其状态开句，空间/景别/光色组织成同一瞬间。

## 与配图策略组合
一句一景预算（句数×0.8~1.0）、全局时间运镜 SSOT 沿用 longvideo-image-richness.md；⚠️ 交叉淡化基线以 video-route-local-h3.md §复盘A 为准（0.6–0.8s、预加载+常驻挂载+双向 ease-in-out；旧 0.7s 单层 fade-in 是致闪黑的旧实现），本 playbook 只换出图引擎与提示词纪律。

## 实测记录
- v1 测试：prompt_id cd713588（考古工作室夜景），output/images/cd713588_000.png，4 项 PASS。
- v2 测试：prompt_id cbf85894（沙漠考古清晨，加速档+PreviewImage temp 取回），output/images/cbf85894_000.png，5 项 PASS。
