# omni_compose — 模板 + 参考图 → 成稿

> 脚本：`skills/user/image_edit/scripts/omni_compose.py`
> 主脑选定未填模板。独立 omni 看着该 look 的参考图填槽，返回可直接贴上画布的提示词。
> 成稿写入 `looks[i]`，不是画布节点的 `systemPrompt`（该栏保持空白）。

## 主脑做什么

1. 只打开 `references/prompts/<场景id>/nano_banana.md`、`image25.md` 或 `qwen_image_21.md` 这一份。不要打开 scene 全文，也不要打开 `prompts/README.md`。尖括号槽位保留，不要用识别结果填槽。`qwen_image_21` 模板里的 `<imageN>` 是图号，不是待填槽。
2. `Write output/files/compose/plan.json`（路径只进 JSON）。
3. `python <技能包绝对路径>/scripts/omni_compose.py --args-file output/files/compose/plan.json`
4. `Read output/files/compose/compose.json`。按下面的 fixer 四项改完再 patch。`lookRefAssetIds` 按同一条 `members` 的 `aid` 顺序写。不要读 `raw/`，不要读 `recognize.json`。

## fixer（成稿返回后做一次，不打回 omni）

每条 `looks[].prompt` 只改文字，不重跑 compose。四项都过再贴画布。

| 项 | 改什么 |
|---|---|
| 逻辑 | 图号与 `members` 一致。外套、内搭、下装各指自己的图。特写句指向真正那一件。口袋在外套或下装上，下装写 `bottom`。全身档只留「头、脚、地面入镜」，不要同时写「下缘在大腿」。`qwen_image_21` 改核对 `<imageN>`，不要改回 `图N`。 |
| 防漂移 | 删掉 `drape`、`hang`、`cape`、`shawl`、`product photo`、`drapery`。不补织法、光泽、褶皱种类、tailored、relaxed、oversized，也不补中文的织法、光泽、垂坠。`qwen_image_21` 用中文，脸和衣服只指向 `<imageN>`。其它档件名用英文加颜色。删掉 `has no`、`no visible`、空引号、`: .` 空行。 |
| 符合模板 | 人、姿势、相机、穿着（袖管、肩缝、前襟）还在。`nano_banana` / `image25` 保留 `The cloth is the cloth in 图N`。`qwen_image_21` 保留「布就是 `<imageN>` 里的布」和「只按角色保住」。缺的从该份模板补回一句。不另起一套结构。 |
| 删重复 | 同一句相机、同一句「不要编造」、同一件衣服说两遍，只留一句。 |

`status=failed` 且 prompt 为空：最多再跑一次 compose。不要从零编一条提示词。

局部重绘的成稿同样过这四项：图1 只是烧过框的成品，图2 只是这一处特写，只留一件改动，红框移除句留着。

脚本会删掉模板里指向「这条 look 没有的图号」的句子，所以三件衣服的模板用在只有外套时，不会留下 `图3`。

## 局部重绘（烧框之后）

对比只出框和分数。红框烧进像素之后另跑一次，图号重新从这两张图排：

```json
{
  "mode": "local_refine",
  "engine": "nano_banana",
  "template": "<local_refine 模板代码块>",
  "images": [
    {"role": "marked_result", "id": 501},
    {"role": "closeup", "id": 181}
  ],
  "out": "output/files/refine_compose"
}
```

`images` 只能两张。第一张是烧过框的图，第二张是该条 `ref_asset_id`。成稿只使用 `图1` 和 `图2`。

## plan

```json
{
  "mode": "pose_framing_garmentswap",
  "engine": "nano_banana",
  "template": "Edit 图1. Change only the clothes. The person is the person in 图1.\nHer body matches 图1: <pose, one sentence>.\nTake the coat from 图2 and dress her in it. <wearing-state sentence>.",
  "forbid": ["drape", "hang", "cape", "shawl"],
  "hero": ["C:\\\\Users\\\\…\\\\模特.jpg"],
  "garments": ["C:\\\\Users\\\\…\\\\外套.png"],
  "materials": [],
  "looks": "modelA",
  "out": "output/files/compose"
}
```

| 字段 | 作用 |
|---|---|
| `mode` | 与场景 id 同名 |
| `engine` | `nano_banana` / `image25` / `seedream` / `qwen_edit` / `qwen_image_21`。只告诉 omni 这是哪一档 |
| `template` | 未填模板。`qwen_image_21` 的图号写成 `<image1>`，其它档写成 `图1` |
| `forbid` | 成稿里不许出现的词。nano 带袖任务至少带上表里那四个 |
| `hero` / `refs` / `garments` / `materials` / `looks` | 与 `omni_recognize` 相同。一条 look 一张调用，图号顺序即附件顺序 |
| `dry_run` | 只排出图号，不调用模型 |

keepface / changeface：`图1` = hero，`图2` = 一张 refs，每张 refs 一条 look。garmentswap 不展开笛卡尔积。

一条 look 的参考图超过 8 张先拆 look。不要 `run_py`，不要把中文路径写进命令行。
