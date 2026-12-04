---
title: 换装场景：服装细节与材质保留的官方提示词研究结论
tags: [garmentswap, material, detail-preservation, prompt-engineering, nano-banana, qwen-image-edit, seedream, gpt-image, model-profiles]
updated: 2026-09-20T13:42:48Z
---

# 换装场景 · 服装细节与材质保留（官方口径研究结论）

适用：`pose_framing_garmentswap`（模特穿指定参考服装）。研究日期 2026-09-20。
来源：Google Gemini/Nano Banana 图片生成官方文档、阿里云百炼 Qwen-Image-Edit 官方指南、火山引擎 Seedream 官方使用指南与 LAS 文档、**OpenAI Cookbook《GPT Image Generation Models Prompting Guide》（含 §5.2 虚拟试穿专章）**。
按引擎分档的写法细则见 `references/model-profiles.md`。

> **`nano_banana`（含 Nano Banana 2）不要把下面的材质长描述写进提示词。** 面料只指向衣物图或特写：`The cloth is the cloth in 图N.` 织法、光泽、厚度、起绒不写。logo、水印、文字、图案要写出内容（刻字原文照抄）。本文件其余段落给 `image25` 等档。用户 2026-09-23。

## 一、官方原文要点（可引用）

### Google（Nano Banana / Gemini 3 Pro Image）
- **多图组合模板**（官方示例正是虚拟试穿）：`Create a new image by combining the elements from the provided images. Take the [element from image 1] and place it with/on the [element from image 2]. The final image should be a [description of the final scene].`
- **高保真细节保留**：官方明确"为确保编辑过程中保留关键细节（例如面部或徽标），请在编辑请求中**详细描述这些细节**"；模板含 `Ensure that the features of [element] remain completely unchanged` + 说明新元素**应如何融合**。
- **语义遮盖**：`change only the [specific element] to [new element]. Keep everything else in the image exactly the same, preserving the original style, lighting, and composition.`
- 最佳做法 6 条：具体化（写"华丽的精灵板甲，蚀刻银叶图案，高领，猎鹰翅膀形肩甲"而非"奇幻盔甲"）／说明用途与意图／迭代小幅改／分步指令／**语义负面提示**（正面描述期望场景，不写"没有X"）／镜头语言控构图。
- Gemini 3：最多 14 张参考图、最高 4K 输出。

### Qwen-Image-Edit（阿里云百炼）
- 多图 1–3 张，**图号必须与 image 数组顺序一一对应**；支持 `图1/图2` 或 `[图1]` 标记。
- 官方换装类示例：`图1中的女生穿着图2中的黑色裙子按图3的姿势坐下`；配饰：`图1中的女生戴着图2中的项链，左肩挎着图3中的包`。
- **服装上的文字**：`人物穿着粗笔刷字体的"千问图像"的黑色卫衣` → 文字放引号内 + 描述字体风格（继承 Qwen 文字渲染能力）。
- 官方描述风格是**逐件枚举**：颜色+图案+材质+品类（"带有紫色星星图案的深蓝色围巾""黑色皮夹克""豹纹镜框"）。
- `prompt_extend=True` 官方注明"对描述性不足、较为简单的 prompt 提升效果较明显"。

### Seedream（火山引擎）
- 官方换装示例极简：`将图1的服装换为图2的服装` + 两张图。
- **编辑公式：变化动作 + 变化对象 + 变化特征**（移除/添加/替换/参考 + 主体/背景/光影/色彩 + 明亮/粗糙/雨天）。
- 多图时"明确指出不同图片需参考/编辑的不同元素可提高精准度"。
- **官方长度红线**：`建议不超过300个汉字或600个英文单词。字数过多信息容易分散，模型可能因此忽略细节，只关注重点，造成视图片缺失部分元素。`
- 官方能力主张：强一致性（跨图保持角色特征/风格/细节统一）、强指令遵循、4K；应用场景明确列"电商素材：试穿试戴"。
- 输入约束：单次最多 10 张参考图；宽高比 [1/3,3]；≤10MB；总像素 ≤6000×6000。

### OpenAI gpt-image-2 / 2.5（Cookbook §5.2 Virtual Clothing Try-On · **官方有换装专章**）
- 官方原则原话：`identity preservation is critical` → **显式锁人**（face, body shape, pose, hair, expression）+ **只允许改 garments** + 要求 `realistic fit (draping, folds, occlusion)` + `consistent lighting/shadows`，落点是 `naturally worn—not pasted on`。
- 官方整段可抄 prompt（一次传 5 张图：人物 1 + 衣物 4）：`Edit the image to dress the woman using the provided clothing images. Do not change her face, facial features, skin tone, body shape, pose, or identity in any way. Preserve her exact likeness, expression, hairstyle, and proportions. Replace only the clothing, fitting the garments naturally to her existing pose and body geometry with realistic fabric behavior. Match lighting, shadows, and color temperature to the original photo so the outfit integrates photorealistically, without looking pasted on. Do not change the background, camera angle, framing, or image quality, and do not add accessories, text, logos, or watermarks.`
- ⚠️ **与本技能写法相反的一点**：官方**不逐件枚举款式**，只用 `the provided clothing images` 集体指代，细节完全交给图像。本档优先信任素材图。
- 但**图号仍要绑**：官方 fundamentals 要求多图输入按 **索引 + 描述** 引用（`Image 1: product photo… Image 2: style reference…`）并说明如何交互。
- **材质纹理钩子**（§4.3 写实章节）：`explicitly ask for real texture (pores, wrinkles, **fabric wear**, imperfections)`；**避免**暗示棚拍抛光的词；`When detail matters, set quality="high"`。
- **官方多了两个本技能原本没写的维度**：合体度（draping/folds/**occlusion** 遮挡关系）与光照一致（match lighting, shadows, **color temperature**）。
- 长度：官方明示**无字数红线**（`Long prompts can work well`），但建议干净底稿 + 单点小改；漂时 re-specify critical details。
- 参数：`quality` low/medium/high（身份敏感编辑要比 medium/high）；**`input_fidelity` 对 `gpt-image-2` 已禁用**（官方：输出本身已高保真）；size 最长边 <3840、两边为 16 倍数、长短边比 ≤3:1、总像素 ≤8,294,400，**>2560x1440 官方标 experimental**；官方试穿示例用 `1024x1536` + `quality="medium"`。
- ✅ **同源已确认（用户 2026-09-20）**：画布在用的「全能图片G **IMAGE 2.5 Sunburst**（RunningHub）」就是官方 SDK 枚举里的 **`gpt-image-2.5-sunburst`**。
  → 本技能实测档 **直接继承**上述官方口径与参数（`quality="high"`、`input_fidelity` 已禁用、size 可靠上界 2560x1440），
  成为四档里唯一「官方 + 实测」双重依据的档位。分档与选用规则见 `references/model-profiles.md` §三 `image25`。

## 二、核心矛盾与定调

官方各家一致主张**强参考图优先**（Seedream 300 字红线、Google"强参考图优于长提示词"、OpenAI 换装示例干脆不描述款式），
而本技能 garmentswap 实测必须**逐件列表锁定**（混色/合并/层次错乱是真发生过的事故）。

**定调（三条，按优先级）**：
1. **细节的第一载体是像素，不是形容词** —— 素材图分辨率、清晰度、可见性 > 提示词篇幅。
2. **锁定项用列表、但每行写"可判别值"**（颜色+材质+版型+长度+图案+工艺），删掉所有氛围/搭配/营销词。
3. **长度按引擎给预算**（Seedream ≤300 汉字须做减法；Nano Banana/Qwen 可放宽到逐件段）。

## 三、9 条可落地规则

| # | 规则 | 官方依据 / 实测依据 |
|---|---|---|
| 1 | **输入像素优先**：每件衣物素材长边 ≥1536、图案区域 ≥512²；重要工艺细节必须在素材图中**未被遮挡、清晰可见** | 实测：裙子"两侧各三颗纽扣"被大衣前襟遮挡 → 成品必然丢失（堆词无效） |
| 2 | **输出分辨率拉满**：2K/4K 档。低分辨率下织法纹理、刺绣、细密闪光必然糊 | Seedream 4K 主张、Gemini 最高 4K；实测成品 1086×1448 偏小 |
| 3 | **逐件一段 + 逐张点名图号**：`图3 = 粉色长款大衣平铺图`，禁止"图2..图5 是衣物" | Qwen 图号契约、Seedream"明确指出不同图片参考的不同元素"；实测 10 张逐张点名零错位 |
| 4 | **服装文字单独处理**：引号包裹原文 + 字体风格 + 位置 + 大小（"胸前左上方粗笔刷字体'千问图像'"） | Qwen 官方示例原文 |
| 5 | **材质写物理光学属性，不写形容词**：见 §四词表。禁用"高级感/质感好/精致" | Google"具体化"原则；实测羊毛呢哑光起绒、异质面料防串味均靠物性词命中 |
| 6 | **异质面料必须写防串味句**：`图4 保持自身质感，不得被套用图2 的大衣质感` | 实测：6 张毛呢特写下裙子未被带成毛呢，正是该句生效 |
| 7 | **换装 = 语义遮盖**：`只替换服装，其余（面部/发型/姿态/背景/光线/构图）完全不变` + **正面描述期望**，不写"不要改变X" | Google 语义遮盖模板 + 语义负面提示；Seedream 变化动作+对象+特征 |
| 8 | **单一变更、分步迭代**：一轮只换服装；改背景/光线/姿势另起一轮 | Google"分步指令"、identity-lock §五 转换距离；实测堆词会挤占服装段权重 |
| 9 | **引擎侧参数**：Seedream 关 `sequential_image_generation`、`prompt_extend` 谨慎开（会重写描述、冲淡锁定词）；Qwen 简单指令才开 extend | Seedream 官方示例参数、Qwen 官方说明 |

## 四、材质词表（物理光学属性 · 直接抄）

| 面料 | 写这些 | 别写这些 |
|---|---|---|
| 羊毛呢/大衣呢 | 哑光、表面起绒、织纹细密、厚实挺括、垂坠感强 | 高级、质感好 |
| 针织/毛衣 | 罗纹织法可见、线圈颗粒、柔软微弹、边缘轻微卷曲 | 温暖舒适 |
| 真丝/缎面 | 高光锐利、反光呈条带状、垂坠流动、表面无织纹颗粒 | 顺滑高级 |
| 雪纺/薄纱 | 半透明、可见内层轮廓、轻盈飘动、哑光细微褶皱 | 仙气、飘逸（属氛围词） |
| 牛仔 | 斜纹织法、洗水磨白、撞色明线、金属铆钉反光 | 复古百搭 |
| 皮革/PU | 镜面高光、表面涂层反光、硬挺折角、缝线压边 | 帅气 |
| 蕾丝 | 镂空花纹、图案重复单元、边缘 scallop 波浪、透肤 | 性感精致 |
| 亮片/闪光 | 点状高光密度、闪光颗粒尺寸、随角度变化的反射 | 闪亮夺目 |
| 棉麻 | 哑光、天然纤维颗粒、易皱折痕、无光泽 | 自然舒适 |

## 五、验收增项（细节/材质维度）

- [ ] 图案：位置 + 重复单元 + 比例 = 素材图（并排比，不靠记忆）
- [ ] 纽扣/拉链/口袋/明线数量与位置 = 素材图
- [ ] 服装上的文字内容与字体形态 = 要求
- [ ] 织法纹理在输出分辨率下**可辨**（放大到 100% 看，不看缩略图）
- [ ] 光泽等级正确（哑光件没有被带成反光件；异质件未被串味）
- [ ] 厚度与垂坠：褶皱纹理方向符合面料厚度
- [ ] 边缘处理（毛边/滚边/波浪边/scallop）保留
- [ ] 长度锚点复核：写到具体身体位置（"下摆落在膝盖下方 5cm"）而非"及膝"
- [ ] 非变更区完全不变（脸/发/姿态/背景/光线）

## 六、已知硬上限（不要试图用提示词修）

1. **被遮挡的内层工艺细节**：写进去也出不来 → 改素材（露出该细节的图）或改姿势/敞开外套。
2. **长度锚点会轻微漂**（实测"及膝"→ 略过膝）→ 写身体位置锚点 + 多跑几张挑。
3. **左右侧与微表情**：模型弱项，锚不住 → 靠重跑筛，不靠堆词。
4. **提示词不是像素锁**：同一件重说两遍仍漂 → 停手改走合成/局部重绘，不继续加词。
5. **超 300 汉字（Seedream）会主动丢细节** → 减法优先级：删氛围词 > 删搭配建议 > 删重复锁定 > **最后才删逐件锁定行**。

## 七、五金细节（纽扣/拉链/锁眼）——独立于面料的一类信息

> 实测事故（2026-09-20 第二次跑）：首跑 5 张成品纽扣**全部无孔、无刻字**，被误判为"模型弱项"。
> 真实根因在**识别阶段**：扣子特写被当材质特写，`MATERIAL_PROMPT` 只问织法/光泽/厚度，
> 返回 `羊毛呢、绒面、哑光` —— 孔洞与刻字**从未进入 JSON**，提示词里根本没有这个信息。
> **所以堆形容词永远修不好它**：信息不在管线里，不在模型里。

**三条对策**：

1. **识别侧分流**：`omni_recognize` 的 `MATERIAL_PROMPT` 已加 `macro_subject`（fabric / hardware / mixed）
   与 7 个 `hardware_*` 字段 + `hardware_lock_zh`：`hardware_count / shape_color / holes / thread / marking / other`。
   刻字要求**原文照抄**（大小写与空格照原样）。**看不见的填 none，禁止按"常见大衣纽扣"推测**。
2. **提示词侧单列段**：【纽扣结构 · 图N 逐项照画】——写形状、颜色花纹、光泽、**刻字原文**、
   "孔为实心穿孔、可见孔内深色阴影"，并禁止：画成无孔光面扣 / 把孔填满 / 改成缝线十字 / 省略刻字。
   双排扣要补一句"两列每一颗都还原，不得只有部分带孔带字"。
3. **五金图必须从面料图里摘出来**：不要写「图5–图8 均为羊毛呢质感」（这句等于告诉模型图8 看质感就行）。
   改成「图5、图6、图7 为面料质感」+「图8 是五金特写，不是面料图：不得当作面料质感来源，
   也不得把它的棕色玳瑁纹当成大衣颜色」。**否则五金的颜色会污染整件衣物的颜色**。

**孔数/排列两次识别冲突 → 不要猜，做「原图裁切仲裁」**：

本次实测：整图读像素判"四孔 2×2"，omni 判"两孔横向排列"，冲突。
根因是**分辨率不足**：6539×4359 的原图被压到 ~1280px 送识别，纽扣只剩 ~180px，
每列的「上孔 + 缝线 + 下孔」在低分辨率下糊成**一个长条孔** → 看起来就是"两孔横向"。

**仲裁方法（现行 · 画布 MCP）**：

1. `fashion_studio__get_asset` 看预览，主脑估规一化框 `{x,y,w,h}`（0–1）。
2. `fashion_studio__asset_crop`（默认 `min_long_edge=1024`）→ 新 `asset_id`，插件本地 Lanczos，**不**跑视觉 LLM、**不**需生成授权。
3. **只对这张新 id** 再识别一次（omni `--materials`），逐项问孔数/排列/孔形/孔缘/材质/颜色/刻字/扣缘/缝线。
4. 以裁切图结论为准，**写死具体数字**（4 孔、2×2、纵向缝线），不再写"照实物"。新 id **追加**到 `lookRefAssetIds` 末尾，提示词点名「图N = 五金特写，不是款式图」。

框估法与禁止项：`references/canvas-native.md`。过小框 `crop_too_small`（短边映射后 <32px）→ 放大框再试，不要改走 workspace。

**降级（仅 MCP `asset_crop` 不可用时）**：按 vision 坐标反算原图（`COORD_SCALE`：`x_png = x_vis * 原宽 / 视宽`），workspace 裁切 + 2× LANCZOS + `insert_asset`。这是旧路径，会撞中文路径/GBK，不要当默认。

→ 教训：**"照实物"是仲裁失败后的兜底，不是首选**。像素够清晰时写死数字比让模型自己看图更可靠；
只有在裁切仲裁后仍无法判定时才退回"照实物"。这仍符合第一条定调（细节载体是像素），
只是补上了"像素不够时先把像素放大"这一步。

⚠️ 另注：omni 对**缝线**也判错过（报 `hardware_thread=none`，实际有深棕缝线纵向穿过每列两孔）。
五金件的孔/线/刻字三者互相遮挡，**低分辨率下会互相误判** → 裁切仲裁时三者一起问。

**验收新增两项**：
- [ ] 纽扣孔洞**可见且数量排列 = 素材图**（放大到 100% 看，不看缩略图）
- [ ] 扣面刻字**原文正确**、字形与位置 = 素材图；双排扣**每一颗**都有孔有字

**实测分层结论（2026-09-20 第三次跑，asset 244 / look2 / 1536×2048）**——按裁切仲裁写死数字后：

| 细节粒度 | 在 1536×2048 下 | 结论 |
|---|---|---|
| 孔数与排列（4 孔 2×2） | ✅ 4 颗大衣扣全部正确还原 | 提示词写死数字有效 |
| 孔形（圆形穿孔、非光面扣） | ✅ 正确 | 同上 |
| 颜色（玳瑁纹深棕底 + 琥珀云纹） | ✅ 正确 | 同上 |
| 纵向缝线（孔内深棕线） | ❌ 仍丢失 | **输出分辨率硬上限**，非提示词问题 |
| 刻字（CHIU SHUI 两行阴刻） | ❌ 仍丢失 | 同上 |

**中英 A/B 实测（2026-09-20，look2，同素材同尺寸 1536×2048）**：
同一份提示词的中文版（asset 244 / 246）与英文版（asset 246 之后的英文跑）对照，
用户目视判断「**英文版稍微好一点**」，据此把英文定为 image25 档默认输出语言（SKILL.md 硬规则 12）。
⚠️ 样本量＝1 组、判定＝人眼观感（未做量化打分），结论强度有限：
只够支持「英文可用且略优」，**不足以支持外推到 seedream / qwen_edit 等中文原生引擎**。
两版共同未还原项仍是缝线与刻字 → 语言不是这两项的瓶颈，**分辨率才是**。

→ **可写死并生效的粒度 ≈ 结构性特征（数量/排列/形状/颜色）**；
**亚毫米级纹理（孔内缝线、凹陷刻字）受输出分辨率限制**，要还原须上 2560×1440（image25 档可靠上界）或走局部重绘，
**继续堆提示词无效**。这条边界要写进交付话术，避免用户以为还能靠改词修。

**首轮出图后结构性特征仍不够**（扣子光面、织纹抹平、五金串色）→ 不要再加长 Look 提示词。走 playbook `garment-detail-refine`：评估标记 → 一台复修 multi-look → 按行抽卡。

