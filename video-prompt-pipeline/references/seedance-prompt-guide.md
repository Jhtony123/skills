# Seedance 2.0/2.5 提示词完整指南

> 来源：ChatCut 官方指南（5 Formulas + Worked Examples）+ seedance.tv 指南 + 多社区综合
> 原文链接：
> - https://chatcut.io/blog/seedance-2-prompt-guide
> - https://www.seedance.tv/blog/seedance-2-5-prompt-guide

## 核心理念：Give Every Asset a Job

> Seedance 的最佳提示词感觉不像创意写作，更像导演指令。

上传素材不够——必须告诉模型每个文件的职责：

**弱**：
```
@image1 @image2 @video1 create a 12-second cinematic video
```

**强**：
```
@image1 as first-frame reference
@image2 as outfit and material reference
@video1 as camera movement and pacing reference
Create a 12-second nighttime chase scene in a subway station.
```

## 工作限制（实用参考）

| 输入类型 | 限制 | 格式 |
|---------|------|------|
| 图片 | 最多 9 个，<30MB | jpeg, png, webp, bmp, tiff, gif |
| 视频 | 最多 3 个，<50MB | 2-15秒，mp4 或 mov |
| 音频 | 最多 3 个，<15MB | 最长15秒，mp3 或 wav |
| 输出时长 | 4-15 秒 | 延伸时仅计新段 |
| 合计上传 | 12 个文件 | 图片+视频+音频合计 |

**素材优先级**（槽位不够时）：
1. 摄像机/运动参考
2. 主体/产品一致性参考
3. 情绪/音频参考

## 完整提示词公式

```
[asset] + [job of asset] + [what happens] + [when it happens] + [camera behavior] + [sound behavior] + [constraints]
```

**示例**：
```
@image1 as product design reference
@video1 as camera movement reference
@audio1 as music mood reference
0-4s: Slow push-in on the product sitting on a reflective black surface. Soft rim light. Premium commercial look.
4-8s: Camera orbits slightly while fine particles drift around the object, synchronized to the beat.
8-12s: Bold centered text appears. Keep the typography crisp, correctly spelled, and free of visual distortion.
```

## 各输入类型最佳用途

| 输入 | 最适合 |
|------|--------|
| **图片** | 首/尾帧参考、角色造型、产品轮廓/材质、场景氛围/色彩 |
| **视频** | 摄像机运动、身体动作、转场节奏、镜头节奏、环境音参考 |
| **音频** | 语音语调、BGM情绪、环境音设计、节拍 |
| **文本** | 逐镜头指令、动作和时间、对话、约束、叙事逻辑 |

## 角色/产品/场景一致性锁定

### 锁定角色外观
```
@image1 as front-face reference
@image2 as side-profile reference
@image3 as outfit reference
Keep the same facial structure, hairstyle, and clothing details across all shots.
```

### 锁定产品细节
```
@image1 as overall silhouette reference
@image2 as side profile reference
@image3 as material texture reference
@image4 as zipper and hardware detail reference
```

### 锁定场景氛围
```
@image1 as warm cafe lighting reference
@image2 as wood texture and tabletop reference
Maintain the same amber color temperature throughout the sequence.
```

> 关键区别：`Use as first frame` = 锁定帧；`Reference` = 借用视觉概念但不强制帧本身。

## 摄像机复制（参考视频驱动）

**公式**：
```
Reference @video1 for camera work / pacing / motion.
Use @image1 or text instructions for the new subject and scene.
```

> 不要在同一句话里混合"参考什么"和"生成什么"。

**示例：纯摄像机复制**
```
Reference @video1 for all camera movement.
Generate a tense hallway scene with one character.
At the moment of panic, use a Hitchcock-style zoom effect, then move into a slow orbit shot.
```

**示例：运动参考 + 场景替换**
```
@image1 as character reference
@image2 as environment reference
Reference @video1 for camera movement and facial performance rhythm.
Generate a dramatic elevator scene with rising tension.
```

**示例：多视频参考**
```
Reference @video1 for body action.
Reference @video2 for orbiting camera language.
Generate a two-character fight sequence in a warehouse.
```

## 特效/模板复制：借用逻辑，不借用内容

**公式**：
```
[effect reference] + [which effect to borrow] + [new subject or text]
```

**示例：拼图碎裂转场**
```
Reference @video1 for the puzzle-shatter transition effect.
Use @image1 as the subject and reveal the product logo after the transition.
```

**示例：粒子扫过/金尘揭示**
```
Reference @video1 for particle texture and movement style.
Golden particles sweep from left to right and reveal the title from @image1 in the center.
```

**示例：广告结构复制**
```
Reference @video1 for ad structure and shot rhythm.
Use @image1 and @image2 as product references.
Generate a premium product film with a clean hero shot, fast detail inserts, and a simple logo ending.
```

## 视频延伸（不重新生成）

**关键规则**：时长设置为新段时长，不是总时长。

**公式**：
```
Upload @video1 + extend by X seconds + describe only the new material
```

**示例**：
```
Extend @video1 by 6 seconds.
0-2s: Camera tilts upward as the neon sign flickers on.
2-4s: Steam rises from the coffee cup. The door opens. Warm street light spills into the room.
4-6s: Title text fades in: Breakfast Served / 7:00-10:00
```

## 音频作为方向（不是后期）

### 语音语调
```
@audio1 as voiceover tone reference
Narration should sound calm, confident, and premium.
```

### 环境音（从视频参考）
```
Reference the ambient sound in @video1.
Use the same rainy city atmosphere with distant traffic and soft footsteps.
```

### BGM 情绪
```
@audio1 as background music reference
Use restrained bass, airy synth textures, and a sleek technology-commercial feel.
```

### 对话 + 情感方向
```
Dialogue: "I knew you would come back."
Delivery: quiet, intimate, slightly breathless, close-mic tone.
```

## 视频编辑：修复，不重拍

**公式**：
```
Upload @video1 + describe what must stay + describe what must change
```

**示例：角色替换**
```
Keep the original motion and camera work from @video1.
Change the character's hair to long red hair.
Add the shark from @image1 slowly rising in the background.
```

**示例：故事重写**
```
Use @video1 as the scene base.
Keep the original environment and camera rhythm, but completely change the story.
Frame by frame, replace the original suspense with a surreal comedy beat.
```

> 先描述保留的运动，再描述改变。

## 节拍同步

**基本规则**：视频/音频负责节奏，图片负责内容。

```
@audio1 as beat reference
@image1, @image2, @image3, and @image4 as visual content
Cut only on strong beats.
Use high-energy transitions.
Every major beat should trigger a scene change, text reveal, or scale shift.
```

## 常见错误

| 错误 | 说明 |
|------|------|
| 素材无职责 | 上传了但不说每个文件干什么 |
| 太多动作 | 三个不相关运动→卡顿和变形 |
| 方向冲突 | "Static locked-off with fast orbit" 自相矛盾 |
| 图生视频过度描述 | 重复已有图片内容会混淆模型 |
| 忽略镜头和光线 | 这两项性价比最高 |
| 忘记音频 | 有原生声音却不用是浪费 |
| 形容词堆砌 | "Beautiful stunning gorgeous amazing" 没有帮助 |
| 混合参考和生成 | 在同一句话里既说参考什么又说生成什么 |

## 与本技能的对接

在 M4 模块中为 Seedance 2.0 生成提示词时：
1. 每个参考素材必须分配明确职责（`@image1 as ... reference`）
2. 使用时间戳分段（0-4s / 4-8s / 8-12s）
3. 每段一个清晰的运动弧线
4. 角色一致性用多角度参考图 + 锁定文本
5. 摄像机运动优先用参考视频驱动
6. 音频写在提示词中（环境音 + 音乐 + 对话）
7. 约束写在最后（文字拼写、风格一致性等）
8. 图生视频模式只描述变化和运动
9. 视频延伸时时长只计新段
