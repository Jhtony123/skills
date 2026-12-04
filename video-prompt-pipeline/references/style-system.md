# 风格体系（Style System）

## ⚠️ 核心原则

**风格是全局决策，与方案选型同级，必须在 M0 阶段确认。**
风格一旦确认，所有后续图像提示词（M3）和视频提示词（M4）都必须携带统一的风格关键词。

> 风格不一致 = 碎片化的另一个来源。即使叙事连贯，风格跳跃也会让观众出戏。

## 风格确认时机

在 M0 阶段，与方案选型一起确认：

```
需要确认两个全局决策：
1. 视频生成方案（A 图生视频 / B 首尾帧 / C 参考生视频）
2. 整体视觉风格（见下方风格分类）
```

## 风格分类

### 一级分类（大类）

| 风格大类 | 代号 | 核心特征 | 典型应用 |
|---------|------|---------|---------|
| **真人写实** | REAL | 真实摄影质感，自然光影 | 广告、短片、纪录片风格 |
| **电影质感** | FILM | 写实但有强烈电影语言（调色、景深、颗粒） | 叙事短片、MV、概念片 |
| **3D 渲染** | 3D | 三维建模渲染质感 | 产品展示、建筑漫游、科幻 |
| **2D 动漫** | ANIME2D | 日系/手绘动画风格 | 动画短片、故事叙述 |
| **3D 动漫** | ANIME3D | 三维渲染但动漫化（赛璐璐/卡通渲染） | 游戏CG、动漫风短片 |
| **插画/概念艺术** | ILLUST | 绘画感强，非写实非动漫 | 绘本、概念设计、艺术短片 |
| **混合风格** | MIX | 多种风格混搭（需明确规则） | 实验性短片、转场设计 |

### 二级细分（子类）

#### REAL 真人写实

| 子类 | 关键词模板 | 说明 |
|------|-----------|------|
| 自然纪实 | `natural lighting, documentary style, handheld camera feel, muted color grading` | 纪录片、vlog |
| 商业广告 | `studio lighting, commercial photography, clean composition, vibrant color` | 产品广告、品牌片 |
| 电影写实 | `cinematic lighting, anamorphic lens, shallow depth of field, film grain` | 电影感叙事 |
| 暗调写实 | `low-key lighting, dark moody atmosphere, high contrast, desaturated` | 悬疑、恐怖 |

#### FILM 电影质感

| 子类 | 关键词模板 | 说明 |
|------|-----------|------|
| 好莱坞商业 | `Hollywood blockbuster look, teal and orange grading, epic scale, dramatic lighting` | 大片感 |
| 文艺独立 | `indie film aesthetic, natural light, muted palette, contemplative pacing` | 文艺片 |
| 黑色电影 | `film noir, high contrast black and white, dramatic shadows, venetian blind lighting` | 黑白/复古 |
| 赛博朋克 | `cyberpunk aesthetic, neon lights, rain-soaked streets, holographic displays, dark futuristic` | 科幻都市 |
| 复古胶片 | `vintage film look, 8mm/16mm grain, warm faded colors, light leaks` | 怀旧、回忆 |

#### 3D 渲染

| 子类 | 关键词模板 | 说明 |
|------|-----------|------|
| 写实渲染 | `photorealistic 3D render, ray tracing, global illumination, physically based materials` | 建筑、产品 |
| 风格化渲染 | `stylized 3D render, soft shadows, pastel palette, clean geometry` | 品牌动画 |
| 科幻渲染 | `sci-fi 3D render, metallic surfaces, volumetric lighting, holographic UI` | 科幻场景 |
| 微缩模型 | `tilt-shift photography, miniature model look, soft focus edges, saturated colors` | 微缩感 |

#### ANIME2D 2D 动漫

| 子类 | 关键词模板 | 说明 |
|------|-----------|------|
| 日系赛璐璐 | `Japanese anime style, cel shading, clean line art, vibrant flat colors, anime key visual` | 标准日漫 |
| 新海诚风 | `Makoto Shinkai style, hyper-detailed backgrounds, volumetric light rays, lens flare, emotional sky` | 唯美背景 |
| 吉卜力风 | `Studio Ghibli style, watercolor backgrounds, soft character design, warm pastoral palette` | 温暖手绘 |
| 暗黑动漫 | `dark anime style, heavy shadows, muted desaturated palette, gothic atmosphere` | 暗黑系 |
| 中国水墨 | `Chinese ink wash animation style, flowing brushstrokes, minimalist composition, traditional palette` | 国风 |

#### ANIME3D 3D 动漫

| 子类 | 关键词模板 | 说明 |
|------|-----------|------|
| 卡通渲染 | `cel-shaded 3D, toon rendering, bold outlines, flat color fills, anime-inspired` | 游戏CG风 |
| 皮克斯风 | `Pixar-style 3D animation, expressive characters, soft lighting, warm palette, subsurface scattering` | 合家欢 |
| 虚幻引擎风 | `Unreal Engine cinematic, realistic 3D characters with anime proportions, dramatic lighting` | 游戏过场 |

#### ILLUST 插画/概念艺术

| 子类 | 关键词模板 | 说明 |
|------|-----------|------|
| 概念艺术 | `concept art style, painterly brushstrokes, epic composition, matte painting quality` | 概念设计 |
| 水彩绘本 | `watercolor illustration style, soft edges, gentle palette, storybook aesthetic` | 绘本 |
| 扁平设计 | `flat design animation, geometric shapes, bold colors, minimal detail` | MG动画 |
| 像素风 | `pixel art style, retro gaming aesthetic, limited color palette, 16-bit` | 复古游戏 |

## 风格描述模板

确认风格后，生成一段**风格锚定描述**（50-100词），作为所有提示词的全局前缀：

```
【风格锚定描述模板】

视觉风格：[一级分类] · [二级子类]
画面质感：[材质/渲染特征]
色彩基调：[主色调 + 辅助色 + 整体倾向]
光影特征：[光源类型 + 方向 + 强度]
镜头特征：[景深/画幅/镜头类型]
后期特征：[颗粒/调色/特效]
```

### 示例

```
【风格锚定描述】

视觉风格：电影质感 · 赛博朋克
画面质感：写实摄影 + 霓虹反射 + 雨水质感
色彩基调：深青/品红霓虹为主，暗部偏冷蓝，高光偏暖橙
光影特征：多源霓虹灯 + 体积光 + 雨后反射
镜头特征：变形宽银幕（2.39:1），浅景深，偶尔光斑
后期特征：轻微胶片颗粒，暗角，霓虹溢色
```

## 风格在各模块中的传播规则

### M2（分镜规划）

- 分镜表的"情绪/氛围"字段必须与风格一致
- 镜头运动选择应符合风格惯例（如：日系动漫少用手持，纪录片多用）

### M3（图像资产生成）

**所有图像提示词必须包含风格关键词**：

| 图像类型 | 风格注入位置 |
|---------|-------------|
| 角色三视图 | 提示词末尾追加风格关键词 |
| 场景参考图 | 提示词中融入风格光影/色调 |
| 首帧图/关键帧 | 风格关键词 + 该风格的光影/色调描述 |
| 视觉板 | 整体构图按风格设计 |

**格式**：

```
[图像主体描述], [风格关键词模板], [画幅]
```

### M4（视频提示词）

**风格写入全局规则/系统提示词**：

| 方案 | 风格注入方式 |
|------|-------------|
| A 图生视频 | 提示词中融入风格描述（光影/色调/质感） |
| B 首尾帧 | 关键帧提示词 + 运动描述中的光影变化符合风格 |
| C 参考生视频 | 写入全局规则层（Wan）/ systemPrompt（画布）/ 约束段（Seedance） |

**画布节点**：风格描述写入 `systemPrompt` 字段（所有 look 共用）。

## 风格一致性检查

| 检查项 | 通过标准 |
|--------|---------|
| 关键词一致 | 所有提示词中的风格关键词完全相同（不能一段写"cinematic"另一段写"anime"） |
| 色调统一 | 所有图像/视频的色调描述一致 |
| 光影统一 | 光源类型和方向一致（除非剧情需要变化） |
| 画幅统一 | 全片画幅一致（16:9 / 9:16 / 2.39:1 / 1:1） |
| 质感统一 | 不能一段有胶片颗粒另一段没有 |

## 风格确认话术

在 M0 阶段，应向用户确认：

```
接下来确认整体视觉风格：

🎨 真人写实（REAL）— 自然摄影/商业广告/电影写实/暗调
🎨 电影质感（FILM）— 好莱坞/文艺/黑色电影/赛博朋克/复古胶片
🎨 3D 渲染（3D）— 写实渲染/风格化/科幻/微缩
🎨 2D 动漫（ANIME2D）— 日系/新海诚/吉卜力/暗黑/中国水墨
🎨 3D 动漫（ANIME3D）— 卡通渲染/皮克斯/虚幻引擎
🎨 插画/概念艺术（ILLUST）— 概念艺术/水彩/扁平/像素

您想要什么风格？或者提供参考图/作品名，我来判断。
```

如果用户提供了参考图或作品名，分析其风格特征后确认归类。

## 混合风格规则

如果用户需要混合风格（如：现实段落用写实，回忆段落用水彩）：

1. 必须明确**切换规则**（哪些段用什么风格）
2. 分镜表增加"风格"列
3. 风格切换点 = 有意义的叙事转折（不能随意切换）
4. 每个风格区间内部必须保持一致

```
分镜表风格列示例：
Shot 01-03: FILM · 电影写实（现在时）
Shot 04:    ILLUST · 水彩（回忆闪回）
Shot 05-07: FILM · 电影写实（回到现在）
```
