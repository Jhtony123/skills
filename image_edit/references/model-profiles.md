# 出图引擎档位（按模型分档的提示词规范）

> **为什么必须有这份文件**：各家官方对「换装类编辑提示词该怎么写」的口径**互相矛盾**，不存在通用写法。
> - Seedream 官方明示 prompt **超过 300 汉字就会丢细节**；
> - Qwen-Image-Edit 官方 messages **只收 1–3 张图**，且官方示例风格是逐件枚举长描述；
> - Google 官方主张「强参考图 + 有限修改范围 优于 长提示词」，但同时有「高保真细节保留」章节要求**详细描述**要保留的细节；
> - 本技能实测档 IMAGE 2.5 用 10 张参考图 + 逐件锁定段落跑通。
>
> **结论：先定引擎，再写词。** 引擎未确认时写出来的提示词，换引擎即作废。
> 依据来源见 §六。研究日期 2026-09-20；`nano_banana` 按 Google 官方提示指南复核于 2026-09-23。

## 一、总表（写词前先看这张）

| 档位 id | 引擎 | 参考图上限 | 提示词长度预算 | 图号写法 | 换装 prompt 风格 | 引擎侧参数 |
|---|---|---|---|---|---|---|
| `image25` | **全能图片G IMAGE 2.5 Sunburst（RunningHub）= OpenAI `gpt-image-2.5-sunburst`**（同源，用户 2026-09-20 确认） | **10 张（本技能实测）**；官方文档未明示 API 硬上限（示例 5 张；二手称 ≤16，未采信） | **无字数红线**（官方：`Long prompts can work well`）；但迭代要单点小改 | `图1`/`图2`… 首次出现即绑语义（官方等价写法：`Image 1: …` 索引+描述） | 六段骨架 + 逐件【服装锁定 · 图N】+【材质质感】；官方另有 §5.2 虚拟试穿**极简整段模板**（见 §三 选用规则） | `quality="high"`（细节/身份敏感）；`input_fidelity` **已禁用**；size ≤2560x1440 为可靠上界 |
| `seedream` | 火山 Seedream 4.x/5.x（即梦同源） | 单次 ≤10 张 | **≤300 汉字 / ≤600 英文词（官方红线）** | `图1`/`图2`，须逐图点名各自参考什么 | 官方极简式 + 变化动作/对象/特征；细节靠图不靠词 | 关 `sequential_image_generation`；`prompt_extend` 谨慎开 |
| `nano_banana` | Google **Nano Banana 2** = Gemini 3.1 Flash Image（`gemini-3.1-flash-image`）；Pro = Gemini 3 Pro Image | **最多 14 张**。Banana 2：角色一致性最多 **4** 张人物图，高保真物体最多 **10** 张 | 无硬上限。脸和面料靠图，不靠形容词 | 画布槽位仍写 `图1`（直连 API 才用 `image 1`） | **叙事编辑式**：一句姿势 + 穿上的结果。脸与面料只指向图号。logo / 水印 / 文字 / 图案写出来 | 输出 2K/4K；编辑只改一件事 |
| `qwen_edit` | 阿里百炼 Qwen-Image-Edit | **1–3 张（官方硬限）** | 官方风格＝逐件枚举长描述，无字数红线 | `图1`/`图2` 或 `[图1]`，**必须与 image 数组顺序一一对应** | `图1中的女生穿着图2中的黑色裙子`；服装文字用引号 + 描述字体 | 简单指令才开 `prompt_extend`（会重写描述） |
| `qwen_image_21` | **Qwen-Image-2.1** | 开源管线最多 **10** 张参考图。百炼旧编辑接口的 1–3 张不要套到本档 | 中文一段。比例不写进正文 | `<image1>` / `<image2>`，编号等于附件顺序。不要写 `图N` | 只改点名的属性并写足；脸和衣服指向标签，不重绘外观 | 节点画幅承接画布那张的比例，正文不写 `wh_ratio` |
| `gpt_image` | OpenAI 其它 gpt-image 型号（`gpt-image-2` / `2.5-flare` / `1.5` / `1-mini`） | 官方示例 5 张跑通；API 上限官方未明示 | 同 `image25`（无红线） | `Image 1: …` 索引 + 描述 | **与 `image25` 同一套写法**（官方 §5.2） | `quality` medium/high；`input_fidelity` 仅 `1.5`/`1`/`1-mini` 支持 `high` |
| `unknown` | 用户没说 / 说了但不在上表 | — | — | — | **停手先问**（见 §二），或按 `image25` 写并在交付里声明「引擎未确认」 | — |

> ✅ **同源已确认（用户 2026-09-20）**：画布在用的「全能图片G **IMAGE 2.5 Sunburst**（RunningHub）」
> 就是 OpenAI **`gpt-image-2.5-sunburst`**（官方 SDK `ImageModel` 枚举内的型号）。
> 因此：**`image25` 档＝官方口径 + 本技能实测双重依据**，是四档里唯一两者都有的档位，可放心当默认档。
> `gpt_image` 档保留，仅用于用户指名要用**其它** gpt-image 型号（如 `2.5-flare`）；写法与 `image25` 相同。
> ⚠️ 唯一未证实项：官方文档的 `size`/`quality` 约束是 API 参数，**RunningHub 画布节点是否原样暴露这些字段未核对**
> （技能硬边界：画幅等引擎字段主脑不可写，只提示用户在节点 Dock 改）→ 参数建议**以「给用户在 Dock 设」的话术交付**。

## 二、引擎确认门（硬门，未过不得写词）

**触发**：任何要产出提示词的任务（三个场景都适用，garmentswap 尤其）。

**判定「已确认」的四种情况**（满足任一即不再问）：

1. 用户本轮或以往明确说了引擎名（"用即梦"/"Seedream 4.5"/"Nano Banana"/"Qwen 图像编辑"/"全能图片G"/"IMAGE 2.5"）。
2. 用户 cite 的画布节点**已经挂了引擎**：`canvas_get_node` 看下游 runninghub 子节点的模型字段，读到什么就是什么。
3. 用户 cite 了工作流/预设且其中已绑定引擎档。
4. 同一会话内已确认过引擎，且用户没有改口。

**否则必须问**，用 `present_structured_options` 一次给出候选（不要开放式问「你想用什么模型」）：

```
选项建议（按用户环境可得性排序）：
- 全能图片G IMAGE 2.5 Sunburst / RunningHub（= gpt-image-2.5-sunburst；本技能实测档 + 官方有虚拟试穿专章，默认推荐）
- 即梦 / Seedream（≤300 汉字，写法要极简，细节靠素材图）
- Nano Banana / Gemini（≤14 图，可 4K，官方有虚拟试穿模板）
- Qwen-Image-2.1（`qwen_image_21`：中文一段，正文 `<imageN>`，开源最多 10 张参考图）
- Qwen-Image-Edit（旧档 `qwen_edit`，只能 1–3 张图，多图任务需先拆）
- 其它 GPT-Image 型号（gpt-image-2 / 2.5-flare / 1.5）——写法同上第 1 项
- 其他 / 我先不定（按实测档写，交付里声明引擎未确认）
```

> 用户答「IMAGE 2.5」「全能图片G」「GPT-Image 2.5」「sunburst」中任一 → 都归 `image25` 档（同源已确认）。
> 只有明确指名**其它**型号（如 `2.5-flare`）才走 `gpt_image` 档，且两档写法一致。

**问法要点**：

- 缺供应商或模型时，并进 SKILL.md 第 1 步的连续补完，不要另开一轮引擎问答。用户已经写了平台和模型（如 RunningHub + nano_banana2）就不要再问。
- 问的是**「用哪个供应商节点、哪个模型」**，不是「要不要我帮你选」。6 项都齐、且本轮已授权出图，才代挂一台已上架引擎并 MCP 开火。不要点页面按钮。
- 用户选「我先不定」→ 按 `image25` 档写，交付第 ① 项前加一行声明：
  「本次按 IMAGE 2.5 档撰写；若改用 Seedream 需压缩到 300 字内、改用 Qwen 需把参考图减到 3 张。」

**红线**：**禁止**因为「上一轮用的是即梦」就默认本轮也是即梦；跨会话更不得沿用。

## 三、逐档写法细则

### `image25`（= `gpt-image-2.5-sunburst` · 实测档 · 默认）

**本档是四档里唯一「官方口径 + 本技能实测」双重依据的档位**，官方 Cookbook §5.2 虚拟试穿专章直接适用。

- **默认极简叙事式**（2026-09-23 A/B 改判，见 `scene-pose_framing_garmentswap.md` §三）：先说做什么 → 要求 id/姿势/取景不变 → **只加离散细节件（扣子/logo/水印/文字/印花）**。400–900 字符。
- ⛔ **面料材质描述不进提示词**（任何件数都不进）：`material_lock_zh` 只用于 `omni_compare` 与复修阶段。有特写图也只点名「图K 是图N 那块布的近景」，不写织法/光泽/厚度。
- 六段骨架（`prompt-skeleton.md`）**不再是默认**，只作**升级件**：脸漂→加身份锁定段；披挂→加穿着状态；同色混→加区分句；拉远→加取景优先句；扣子错→单列纽扣结构段。一次只升一层。
- 实测有效项（garmentswap 首跑，10 张参考图 / 2 张成品）：逐件点名图号防错位、「特写不提供款式信息」声明、鞋类例外条款（未给素材时点名沿用图1 的鞋）。
- 实测弱项：被遮挡的内层工艺细节必丢、长度锚点轻微漂、左右侧与微表情锚不住 → **靠重跑筛，不靠堆词**。
- 局部重绘变色（2026-09-22，OpenAI Image prompting + GPT Image 2.5 编辑指南）：二次编辑会整图重绘，连改会继承上一张而不是原像素，白平衡和背景会漂。写法用 Change / Preserve / Exclude：只改框内一件事；锁死身份、姿势、机位、未标注服装、白平衡、光向、背景；特写图只提供工艺，不提供整图色调。变色后不要拿变色成片再当图1，回到烧框前的原图重来。要像素级不变的区域交给人用 PS 合成。Nano Banana 2 同样是场景级重绘，不是蒙版锁像素：句尾加 preserve lighting, white balance, and background；一次只改一处。

#### 逐件枚举 vs 官方极简 —— 选用规则（同源后必须讲清）

官方 §5.2 模板**不逐件枚举款式**，只用 `the provided clothing images` 集体指代，细节全交给图像；
而本技能实测必须逐件锁定（混色/合并/层次错乱是真发生过的事故）。**两者不矛盾，按件数选**：

| 情况 | 用哪种 | 理由 |
|---|---|---|
| 衣物 **≤2 件**、无异质面料混搭 | **官方极简式**（集体指代 + 锁人 + 合体度 + 光照一致） | 件数少不会混色，堆词反而挤占权重（实测：堆词得不偿失） |
| 衣物 **≥3 件**，或含**异质面料**（毛呢 + 亮片 + 雪纺等同框） | **逐件锁定**（本技能六段骨架 + 逐件【服装锁定 · 图N】+【材质质感】） | 实测防混色/防串味正是靠逐件划界；首跑 3 件 + 6 张材质特写即属此类 |
| 同一件出图后**混色/串味/层次错** | 从极简式**升级**到逐件锁定 | 官方「漂时 re-specify critical details」的具体做法 |

> 官方极简模板整段见 §三 `gpt_image` 小节（两档共用）。

#### 官方参数 → 本档落地指引（补首跑「成品仅 1086×1448 偏小」的缺口）

| 项 | 官方约束 | 本档建议（**以「请用户在节点 Dock 设」的话术交付，主脑不代写引擎字段**） |
|---|---|---|
| `quality` | low / medium / high；官方：身份敏感编辑要比对 medium/high；细节重要时 `set quality="high"` | 换装/换脸一律 **high**；官方试穿示例用 medium，但那是 4 件衣物的小样验证 |
| `size` | 最长边 <3840；两边为 **16 的倍数**；长短边比 ≤3:1；总像素 ∈ [655,360 ; 8,294,400]；**>2560x1440 官方标 experimental（结果更不稳）** | **可靠上界 `2560x1440`**。首跑 1086×1448 远低于此 → 织法纹理/刺绣必糊，这是**分辨率问题不是提示词问题**，先提分辨率再改词 |
| 常用档 | `1024x1536`（竖构图，官方试穿示例值）/ `1536x1024` / `1024x1024` / `2560x1440` | 竖构图人像先 `1024x1536` + high **验款式与身份**，确认无误再上 2K 出终稿；不要一上来 4K 反复重跑 |
| `input_fidelity` | ⚠️ **对 gpt-image-2 系已禁用**（官方：输出本身已高保真） | **不能靠它锁脸**，身份锁定只能靠提示词（`identity-lock.md` 全套照用） |
| 输入图数 | 官方示例 5 张跑通；API 硬上限官方未明示（二手称 ≤16，未采信） | 本技能实测 **10 张可用**；>10 张先小批试，不要一次全塞 |

#### 官方两个本技能原本没写的维度（建议补进【材质质感】段）

1. **合体度**：`realistic fabric behavior` + `draping, folds, occlusion`（垂坠/褶皱/**遮挡关系**）+ `fitting naturally to her existing pose and body geometry`
   → 与本技能实测弱项呼应：官方也认为遮挡关系要显式写。
2. **光照一致性**：`match lighting, shadows, and color temperature`，落点 `naturally worn—not pasted on`（不像贴上去的）。

**材质纹理钩子**（官方 §4.3）：`explicitly ask for real texture (pores, wrinkles, **fabric wear**, imperfections)`；
**避免**暗示棚拍抛光的词（studio polish / staging）——否则模型默认走"干净抛光"，面料磨损与织纹出不来。

⚠️ 官方禁止句式含 `do not add accessories`，与本技能**鞋类例外条款冲突**（未给鞋素材时要显式放行沿用图1 的鞋）→ **以用户意图为准**，需在提示词里显式放行。

### `seedream`（官方 300 字红线）

- **减法优先级**（超长时按此顺序删，最后才动逐件锁定行）：
  1. 氛围词 / 搭配建议 / 营销话术（"适合通勤""高级感"）
  2. 与素材图重复的视觉描述（图里已经看得见的款式细节）
  3. 重复锁定（【锁定清单】与【服装锁定】内容重叠的部分 → 只留一处）
  4. 【禁止改变】长清单 → 压成一句
  5. **逐件锁定行（最后才删；删到这一步说明素材件数已超该引擎承载力，回报用户减件或换引擎）**
- **官方编辑公式**：`变化动作（替换/添加/移除/参考）+ 变化对象（服装/主体/背景/光影）+ 变化特征`。
  换装最小式：`将图1的服装换为图2的服装`（官方示例原文）。
- **多图必须逐图点名各自参考什么**（官方：「明确指出不同图片需参考/编辑的不同元素可提高精准度」）。
- 输入约束（官方）：宽高比 ∈ [1/3, 3]；单图 ≤10MB；总像素 ≤6000×6000。**超限先报用户，不要硬试**。
- 参数：关 `sequential_image_generation`；`prompt_extend` 会重写描述、可能冲淡锁定词 → 默认不开，
  仅当指令过于简短（如只有一句换装式）时才开。

### `nano_banana`（Google · Nano Banana 2 = `gemini-3.1-flash-image`）

Nano Banana 2 先读懂提示词再作图（Google Cloud，2026-03-05）。没写进句子里的姿势、穿法，推理步骤没有东西可锁。本档**不套** `prompt-skeleton.md` 六段骨架。

**官方依据（2026-09-23 核对原文）**

| 来源 | 要用的写法 | 不要照搬的句子 |
|---|---|---|
| [Gemini API 图像提示指南](https://ai.google.dev/gemini-api/docs/image-generation) | 叙事段落。编辑只改一处。多图例句：`Take the blue floral dress from the first image and let the woman from the second image wear it.` 复杂姿势另附姿势图。 | 同段的 `Generate a realistic, full-body shot` 会换掉景别。官方「把脸写成具体特征」**不用于本档**：用户 2026-09-23 确认脸跟参考图走，文字五官省略。徽标、文字仍按官方写出来。 |
| [Google Cloud Ultimate prompting guide](https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-nano-banana)（2026-03-05） | 强动词开头。有参考图的公式：`[参考图角色] + [关系指令] + [新画面]`。生成公式里 **Action（姿势）是必填槽**。正面叙述（写要看到的），用摄影词控制镜头。 | `no cars` 这类否定。`drape` / `cape` / `NOT a cape` 会让模型去推理「披」。 |
| Gemini 3.1 Flash Image 模型页 | 最多 14 张：其中人物一致性最多 4 张，高保真物体最多 10 张。 | 衣物图里若有另一张人脸，会占掉人物名额并抢身份。平铺、挂拍、无人台优先。 |

**本档五条硬规则**

1. **一句姿势，绑到姿势来源图。** 用 `recognize.json` 的 `pose`，逐项译成英文，不加情绪词。keepface / changeface 的姿势来源是 `图2`，garmentswap 是 `图1`。不写这句 = 换装被画成正面展示站姿（用户 2026-09-23：按旧技能出词，姿势锁不住）。
2. **人只指向参考图。** 写 `The person is the person in 图N.` 不写脸型、眼、眉、鼻、唇、年龄、肤质，不把 `identity_anchor_zh` 翻译进提示词。不写 `Do not redesign, beautify, make younger or older, or replace her identity.` 以及 `[DO NOT CHANGE]`、`[AVOID]`、`NOT a cape`、`do not rewrite or add pose`。
3. **面料只指向图，文字和图案要写出来。** 织法、光泽、厚度、起绒、垂坠不写。衣物图或材质特写用 `The cloth is the cloth in 图N.` 点到即可。logo、水印、衣服上的文字、印花或排列图案要写出内容（刻字原文照抄，如 `"CHIU SHUI"`）。没有这些就不要编一句。
4. **带袖外套**：关系动词在前（`Take the coat from 图N and dress her in it`），紧接着穿上的结果句。全文不要出现 `drape`、`draped`、`cape`、`shawl`、`hang`、`empty`、`product photo`。句子见 `wearing-state-not-draped.md`。
5. **镜头只写正面景别**，按档二选一，不要两套叠在一起：
   - 裁切：`medium-full shot matching 图N, the frame ending at <mid-thigh / the upper calves>.`
   - 全身：`full-length shot matching 图N, head to feet, the ground visible, the same camera distance as 图N.`

**可直接套的关系句（尖括号替换；图号保持 `图1`）**

换衣不换脸（姿势在模特图 `图1`）：

```
Edit 图1. Change only the clothes. The person is the person in 图1.
Her body matches 图1: <pose, one sentence>.
The camera is a <framing sentence>.
Take the <coat> from 图2 and dress her in it. <wearing-state sentence>. The cloth is the cloth in 图2.
Take the <inner top> from 图3 and the <bottom> from 图4 and dress her in those too. Their cloth is the cloth in those images.
<marks: logo, watermark, printed text, or pattern, only when present>.
Light and the background stay as in 图1.
```

保脸改姿势（人与衣服在 `图1`，姿势在 `图2`）：

```
Using 图2 as the body structure and 图1 as the person, make one photograph in the same studio.
The person and the clothes are the person and the clothes in 图1.
Her body matches 图2: <pose, one sentence>.
The camera is a <framing sentence tied to 图2>.
<marks on the clothes, only when present>.
```

换脸不换衣（衣服在 `图1`，人与姿势在 `图2`）：

```
Using 图2 as the person and the body, and 图1 as the clothes only, make one photograph.
The person is the person in 图2. Her body matches 图2: <pose, one sentence>.
The camera is a <framing sentence tied to 图2>. Background and light stay as in 图2.
Dress her in the clothes from 图1. The clothes and their cloth are the clothes in 图1.
<wearing-state sentence if a piece has sleeves>.
<marks on 图1, only when present>.
```

整段模板在对应 `scene-*.md` 的 nano 小节。多件衣服靠图号分开（`图2` 是外套，`图3` 是内搭），不写面料形容词。

- 输出能选 2K/4K 就选。低分辨率下织纹必糊。
- 节点若有 thinking 档：复杂换装用更高一档；没有这个字段就不要在提示词里提。
- 同一条 look 仍只改一个失败点。左右手镜像写清一次「哪只手臂」后仍反，重抽，不要再加一段姿势。

### `qwen_edit`（1–3 图硬限 → 本技能多数场景装不下）

- **先做素材预算校验**：
  - `pose_framing_keepface` / `changeface`（人物图 + 1 张姿势参考）= 2 张 → **可用**。
  - `pose_framing_garmentswap`（模特 + N 件衣物 + M 张材质特写）= 常 ≥4 张 → **超官方上限**。
- **超限时按此顺序处置（先告知用户，不要默默降级）**：
  1. **拼图**：用 `pose_toolkit sheet` 把同类素材（多件衣物 / 多张材质特写）拼成 1 张，
     占 1 个图号；提示词里逐格点名（"图2 左格＝大衣，中格＝内搭，右格＝下装"）。
     ⚠️ 拼图会**降低单件像素**，与「细节靠像素」冲突 → 拼完必须告知用户这一取舍。
  2. **减件**：只保留用户最在意的 1–2 件，其余在提示词里用文字描述（文字描述精度低于素材图）。
  3. **换引擎**：件数不可减 → 建议改用 `image25`（10 图）或 `nano_banana`（14 图）。
- 服装上的文字：**引号包裹原文 + 描述字体风格 + 位置**（官方示例：`人物穿着粗笔刷字体的"千问图像"的黑色卫衣`）。
- 官方描述风格＝逐件枚举「颜色 + 图案 + 材质 + 品类」（例："带有紫色星星图案的深蓝色围巾"）。
- `prompt_extend=True` 官方注明「对描述性不足、较为简单的 prompt 提升明显」→ 逐件枚举的长 prompt **不要开**。

### `qwen_image_21`（Qwen-Image-2.1）

本档不是 `qwen_edit`。提示词按 [qwen-image-2.1-skill](https://github.com/iamyoki/qwen-image-2.1-skill/tree/main) 所载的官方编辑规格来写：属性解开、多图标签、中英分轨。三个场景的成稿在 `references/prompts/<场景id>/qwen_image_21.md`。

- **只改点名的那一项，并写足。** 换装只改衣服；保脸只改姿态和取景；换脸只把 `<image1>` 的衣服换到 `<image2>` 的人身上。没点名的脸、衣服、背景按角色保住，不要把外观再描写一遍，写细了模型会重绘。
- **身份和款式指向图。** 不写五官，不写织法、光泽、垂坠。看得清的文字、logo 用英文直引号照抄。
- **图号是 `<imageN>`。** 第 1 张附件 = `<image1>`，与 `members` 顺序一致。不要写成 `图1`。成稿收成一段，不要把画幅比例写进正文。
- **张数。** 开源 README 写最多 10 张参考图（[Qwen-Image-2.1](https://github.com/QwenLM/Qwen-Image-2.1)）。超过 10 张先告诉用户，再拼图或减件。百炼文档里「1–3 张」属于旧的 Qwen-Image-Edit 接口，不要当成这一档的上限。
- 用户用中文下指令，成稿用中文。衣服上要画出来的字保持原文。

### `gpt_image`（OpenAI 其它 gpt-image 型号 · 写法与 `image25` 相同）

> 适用范围：用户指名用 `gpt-image-2` / `2.5-flare` / `1.5` / `1-mini`。
> **`gpt-image-2.5-sunburst` 就是本技能实测档 `image25`**（同源已确认，见 §一）→ 用 sunburst 时看 `image25` 小节。
> 下方官方原文两档共用。

官方 Cookbook §5.2「Virtual Clothing Try-On」原话（可直接当规范用）：

> Virtual try-on is ideal for ecommerce previews where **identity preservation is critical**.
> The key is to **explicitly lock the person** (face, body shape, pose, hair, expression) and allow changes
> ***only*** to garments, then require **realistic fit (draping, folds, occlusion)** plus
> **consistent lighting/shadows** so the outfit looks **naturally worn—not pasted on**.

**官方整段 prompt（原样抄，方括号替换）**：

```
Edit the image to dress the [woman] using the provided clothing images. Do not change her face,
facial features, skin tone, body shape, pose, or identity in any way. Preserve her exact likeness,
expression, hairstyle, and proportions. Replace only the clothing, fitting the garments naturally
to her existing pose and body geometry with realistic fabric behavior. Match lighting, shadows,
and color temperature to the original photo so the outfit integrates photorealistically, without
looking pasted on. Do not change the background, camera angle, framing, or image quality, and do
not add accessories, text, logos, or watermarks.
```

**官方写法与本技能六段骨架的 5 点关系（`image25` 档同样适用，两档同源）**：

1. **官方不逐件枚举服装**：整段只用 `the provided clothing images` 集体指代，
   **细节完全交给图像**（官方示例一次传 5 张：人物 1 + 衣物 4）。
   → **与本技能逐件锁定并非对立，而是按件数分工**：≤2 件且无异质面料混搭 → 用官方极简式；
   ≥3 件或含异质面料（毛呢 + 亮片 + 雪纺同框）→ 用逐件锁定（实测防混色/防串味正靠此）。
   选用表见 §三 `image25` 小节。
2. **但图号仍要绑**：官方 fundamentals 要求多图输入「**按索引 + 描述**引用」（`Image 1: product photo… Image 2: style reference…`），
   并说明它们**如何交互**（`apply Image 2's style to Image 1`）。图号用英文 `Image 1/2`，同篇统一。
3. **官方多了两个本技能没写的维度**，建议补进【材质质感】段：
   - **合体度**：`realistic fabric behavior` + `draping, folds, occlusion`（垂坠/褶皱/**遮挡关系**）+ `fitting naturally to her existing pose and body geometry`
   - **光照一致性**：`match lighting, shadows, and color temperature`，落点是 `not pasted on`（不像贴上去的）
4. **材质纹理的官方钩子**（§4.3 写实章节原话）：
   `explicitly ask for real texture (pores, wrinkles, **fabric wear**, imperfections)`；
   **避免**暗示棚拍抛光的词（studio polish / staging）；`When detail matters, set quality="high"`。
   → 面料磨损、织纹、瑕疵要**显式点名**，否则模型默认走"干净抛光"。
5. **禁止项用官方句式**：`do not add accessories, text, logos, or watermarks`（注意：连"不要加配饰"都写了，
   与本技能鞋类例外条款冲突时**以用户意图为准**，需显式放行）。

**参数（官方示例值 + 约束）**：

| 项 | 值 / 约束 |
|---|---|
| `model` | `gpt-image-2`（官方推荐默认）；枚举另含 `gpt-image-2.5-sunburst`、`gpt-image-2.5-flare`、`gpt-image-1.5`、`gpt-image-1-mini` |
| `quality` | `low` / `medium` / `high`。**身份敏感编辑与细节优先 → 官方要求比对 `medium`/`high`**；官方试穿示例用 `medium` |
| `input_fidelity` | ⚠️ **对 `gpt-image-2` 已禁用**（官方：输出本身已高保真）；`gpt-image-1.5`/`1`/`1-mini` 才支持 `high` |
| `size` | 最长边 <3840px；两边均为 16 的倍数；长短边比 ≤3:1；总像素 ∈ [655,360 ; 8,294,400]。**>2560x1440（2K）官方标注为 experimental，结果更不稳定** |
| 常用档 | `1024x1536`（竖构图，官方试穿示例值）/ `1536x1024` / `1024x1024` / `2560x1440`（可靠性上界） |
| 输入图数 | 官方示例一次 5 张跑通；**API 硬上限官方文档未明示**（二手资料称 ≤16，**未采信**）。件数多时先小批试 |

**长度**：官方明示**无字数红线**，且「长提示词可以用（Long prompts can work well），
但从干净底稿开始 + 单点小改更易调试」，并在漂时**重新指定关键细节**（re-specify critical details if they start to drift）。
→ 与本技能「逐件锁定」不冲突：可写长，但**迭代时一次只改一处**。

**分辨率与细节的取舍（本档特有）**：想要 4K 细节就得接受 experimental 波动；
要稳就压在 `2560x1440` 以内。**建议**：先 `1024x1536` + `quality="high"` 验款式与身份，
确认无误后再上 2K 出终稿；不要一上来就 4K 反复重跑（贵且不稳）。

## 四、跨档通用（与引擎无关，任何档都要做）

1. **细节的第一载体是像素，不是形容词**：素材长边 ≥1536、图案区域 ≥512²、关键工艺**未被遮挡且清晰可见**。
   被外套前襟挡住的纽扣，任何引擎、任何提示词都出不来（实测）。
2. **输出分辨率拉满**：能选 2K/4K 就选。低分辨率下织法纹理、刺绣、细密闪光必糊（首跑成品仅 1086×1448 偏小）。
3. **材质**：`image25` / `gpt_image` / `qwen_edit` / `seedream` 写物理光学属性（哑光/起绒/织纹/高光…），禁用「高级感/质感好」。词表见 `garment-detail-preservation` §四。**`nano_banana` 不写这些**，只指向衣物图或特写图号。
4. **异质面料**：上述几档写防串味句。`nano_banana` 用图号分开（`图4` 的布就是 `图4` 的布），不写质感词。
5. **换装＝语义遮盖**：只替换服装，其余（面部/发型/姿态/背景/光线/构图）完全不变。
6. **单一变更、分步迭代**：一轮只换服装；改背景/光线/姿势另起一轮。
7. **锁定项写成列表**适用于 `image25` 等档。`nano_banana` 的脸不写成列表，只指向人物图。logo、水印、文字、图案在任何档都写出内容。
8. **提示词语言按档位定，不要一律英文**（SKILL.md 硬规则 12 的落地表）：

   | 档位 | 语言 | 依据 |
   |---|---|---|
   | `image25` / `gpt_image` | **英文**（默认） | 引擎官方档位是 OpenAI `gpt-image-2.5-sunburst`，官方 Cookbook §5.2 虚拟试穿示例本身即英文 prompt；本技能 A/B 实测英文观感略优 |
   | `nano_banana` | **英文** | Google 官方模板即英文（`Create a new image by combining…`） |
   | `seedream` | **中文** | 中文原生引擎，官方示例全中文；300 汉字红线也是按汉字计 |
   | `qwen_edit` | **中文** | 中文原生引擎，官方示例全中文（`图1中的女生穿着图2中的黑色裙子`）；且继承 Qwen 中文文字渲染能力 |
| `qwen_image_21` | **中文** | 用户用中文下指令时，描述用中文；正文图号用 `<imageN>`，不要写成 `图N`。依据是 Qwen-Image-2.1 编辑规格的语言分轨和多图标签 |

   ⚠️ 两个**任何档位都保持原样**的东西：
   ① **图号 token**——RunningHub / 印象画布的 `nano_banana` / `image25` 必须写 `图1`/`图2`（与 `mediaSlotLabels` / `incomingMedia[].token` 一致），
      写成 `image 1` 会对不上槽位；直连 OpenAI / Google API 时才用 `Image 1` / `image 1`。
      **`qwen_image_21` 例外**：正文写 `<imageN>`，编号仍等于 `members` 顺序。
   ② **刻字 / logo / 图案文字**——照抄原文（如 `CHIU SHUI`），不翻译、不改大小写与空格。

   ⚠️ A/B 结论强度有限（样本 1 组、人眼观感、未量化打分），**只支持 image25 档，禁止外推到未测档位**。

## 五、验收增项（细节/材质维度，各档通用）

- [ ] 图案：位置 + 重复单元 + 比例 = 素材图（**并排比**，不靠记忆）
- [ ] 纽扣 / 拉链 / 口袋 / 明线的数量与位置 = 素材图
- [ ] 服装上的文字内容与字体形态 = 要求
- [ ] 织法纹理在输出分辨率下**可辨**（放大到 100% 看，不看缩略图）
- [ ] 光泽等级正确：哑光件没被带成反光件，异质件未被串味
- [ ] 厚度与垂坠：褶皱方向符合面料厚度
- [ ] 边缘处理（毛边 / 滚边 / 波浪边 scallop）保留
- [ ] 长度锚点：写「下摆落在膝盖下方 5cm」而非「及膝」（实测「及膝」漂成略过膝）
- [ ] 非变更区完全不变：脸 / 发 / 姿态 / 背景 / 光线
- [ ] **引擎档已在交付里声明**（写的哪一档、长度多少字、是否触发过减法）

## 六、依据来源

| 档位 | 来源 | 性质 |
|---|---|---|
| `seedream` | 火山引擎 Seedream 官方使用指南（developer.volcengine.com/articles/7553203404664176650）、火山 LAS Seedream 文档（volcengine.com/docs/6492/2172373） | 官方原文（含 300 字红线原句、编辑公式、输入约束、场景列「电商素材：试穿试戴」） |
| `nano_banana` | Gemini API 图像提示指南与 Google Cloud 2026-03-05 指南（叙事、试穿例句、姿势、镜头）。脸与面料只指向图、身份否定句省略、文字图案照写：用户 2026-09-23 在 Nano Banana 2 上的用法 | 官方管结构；脸/面料/否定句以用户用法为准，与 IMAGE 2.5 的五官列表和材质长描述分开 |
| `qwen_edit` | 阿里云百炼 Qwen-Image-Edit 官方指南（help.aliyun.com/zh/model-studio/qwen-image-edit-guide）与 API 文档 | 官方原文（1–3 图 messages 限制、图号契约、换装示例、服装文字引号写法、prompt_extend 说明） |
| `qwen_image_21` | [Qwen-Image-2.1 README](https://github.com/QwenLM/Qwen-Image-2.1)（最多 10 张参考图）；编辑写法采用 [qwen-image-2.1-skill](https://github.com/iamyoki/qwen-image-2.1-skill/tree/main) 所载官方编辑规格（属性解开、`<imageN>`、中文描述） | 官方模型说明 + 官方编辑规格的技能转写。本技能三个场景的成稿尚未在该模型上复验 |
| `image25` | 本技能实测：garmentswap 首跑（2026-09-20，画布19，模特 asset 170 + 3 件衣物 + 6 张材质特写，2 张成品）；IMAGE 2.5 提示词指南 KEEP 框架与角色一致性专文（见 `identity-lock.md`）；**＋ OpenAI Cookbook §5.2/§4.3/§1.1（同源，见下行）** | **实测 + 官方原文双重依据**（四档中唯一） |
| `image25` ≡ `gpt_image` 同源 | **用户 2026-09-20 确认**：画布在用的「全能图片G IMAGE 2.5 Sunburst（RunningHub）」即 `gpt-image-2.5-sunburst`；与官方 SDK `ImageModel` 枚举吻合 | **已确认**（用户口径 + SDK 枚举互证）。仅余一处未核对：RunningHub 画布节点是否原样暴露 `size`/`quality` 字段 → 参数一律以「请用户在节点 Dock 设」话术交付 |

> 维护：新增/修正档位时，**必须同时**标注来源与性质（官方原文 / 实测 / 假设）。
> 禁止把假设写成实测结论（同 `adding-scenes.md` 禁止项）。
