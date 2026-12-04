---
title: 换装默认必须写「穿着状态」：穿上 ≠ 披挂（实测失败案例 + 默认段落模板）
tags: [garmentswap, wearing-state, drape-failure, nano_banana, image25, default-rule]
platform: -
updated: 2026-09-23T09:40:00Z
---

# 默认规则：garmentswap 提示词必须显式写「穿着状态」

**来源**：2026-09-21 用户明确要求（画布 27 / 28 两轮实测失败后固化为默认）。
**性质**：实测（nano_banana 档，RunningHub 出图，2 次失败 → 1 次修正生效路径已定；image25 档为同段落移植，**未单独实测**）。

## 一、硬规则（默认，不需用户提醒）

生成 garmentswap / keepface / changeface 提示词时，**只要素材里含带袖服装（外套/衬衫/大衣/针织）**，
必须在提示词里写「穿着状态段」，声明**穿上（put on / worn）**，而不是披挂。

缺失该段 = 默认失败。只写 `dress the person in them` / `Both arms go through its sleeves` **不够**。

## 二、实测失败案例

| 轮次 | 档位 | 素材 | 写法 | 结果 |
|---|---|---|---|---|
| 画布27 首跑 | image25 | 大衣/衬衫/裙（人台图） | 六段骨架 + 逐件锁定，无穿着状态段 | 外套**披在肩上**，袖子空垂 |
| 画布27 二跑 | nano_banana | 同上 | Step 2 只写 `Both arms go through its sleeves` | 仍**搭在身上** |
| 画布28 首跑 | nano_banana | 粉色毛呢外套（人台图）等 3 件 | Step 2 同上写法 | 外套**披挂**，用户截图反馈 |
| 画布28 二跑 | nano_banana | 同上 | 加「袖子被手臂填满 + 4 条 NOT 排除」 | 待验收 |
| 2026-09-23 用户按技能出词 | nano_banana2 | 三个场景 | 2026-09-22 短句：`product photo` + `hang down`，且姿势写「不要用文字描述」 | 外套仍披在身上；姿势锁不住。短句作废，改 2026-09-23 穿上句 |

**根因（两条，都不是词不够长）**：
1. **人台素材的肩膀与袖子是空的** → 像素里「空袖垂挂」的特征强于文字，模型照抄素材状态。
2. 只描述「手臂穿过袖子」是**动作**，没描述**结果状态**（袖子被填满、肩缝落在肩点、前襟垂直下垂）→ 模型可以满足字面而仍出披挂。

## 三、穿着状态段模板（默认必写，按档位调结构）

必须同时写「正向状态」+「排除披挂形态」两半。正向半是主力，排除半是补强。

### 正向（结果状态，逐项写死）
- 双臂从肩到腕穿入袖子（both arms threaded through the sleeves from shoulder to wrist）
- **袖子被手臂填满**（the sleeves are FILLED by her arms）← 关键，缺此句最易披挂
- 袖口止于手腕，内搭袖口露出于其外（sleeve ends reach her wrists, inner cuffs showing just beyond）
- 衣身裹住躯干、由肩部承重（the body wraps around her torso, hangs from her shoulders）
- **肩缝正落在肩点**（shoulder seams sit exactly on her shoulder points）← 关键，防「搭在肩头」
- 前襟沿躯干两侧垂直下垂（front panels hang vertically down along both sides）
- 领口框住锁骨，内搭领在其内升起（neckline frames her collarbones, inner collar rises inside it）
- 袖子在手臂弯折处起褶、袖料跟随内部手臂体积（sleeves crease where the arms bend, fabric follows arm volume）

### 排除（只给 image25 / gpt_image，集中一处）
`NOT a cape, NOT a shawl, NOT resting on her shoulders with empty hanging sleeves, NOT pushed back behind her arms, NOT held in the hands.`
⚠️ `nano_banana` **整段不要抄这句**。见下一节。中文原生档（seedream / qwen_edit）也改正面陈述：「袖子被手臂撑满、肩缝在肩点」。

### 各档落位
| 档位 | 放在哪 |
|---|---|
| `image25` / `gpt_image` | 独立一段 `[WEARING STATE · DEFAULT AND MANDATORY]`，紧随【服装锁定】之后、【层次】之前；并在 `[DO NOT CHANGE]` 补 `do not turn the jacket into a draped cape or shawl; do not leave the sleeves empty`，`[AVOID]` 补 `a cape-like draped jacket, empty hanging sleeves` |
| `nano_banana`（含 Nano Banana 2 / Gemini 3.1 Flash Image） | 用下一节。关系动词放在该件衣服的第一句，结果句紧跟。不要独立负面段，也不要写进六段骨架 |
| `seedream` / `qwen_edit` | 中文正面句，压在 300 汉字预算内优先保留「袖子撑满/肩缝在肩点」，可删氛围词 |

## Nano Banana 2：穿上句（2026-09-23）

依据：Gemini API 多图试穿例句 `let the woman wear it`；Google Cloud 2026-03-05 的正面叙述与「强动词开头」。Nano Banana 2 先理解提示词再作图，提示词里出现的名词会被当成要画的东西。

**2026-09-22 那版短句作废。** 原文是 `The jacket is a product photo` + `front panels hang down`。用户按技能出词后外套仍披在身上。`product photo` 把衣服当成贴上去的商品，`hang` 与 `drape` 是同一类词。再叠加六段骨架里的 `natural drape`，推理步骤会走向披挂。画布 27/28 已证实只写 `Both arms go through its sleeves` 也不够：那是动作，不是袖管里已经有手臂的结果。

**全文禁止**：`cape`、`shawl`、`drape`、`draped`、`draping`、`hang`、`hanging`、`empty`、`product photo`、`NOT a`、`do not leave the sleeves`、`不要披`。人台空袖不要写进 prompt。下摆长度写 `the hem ends at the knee`，不要写 `hangs to the knee`。

带袖外套，作为该件的**第一句**（英文，替换尖括号）：

```
Take the <coat> from 图N and dress her in it. She wears it with both arms inside the sleeves from shoulder to wrist. The sleeve fabric follows the volume of those arms. The shoulder seams sit on her shoulder points. The front panels lie along the front of her torso.
```

衣物图已经是真人双臂入袖时，删掉前两句里的来源说明，只留 `She wears the <coat> from 图N with both arms inside the sleeves...` 这一结果。

姿势是双手插兜时再加一句，点明口袋属于哪一件（通常是外套，不是裙子）：

```
Both hands go into the jacket's hip pockets. The pocket openings are on the jacket. The skirt keeps one continuous outer surface over the legs.
```

裙子本身没有口袋、姿势又不是插兜：不要写口袋。手停在裙外时写手实际放在哪（髋上、身侧）。

不要再加收束禁止项。上面五句已经是结果。

抽卡只替换失败的那一件的穿上句。不要把 image25 的 NOT 清单、也不要把 `natural drape` 补回来。

### 同一件外套，袖子随姿势改最后半句
- 垂手：`The sleeve fabric follows her arms straight down and creases softly at the elbow.`
- 叉腰：`The sleeves bend at the elbows and her hands rest on her hips on top of the jacket.`
- 插兜：只在姿势参考就是插兜时写上一节的口袋句
- 单臂后抬：`That sleeve follows the raised arm, with the arm inside it.`
- 双臂交叠：`The two sleeves cross on the front of her torso, with both arms inside them.`

## 四、验收增项（出图后必查，放大 100%）

- [ ] 袖子内部有手臂体积（不是空筒垂挂）
- [ ] 肩缝位置 = 肩点（不是搭在肩头外侧/滑到上臂）
- [ ] 前襟垂直下垂且与躯干有遮挡关系（不是浮在身体后方）
- [ ] 领口内可见内搭领（不是整片披布盖住颈肩）
- [ ] 袖口与内搭袖口的层叠关系正确
- [ ] 插兜时手在外套口袋里，裙子表面连续（手没有没进裙身）

## 五、若加了段落仍披挂（按顺序，不要继续堆词）

1. **换素材（最有效）**：图2 改用「外套穿在真人身上、双臂入袖」的实拍。人台空袖会持续把模型往披挂带，这是像素权重问题，不是提示词问题。
2. **改素材**：把人台图的空袖区域裁掉/补实后重新入库，减少「空袖垂挂」视觉暗示。
3. **换档**：穿上句仍披挂或手仍进裙子 → 试 image25，并改用 image25 的穿着状态段（含 NOT 清单）。不要在 nano 提示词里补 NOT，也不要加回 `drape` / `hang`。
4. **多跑几张挑**：左右侧/微表情属模型弱项，堆词会挤占服装锁定段权重，得不偿失。

## 六、边界（写进交付话术）

- 结构性特征（袖子是否填满、肩缝位置、层次遮挡）可写死生效。
- 珍珠饰边的**单颗排列数量**、亮片**个体颗粒**在输出分辨率不足时仍会糊 → 分辨率上限，堆词无效。
- 本 playbook 的 image25 段落为**移植未实测**，禁止把 nano_banana 的生效结论外推为 image25 已验证。
