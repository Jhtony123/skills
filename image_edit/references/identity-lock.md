# 身份锁定（面部 ID）写法 — IMAGE 2.5 / 多参考图编辑

> **`nano_banana`（含 Nano Banana 2）不用本文件的五官列表，也不用 `[DO NOT CHANGE]`。** 人只写 `The person is the person in 图N.` 用户 2026-09-23：该模型脸跟参考图走，`Do not redesign, beautify, make younger or older, or replace her identity` 这类句子省略。下面的列表与禁止改变段只给 `image25` / `gpt_image`。

> 依据：IMAGE 2.5 提示词指南（KEEP 框架，2026-09）、IMAGE 2.5 角色一致性专文（面部与姿态漂移，2026-09-19），
> 及 OpenAI 图像提示指南的通用原则。实测事故见文末。
> 本文件是 `prompt-skeleton.md` 的身份段扩展；场景文件引用它，不复制。
>
> ✅ **同源已确认（用户 2026-09-20）**：本技能实测档「全能图片G IMAGE 2.5 Sunburst（RunningHub）」
> 即 OpenAI **`gpt-image-2.5-sunburst`**。故本文件的身份锁定写法**同时受 OpenAI Cookbook §5.2 官方口径背书**：
> `explicitly lock the person (face, body shape, pose, hair, expression) and allow changes **only** to garments`。
> ⚠️ 官方 `input_fidelity` 参数**对 gpt-image-2 系已禁用** → **不能靠参数锁脸，只能靠本文的提示词写法**。
> 官方整段锁人句式（可直接抄）见 `references/model-profiles.md` §三 `gpt_image`。

## 一、为什么会漂（机理）

1. **「相同角色」这类词描述的是意图，不是视觉几何** → 模型无从对齐。
2. **锁定项写在形容词里等于没写**；写成**列表**模型才跟得上。
3. **参考图锚定悖论**：参考图影响太小 → 身份漂移；影响太大 → 姿势与构图被锁死。
4. **多参考图信息冲突时模型会混合**。姿势参考图里也有人脸，不显式划界，脸就被"平均"过去。
5. **长提示词制造相互竞争的指令**：同时要保脸、改表情、改年龄印象、换光线、换角度 → 模型只能挑着满足。
6. 一致性甚至可能在**一张图内部**失败（多面板分镜之间面部结构、表观年龄、下颌线变化）。

**结论**：`强参考图 + 明确参考角色 + 有限修改范围` **优于** 长提示词。
`精准改图是锁定清单，不是把人物重新描述一遍。`

## 二、参考图分工表（必须显式写进提示词）

| 参考图角色 | 控制什么 | **必须忽略什么** |
|---|---|---|
| 身份参考图（图1） | 面部、面部特征、比例、头发 | 光线、背景、当前姿势 |
| 姿势参考图（图2） | 身体位置、肢体排列、动作 | **姿势图像中人物的面部** |
| 服装参考图 | 特定服装、面料、版型 | 角色身份、环境 |
| 场景参考图 | 环境、背景道具、设置 | 角色本身 |
| 风格参考图 | 渲染风格（油画/3D…） | 内容和主体 |

写法示例：

```
图1 = 身份参考图：只提供面部、面部特征、身体比例、头发。
      图1 的光线、背景、当前姿势一律不采纳（会被图2 覆盖）。
图2 = 姿势参考图：只提供身体位置、肢体排列、动作与镜头取景。
      图2 中人物的面部、五官、发型、肤色、妆容、服装、背景一律不采纳。
```

> 关键是**双向划界**：不仅说"图2 的脸不要"，还要说"图1 的姿势不要"。
> 只写单向时模型仍会把图1 的坐姿/构图带进新镜头（参考图锚定）。

## 三、身份锚点怎么写（可判别 > 形容词）

**只重复会漂移的少数身份细节**，不必重写所有可见信息。优先级：

1. 脸型
2. 眼睛形状与颜色、眼皮（单/双）、眉形眉色
3. 发型轮廓（长度、分缝、直/卷、发际线）
4. 鼻、唇、下颌与下巴
5. 肤色肤质 + 独特标记（痣/雀斑/疤痕，**写清位置**）
6. 表观年龄
7. 身体比例（头身比、体型）
8. 一两个标志性配饰

正例（可判别）：`鹅蛋脸；杏仁眼、双眼皮、深棕瞳；鼻梁中等、鼻头圆润；唇形饱满中等厚薄；下颌线清晰、下巴圆润；肤色白皙细腻；约20-25岁；约7.5头身、体型纤细；深棕长发中分及腰`

反例（无信息）：`五官精致、气质优雅、面容姣好、同款角色、高质量人脸`

正例里"右耳下方月牙形疤痕"这类**独特标记**信息量最高 —— 有就一定要写。

## 四、固定身份段（可直接抄）

> ⛔ 正文用英文（SKILL.md 硬规则 12）；图号 token 保留 `图1`/`图2`。
> `seedream` / `qwen_edit` 档例外 → 写中文。身份锚点取自 `identity_anchor_zh`，须**逐项忠实翻译**，禁止压缩或省略锁定项。

```
[IDENTITY LOCK · 图1 ONLY] Facial identity comes from 图1 alone. Lock every item:
<identity anchors, in the order of the table above, comma separated>.
All of the above come from 图1 and are non-negotiable.

[图2 AUTHORITY] 图2 authorises only: body position, limb arrangement, head orientation, action,
camera distance and the frame crop. The face, features, face shape, eye shape, nose shape, lip shape,
jawline, skin tone, hair colour and hairstyle, makeup, age impression, clothing and background of the
person in 图2 are all not adopted, not referenced, not blended.
The output face must be the face from 图1 — not the face from 图2, and not an average of the two.

[DO NOT CHANGE] Do not redesign, beautify, make younger or older, slim the face, enlarge the eyes,
change the face shape or jawline, change the eye shape or iris colour, change the hairstyle outline or
hair colour, change the skin tone or texture, repaint the features, or replace the person's identity.

[LOCK CHECKLIST (repeat every round)] face shape / eye shape, lid and iris colour / brow shape and
colour / nose / lips / jawline and chin / skin tone and texture / apparent age / head-to-body ratio /
hairstyle outline / signature accessories.
```

要点：
- **锁定项写成列表**，不要揉进一段形容词。
- **禁止改变要显式列举**（重新设计/美化/老化/重绘），这是官方模板里的独立一块。
- **走样就把锁定项再贴一遍**：一轮只改一件事；漂移时不要继续叠加编辑，回到身份正确的上一版重来。

## 五、提示词不是像素锁（硬上限）

官方与实测一致：**提示词替代不了必须像素级一致的场景**。

- 若身份必须几乎像素级一致，且**重说两遍锁定仍在漂** → **停手，改走合成**（把原脸贴回），不要再加提示词。
- 姿势与身份的"转换距离"越大（同时改姿势+服装+角度+光线+环境），越要**分阶段**：
  `服装 → 环境 → 构图 → 姿势 → 光线`，每轮只改一个主变量。好处是减少竞争约束，且**失败可诊断**（知道是哪一步引入漂移）。
- 本场景（只改姿势与取景）属于**中距离**：一轮改一个变量即可，不必分阶段；但若同时要求换装+换景+换姿势，必须拆轮。

## 六、验收（身份维度）

出图后逐项核，不要只看"像不像"：

- [ ] 脸型、下颌线、下巴 = 图1
- [ ] 眼形、眼皮、瞳色、眉形眉色 = 图1
- [ ] 鼻、唇 = 图1
- [ ] 肤色肤质、独特标记（痣/疤） = 图1
- [ ] 表观年龄 = 图1（未变年轻/老化）
- [ ] 发型轮廓、发色、分缝 = 图1
- [ ] 头身比与体型 = 图1
- [ ] **脸不是图2 那张脸**（并排比对图2 人物面部）
- [ ] 服装逐件未改款改色；标志性配饰未丢

证据：`pose_toolkit accept` 出参考∥成品并排给人看；服装还原度走 `omni_compare`。
身份漂移的判定**必须并排比**，单看成品会"自我说服"。

## 七、实测事故记录

| # | 现象 | 根因 | 修复 |
|---|---|---|---|
| 1 | 5 条 look 的服装不变量全错（写成黑色吊带+短裤，实际是粉色大衣+米白毛衣+格纹短裙+棕色过膝靴） | 主脑视觉把**姿势参考图人物的服装**串台到角色原图上 | 识别改由 `omni_recognize.py` 出固定 JSON；hero/pose_ref 两套提示词分离，`ignored_outfit` 显式标记"不采纳" |
| 2 | look5 出图变成全身，参考图实为裁切 | omni 把 cropped 判成 `full_body`（被"站姿完整、头顶留白多"的观感带偏） | 判档规则四条硬约束 + 保守默认 cropped + `--verify-tier` 二次复核（下缘条带交第二模型） |
| 3 | 部分出图人脸变成图2 的脸 | 只写了"图2 的面容不采纳"一句否定，缺**可判别的身份锚点**、缺**图1 反向划界**、缺**禁止改变清单**，且锁定项混在形容词里 | 按本文件 §四 固定身份段重写；身份锚点由 `hero.json` 的 `identity_anchor_zh` 提供 |
