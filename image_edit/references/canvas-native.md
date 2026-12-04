# 画布原生接线（印象画布 MCP）

> 本文件是 `image_edit` 落画布的**短指针**。插件细则仍走 `ext_fashion_studio__handbook` 分册，不要把 70 个工具抄进本技能。

## 接入（每会话一次）

1. `skill_find(activate, name="ext:fashion_studio")` — 未激活则 `fashion_studio__*` 全不可用。
2. `skill_find(read, "ext_fashion_studio__handbook")` → 只 `load` 当前需要的 1 份：写节点 `30-canvas-ops.md`，素材/`asset_crop` `31-assets.md`。工具组已激活就能读，不必再单独 bind。
3. 再按需 `read` `ext_fashion_studio__canvas_edit` / `__asset_library`。不要 Glob 插件目录。

## 确认画布（少问、不重建）

| 情况 | 动作 |
|------|------|
| 用户 cite `node:{canvasId}:{nodeId}` | 该画布+节点已确认 |
| `canvas_current` 有打开中的画布 | 视为已确认，用返回的 `canvas_id` |
| `query_canvases` = 0 | **当轮** `canvas_create`，id 记草稿，全程复用 |
| ≥1 张且未挂载 | 列 id+名称问一次 |

禁止：查过 0 张后又插别的轮再 `canvas_create`（会留废画布）。禁止点页面按钮（`fs-gen-run` / `fs-gen-stop` / 标注灯箱裁切）。

## 命名门（入库之前）

人上传的是文件夹或单张图。**名字由人定，AI 不代起名。** 看不出名字含义就停手，列出要改的路径，等人改完再 `insert_asset`。已经入库的乱名，也先请人给出正式名字，再用 `update_asset` 把 `title` 改成他给的名字，不要自己编。

| 对象 | 规则 |
|---|---|
| 文件夹 | **一个文件夹 = 一套**。名字是这套的称呼，例如 `粉色毛呢套装`。不要 `新建文件夹`、纯日期、`images`。多套就多个文件夹，不要把两套混在一个文件夹里。 |
| 单张、没有文件夹 | 文件名本身就是标签。几张散图要进同一套时，先问人这套叫什么、哪几张属于它。 |
| 模特 | 文件名能看出是模特，多张时还能互相区分（构图或姿态）。 |
| 衣物本体 | 文件名是品类：外套、大衣、衬衫、裙、裤、鞋。 |
| 材质 / 五金特写 | 文件名同时有所属衣物和细节词（细节、近景、材质、扣子、领口）。只写「外套」会被当成又一件衣服。 |

这些不算名字：`IMG_`、`DSC`、`微信图片`、`screenshot`、`未命名`、`image`、纯数字。人已经写清的，不要再问一遍。

## 素材：入库 vs 材质截图

| 要做什么 | 工具 | 授权 |
|----------|------|------|
| 会话附件/本机路径进库 | `insert_asset`（多张并行） | 不需生成授权 |
| 参考图材质/五金不够清，截局部当独立参考 | **`fashion_studio__asset_crop`** | **不需**「帮我生成」；同步核 |
| 挂到 Look | `lookRefAssetIds[i]` CSV，顺序即图号 | — |
| 开火 | 任务开头已授权出图：主脑挂一台引擎并 `canvas_look_run` / `canvas_run_generate`。未授权才停在确认点 | 硬门 |

`asset_crop` 入参：`asset_id` + 规一化 `{x,y,w,h}`（0–1，相对原图）。默认 `min_long_edge=1024`（裁后长边不足则本地 Lanczos）。出参：新 `asset_id`、`parent_asset_id`、`preview_url`。**不自动挂画布**。过小框 `crop_too_small`；非图片/缺文件失败。

### 何时截

- garmentswap 面料织纹或五金孔洞/刻字在整图里看不清（整图送识别会被压糊）。
- omni 两次孔数/排列冲突，或 `hardware_*` 与目视矛盾。
- 用户说「材质细节不够」。

### 何时不截

- 该张**已经是**特写/近景（文件名含材质/扣子/近景，或画面几乎满幅细节）。
- keepface/changeface 纯姿势任务，没有衣物特写槽。

### 框怎么给（插件不跑视觉 LLM）

主脑看 `get_asset` 预览后估一块框。常用：

| 目标 | 建议框 |
|------|--------|
| 扣子/拉链在图中部 | `{x:0.25,y:0.25,w:0.5,h:0.5}` 再按预览微调 |
| 下摆/袖口织纹 | 贴目标边，最短边映射后须 ≥32px |
| 整图已是特写 | 不要 crop，直接当材质槽 |

新 id **追加**到该 look 的 `lookRefAssetIds` 末尾（特写排在衣物后面），提示词里点名「图N = 面料/五金特写，不是款式图」。Qwen 档 1–3 张硬限：截完若超限，减件或 `pose_toolkit sheet` 拼图，先告知用户。

⛔ **不要**用 workspace 裁切 + `insert_asset` 当默认（Bash 中文路径、GBK、重复上传会撞墙）。仅当 MCP `asset_crop` 不可用时才降级到 playbook `garment-detail-preservation` §七旧法。

## 写入硬边界（与专家/工作流一致）

首轮 Look：只写 `looks[i]` 与 `lookRefAssetIds[i]`。不写 `systemPrompt`、子节点 `promptText`、`lookRefRoles`/`lookRefKinds`、`mediaAssetIds`。**本轮已授权出图则代挂一台引擎并 connect**；未授权才不铺下游。不要点页面生成 / `startJob`，开火走 MCP。

**例外（换装出图后复修）**：新建一台 `batchMultiLook`，克隆首轮引擎并用 `connect_from` 挂在这台上。一行一处，多处多行。提示词写 `looks[i]`，参考写 `lookRefAssetIds[i]`。圈选 `apply=true, redraw=false, run=false`。人类允许后 `canvas_look_run`。不要挂回首轮 Look，不要另建独立生成节点。细则 `references/canvas-local-refine.md`。

`canvas_validate`：`error_count=0`；未接引擎时 `batch_unconnected` 是预期 warning。

## 并行（省轮次）

同轮可并行：`insert_asset`×N + `query_canvases`/`canvas_current` + `skill_find load` 分册。识别必须等入库拿到 id。`asset_crop` 可对多张特写源**并行**（每张一次调用）。
