# M3: 图像资产生成（按方案分路径）

## 目标

根据 M0 确认的方案和风格，以及 M2 的分镜表，生成视频生成所需的全部图像资产。

**⚠️ 不同方案的图像生成路径完全不同，这是本模块的核心分叉点。**

## 前置条件

- M0 方案已确认（A/B/C）
- M0 风格已确认（风格锚定描述已产出）
- M2 分镜表已完成（含方案对应的首帧/尾帧/视觉板字段）

---

## ⚠️ 角色设计方法论（生成角色资产前必读）

角色资产不是"画一个人"，而是**从内到外构建一个可信的视觉存在**。
按以下三层递进设计，确保角色"立得住、有特点、有魅力"。

### 第一层：内核配置（角色为什么存在）

| 维度 | 问题 | 示例 |
|------|------|------|
| **渴望** | 角色最想要什么？ | "找到失踪的姐姐" |
| **矛盾** | 内心冲突是什么？ | "渴望真相但害怕真相" |
| **信念** | 角色相信什么？ | "只要不放弃就还有希望" |
| **缺口** | 角色缺什么？（成长空间） | "缺乏信任他人的能力" |
| **表里关系** | 外在表现 vs 内在真实 | "表面冷漠，内心极度渴望被爱" |

> 内核配置决定角色的**行为逻辑**和**视觉气质**。一个"渴望自由但被困住"的角色，
> 视觉上应该有束缚感（紧窄空间/锁链意象/压抑色调）。

### 第二层：行为设计（角色怎么动）

| 维度 | 说明 | 视觉转化 |
|------|------|---------|
| **决策模式** | 冲动型/犹豫型/果断型 | 姿态：前倾/后缩/挺直 |
| **语言签名** | 口头禅/说话方式 | 嘴型/表情习惯 |
| **动态签名** | 标志性动作/习惯 | 如"总是摸后脑勺""走路时手插兜" |
| **表情域** | 表情范围和默认状态 | 默认微表情 + 极端表情 |

> 动态签名是角色辨识度的关键——在视频提示词中反复出现的标志性动作。

### 第三层：视觉概念设计（角色长什么样）

| 维度 | 说明 | 设计要点 |
|------|------|---------|
| **Shape Language** | 剪影形状语言 | 圆=友善/方=稳重/尖=危险 |
| **比例** | 头身比/肢体比例 | 夸张比例增加辨识度 |
| **色彩** | 主色+辅色+点缀色 | 与角色性格对应（冷=理性，暖=感性） |
| **服装道具** | 穿着+随身物品 | 反映身份/时代/性格 |
| **签名特征** | 一眼记住的视觉锚点 | 如"左眼下的泪痣""永远戴着的红色围巾" |

### 角色诊断（当角色"立不住"时）

| 症状 | 诊断 | 修法 |
|------|------|------|
| 立不住 | 内核缺失或矛盾未建立 | 回到第一层，明确渴望+矛盾 |
| 没特点 | 缺少签名特征/动态签名 | 增加1-2个视觉锚点+1个标志动作 |
| 没魅力 | 表里关系太平/缺口不明显 | 增加表里反差，让观众"想探究" |
| 没记忆点 | 剪影不够独特 | 强化 Shape Language，拉大比例差异 |

### 角色资产产出清单

| 产出 | 用途 | 数量 |
|------|------|------|
| **三视图 (turnaround)** | 跨段一致性锚定 | 每角色1张 |
| **定妆立绘** | 角色气质/表情基准 | 每主角1张（可选） |
| **表情表** | 微表情/情绪变化参考 | 有对白角色（可选） |
| **姿态表** | 动态签名/标志动作参考 | 动作密集角色（可选） |

> 最低要求：每角色一张三视图。主角建议加定妆立绘。
> 所有角色资产必须在**白底/纯色背景**上生成（无环境无场景），
> 角色与环境的合成图属于首帧图/视觉板的职责。

---

## ⚠️ 世界观与场景设计方法论（生成场景资产前必读）

当项目涉及架空世界、特定时代、或强风格化场景时，
先完成**世界观四轴设计**，再产出场景参考图。

### 世界观四轴

| 轴 | 核心问题 | 设计产出 |
|----|---------|---------|
| **可信** | 这个世界的规则自洽吗？ | 核心法则/物理规则/社会制度 |
| **独特** | 和"普通世界"有什么不同？ | 视觉母题/地标/独有元素 |
| **表意** | 这个世界在隐喻什么？ | 主题映射/象征系统 |
| **情绪基调** | 进入这个世界感受到什么？ | 色彩/光影/声音的整体氛围 |

### 三层设计结构

| 层 | 内容 | 对场景图的影响 |
|----|------|--------------|
| **内核层** | 核心法则/信仰/禁忌 | 决定场景中"什么可以出现/什么不能出现" |
| **系统层** | 建筑/服装/器物/交通/经济 | 决定场景中的具体物件和空间逻辑 |
| **视觉层** | 色彩/材质/光影/视觉母题 | 决定场景图的风格关键词 |

### 场景设定图提示词结构

```
[场景名称] — [世界观背景一句话]
环境：[空间类型 + 尺度 + 纵深]
建筑/物件：[系统层产出的具体元素]
色彩：[视觉层色板]
光影：[情绪基调决定的光源方向/色温]
氛围：[四轴情绪基调的具象描述]
画幅：[与项目一致]
风格：[风格锚定关键词]
```

### 场景诊断

| 症状 | 修法 |
|------|------|
| "世界观立不住" | 检查四轴中"可信"轴——规则是否自洽 |
| "没特点/太普通" | 检查"独特"轴——增加1-2个视觉母题 |
| "和故事无关" | 检查"表意"轴——场景是否映射主题 |
| "氛围不对" | 检查"情绪基调"轴——调整色彩/光影 |

---

## ⚠️ JSON 强制输出格式（所有图像提示词）

**本模块产出的所有图像提示词，必须以 JSON 格式输出。**

> 优秀的图 = 高质量视频的基础。首帧图/关键帧/视觉板的质量直接决定最终视频质量。
> JSON 结构化可以精确控制画面的每一个要素，避免自然语言描述的模糊性。

### JSON 维度（必填项）

| 维度 | 说明 |
|------|------|
| `meta` | 用途/段号/风格/画幅 |
| `subject` | 主体描述（外观+姿态+位置+细节） |
| `composition` | 构图（景别/角度/布局/视线引导） |
| `scene` | 场景（环境/时间/天气/氛围/道具/空间纵深） |
| `lighting` | 光影（主光/补光/轮廓光/色温/对比度/特效） |
| `camera` | 镜头（焦段/光圈/景深/焦点/虚化/机位高度） |
| `color` | 色彩（色板/主色/点缀色/饱和度/调色） |
| `depth_layers` | 深度关系（前景/中景/背景/远景+深度线索） |
| `texture_and_quality` | 质感（渲染风格/材质细节/颗粒/质量关键词） |
| `text_overlay` | 文字显示（仅在需要时填写） |
| `style_keywords` | 风格关键词（从风格锚定描述提取） |
| `negative_prompt` | 负面提示词 |

### 完整 Schema、字段说明和示例

**必须先读取** `references/json-image-prompt-schema.md`，里面包含：
- 完整 JSON Schema 结构（所有字段定义）
- 各字段的详细说明和对照表（光圈/景深/光源方向/景别）
- 首帧图和角色三视图的完整 JSON 示例
- JSON → 自然语言提示词的转换规则（用于画布节点写入）
- 按图像类型的必填字段表

### 工作流程

```
1. AI 按 JSON Schema 输出完整 JSON（用户审核每一项）
2. 用户确认/修改后
3. 转换为自然语言提示词（按 schema 文件中的拼接顺序）
4. 写入画布 batchLook.looks[]
```

> 用户说"把光影改暖一点"时，只修改 JSON 对应字段，重新转换即可——
> 这正是 JSON 格式的价值：**改一个维度不影响其他维度**。

---

## ⚠️ 风格关键词注入规则（所有图像通用）

**本模块产出的每一条图像提示词，都必须携带风格关键词。**

风格关键词来自 M0 确认的"风格锚定描述"，注入位置：

| 图像类型 | 风格注入位置 |
|---------|-------------|
| 角色三视图 | 提示词末尾追加风格关键词（如 `anime style, cel shading`） |
| 场景参考图 | 提示词中融入风格光影/色调描述 |
| 首帧图/关键帧 | 风格关键词 + 该风格的光影/色调/质感 |
| 视觉板 | 整体构图按风格设计，末尾追加风格关键词 |
| 道具参考图 | 提示词末尾追加风格关键词 |

**格式**：`[图像主体描述], [风格关键词], [画幅]`

> 风格关键词模板详见 `references/style-system.md`
> 风格不一致 = 碎片化的另一个来源。所有图像必须使用完全相同的风格关键词。

---

## ⚠️ VISUAL DNA（项目级视觉约束底座）

对于多集/长项目，在第一集建立 **VISUAL DNA**，后续所有资产复用：

```
VISUAL DNA — 《[项目名]》项目级约束
COLOR & LIGHT:
  Color palette: [主色1]+[主色2]+[辅色]
  Color temperature: [K值]
  Contrast ratio: [比例]
  Shadow tone: [描述]
  Highlight tone: [描述]
CAMERA LANGUAGE:
  Focal length: [mm]
  Depth of field: [f值]
  Movement: [运镜方式]
  Aspect ratio: [比例]
  Frame rate: [fps]
```

**抽象词具象化规则**（提示词中禁止空洞形容词）：

| 抽象词 | 具象化 |
|--------|--------|
| 高级感 | 色彩克制(≤3色)+留白合理+材质统一+光线收敛 |
| 电影感 | 单侧主光+高光比+色彩分级+空间层次保留 |
| 氛围感 | 光线方向+色温+背景虚化程度 |
| 商业成片感 | 主体突出+信息层级清晰+背景干净+缩略图识别度高 |

---

## 方案 A（图生视频）图像路径

```
第一步：角色三视图 / 场景参考 / 视觉板（建立角色和场景的视觉基准）
    ↓
第二步：按分镜剧情，为每段生成【首帧提示词】
    ↓
首帧图 = 视频生成节点的唯一图像输入
```

### 第一步：基础资产（与方案C共用）

生成角色/场景的视觉基准：

| 资产类型 | 提示词格式 | 数量 |
|---------|-----------|------|
| 角色三视图 | turnaround reference sheet | 每角色1张 |
| 场景参考 | 场景全景描述（按世界观方法论） | 每场景1张 |
| 视觉板（可选） | 关键画面组合 | 1-2张 |

> 这些图不直接传入视频节点，而是作为生成首帧图时的**风格/角色一致性参考**。

### 第二步：首帧图提示词（核心产出）

每段分镜生成一条首帧提示词，**纯静态描述，禁止运动词汇**。

**首帧图提示词结构**：

```
[景别] + [主体描述（外观+姿态+位置）] + [环境描述] + [光线/色调] + [画幅] + [风格]
```

**禁止出现的词汇**：移动、走、跑、转身、推、拉、摇、飘、流动……（任何暗示运动的词）

**首帧图提示词示例**：

```
【Shot 01 首帧】
Medium shot, a 30-year-old East Asian woman in black wetsuit standing 
with her back to camera, right hand raised hovering above glowing green 
symbols on a massive stone wall, dive light cone from left hand casting 
cold blue illumination, dark underwater environment, floating sediment 
particles, cold blue-green color palette, cinematic still frame, 
9:16 vertical composition

【Shot 02 首帧 · 延续型】
Close-up of the same woman's right hand fingertips touching stone wall 
surface, faint green bioluminescent glow from contact point, cold blue 
ambient light from left, shallow depth of field, dark background, 
cinematic still frame, 9:16 vertical composition

【Shot 03 首帧 · 切换型】
Wide shot, entire underwater ruin complex illuminated by pulsing green 
bioluminescent symbols, small figure at base of massive wall for scale, 
sediment clouds in light, blue-to-green color transition, cinematic 
still frame, 9:16 vertical composition
```

### 首帧图与视频节点的关系

```
视频节点输入 = 首帧图（单张）+ 运动提示词
不需要额外传参考图（首帧本身已包含角色/场景的完整视觉信息）
```

---

## 方案 B（首尾帧）图像路径

```
第一步：角色三视图 / 场景参考（建立视觉基准）
    ↓
第二步：按分镜剧情，生成关键帧链（首帧+尾帧）
    ↓
⚠️ 关键帧链规则：Shot N 尾帧 = Shot N+1 首帧（同一张图）
    ↓
每段视频节点输入 = 首帧图 + 尾帧图
```

### 第一步：基础资产（同方案A）

### 第二步：关键帧链提示词（核心产出）

需要生成的关键帧总数 = **总段数 + 1**

```
4段视频 → 5张关键帧（KF1, KF2, KF3, KF4, KF5）
Shot 1: 首帧=KF1, 尾帧=KF2
Shot 2: 首帧=KF2, 尾帧=KF3
Shot 3: 首帧=KF3, 尾帧=KF4
Shot 4: 首帧=KF4, 尾帧=KF5
```

**关键帧提示词规则**：
- 纯静态描述（同方案A首帧规则）
- 相邻关键帧之间的视觉变化 = 一个连续运动可完成的范围
- 每对关键帧之间变化约 20-40%（构图/景别/主体位置有明显变化但不跳跃）
- 所有关键帧必须保持角色外观、光线方向、色调的高度一致

**关键帧提示词示例**（4段一镜到底）：

```
【KF1 · Shot 01 首帧】
Wide shot from corridor entrance, long dark hallway stretching ahead, 
a single wooden door at the far end, cold white overhead lighting 
creating evenly spaced light pools on the floor, slight fog, 
cinematic still frame, 16:9 horizontal composition

【KF2 · Shot 01 尾帧 = Shot 02 首帧】
Medium shot from mid-corridor position, walls now visible with 
cracked plaster and faded paintings, the door at the end appears 
larger, lighting transitions from cold white to warm amber near 
the door, cinematic still frame, 16:9 horizontal composition

【KF3 · Shot 02 尾帧 = Shot 03 首帧】
Close shot approaching the door, brass door handle clearly visible, 
warm amber light glowing from beneath the door gap, wall textures 
in sharp detail, cinematic still frame, 16:9 horizontal composition

【KF4 · Shot 03 尾帧 = Shot 04 首帧】
The door is opening, bright warm light flooding through the widening 
gap, silhouette of a sunlit garden visible beyond, dramatic 
contrast between dark corridor and bright exterior, 
cinematic still frame, 16:9 horizontal composition

【KF5 · Shot 04 尾帧】
Full view of the garden beyond the open door, lush green plants, 
stone pathway, golden hour sunlight, the door frame visible at 
image edges as a natural border, cinematic still frame, 
16:9 horizontal composition
```

### 关键帧链自检

- [ ] 相邻关键帧之间的变化是否可被一个连续运动连接？
- [ ] 角色/光线/色调是否跨帧一致？
- [ ] 整条链连起来读，是否像一个长镜头的分镜草图？
- [ ] 每对帧之间的变化幅度是否适中（20-40%）？

---

## 方案 C（参考生视频）图像路径

```
第一步：角色三视图（每角色一张 turnaround）
第二步：道具参考图（关键道具）
第三步：场景参考图（每个场景，按世界观方法论设计）
第四步：每分镜的视觉板（该段所有元素的组合画面）
    ↓
所有参考图 + 视觉板 → 传入视频生成节点
不生成关键帧！
```

### 第一步：角色三视图（turnaround sheet）

**⚠️ 核心原则：三视图必须在一张图内生成，不要拆成多张。**

```
Character turnaround reference sheet of [角色完整外观描述]. 
Three views in one image: [角度1], [角度2], and [角度3] arranged side by side. 
All three views show the exact same character with identical appearance. 
[姿态], full body, [背景], [光照], character design sheet layout, [画幅]
```

| 要素 | 说明 | 示例 |
|------|------|------|
| 开头声明 | 明确是 turnaround sheet | "Character turnaround reference sheet of..." |
| 角色描述 | 完整外观（只写一次） | "a 30-year-old East Asian woman with ear-length black hair..." |
| 视图声明 | 明确几个视图、如何排列 | "Three views in one image: front, side profile, back" |
| 一致性强调 | 强调所有视图是同一角色 | "All three views show the exact same character" |
| 姿态 | 统一姿态 | "Neutral standing pose" |
| 背景 | 纯色/简洁 | "clean dark gray background" |
| 光照 | 均匀 | "even studio lighting" |

**角色描述撰写要点**（基于角色设计方法论）：
- 必须包含：签名特征（视觉锚点）+ 服装 + 体型 + 发型 + 肤色
- 动态签名体现在姿态中（如"右手习惯性插兜"）
- 色彩与角色性格对应（由第三层视觉概念设计决定）

### 第二步：道具参考图

```
【道具名称】: 克苏鲁符号墙壁
【出现分镜】: Shot 01, 03

A massive ancient stone wall covered in densely carved alien symbols 
resembling a hybrid between cuneiform writing and biological vein 
patterns, dark basalt with green-black algae growth, illuminated by 
a single cone of white dive light, deep underwater atmosphere, 
cinematic, 9:16 vertical composition
```

### 第三步：场景参考图

按世界观方法论设计后输出：

```
【场景名称】: 海底遗迹
【出现分镜】: Shot 01, 03
【世界观四轴】:
  可信：深海高压环境，生物荧光为唯一光源
  独特：符号是活体生物而非雕刻
  表意：知识/真相深埋于黑暗之下
  情绪基调：敬畏+不安+探索欲

Deep underwater archaeological site at 200 meters depth, near-total 
darkness, a massive stone wall with carved symbols, fine sediment 
particles, a single cone of dive light, oppressive atmosphere, 
cinematic wide shot, 9:16 vertical composition
```

### 第四步：分镜视觉板（方案C核心产出）

**每段分镜生成一张视觉板** = 该段所有角色+道具+场景的"合照"。

视觉板的作用：给视频模型一个"这段画面大概长什么样"的整体构图参考。

**视觉板提示词结构**：

```
[该段所有角色（含外观+姿态+位置关系）] + [在什么场景] + [做什么/互动] + 
[关键道具] + [景别/构图] + [光线/色调] + [画幅]
```

**视觉板提示词示例**：

```
【Shot 01 视觉板】
Two figures standing side by side at the entrance of an underwater 
ancient ruin: a 30-year-old East Asian woman in black wetsuit (left, 
pointing forward with right hand) and a 55-year-old male professor in 
gray expedition jacket (right, holding a glow stick). Before them, a 
massive stone gate covered in bioluminescent green symbols. Medium 
shot, cold blue-green lighting from above, sediment particles floating, 
cinematic composition, 9:16 vertical

【Shot 02 视觉板】
The woman (black wetsuit, same appearance) pressing her right palm 
against the stone gate surface, green glow intensifying around her 
hand. The professor stands 2 meters behind her, watching with a 
handheld light. Close-medium shot, green glow illuminating both 
figures' faces, dark background, cinematic, 9:16 vertical
```

### 方案 C 图像清单汇总示例

| # | 类型 | 内容 | 用途 | 绑定角色 |
|---|------|------|------|---------|
| 1 | 角色 | 林深 三视图 | 跨段一致性 | hero |
| 2 | 角色 | 陈教授 三视图 | 跨段一致性 | hero |
| 3 | 道具 | 符号石门 | 道具一致性 | style |
| 4 | 场景 | 海底遗迹 | 环境一致性 | style |
| 5 | 视觉板 | Shot 01 组合画面 | 该段构图参考 | pairing |
| 6 | 视觉板 | Shot 02 组合画面 | 该段构图参考 | pairing |
| ... | ... | ... | ... | ... |

> 资产参考图（三视图+道具+场景）控制在 5-8 张；视觉板每段一张（= 总段数）。

---

## 特殊状态单独出图（所有方案通用）

以下情况需要单独一条提示词：
- 角色的**关键表情特写**（如竖瞳、伤痕）
- 角色的**状态变化**（如换装后外观差异大）
- 道具的**状态变化**（如发光/不发光）

---

## 输出汇总

### 方案 A/B 输出

| 批次 | 内容 | 数量 | 用途 |
|------|------|------|------|
| 第一批 | 角色三视图 + 场景参考 | 3-5张 | 生成关键帧时的一致性参考 |
| 第二批 | 首帧图（方案A）或关键帧链（方案B） | 段数张 / 段数+1张 | 视频节点直接输入 |

### 方案 C 输出

| 批次 | 内容 | 数量 | 用途 |
|------|------|------|------|
| 第一批 | 角色三视图 + 道具 + 场景参考 | 5-8张 | 视频节点参考输入 |
| 第二批 | 每段视觉板 | 段数张 | 视频节点构图参考 |

## 与印象画布的对接

使用 `batchLook` 节点批量生成：

```
第一批（基础资产）：
canvas_patch_node(node_id, {
  "label": "项目名 · 基础资产",
  "systemPrompt": "共用风格约束...",
  "looks": ["三视图提示词1", "场景提示词1", ...],
  "runLimit": "all",
  "jobGapSec": 3
})

第二批（关键帧/视觉板）：
canvas_patch_node(node_id, {
  "label": "项目名 · 首帧图/视觉板",
  "systemPrompt": "共用风格约束...",
  "looks": ["首帧/视觉板提示词1", "首帧/视觉板提示词2", ...],
  "runLimit": "all",
  "jobGapSec": 3
})
```

生成完成后记录每张图的 `asset_id`，供 M4 使用。
