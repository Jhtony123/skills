# 固定提示词结构（骨架 + 槽位）

> ⚠️ **本文件自 2026-09-23 起是「升级件」，不是默认写法。**
> 换装类任务（garmentswap）默认走 `scene-pose_framing_garmentswap.md` §三 的**极简叙事式**：
> ① 先说要做什么 ② 要求 id/姿势/取景不变 ③ **只加离散细节件（扣子/logo/水印/文字/印花）**，
> **面料材质一律不写**（400–900 字符）。
> 依据：画布35 同素材 A/B，用户手写一句叙事词（asset 633）优于本骨架 7694 字符版（asset 634）。
> 下面六段骨架只在**实测到具体漂移**时按段取用（脸漂→身份锁定段；披挂→穿着状态；同色混→区分句；
> 拉远→取景优先句；扣子错→纽扣结构段），**一次只升一层，不预防性堆词**。
> keepface / changeface 仍以本骨架为默认（身份是主变量，锁定段是刚需）。

`image25` / `gpt_image` / `seedream` / `qwen_edit` 共用这套骨架。场景文件只规定「各段填什么」，不改段序、不删段。

> **`nano_banana`（含 Nano Banana 2）不要用本文件。** 该档走叙事编辑式，见 `model-profiles.md` §三 与各 `scene-*.md` 的 nano 模板。把六段骨架、`[AVOID]`、`do not rewrite pose` 贴进 Nano Banana 2，会把姿势写成空指令，并把「披」写进模型要推理的词。

> **写之前先给每条 look 判取景档位**（裁切档 / 全身档），套对应段落 —— 混档任务一份模板套全部会翻车。
> 细则：`references/framing-tiers.md`。

## 六段骨架（含身份锁定）

> **凡涉及人物 ID 保持的场景，第一段必须是【身份锁定】。**
> 依据 IMAGE 2.5 官方写法（= OpenAI `gpt-image-2.5-sunburst`，同源已确认；另受 OpenAI Cookbook §5.2 虚拟试穿专章背书）：
> 锁定项要**写成列表**（揉进形容词等于没写）、要给**每张参考图明确分工**、
> 要**双向划界**（既说"图2 的脸不要"，也说"图1 的姿势不要"）、要显式列【禁止改变】。
> 细则与实测事故：`references/identity-lock.md`。身份锚点由 `omni_recognize.py` 的 `hero.identity_anchor_zh` 提供。
>
> ⛔ **正文用英文**（SKILL.md 硬规则 12）：下方模板即为英文权威版，直接填槽位。
> **两处保持原样**：① 图号 token 仍写 `图1`/`图2`（须与 `mediaSlotLabels` 一致，译成 `image 1` 会对不上槽位）；
> ② 刻字/logo 原文照抄。`identity_anchor_zh` 等 `*_zh` 字段要**逐项忠实翻译**，禁止翻译时压缩或省略锁定项。
> 段落标题也写英文（如 `[IDENTITY LOCK · 图1 ONLY]`）。**档位例外**：`seedream` / `qwen_edit` 为中文原生引擎 → 写中文。

```
[IDENTITY LOCK · 图1 ONLY] Facial identity comes from 图1 alone. Lock every item:
<face shape>; <eye shape / lid / iris colour>; <brow shape and colour>; <nose>; <lips>;
<jawline and chin>; <skin tone and texture>; <apparent age>; <head-to-body ratio and build>;
<hairstyle outline, hair colour, parting>. All of the above come from 图1 and are non-negotiable.

[REFERENCE ROLES] 图1 = identity reference: supplies only the face, facial features, body proportions,
hair, plus <garments item by item>, <background>, <lighting>. The current pose and composition in 图1
are not adopted at all (they are overridden by 图2).
图2 = pose reference: supplies only body position, limb arrangement, head orientation, action and
camera framing (including <scope note>).
(add further images in order: 图3 = …)

[图2 AUTHORITY] The face, features, face shape, eye shape, nose shape, lip shape, jawline, skin tone,
hair colour and hairstyle, makeup, age impression, clothing <state what 图2 actually wears> and
background of the person in 图2 are all not adopted, not referenced, not blended.
The output face must be the face from 图1 — not the face from 图2, and not an average of the two.

[EXECUTION] <who overrides whom>; do not rewrite or add <dimension B> details in words.
Framing for this look: <cropped tier: state where the bottom edge falls and what must not appear;
full-body tier: "full body including feet, feet and ground in frame">.

[FRAMING — PICK ONE BY TIER]
  cropped: [FRAMING PRIORITY] The subject's size and crop position follow 图2 exactly. 图1 supplies no
           composition: 图1 being a full-body photo does not mean this look should be full body.
           Do not pull the camera back or switch to a full-body shot to reveal parts 图2 did not
           photograph (skirt hem / boot shaft / feet / headroom).
  full-body: [FULL-BODY FRAMING] 图2 is a full-body composition: head to feet fully in frame, bottom
           edge on the ground, feet and ground visible, a little headroom. Output the complete
           full-body frame per 图2: do not crop the head or the feet, keep everything visible between
           the feet and the ground as in 图2; the subject's height ratio matches 图2.
           Do not come closer or crop tighter than 图2, and do not pull further back.

[MUST MATCH 图1 EXACTLY] <invariant list, item by item>. (Scope: keep consistent only within the area
visible in 图2; parts 图2 did not photographed retain 图1's true appearance, but this must not be used
as a reason to change the framing.)  ← second half only for the cropped tier

[AVOID] extra hands or feet, distorted proportions, garments restyled or recoloured, text and watermarks.
```

## 槽位填写规则

| 槽位 | 填什么 | 反例（会坏事） |
|---|---|---|
| **`<身份锚点>`** | **可判别特征**，按序：脸型 / 眼形眼皮瞳色 / 眉形眉色 / 鼻 / 唇 / 下颌下巴 / 肤色肤质 / 表观年龄 / 头身比 / 发型轮廓发色分缝 / 独特标记（痣疤，写位置）。取自 `hero.identity_anchor_zh` | 「五官精致」「气质优雅」「同款角色」——**形容词等于没写** |
| `维度A` | 身份参考图权限：面部+比例+头发+服装+背景+光位；**并声明图1 的姿势与构图不采纳** | 「图1 是参考图」 |
| `维度B` | 场景变量：姿势+镜头距离 / 风格 / 光位 … | 「图2 参考一下」 |
| `<范围说明>` | 「含人物在画面中的大小与画面裁切」这类边界 | 不写 → 模型自行发挥 |
| **`【图2 权限】`** | **逐项列出图2 不采纳的面部维度**（五官/脸型/眼形/鼻形/唇形/下颌/肤色/发色发型/妆容/年龄印象）+ 服装 + 背景，并写明「输出人物的脸必须是图1 的脸，不是图2 的脸，也不是两者的平均」 | 只写一句「图2 的面容不采纳」——**实测会漂成图2 的脸** |
| `<逐件不变量清单>` | 逐件核对过的部件：脸/发/妆/衣物各件/鞋/配饰/背景/光位/质感 | 「衣服不要变」 |
| **取景段** | **按档位二选一**；全身档**禁止**出现「禁止拉远 / 不得改为全身」 | 一份模板套全批 |
| **`【禁止改变】`** | 显式列举：重新设计 / 美化 / 年轻化或老化 / 瘦脸 / 放大眼睛 / 改脸型下颌线 / 改眼形瞳色 / 改发型轮廓发色 / 改肤色肤质 / 重绘五官 / 更换身份 | 不写 → 模型默认"顺手优化"人脸 |
| 禁止项 | 2–4 条短句，只收尾 | 长串否定式清单 |

## 填写硬规则

1. **姿态/构图类场景：没有姿态段、没有景别段**。文字只负责「以图2 为准」+ 锁不变量。
   （唯一例外：图2 与图1 的原有几何冲突且必须显式覆盖时，用**一句**冲突消解：
   「图中原手插口袋的姿态被图2 取代」。）
2. **取景先分档**：逐条 look 判「裁切档 / 全身档」，套 §六段骨架 里对应那套。**全身档禁止照抄裁切档的压制措辞**（那是反向指令，会把脚压没）。档位由 `omni_recognize --verify-tier` 给出，冲突时下缘条带目视为准。
8. **人物 ID 场景必须有【身份锁定】段**：`锁定项写成列表` 才生效，揉进形容词等于没写（IMAGE 2.5 官方写法）。
   身份锚点**只写可判别特征**，且**不含服装、背景、姿态、情绪形容词**。
9. **划界必须双向**：既写「图2 的面部/服装不采纳」，也写「图1 的姿势与构图不采纳」。
   只写单向 → 模型会把图1 的坐姿/构图带进新镜头（参考图锚定）。
10. **提示词不是像素锁**：身份必须几乎像素级一致、且锁定项重说两遍仍在漂 → **停手改合成**（把原脸贴回），不要继续堆提示词。
    同时要改姿势+服装+角度+光线+环境（高转换距离）→ 必须拆轮，`服装 → 环境 → 构图 → 姿势 → 光线`，一次只改一个主变量（失败可诊断）。
    细则：`references/identity-lock.md`。
3. **画幅 / 尺寸是软提示**：默认不必量、不必对齐。只在用户反馈景别/姿势偏差需要排查时，才把「画幅窄于参考 → 底边可能被机械裁掉」当作**候选原因之一**逐条排除；确认无关就别加尺寸动作。真要改画幅：画幅字段多不在主脑可写白名单，**只提示用户在节点 Dock 改**。
4. 首次出现图号就绑定语义，全篇一致。**batch 家族子节点自报的 token 表可能是整表合并的全局编号**，与实际下发不一致；有疑用实测定，别盲信。
5. 需要写数字（占比/留白/裁切）时：先实测 + 双法互验，不一致就不写数字，回到「以图2 为准」。
   棚拍图（白墙+地面阴影）上背景分割类自动测量常整体失效（本次 5 张全测出离谱值）→ 改**目视下缘条带**判定，不硬写数字。
6. 不变量必须带作用域，否则模型会为了让「完整服装入镜」而把镜头拉远。
7. ⛔ **`systemPrompt`（公共约束）一律留空，不要写任何内容**。它会被节点**自动拼装进每一条 look 的最终提示词**，
   所以写进去＝给每条 look 都注入一份冗余段落：**污染生图**、挤占【身份锁定】【服装锁定】等关键段的权重，
   且同一约束在 prompt 里出现两遍（拼装的一份 + `looks[i]` 里自带的一份）会让模型困惑、失败难诊断。
   - 想写的"共用措辞"→ 写进**每条** `looks[i]`（各 look 自包含，拼装与否都不受影响）。
   - 引擎参数 / 尺寸 / 图号对照等**给人看的**内容 → 写进**交付话术**或提示用户在**节点 Dock** 设，不进 `systemPrompt`。
   - 用户已存在的 `systemPrompt` 内容：**不代删、不代改**，只提示用户自行清理（与"不代点生成"同一边界）。
   - 视频任务同样禁止写此栏（原有约束继续有效）。

## 最小可复制版

> ⛔ 以下最小版同样**用英文**（SKILL.md 硬规则 12）；图号 token 保留 `图1`/`图2`。
> `seedream` / `qwen_edit` 档例外 → 写中文。

### 裁切档单 look

```
[REFERENCE ROLES] 图1 = the only source for the person and the garments: <each garment + background + lighting>.
图2 = the only source for pose, limb positions, head orientation and camera framing (including the
      subject's size in frame and the crop); the person, hairstyle, makeup, clothing and background
      in 图2 are all not adopted.

[EXECUTION] Pose, framing and crop all follow 图2 exactly; do not rewrite or add pose and composition
details in words. Framing for this look: the bottom edge falls on the thigh above the knees; knees,
lower legs, feet and ground do not appear.

[FRAMING PRIORITY] The subject's size and crop position follow 图2 exactly; 图1 supplies no composition.
Do not pull the camera back or switch to a full-body shot to reveal parts 图2 did not photograph.

[MUST MATCH 图1 EXACTLY] <invariant list, item by item> (keep consistent only within the area visible in 图2).

[AVOID] extra hands or feet, distorted proportions, garments restyled or recoloured, text and watermarks.
```

### 全身档单 look

```
[REFERENCE ROLES] 图1 = the only source for the person and the garments: <each garment + background + lighting>.
图2 = the only source for pose, limb positions, head orientation and camera framing (including the
      subject's size in frame and the crop); the person, hairstyle, makeup, clothing and background
      in 图2 are all not adopted.

[EXECUTION] Pose, framing and crop all follow 图2 exactly; do not rewrite or add pose and composition
details in words.

[FULL-BODY FRAMING] 图2 is a full-body composition: head to feet fully in frame, bottom edge on the
ground, feet and ground visible, a little headroom. Output the complete full-body frame per 图2: do not
crop the head or the feet, keep everything visible between the feet and the ground as in 图2; the
subject's height ratio in frame matches 图2. Do not come closer or crop tighter than 图2, and do not
pull further back.

[MUST MATCH 图1 EXACTLY] <invariant list, item by item> (keep consistent only within the area visible in 图2).

[AVOID] extra hands or feet, distorted proportions, garments restyled or recoloured, text and watermarks.
```