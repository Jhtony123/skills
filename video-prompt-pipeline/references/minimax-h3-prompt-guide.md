# MiniMax 视频生成提示词指南（基于官方 skills 仓库）

> 来源：MiniMax-AI/skills 官方仓库 `skills/minimax-multimodal-toolkit/SKILL.md`
> 原文链接：https://github.com/MiniMax-AI/skills/tree/main/skills
> 默认模型：`MiniMax-Hailuo-2.3`（另有 `MiniMax-Hailuo-2.3-Fast`）

## ⚠️ 核心原则

**MiniMax 视频提示词 = 纯自然语言视频描述。**

不需要三字段结构、不需要 `integrated_multimodal_description` 等标签。
直接用一段生动的英文描述"这段视频里发生了什么"即可。

## 生成模式

| 模式 | 输入 | 说明 |
|------|------|------|
| **T2V**（文生视频） | 仅文本提示词 | 模型自由构图 |
| **I2V**（图生视频） | 首帧图 + 文本 | 视频从首帧开始运动 |
| **ref2video**（参考生视频） | 多张参考图 + 文本 | 参考图锚定一致性，模型自由构图 |

## 提示词写法（官方风格）

### 基本原则

1. **纯自然语言**：像给一个摄影师/导演口头描述画面一样写
2. **一段到底**：不需要分段标签、时间戳标记
3. **描述可见内容**：写"观众看到什么"，不写抽象概念
4. **动作连贯**：描述动作的起始→过程→结果
5. **英文撰写**：官方示例均为英文

### 提示词结构（推荐顺序）

```
[风格/画质声明] + [主体描述] + [动作/运动] + [环境/背景] + [镜头运动] + [光影/氛围]
```

### 风格/画质声明（开头）

```
Cinematic, 9:16 vertical video, photorealistic, film grain...
```

或更具体：
```
Live-action cinematic shot, warm golden lighting, shallow depth of field, 9:16...
```

### 主体描述

- 首次出现时完整描述外观（年龄、体型、发型、服装、特征）
- 后续段落可简化但关键特征保留
- 角色一致性：跨段使用相同的外观描述词

### 动作描述

写成连续的自然动作：
```
He walks slowly through the corridor, his left hand holding a golden medal, 
gazing down at it with a subtle smile. His footsteps echo on the marble floor.
```

### 镜头运动

自然语言描述，不用技术标签：
```
The camera follows him from behind, gradually moving closer...
The camera slowly pulls back to reveal the vast landscape...
```

### 光影/氛围

```
Warm golden lamplight bathes the marble corridor...
The scene is extremely dark, only the piercing headlights illuminate the rain...
```

## 各模式提示词示例

### T2V（文生视频）

```
Cinematic, 9:16 vertical. A 32-year-old East Asian man in a black tuxedo 
walks alone through a grand marble corridor lit by warm golden wall sconces. 
He holds a golden medal in his left hand, looking down at it with a quiet 
smile. The camera follows from behind, slowly pushing closer. His polished 
shoes echo softly on the marble floor. The atmosphere is triumphant yet lonely.
```

### I2V（图生视频）

```
Starting from the image shown, the man begins to walk forward slowly through 
the corridor. His left hand holding the medal sways gently with each step. 
The warm golden light flickers slightly on the marble walls. The camera 
tracks alongside him at a steady pace. His expression shifts from a subtle 
smile to quiet contemplation.
```

### ref2video（参考生视频）

参考图通过平台/画布上传，提示词中无需特殊语法引用参考图。
提示词专注于描述"画面中发生什么"，参考图由模型自动匹配到对应角色/场景。

```
Cinematic, 9:16 vertical. A young man in rough linen clothing struggles to 
his feet beside an ancient olive tree, stumbling forward. He looks around 
in bewilderment at the vast Mediterranean landscape — a distant white village 
on the hillside, the sea catching golden twilight. He crouches down and 
stares at his reflection in a small puddle on the cracked earth, touching 
the water with trembling fingertips. Ripples shatter his reflection. His 
expression shifts from confusion to horror as he realizes this is not his face.
```

## 台词/对话处理

MiniMax Hailuo 2.3 支持音视频联合生成。台词直接写入提示词：

```
He whispers in a hoarse, trembling voice: "这不是我的脸。" 
His voice sounds foreign to him — not his own voice.
```

> 台词用引号包裹，注明说话方式和语气。中文台词直接写中文。

## 音频描述

声音可以直接在提示词中描述：

```
The sound of heavy rain hammering against glass fills the scene. 
A sudden violent crash, then complete silence. Only a faint heartbeat 
remains, slowing... then stopping.
```

## 与本技能的对接

在 M4 模块中为 MiniMax 生成提示词时：
1. **纯自然语言**，一段完整描述
2. 开头声明风格和画幅（`Cinematic, 9:16 vertical...`）
3. 主体描述精确且跨段一致
4. 动作写成连续过程
5. 镜头运动用自然语言
6. 台词用引号 + 语气描述
7. 声音/音效可融入描述
8. 参考图通过画布 `lookRefAssetIds` 传入，提示词中不需要特殊引用语法

## 画布对接

```
batchMultiLook 节点：
- looks[]: 每段一条纯自然语言提示词
- lookRefAssetIds[]: 每段对应的参考图（角色三视图+场景+视觉板）
- systemPrompt: 共用风格约束（可选，简短）
```

## 质量检查

- [ ] 提示词是否为纯自然语言（无标签、无字段名）
- [ ] 是否以风格/画幅声明开头
- [ ] 主体描述是否精确且跨段一致
- [ ] 动作是否写成连续过程（非静态描述）
- [ ] 镜头运动是否用自然语言
- [ ] 台词是否用引号包裹 + 语气描述
- [ ] 是否避免了技术标签（如 `[Shot 1]`、`integrated_multimodal_description:`）
