---
name: blender
description: Blender 伞形技能（MCP + 无头 CLI 双通道）。整合 ahujasid/blender-mcp 服务端与 cc-blender-skill 的 30+ 个专业子技能 + 16 域知识库。覆盖：自然语言 3D 建模（text-to-blender 编排器）、材质/灯光/相机/渲染/动画/导出（glTF/FBX/OBJ/USD/STL）、UV 贴图、线框图转 3D、参考图 1:1 重建（品牌吉祥物/logo）、多视图拟合校验、几何节点、物理粒子、合成后期、高斯泼溅产品拍摄（3DGS/Gaussian Splatting，需 Blender 5.3）。任何涉及 Blender、3D 创建、渲染出图、3D 动画的任务都用本技能——即使用户没说"Blender"（如"做个 3D 模型""渲染这张图""导出 glTF""高斯泼溅""splat 产品视频"）。
when_to_use: 用户要求任何 3D 创建、修改、灯光、渲染、动画、导出任务，或明确提到 Blender。
---

# Blender 伞形技能（MCP + CLI）

一个技能包含 Blender 全部能力。**双执行通道**，按场景选择：

| 通道 | 适用 | 入口 |
|------|------|------|
| **无头 CLI**（默认，高可用） | 渲染、批量出图、动画帧、长任务、无需交互 | `blender -b -P <script.py>`（见 `references/cli-headless.md`） |
| **MCP 实时**（可选） | 交互式建模、需要视口截图逐步验证 | blender-mcp 服务端 + Blender 插件端口 9876（见 `references/mcp-setup.md`） |

本机 Blender：`D:\Blender\blender-5.3.0-windows-x64\blender.exe`（5.3.0，2026-12-02 由 4.5.14 升级；4.5 已移入回收站）。
注意：子技能文档多按 4.5 API 编写，5.x 有少量 API 变更（报错先查版本差异，勿盲改脚本）。

## 执行铁律（Windows / Desktop 环境）

1. **Bash 调 blender 必须用 `-P`，禁止 `--python`** —— sidecar 会把 `--python` 中的 python token 误改写为宿主解释器路径，导致 Blender 报 unknown argument。`scripts/blender_headless.py` 已封装好，优先用 `run_py` 调它。
2. **长渲染走 CLI 不走 MCP** —— MCP socket 执行会超时（历史教训：10 秒动画 240 帧 MCP 挂死，CLI 8.3 分钟完成）。
3. **Blender 4.5 API 兼容**：Filmic 枚举已变（`look` → View Transform 名称差异）、`ShaderNodeTree` 无 `outputs` 属性、`cylinder` 无 `radius1/radius2`、ColorRamp element 数量需先加再索引。详见 `skills/text-to-blender/references/blender-version-compat.md`。
4. **动画渲染引擎选择**：EEVEE Next 远快于 Cycles（实测 32 采样 240 帧 8.3 分钟）；静帧写真才用 Cycles。
5. 生成的 bpy 脚本 `print()` 只用 ASCII（`[OK]`/`WARN`），避免编码假失败。

## 子技能路由（skills/ 下 30 个）

先读 `skills/text-to-blender/SKILL.md`（总编排器），它会链式加载下列子技能。也可直接按表路由：

### 编排层
- `skills/text-to-blender/` — 总入口：自然语言 → bpy 代码，含 World reset、真实尺寸查表（`references/common-object-dimensions.md`）、装配顺序（`references/assembly-order.md`）、视觉验证闭环
- `skills/blender-skill-harmonizer/` — 多技能冲突/优先级仲裁（复杂任务先读）
- `skills/quality-refinement-autoloop/` — 用户不满意产出时的诊断-修复-沉淀循环
- `skills/blender-pro-workflow/` — 多阶段生产管线、评审协议、恢复模式
- `skills/mascot-logo-reconstruction/` — 品牌吉祥物/logo 1:1 重建总控（fail-gated）

### 领域层（通用 3D 制作）
- `skills/blender-modeling/` — 建模、硬表面、修改器栈、bmesh
- `skills/blender-materials/` — PBR 材质（金属/玻璃/塑料/织物/皮肤/程序化）
- `skills/blender-lighting/` — 三点布光、HDRI、影棚、戏剧光
- `skills/blender-cameras/` — 相机、焦段、景深、运镜（环绕/推拉）
- `skills/blender-rendering/` — Cycles vs EEVEE、采样、降噪、色彩管理、输出
- `skills/blender-animation/` — 关键帧、F-curve、形变键、驱动、NLA
- `skills/blender-export/` — glTF/GLB、FBX、OBJ、USD、STL 导出调优
- `skills/blender-uv-texturing/` — UV 展开、图集、alpha 贴花、烘焙

### 高斯泼溅单元（3DGS 产品拍摄，需 Blender 5.3）
- `skills/gaussian-splatting/` — 原生 GAUSSIAN_SPLAT 产品拍摄全流程：绕拍素材选片 → Brush/COLMAP 重建 → radiance 混合材质重打光 → 四套影棚灯位（softbox/halo/orbit/scan）→ 24 秒六镜开场 → 开关灯 A/B 验收。内置 CC0 脚本 `assets/studio_shots.py` + `render_studio.py`。**版本门禁：仅 Blender 5.3**（本机已装 5.3.0，无头验证 GAUSSIAN_SPLAT 通过）；来源与另两个附件包见其 `references/source-and-packs.md`。

### 专精层（参考图重建 / 验证闭环）
- `skills/wireframe-to-3d/` — 2D 线框图 → 参数化 3D → glTF
- `skills/reference-to-3d/` — 模板/品牌/正交参考锁定重建
- `skills/reference-analysis-validator/` — IoU/SSIM/bbox 验证门
- `skills/contour-to-mesh/` · `skills/orthographic-registration/` · `skills/multiview-constraint-solver/` · `skills/multiview-fit-loop/` · `skills/fit-repair-optimizer/` · `skills/reference-look-calibration/` · `skills/source-part-segmentation/` · `skills/texture-driven-mesh-fitting/` · `skills/landmark-fit-repair/` · `skills/atlas-uv-fitting/` · `skills/closed-surface-uv-coverage/`
- `skills/texture-state-animation/` · `skills/orbital-hud-motion/` · `skills/animation-quality-gate/`

## 知识库（knowledge/ 16 域）

按需查阅原始研究材料：`01-modeling` `02-curves-surfaces` `03-sculpting-retopo` `04-geometry-nodes` `05-materials-shading` `06-uv-texturing` `07-lighting` `08-cameras-composition` `09-animation` `10-rigging` `11-rendering` `12-compositing` `13-physics-particles` `14-import-export` `15-cross-cutting` `16-pro-workflows`。索引见 `knowledge/README.md`。

## MCP 服务端（已部署，勿重复安装）

registry `server_id: blender` → `mcp/user/blender/.venv/Scripts/python.exe -m blender_mcp.server`（`mcp-for-blender 2.1.9` + `mcp 1.30`）。工具名 `mcp__blender__*`：`execute_blender_code` / `get_scene_info(fields=…)` / `look(mode=viewport|camera|angles|frames)` / `generate_3d` / `search_assets` / `import_asset`。

- 用前需 Blender 内 `N` → `BlenderMCP` → `Connect to MCP server`（端口 9876）；未连时报 `Could not connect to Blender` 属正常，不是部署失败。
- **不要**用 sidecar Python 或 `vendor/blender-mcp/` 跑服务端：sidecar 是 `mcp 2.0.0`，已移除 `mcp.server.fastmcp`，import 必失败。`vendor/` 仅作源码参考 + `addon.py` 分发源。
- 细节与升级步骤见 `references/mcp-setup.md`。

## 典型流程

```
用户: "做一把剑，电影感渲染"
1. Read skills/text-to-blender/SKILL.md（编排器）
2. 查 references/common-object-dimensions.md 拿真实尺寸
3. Read skills/blender-modeling/ + blender-materials/ + blender-lighting/ + blender-rendering/
4. Write scripts/sword_scene.py（bpy，ASCII print）
5. run_py scripts/blender_headless.py 包装执行渲染（或 run_inline 直接调）
6. Read 渲染图视觉验证 → 迭代 → 交付 output/images/
```
