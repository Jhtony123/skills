---
name: image_edit
description: 多图图像编辑提示词 + 姿势/换装落地（印象画布）。触发：调整姿势、按参考图改取景、换脸不换衣、换衣不换脸、材质截图、出图细节复修。写词前必须确认出图引擎。主脑只交未填模板，由 omni_compose 看图返回成稿，主脑不根据识别 JSON 拼词。三个场景默认不写 md、不建画布报告，除非用户明确要求。冷启动见正文；画布 `references/canvas-native.md`；填词 `references/omni-compose.md`。
---

# image_edit

人物图 + N 张参考图 → 主脑选定模板，omni 看图填成提示词，再落画布。新场景只加 `references/scene-*.md`，不动本文件。

**顺序**：`@workflow:pose_framing.v1`（门禁）→ 本冷启动（怎么做）→ 每步只 load **一份** 指针表里的文件。不要把专家 SOP + 本文件 + playbook 三份当三套流程。

## 冷启动（0–5）

### 0 · 工具

| 需要 | 动作 |
|---|---|
| 本规范 | 正在读 |
| 画布插件 | `skill_find(activate, name="ext:fashion_studio")`；分册见 `canvas-native.md` |
| 工作区 | `skill_find(activate, name="workspace")` |
| 脚本 | 技能包内 `omni_compose.py`（填词）/ `omni_compare.py` / `pose_toolkit.py`。`omni_recognize.py` 只在对比需要锁字段时用，不用于写词。都用 `--args-file`。`run_py` 不可用。 |

### 1 · 首轮补完（连续问，已给的不重复问）

触发本技能、`@pose-framing` 或 `@workflow:pose_framing.v1` 时，先对下面 6 项。用户开口已经写全的（例如已点名换衣不换脸、RunningHub、nano_banana2、完全授权、2K、3:4），**不要再问**，直接往下做。缺哪项，首轮就只问缺的，按这个顺序补完；下一句只问仍空的项，问完为止。未补完不得写词、不得入库、不得开火。

1. **任务**：只给下面三个模式，不要另起任务种类。用户已经说了换装、换脸或改姿势，对上模式即可，不要再问一遍。套数或姿势条数没说时，跟在这一项后面补问。
   - `pose_framing_keepface`：保脸改姿势。人和衣服用原图，姿势和镜头距离用参考图。
   - `pose_framing_changeface`：换脸不换衣。脸用参考图的人，衣服用原图。
   - `pose_framing_garmentswap`：换衣不换脸。模特不变，衣物逐件换上。
2. **素材**：模特、衣物、特写在哪；文件夹名是否已是套装名（命名门见 `canvas-native.md`）。
3. **授权**：是否授权 AI 完成本轮出图，含姿势、镜头距离、外套是否穿上、插兜检查。二次局部重绘不在这句话里，要等一阶段结束后再问。
4. **成图尺寸和分辨率**：例如 3:4、2K。这是必问项，不是等用户主动提。
5. **供应商节点**：RunningHub 还是 Comfy 超市里的哪一行。不要默认内置图像节点。
6. **模型**：例如 nano_banana2、IMAGE 2.5。选项表在 `model-profiles.md` §二。

6 项齐了之后，可以再补问一句其它要求（背景、要不要鞋、不要改的地方）。没有就跳过，不要为了补问卡住。

引擎不得跨会话沿用。禁止点页面按钮。

### 2 · 填词

主脑不看图、不读 `recognize.json`、不把槽位填成成稿。按场景和引擎**只打开一份**模板：`references/prompts/<场景id>/<引擎>.md`。场景 id 是 `pose_framing_garmentswap`、`pose_framing_keepface`、`pose_framing_changeface`。引擎文件名是 `nano_banana.md`、`image25.md` 或 `qwen_image_21.md`（`gpt_image` 用 `image25.md`）。索引在 `references/prompts/README.md`，知道路径就不要再读索引。

把该文件里的代码块放进 `plan.json` 的 `template`，交给 `references/omni-compose.md`。尖括号留给 omni。不要同时打开 scene 全文、另一档模板或 `model-profiles.md`。

omni 看着该 look 的参考图填槽，成稿在 `compose.json`。每条 look 只调用一次。主脑按 `omni-compose.md` 的 fixer 四项改完再贴画布：逻辑、防漂移、符合当前模板、删掉重复句。不要为了措辞再把成稿打回独立模型。`lookRefAssetIds` 的顺序必须与该条 `members` 一致。`nano_banana` / `image25` 的图号 token 保持 `图1`。`qwen_image_21` 正文写 `<imageN>`，编号仍等于这条 `members` 的顺序。只有 `status=failed` 且 `prompt` 为空时，才允许再跑一次 compose。

局部重绘不在对比那一次写提示词。`omni_compare` 只出分数和框。红框烧进像素之后，再用 `mode=local_refine`：`images` 第一张是烧过框的图（图1），第二张是该条 `ref_asset_id`（图2）。模板用 `references/prompts/local_refine/<场景id>/` 下对应引擎那一份。

### 3 · 落画布

`canvas-native.md`：只写 `looks[i]` + `lookRefAssetIds[i]`。`lookRefAssetIds` 按 `compose.json` 该条 `members` 的 `aid` 顺序写，这个顺序就是提示词里的图号。**一个 Look 最多 8 条**；超过 8 条再 `canvas_add_node` 一台同类型 Look，每台各自挂引擎。不写 `systemPrompt` / 子节点 `promptText` / 派生字段。`canvas_validate` 要 `error_count=0`；未挂引擎时 `batch_unconnected` 是预期 warning。**本轮已授权出图则代挂一台引擎并 `canvas_look_run`**；未授权才停在确认点。不要点页面按钮。`asset_crop` 不是 Job。`promptText` 例外仅 playbook 步骤 7。

### 4 · 交付

① 引擎档声明 ② 图号对照 ③ 每 look 全文 ④ 验收清单。这四项只写在对话里。**不另存 md，不在画布上建报告或说明节点**（硬门 14）。**任务开头已授权出图：立刻挂引擎并开火，不要再要一次授权。** 有成片先走 `first-pass-pose-frame`（姿势、景别、穿着合理性）。不过关：主脑在该条已有成稿上补一句失败点，替换 `looks[i]`，`canvas_look_run` 只传这一条并 `force=1`。不要再跑 compose。新图落库后 `delete_asset` 旧图。过关后可以跑 `omni_compare` 出评估表。**二次局部重绘不在这次授权里。** 一阶段（姿势 / 镜头距离 / 外套穿上 / 插兜）结束后停手，把评估表给人看，等用户另行说开始复修，才进 `garment-detail-refine` 的步骤 2。无产物不空评。

## 场景

| id | 身份 | 服装 | 姿态取景 | 细则 |
|---|---|---|---|---|
| `pose_framing_keepface` | 图1 | 图1 | 图2 | `scene-pose_framing_keepface.md` |
| `pose_framing_changeface` | 图2 | 图1 | 图2 | `scene-pose_framing_changeface.md` |
| `pose_framing_garmentswap` | 模特图 | 逐件素材+特写 | 模特图 | `scene-pose_framing_garmentswap.md` |

`omni_compose` 的 `mode` 与 id 同名。多 look：`--looks` 显式列出，禁止笛卡尔积（语法在 `omni-compose.md`）。

## 硬门（就地，细则在指针表）

0. 第 1 步 6 项没补完不得写词、不得开火。用户已写全任务、素材、授权、尺寸、供应商和模型时，立刻代挂一台引擎，不要再问、不要点页面按钮。文件名或文件夹名看不出是哪一套、哪件、模特还是特写时，不得入库、不得识别。请人自己改名。
1. 参考图已有的信息不要再用文字说第二遍。
2. 写词禁止主脑视觉，也禁止主脑根据识别 JSON 拼提示词。填词只跑 `omni_compose`，主脑只读 `compose.json` 的 `prompt`。`accept` 只给人看。例外：首轮成片的姿势、景别、穿着合理性只读 `canvas_result` 的 `file_path` 对照参考图（`first-pass-pose-frame.md`）。材质打分走 `omni_compare`，不要为此先跑 `omni_recognize`，除非 compare 计划显式写了 `from_recognize`。
3. 不把 N 张条带拼成一张再传；不对同一文件重复 `multimodal_upload`。
4. 写词不跑 `--verify-tier`。镜头下缘以这次 `omni_compose` 看姿势来源图写下的那一处为准。以前识别条带给出的 mid-thigh 与 upper calves 都属裁切档，不用它推翻 compose。只有成片景别和参考图不一致时，主脑在已有成稿上补一句。全身和裁切两套句子不要叠在同一条里。
5. 全身档禁止裁切档压制句。
6. 成图尺寸和分辨率是首轮必问项（用户已写则不重复问）。量参考图宽高比仍不是开工门槛；节点画幅字段只提示用户在 Dock 改。
7. 图号错 = 全套作废；禁抄 batch 子节点自报 token 表。
8. `systemPrompt` 留空；不写子节点 `promptText`（默认）。
9. 语言按档（英文默认档 / seedream·`qwen_edit`·`qwen_image_21` 中文）。除 `qwen_image_21` 外图号写 `图1`；`qwen_image_21` 正文写 `<imageN>`，编号等于 `members` 顺序。刻字原文。
10. 材质截图走 `asset_crop`，禁止 workspace 裁切当默认。
11. 换装复修是可选的第二阶段。开头的出图授权只覆盖到姿势 / 镜头距离 / 外套是否穿上 / 插兜。`omni_compare` 可以在这一阶段之后跑，用来出评估表，但不得接着烧框、建 multi-look 或 `canvas_look_run`。用户在一阶段完成之后另行说「二次重绘 / 局部重绘 / 开始复修」才进入接线。`garment_structure` / `fabric` / `hardware` 都 ≥4（80 分，高于 70）算通过，不要为了更严的分数去复修。`local_refine` 的 fail 条必须带生成图上的 `diffs[].box`（0–1）和 `ref_asset_id`；缺一就不要编坐标、不要开画。接线：`apply=true, redraw=false, run=false`。新建一台 `batchMultiLook`，`clone_from` 原引擎后 `connect_from` 这台 multi-look（不要挂回首轮 Look，不要另建散落的独立生成节点，不要传 x/y）。一行只修一个区域；多处写成多行。提示词写 `looks[i]`，参考写 `lookRefAssetIds[i]`（图1=烧过框的图，图2=`ref_asset_id` 那张特写）。红框或 note 还在 → **不拿它当图1**，在该行 `looks[i]` 追加移除句，再 `canvas_look_run` 只传这一条并 `force=1`，废片 `delete_asset`；变色或换背景 → 走硬门 12 调色，不要回原图重来。**落库只保留 final**（`garment-detail-refine.md`「命名与落库」表）：compare 直接通过者当轮改名 `look{n}-final`；走过复修者只有调色 `verdict=pass` 那一张入库标 `look{n}-final`，复修各中间版、`_marked.png` 标注图、A/B 试验图、调色中间产物**一律不落库**。未写 `looks[i]` 不得 `canvas_look_run`。同一行子节点 Job ≤3。
12. **复修通过后必做像素调色**（`playbook/post-refine-colour-match.md`）：**仅走过二次重绘才做，首轮一次通过者免做**。复修成品 vs 漂移前基准采样背景/头发/服装；锚定区任一通道 |Δ|>2.0 → 跑 `scripts/colour_cast_fix.py`（纯加性偏移，锚定中性背景；⛔ 不加已废弃的 `--protect-shadows`），`verdict=pass` 才标 `-final` 入库。⛔ 禁止为修颜色再跑生成模型（实测 IMAGE 2.5 过冲变冷并改头发、Qwen 背景死白且降档到 1312×1760）；⛔ 禁止 Reinhard mean+std 迁移（实测过冲 −8.6）；⛔ 尺寸与基准不一致默认硬停（探针采不到同一内容，会假 pass）。`omni_compare` 的 `color_bleed` 评服装串色、**不评全局白平衡**（三版背景 Δ +4/+27/+15 同给 4 分），色偏只能靠像素采样发现；其 `hardware` 项在扣子 <30px 时连续 3 次误报，须像素复核后才采信。
13. **收口必做：主动清理带 box 标记的图**（`garment-detail-refine.md` 步骤 4），**不等用户开口**。一致性收口完成（final 入库，或停手标 `unresolved`）之后，`_marked.png` 标注图与带红框废片属纯废片，走 `delete_asset` → `purge_asset` → `Glob` 磁盘核验三步；`purge_asset` 只清库行与插件 cache，磁盘残留用 `Delete`（进回收站，不要 Bash `rm`/`del`）。被 final 顶替的首轮旧版先软删并把 id 报给人类，确认后再 purge。⛔ 不删 final、参考素材、以及仍被某节点 `result_asset_id` 指向的画布产物（删了预览失效）。人类要「按套装归档」时**先归档再清理**（`shutil.copyfile` → 核验目标树张数 == final 数 → 再清源目录非 final PNG）。核验没全过（库里仍有 `_marked`、磁盘仍有残留、张数不对）= 不算收口，不得只报「已清理」。
14. **三个场景都不给用户落文档。** keepface / changeface / garmentswap，从开工到收口（含首轮抽卡、评估、复修、调色），不新建、不改写任何 `.md`，也不在画布上添加报告、笔记或 Markdown 节点。引擎档、图号对照、look 全文、验收清单只出现在对话里。识别脚本用的 `plan.json` / `recognize.json` 仍按 CLI 写入，那不是交给用户的文档。用户明确说要一份 md 或画布报告时才写。

## 指针（一题一份）

| 题 | 文件 |
|---|---|
| 引擎档 / 语言表 | `references/model-profiles.md` |
| 提示词模板 | `references/prompts/<场景id>/nano_banana.md`、`image25.md` 或 `qwen_image_21.md`（一次一份；索引 `prompts/README.md`） |
| 填词 CLI | `references/omni-compose.md` |
| 识别 CLI（对比/审计，不用于写词） | `references/omni-recognize.md` |
| 出图后对比 CLI | `references/omni-compare.md` |
| 像素工具 | `references/pose-toolkit.md` |
| 命名门 / 画布 / `asset_crop` | `references/canvas-native.md` |
| 六段骨架 / `systemPrompt` | `references/prompt-skeleton.md` |
| 身份锁定 | `references/identity-lock.md` |
| 取景分档 / 返工 | `references/framing-tiers.md` |
| 专家与工作流入口 | `references/preset-bindings.md` |
| 穿着状态 | `playbook/wearing-state-not-draped.md` |
| 材质/五金 | `playbook/garment-detail-preservation.md` |
| 首轮姿势/景别/穿着 | `playbook/first-pass-pose-frame.md` |
| 出图后材质评估→抽卡 | `playbook/garment-detail-refine.md` |
| 复修 MCP | `references/canvas-local-refine.md` |
| **复修后调色（必做）** | **`playbook/post-refine-colour-match.md`**（脚本 `scripts/colour_cast_fix.py`） |
| **收口清理带标记图（必做）** | **`playbook/garment-detail-refine.md` 步骤 4**（硬门 13；短表见 `references/canvas-local-refine.md`「收口清理」） |
| 尺寸排查 | `references/reference-resize-prep.md` |
| 红线全集 / `promptText` 继承 | `playbook/pose-framing-flow.md` |
| 加场景 | `references/adding-scenes.md` |

工作流现行 **v21**（只定顺序+门禁；`… → first_pass_pose_frame → eval_detail → local_refine → colour_match → final_deliver → cleanup_marked`）。`cleanup_marked` 是硬门 13：final 入库或停手标 `unresolved` 之后，主动清掉全部带 box 标记的图并做磁盘核验，不等用户开口。扩展场景：`adding-scenes.md`。
