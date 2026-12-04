# 换装出图后 · 细节还原评估与一轮局部复修

> 适用：`pose_framing_garmentswap`（及用户明确要求「把服装细节修到过关」的已出图任务）。
> 首轮换装无论哪档引擎，细节/材质通常不够。本 playbook 规定 **评估 → 一台复修 multi-look → 按行抽卡**。
> 画布接线短表：`references/canvas-local-refine.md`。评估脚本：`references/omni-compare.md`。分层归因（哪些不靠堆词）：`garment-detail-preservation`。
> **先过** `first-pass-pose-frame.md`。姿势、景别或穿着合理性不过关时，不要打开本文件，不要跑 `omni_compare`。

## 何时走

- Look / 独立生成节点 **已有结果**（`canvas_result` 有 `file_path` / `preview_url` / Look `children`）。
- 尚无产物：停在确认门，请人类授权 **首轮** 生成（`generate_run` / 用户点生成）。**不要**假装已评估。

不要走：keepface/changeface 纯姿势且用户没提服装细节；已知弱项（左右镜像、微表情、被遮挡内层工艺、亚毫米刻字/孔内缝线）——记 `skip_*`，不建复修节点。

## 步骤 1 · 评估并标记（姿势门通过后立刻做）

用 `omni_compare.py`（`--args-file`），**不要**主脑 `multimodal_upload` 打分。

- 批量：`from_recognize` 指向先前那份 `recognize.json`，`results` 与 looks 按下标对齐（`canvas_result` 的 Look `children` / 产物 asset）。
- 单 look：`pairs: [{look, result, garments, materials}]`。
- 工具限流并发（`--max-inflight` 默认 2，`--gap` 卡启动间隔）。这次**不要**带 `refine_template`。读 `compare.json` 的 `disposition` / `diffs[].box` / `diffs[].ref_asset_id`。对比不写重绘提示词。

短表：`references/omni-compare.md`。`pose_toolkit accept` 只给人看并排图，不当裁判。

| 处置 | 何时 | 下一步 |
|------|------|--------|
| `pass` | `garment_structure` / `fabric` / `hardware` 都 ≥4（5=100，4=80，通过线 70） | 结束该 look，标 `look{n}-final` |
| `local_refine` | 上面某一项 ≤3，且该条有生成图上的 `box` 和 `ref_asset_id` | 先把表给人看，**停手等二次授权**，不要进步骤 2 |
| `local_refine` 但缺 `box` 或 `ref_asset_id` | compare 没给可直接用的框或参考素材 id | 不要编坐标，不要开画，告诉人缺哪一项 |
| `skip_resolution` | 孔内缝线、凹陷刻字等亚毫米纹理（1536 档仍丢） | 交付里建议上分辨率或停手，**不建节点** |
| `skip_occlusion` | 被外套挡住的内层工艺 | 改素材/姿势，不堆词 |
| `skip_model_weak` | 左右侧、微表情 | 建议首轮多跑几张挑，不进复修 |

**交付一张评估表**（必填，禁止只说「细节不够」）：

```
look | 结果节点/asset | 失败项 | 对照特写 asset | 处置 | 标注框(0–1 简述)
2    | child-… / 244  | 大衣扣无孔 | 扣子特写 181 | local_refine | 门襟中部 rect
```

`local_refine` 为 0 行 → 本 playbook 结束。有 `local_refine` 行时，先核对 `compare.json`：`box_space` 必须是 `result_image_0_1`；要用的那条 fail 必须有 `diffs[].box`（生成图 0–1，直接写入标注，不要目估）和 `diffs[].ref_asset_id`（参考素材 asset id）。缺了就停在评估表，不要进入步骤 2。

## 步骤 2 · 一台复修 multi-look（须另行授权）

开头那次「帮我生成 / 出图」**不算**本步授权。一阶段（姿势、镜头距离、外套穿上、插兜）完成并交出评估表之后，用户再说「二次重绘 / 局部重绘 / 开始复修」才继续。未听到这句话：不烧框、不建节点、不 `canvas_look_run`。

**不要**调用 `canvas_annotate_redraw` 的默认三开（它会无条件新建 `aiGenerate` 千问并提交）。换装必须 **沿用首轮引擎**，并且默认落在 **新建的一台 `batchMultiLook`** 上。只有一处要修也用这一台，只写一行。不要在结果旁边另建散落的独立生成节点。

1. **已另行授权之后，在「原生结果节点」写圈选**（Look 子节点或独立生图节点，须已有图）。
   `annotateDsl.marks` 用 `#f43f5e`。`x/y/w/h` 原样抄 `diffs[].box`，不要改、不要目估。`text`/`note` 写要还原什么。图2 用该条 `ref_asset_id`。
   坐标 0–1，原点左上。DSL 形状见 handbook `27-annotate-dsl.md`（本步只 `load` 这一份）。
   一处一个框。多处要修就分别烧出多张图，每张只有自己的框。
2. **烧进像素**：`canvas_annotate_redraw(..., apply=true, redraw=false, run=false)` 或 `canvas_apply_annotate`。烧后的图 = 该行的图1。
3. **烧框之后才写重绘提示词。** 只打开 `references/prompts/local_refine/<场景id>/nano_banana.md` 或 `image25.md`。`omni_compose.py --mode local_refine` 只跑一次。`images` 恰好两张：第一张烧过框的图，第二张该条 `ref_asset_id`。成稿在 `compose.json` 的 `looks[0].prompt`。主脑若不满意，直接改这一句再写入 `looks[i]`，不要再跑 local_refine。不要用 compare 时的图号。
4. **只建一台复修 Look，挂一台克隆引擎**（`canvas_get_node` 读首轮 Look 下游那一台）：
   - `canvas_add_node(type=batchMultiLook)`，标签「局部复修」。
   - `canvas_add_node(type=与 src 相同, clone_from=src, connect_from=这台 multi-look)`。
   - 不要传 `x`/`y`，不要把 prompt 写在引擎上，不要把引擎接回首轮 Look。
   - `clone_from` 带上同一条超市工作流。不要另选应用，不要空着 `marketAppId` 就提交。
4. **每一行**：`looks[i]` 原样贴 `compose.json` 的 `looks[0].prompt`。`lookRefAssetIds[i]` = `烧过框的 asset,特写 asset`，顺序就是图1、图2。不要用 `mediaInput`。没写 `looks[i]` 禁止 `canvas_look_run`。
5. `canvas_validate`：`error_count=0`。`canvas_focus` 对准这台 multi-look 给人看一眼。

**人类未另行授权二次重绘 → 停在这里**，只复述评估表。不要烧框，不要 `canvas_look_run`。

**人类在一阶段之后明确说二次重绘 / 局部重绘 / 开始复修** → `canvas_look_run` 打这台复修 Look。多行里只跑其中几行时传 `looks`（从 1 数）。**等到终态**再 `canvas_result`。不要点页面按钮，不要对子节点逐个 `canvas_run_generate`。提交后不要再新建 Look 或引擎。

### 命名与落库（**只保留 final**）

> 用户约定（2026-09-22 收紧）：局部重绘的**中间产物一律不落库、可删**；素材库只留 final。
> 理由：中间版本对人类挑片没有价值，只会让素材库堆满近似重复图，且分不清哪张是成品。

| 产物 | 命名 | 落库 |
|---|---|---|
| 首轮生成结果，**compare 直接通过** | `look{n}-final` | ✅ 落库（它就是 final，无需再调色） |
| 首轮生成结果，**需进复修** | 临时保留（不改名） | ⚠️ 仅作复修与调色的**基准图**（`colour_cast_fix.py --ref`）；final 入库后 `delete_asset` 删除 |
| 复修第 k 次结果（干净的中间版） | 临时保留 | ⛔ **不落库为正式版本**；final 出来后一并删除 |
| **带标记的废片**（红框/描边/note 仍在） | — | ⛔ **当场 `delete_asset`**，不落库、不占版本号、不交人 |
| **烧过圈选的标注图**（`_marked.png`） | — | ⛔ 它是复修的输入，**不是产物**；final 入库后删除 |
| 调色中间产物（scale 扫描、dry-run、未过门版本） | — | ⛔ **不落库**，只留工作区 `output/images/` |
| **最终交付成品** | **`look{n}-final`** | ✅ **唯一落库项**（`verdict=pass` 或首轮直接通过） |

**清理时机**：见下方「步骤 4 · 收口清理」。要点：清理是**收口的必做动作，不等用户开口**；`delete_asset` 只是软删，要真正干净的素材库还得走步骤 4 的 `purge` + 磁盘核验。

每次 `canvas_result` 拿到新 asset 后立刻做三件事，再决定要不要抽卡：

1. **按上表判定：是 final 还是中间产物。** 带标记废片 → 当场 `delete_asset`；干净但未过门的中间版 → 暂留（复修/调色还要用它当输入），final 入库后统一清理。
2. **看这张成片，只查两件事**（读 `file_path`；这不是 compare 打分）：
   - 红框、矩形描边、note / 覆盖文字还在 → 标记没去掉。**不要**拿这张当图1 再开一轮重绘（带标记的图不能当参考）。正确做法是在复修 multi-look 的该行 `looks[i]` 追加 `canvas-local-refine.md` 的「标记还在」句，再 `canvas_look_run` 只传这一条并 `force=1`；图1 仍是最初烧过框的那张。这张废片按上表删掉。
   - 整图变色或背景变了 → **先别回原图重来**。结构/五金已过关时，变色走 `playbook/post-refine-colour-match.md` 像素调色（`scripts/colour_cast_fix.py`，纯加性偏移；⛔ 不要加已废弃的 `--protect-shadows`），一次到位且不降档、不动已修好的五金。⛔ 禁止为修色再跑一次生成模型（实测 IMAGE 2.5 过冲变冷并改头发、Qwen 背景死白且降档 1792×2400→1312×1760）。只有调色也救不回（`verdict=beyond_global_operator` / `over_correction` / `needs_anchor_fix`）才回到烧框前的原图重新烧框再跑；被弃用的变色成片属中间产物，final 入库后删除。
3. **调色通过后才标 final。** `verdict=pass` 的成品入库并 `update_asset` 改名 `look{n}-final`；这是**唯一**交付给人类的那一张。随后按**步骤 4** 收口清理（不等用户开口）：`_marked.png` 与带红框废片直接 purge，首轮基准图与各次复修中间版在 final 入库后清理，并做磁盘核验。

## 步骤 3 · 再评估；不够则抽卡（禁止再建节点）

用步骤 1 同一张表再跑一遍，只看刚才的失败项。

| 结果 | 动作 |
|------|------|
| 失败项已过 | 该 look 结束 |
| 仍不够 | **禁止**再 `add_node`。只 patch 复修 multi-look 的该行 `looks[i]`（收窄到仍失败的那一项），再 `canvas_look_run` 只传这一条并 `force=1`。图1 仍用最初烧过框的原图 |
| 抽卡次数 | 同一节点最多 **再跑 2 次**（含标记复查和变色重出，复修节点总计 ≤3 次 Job）。仍不够 → 停手，把剩余项标 `unresolved`，并如实告诉人类「该 look 无 final」；中间产物按上表在收口时清理，**不交人**（人类只需要 final，需要挑片时另行说明） |

抽卡时改词原则：一次只改一个变量（只强调孔数，或只强调织法），不要把首轮六段骨架整段贴进复修行。

## 步骤 4 · 收口清理（**必做，不等用户开口**）

> 用户约定（2026-09-23 固化）：局部重绘的一致性收口完成后，**主脑必须主动清掉所有带 box 标记的图**，
> 让人类拿到一个干净素材库。不要等人类说「帮我清理一下红框图」。
> 理由：`_marked.png` 与带红框废片对人类挑片零价值，却会把素材库和成品目录堆满近似重复图，
> 且极易被误当成品交付或误当下轮图1（污染参考）。

**触发时机**：该批次所有 look 都已定态（`look{n}-final` 入库，或按步骤 3 停手并标 `unresolved`）之后，
在写交付话术**之前**执行。停手场景同样要清理——`unresolved` 的 look 产生的带标记图更是废片。

### 4.1 清点：列出全部带标记对象

| 对象 | 怎么认 | 典型量级 |
|---|---|---|
| **烧过框的标注图** | `title`/`filename` 以 `_marked.png` 结尾，`source=image_annotate` | = 修的部位数 |
| **带红框的复修废片** | 复修 look 子节点的 `result_asset_id`，且门 A 判定红框仍在 | ≤ 复修 Job 数 |
| **被 final 取代的旧版** | 同一 look 的首轮成品，已有 `-final` 版顶替它 | = final 数 |
| **同节点重复出图** | 同一 `nodeId` 多条 `result_asset_id`，只有最新那条是有效的 | 视抽卡次数 |

清点用 `query_assets`（`keyword=_marked` / `tag=` 画布名）+ `query_trash_assets`，不要靠记忆列 id。

### 4.2 两道删除：软删不够，要 purge + 磁盘核验

```
① delete_asset(id)        软删进垃圾桶（可恢复）
② purge_asset(id)         彻底删库行 + 删插件 cache（不删 link 原文件）
③ 磁盘核验                Glob 成品目录 *_marked.png / gen_*.png，确认文件真没了
```

- `_marked.png` 与带红框废片：**直接走 ①→②→③**，不留垃圾桶（它们是纯废片，没有恢复价值）。
- 首轮成品（被 final 取代的旧版）：先 ① 软删，交付话术里告诉人类 id 和「可从垃圾桶恢复」，人类确认后再 ②。
- 批量清空垃圾桶只在**人类本轮明确要求**时用 `purge_trash_assets`（它是全库级、不可逆）。

### 4.3 磁盘上的文件也要处理

`purge_asset` 只清库行与插件 cache，**link/owned 的原始文件可能仍在磁盘上**（本轮实测：purge 15 张 `_marked` 后，
`E:\画布\<画布名>\` 下 15 个 `*_marked.png` 已随之消失，但这不是保证）。因此必须：

1. `Glob(<成品目录>/**/*_marked.png)` 核验；
2. 仍有残留 → `Delete`（工作区/已 `grant_path` 的主机路径，进系统回收站，不要 Bash `rm`/`del`）；
3. 人类要求「按套装归档 final」时，**先归档再清理**：`shutil.copyfile` 到目标文件夹（用 final 的 `file_path` 作源；
   被顶替的旧版用 final 的路径覆盖），核验目标树张数 == final 数，再清源目录里的非 final PNG。

### 4.4 收口核验（写进交付话术，禁止跳过）

- [ ] `query_assets` 里已无 `_marked.png`、无带红框废片
- [ ] `query_trash_assets` 计数为 0（或剩余项已在话术里逐条列出并说明可恢复）
- [ ] `Glob` 成品目录：0 个 `*_marked.png`；PNG 总数 == final 数
- [ ] 归档树逐目录张数核对（如 3 套装 × 敞开/收拢 × 6 姿势 = 36）
- [ ] 保留项未被误删：final、参考素材、画布节点的 `file_path` 仍指向存在的文件
      （删画布产物前确认它不是某个节点当前 `result_asset_id`，否则画布预览会失效）

**核验没全过 → 不算收口**，如实说明差在哪，不要只报「已清理」。

## 红线

1. 无产物不评估。
2. 复修节点 type ≠ 首轮引擎 → 作废重来（删错节点，不要将错就错用千问修 RH 图）。
3. 默认 `canvas_annotate_redraw` 三开 true → 会切到千问并未授权开火，**换装禁用**。
4. 不要把复修引擎接回首轮 Look，也不要另建散落的独立生成节点。复修只用新建的那一台 `batchMultiLook`。
5. `skip_*` 项禁止进复修（浪费额度、破坏已对的身份/姿势）。
6. 评估不要重跑 `omni_recognize` 整批参考图；用 `omni_compare`，衣物缩放结果会按路径去重。
7. 复修 prompt 没写明部位、没锁白平衡和背景、或没要求成图去掉红框与 note → 不得提交。
8. 成片没改名、或用变色成片接着当图1 → 这轮复修作废。红框或 note 还在却交给人 → 不得收口。
9. **变色不占 Job 额度**：`colour_cast_fix.py` 是本地像素处理（同 `asset_crop`，不是 `canvas_run_generate`），不计入「同节点 ≤3 次 Job」。不要把调色当成一次抽卡，更不要为修色烧 Job。
10. **结构过关 + 变色未处理 → 不得收口**。收口前必须有 `colour_cast_fix.py` 的 `verdict=pass`（或 `local_residual` 且已在交付话术里说明残留属局部色相、不可全局压）。`omni_compare` 的 `color_bleed` **不能**代替这道门——它评服装串色，不评全局白平衡。
11. 禁止用 Reinhard mean+std 迁移修色偏（实测过冲：背景 Δ +4.4 → −8.6，比缺陷更差）。算子只能是加性偏移，见 `post-refine-colour-match.md` §三。
12. **收口必须主动清理带 box 标记的图**（步骤 4），不等用户开口。`_marked.png` 与带红框废片属纯废片，走 `delete_asset` → `purge_asset` → `Glob` 磁盘核验三步；只软删不核验就报「已清理」= 未完成。
13. 清理时禁止误删保留项：final、参考素材、以及仍被某节点 `result_asset_id` 指向的画布产物（删了画布预览会失效）。删之前先确认对象身份，不要按文件名批量删。
