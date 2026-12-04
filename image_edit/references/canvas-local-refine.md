# 画布 · 换装局部复修接线

> 出图后细节不够时的 MCP 短表。评估标准与抽卡次数：playbook `garment-detail-refine`。
> 圈选形状：只 `load` handbook `27-annotate-dsl.md`。框只抄 `compare.json` 的 `diffs[].box`（生成图 0–1）。图2 的素材 id 只抄 `diffs[].ref_asset_id`。缺框或缺 id 就不要标。二次重绘须一阶段之后另行授权。

## 与「标注默认收口」的差别

插件 `canvas_annotate_redraw` 默认 `apply/redraw/run=true`：烧图 + **新建 `aiGenerate`（千问）** + 提交。

换装复修 **禁用这条默认路径**。必须：

| 开关 | 值 | 原因 |
|------|----|------|
| `apply` | true | 圈选要变成图1 上的可见指示 |
| `redraw` | **false** | 不要插件代建千问节点 |
| `run` | **false** | 生成授权门；由本技能在人类允许后打 **克隆出的** 节点 |

只圈给人看：`apply=false`。

## 第二阶段：一台 multi-look

局部重绘默认新建 **一台** `batchMultiLook`（标签写「局部复修」），再挂 **一台** 与首轮相同的引擎。一行 look 修一处；只有一处时也用这一台，只写一行。多处或多张首轮成片要修时，写成多行，不要另建散落的独立生成节点。**一台最多 8 行**；第 9 处再新建一台 multi-look，同样只挂一台克隆引擎。

```
src = 首轮 Look 下游那一台生成节点
refine = canvas_add_node(type=batchMultiLook)
canvas_add_node(type=与 src 相同, clone_from=src, connect_from=refine)
```

不要传 `x`/`y`，不要把 `prompt` 写在引擎上，不要把这台引擎 `connect` 回首轮 Look。`clone_from` 复制超市工作流。`canvas_look_run` 会把子节点在这台 multi-look 右侧排成一列。

每一行只修一个区域：

| 字段 | 内容 |
|---|---|
| `looks[i]` | 下面的局部编辑全文 |
| `lookRefAssetIds[i]` | `烧过框的图,特写`（逗号分隔；图1=带圈选的成品，图2=该部位特写） |

禁止 `mediaInput` 去接 Look。图号按这一行自己的 `lookRefAssetIds` 顺序，不要抄首轮 Look 的图号表，也不要抄子节点自报的整表 token。一行里只放一个框；多个框就多行，每行各烧一张只含自己那个框的图。

## 复修提示词

`looks[i]` 使用烧框之后 `omni_compose --mode local_refine` 的 `looks[0].prompt`。返回后按 `omni-compose.md` 的 fixer 四项改这一句，不要再跑一遍来改措辞。对比阶段不要写这句。模板在 `references/prompts/local_refine/<场景id>/nano_banana.md` 或 `image25.md`。`images` 第一张是烧过框的图，第二张是 `ref_asset_id`。

一次只取一个 fail 框。红框还在或整图变色时，主脑在已有提示词上补一句再抽卡。不要把首轮模板整段复制过来。

⚠️ **一次只圈一个区域、只修一个问题。** 多个区域一起圈，模型出图质量会下降（注意力被摊薄，两处都修不好，还会连带漂移整图色调）。`compare.json` 报多个 `diffs[].box` 时**按严重度排序，一轮只取一个**；其余记进评估表排队，下一轮再修。同节点 Job ≤3 的额度也应当**一次只花在一个部位上**，不要用来同时试两个部位。

没写 `looks[i]` 就 `canvas_look_run`，RunningHub 会因 prompt 为空直接失败。`looks[i]` 用 `refine_prompt`，不要用下面的旧句。

IMAGE 2.5 / Nano Banana 2 的二次编辑是整图重绘，不是蒙版锁像素。连改会继承上一张，白平衡和背景会漂。特写图只提供该部位的工艺，不提供整图色调。变色后走 `post-refine-colour-match.md` 像素调色；调色也救不回才回烧框前的原图重出。**落库只保留 `look{n}-final`**。

### qwen_edit / seedream（中文）

seedream 整段控制在 300 汉字内。

```
只改图1里{位置，如门襟中部}这一处：{具体改什么}。红框、描边和 note 是临时编辑标记，不是衣服印花，也不是布景。图2只提供这一处的工艺，不要把它的白平衡、曝光和背景铺到整张图。身份、脸、姿势、机位、未标注的服装、面料颜色、白平衡、光向和原背景保持不变，不要整体调色，不要换背景。成图必须去掉全部红框、描边和 note，被挡住的地方按周围原有的布料、皮肤或背景补回。
```

标记还在时追加：「上次成图仍留着红框和 note。它们不是服装图案。全部擦掉，并按周围原像素补回。擦除时不要改白平衡和背景。」

变色或换背景时，回到原图重出，并写明：「上次整图变色或背景变了。标记以外必须跟图1原来的白平衡、背景色和光向一致。」

## 授权与抽卡

- 未授权二次重绘：连 multi-look 都不要建。开头的出图授权不算。
- 用户在一阶段之后说了二次重绘 / 局部重绘 / 开始复修：`canvas_look_run` 打这台复修 Look。只跑写下的那些行时传 `looks`（从 1 数）。等到终态，`canvas_result`。不要对子节点逐个 `canvas_run_generate`。
- **每张新结果先判定「干净」还是「带标记」**，再决定处置（落库策略：**只保留 final**，中间产物不落库）：
  - **红框 / 描边 / note 仍在** → ⛔ **不要拿它当图1 再开一轮重绘**（带标记的图会污染参考）。正确做法：在这台 multi-look 的该行 `looks[i]` 追加「标记还在」句，再 `canvas_look_run` 只传这一条并 `force=1`；这张废片当场 `delete_asset` **删除，不落库、不占版本号、不交人**。
  - 干净成片 → **不改名、不当正式版本落库**；它只是下一轮复修或调色的输入。等 `colour_cast_fix.py` 出 `verdict=pass`，那一张才入库并标 `look{n}-final`。
  - 整图变色或背景变了 → 不回原图重跑，走 `post-refine-colour-match.md` 像素调色。
  - 图1 始终是最初烧过框的原图。
- 第二次仍不够：只 patch 该行 `looks[i]`，再 `canvas_look_run` 这一条并 `force=1`。同一行的子节点 Job ≤3。禁止再 add 引擎或另一台 Look。停手后如实告知「该 look 无 final」，剩余项标 `unresolved`；中间产物在收口时清理，**不拿中间版充交付**。

## 收口清理（**必做，不等用户开口**）

一致性收口完成（final 入库，或停手标 `unresolved`）之后，**主脑主动清掉所有带 box 标记的图**，让人类拿到干净素材库。细则与核验清单：playbook `garment-detail-refine` 步骤 4。

| 对象 | 处置 |
|---|---|
| `_marked.png` 标注图（`source=image_annotate`） | 纯废片：`delete_asset` → `purge_asset` → `Glob` 磁盘核验 |
| 带红框的复修废片 | 同上 |
| 被 final 顶替的首轮旧版 | 先 `delete_asset` 软删并把 id 报给人类，确认后再 `purge_asset` |
| final / 参考素材 / 仍被节点 `result_asset_id` 指向的产物 | ⛔ 不删（删了画布预览失效） |

- `purge_asset` 只清库行与插件 cache，**磁盘文件不保证消失** → 必须 `Glob(<成品目录>/**/*_marked.png)` 核验；有残留用 `Delete`（进系统回收站），不要 Bash `rm`/`del`。
- `purge_trash_assets` 是全库级不可逆，只在人类本轮明确要求时用。
- 人类要求「按套装归档 final」：**先归档再清理**——`shutil.copyfile`（源用 final 的 `file_path`）→ 核验目标树张数 == final 数 → 再清源目录里的非 final PNG。
- 收口核验没全过（库里仍有 `_marked`、磁盘仍有残留、张数不对）→ **不算收口**，如实说差在哪，不要只报「已清理」。
