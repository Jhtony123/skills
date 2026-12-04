# JSON 图像提示词 Schema（M3 强制格式）

## ⚠️ 核心原则

**所有图像生成提示词必须以 JSON 格式输出。**

原因：
1. JSON 结构化可以**精确控制画面的每一个要素**，避免自然语言描述的模糊性
2. 各维度独立可控——修改光影不影响构图，调整景深不影响主体
3. 便于画布节点批量解析和程序化调用
4. 跨模型迁移时，只需调整各字段的值，结构不变

> **优秀的图 = 高质量视频的基础。首帧图/关键帧/视觉板的质量直接决定最终视频质量。**

## JSON Schema 完整结构

```json
{
  "meta": {
    "purpose": "首帧图 | 尾帧图 | 关键帧 | 角色三视图 | 场景参考 | 道具参考 | 视觉板",
    "shot_id": "Shot 01",
    "style_preset": "FILM.赛博朋克",
    "aspect_ratio": "16:9 | 9:16 | 1:1 | 2.39:1 | 4:3",
    "resolution_hint": "1920x1080 | 1080x1920 | 1024x1024"
  },
  "subject": {
    "primary": {
      "description": "主体完整外观描述（角色/物体）",
      "pose": "姿态描述",
      "expression": "表情（如适用）",
      "clothing": "服装/外观细节",
      "position": "画面中的位置（如：画面左侧1/3处）",
      "scale": "画面占比（如：占画面高度60%）"
    },
    "secondary": [
      {
        "description": "次要主体描述",
        "position": "位置",
        "relation_to_primary": "与主体的空间关系"
      }
    ],
    "details": [
      "关键细节1（如：左手持发光棒，指尖有荧光残留）",
      "关键细节2"
    ]
  },
  "composition": {
    "shot_type": "extreme_wide | wide | medium | medium_close | close_up | extreme_close_up",
    "angle": "eye_level | low_angle | high_angle | bird_eye | worm_eye | dutch_tilt | over_shoulder",
    "framing": "rule_of_thirds | center | golden_ratio | symmetrical | leading_lines | frame_within_frame",
    "subject_placement": "主体在画面中的精确位置描述",
    "negative_space": "留白方向和比例（如：上方1/3留白）",
    "foreground_element": "前景元素（如：虚化的树叶边缘）",
    "background_element": "背景元素描述",
    "visual_flow": "视线引导方向（如：从左下角到右上角的对角线）"
  },
  "scene": {
    "environment": "场景/环境完整描述",
    "time_of_day": "dawn | morning | noon | afternoon | golden_hour | dusk | night | unspecified",
    "weather": "clear | cloudy | rainy | foggy | snowy | stormy | underwater | none",
    "atmosphere": "氛围描述（如：压抑、宁静、紧张）",
    "props": ["场景中的关键道具列表"],
    "spatial_depth": "空间纵深描述（如：走廊向远处延伸，消失点在画面中央）"
  },
  "lighting": {
    "key_light": {
      "type": "natural_sun | overcast | tungsten | fluorescent | neon | candle | moonlight | bioluminescent | studio_strobe | ring_light | practical",
      "direction": "front | back | left | right | top | bottom | rim | split | butterfly | rembrandt | loop",
      "intensity": "hard | medium | soft | very_soft",
      "color_temperature": "warm_2700K | neutral_4500K | cool_6500K | mixed | 具体色温"
    },
    "fill_light": {
      "type": "描述补光",
      "intensity": "relative_to_key（如：key的30%）"
    },
    "rim_light": "轮廓光描述（可选）",
    "ambient": "环境光整体描述",
    "shadows": "阴影特征（如：锐利的长影子 / 柔和的漫射阴影）",
    "contrast": "high | medium | low",
    "special_effects": ["体积光/丁达尔 | 镜头光晕 | 霓虹反射 | 焦散 | 剪影"]
  },
  "camera": {
    "lens_type": "wide_14mm | standard_35mm | portrait_50mm | telephoto_85mm | macro | anamorphic | fisheye | tilt_shift",
    "focal_length_mm": 35,
    "aperture": "f/1.4 | f/2.8 | f/4 | f/5.6 | f/8 | f/11 | f/16",
    "depth_of_field": "ultra_shallow | shallow | medium | deep | hyperfocal",
    "focus_point": "焦点位置（如：主体眼睛 / 前景道具 / 无限远）",
    "bokeh": "背景虚化特征（如：圆形光斑 / 旋转散景 / 无虚化）",
    "perspective": "normal | wide_distortion | compressed | isometric",
    "camera_height": "地面 | 腰部 | 胸部 | 眼部 | 头顶上方 | 高空",
    "movement_hint": "暗示的运动感（静态图用，如：轻微运动模糊暗示方向）"
  },
  "color": {
    "palette": "主色调描述（如：冷蓝+品红霓虹）",
    "dominant_color": "主导色",
    "accent_color": "点缀色",
    "saturation": "high | medium | low | desaturated | selective",
    "tone": "warm | cool | neutral | teal_orange | monochrome | cross_processed",
    "grading": "后期调色风格（如：暗部偏青，高光偏橙）"
  },
  "texture_and_quality": {
    "render_style": "photorealistic | cinematic | anime_cel | 3d_render | watercolor | oil_painting | concept_art | pixel_art",
    "surface_detail": "材质细节（如：皮肤毛孔可见 / 金属反射 / 布料纹理）",
    "grain_or_noise": "none | subtle_film_grain | heavy_grain | digital_clean",
    "post_processing": ["暗角 | 色差 | 运动模糊 | 景深虚化 | HDR | 胶片颗粒"],
    "quality_keywords": ["masterpiece", "best quality", "highly detailed", "8K", "sharp focus"]
  },
  "text_overlay": {
    "has_text": true,
    "content": "需要显示的文字内容",
    "font_style": "字体风格（如：手写体 / 无衬线粗体 / 霓虹灯管）",
    "position": "文字位置",
    "size": "relative_size（如：占画面宽度30%）",
    "color": "文字颜色",
    "effect": "文字特效（如：发光 / 阴影 / 透视变形）"
  },
  "depth_layers": {
    "foreground": "前景层描述（景深最近处）",
    "midground": "中景层描述（主体通常在此）",
    "background": "背景层描述",
    "far_background": "远景层描述（可选）",
    "depth_cues": ["透视线条 | 大气透视（远处偏蓝偏淡） | 尺寸递减 | 遮挡关系 | 焦点递减"]
  },
  "style_keywords": ["从 style-system.md 风格锚定描述中提取的关键词列表"],
  "negative_prompt": ["不想要的元素：如 blurry, extra fingers, watermark, text artifacts, deformed"]
}
```

## 各字段详细说明

### meta — 元信息

| 字段 | 必填 | 说明 |
|------|------|------|
| purpose | ✅ | 这张图的用途，决定后续优化方向 |
| shot_id | ✅ | 对应哪段分镜 |
| style_preset | ✅ | 来自 M0 确认的风格（大类.子类） |
| aspect_ratio | ✅ | 画幅，必须与全片一致 |
| resolution_hint | 建议 | 生成分辨率建议 |

### subject — 主体描述

**最重要的字段。主体描述必须精确到"换一个人/物就不对"的程度。**

| 字段 | 必填 | 说明 |
|------|------|------|
| primary.description | ✅ | 完整外观（年龄/性别/体型/肤色/发型/特征） |
| primary.pose | ✅ | 姿态（站/坐/跑/转头/抬手） |
| primary.position | ✅ | 画面中的精确位置 |
| primary.scale | 建议 | 主体占画面比例 |
| secondary | 按需 | 次要主体 |
| details | ✅ | 容易被忽略但影响一致性的细节 |

### composition — 构图

**控制"画面怎么组织"。**

| shot_type 对照 | 中文 | 典型用途 |
|---------------|------|---------|
| extreme_wide | 大远景 | 环境建立 |
| wide | 全景 | 角色+环境 |
| medium | 中景 | 叙事主力 |
| medium_close | 中近景 | 对话/互动 |
| close_up | 特写 | 情绪/细节 |
| extreme_close_up | 大特写 | 眼睛/手指/道具 |

### lighting — 光影

**光影是区分"普通图"和"电影感图"的关键。**

关键光源方向对照：

| direction | 效果 | 适用场景 |
|-----------|------|---------|
| front | 平坦、减少阴影 | 证件照、产品展示 |
| back | 剪影、轮廓光 | 神秘感、逆光 |
| left/right | 立体感 | 叙事、肖像 |
| top | 戏剧性 | 审讯、神圣感 |
| rim | 轮廓发光 | 分离主体和背景 |
| rembrandt | 经典三角光 | 电影肖像 |

### camera — 镜头参数

**光圈与景深的关系（关键！）**：

| 光圈 | 景深 | 适用场景 |
|------|------|---------|
| f/1.2 - f/2 | 极浅（背景奶油虚化） | 肖像、情绪特写 |
| f/2.8 - f/4 | 浅（主体清晰，背景柔化） | 叙事中景 |
| f/5.6 - f/8 | 中等（主体+近背景清晰） | 场景交代 |
| f/11 - f/16 | 深（全画面清晰） | 风景、建筑 |

### depth_layers — 深度关系

**控制画面的空间纵深感。**

好的深度设计让画面"有层次"：
- 前景：虚化的元素（增加沉浸感）
- 中景：主体（焦点所在）
- 背景：环境（交代空间）
- 远景：天际线/消失点（增加纵深）

### text_overlay — 文字显示

**仅在需要文字时使用（标题卡、字幕、标志等）。**

> 注意：大多数图像模型对文字渲染不稳定。如果文字是必须的，
> 建议在提示词中精确描述文字内容、字体、位置，并在 negative_prompt 中排除乱码。

## 按图像类型的必填字段

| 图像类型 | 必填字段 | 可省略字段 |
|---------|---------|-----------|
| 首帧图/关键帧 | meta, subject, composition, scene, lighting, camera, color, depth_layers, style_keywords | text_overlay |
| 角色三视图 | meta, subject, lighting(简化), texture_and_quality, style_keywords | scene, depth_layers, text_overlay |
| 场景参考 | meta, scene, lighting, camera, color, depth_layers, style_keywords | subject(可简化) |
| 道具参考 | meta, subject, lighting, texture_and_quality, style_keywords | scene(简化), depth_layers |
| 视觉板 | 全部字段 | 无（视觉板是最完整的） |

## 示例：首帧图 JSON

```json
{
  "meta": {
    "purpose": "首帧图",
    "shot_id": "Shot 02",
    "style_preset": "FILM.赛博朋克",
    "aspect_ratio": "9:16",
    "resolution_hint": "1080x1920"
  },
  "subject": {
    "primary": {
      "description": "30岁东亚女性，耳长黑发，肤色微白，身材纤细，穿全黑潜水服，深灰色拉链线条，左腕潜水电脑表",
      "pose": "背对镜头站立，右手抬起悬于石壁符号上方约10厘米处",
      "expression": "不可见（背影）",
      "clothing": "全黑潜水服，深灰色拉链线条，左腕银色潜水电脑表",
      "position": "画面中央偏左，占画面高度55%",
      "scale": "中景，人物占画面主体"
    },
    "secondary": [],
    "details": [
      "左手持潜水灯，打出锥形冷白光",
      "右手五指微张，指尖距石壁约10厘米",
      "潜水服肩部有细微水珠反射"
    ]
  },
  "composition": {
    "shot_type": "medium",
    "angle": "eye_level",
    "framing": "rule_of_thirds",
    "subject_placement": "人物位于画面左1/3线，石壁符号位于右1/3区域",
    "negative_space": "画面上方1/4为深色海水留白",
    "foreground_element": "画面底部有漂浮的细微沉积物颗粒",
    "background_element": "石壁表面密密麻麻的非人类文明符号",
    "visual_flow": "从人物右手→石壁符号的对角线引导"
  },
  "scene": {
    "environment": "200米深海海底遗迹，巨大石壁前",
    "time_of_day": "unspecified",
    "weather": "underwater",
    "atmosphere": "压迫、神秘、敬畏",
    "props": ["潜水灯（左手）", "石壁上的远古符号"],
    "spatial_depth": "石壁占据画面右侧和背景，人物与石壁之间约1米距离"
  },
  "lighting": {
    "key_light": {
      "type": "practical",
      "direction": "left",
      "intensity": "medium",
      "color_temperature": "cool_6500K"
    },
    "fill_light": {
      "type": "石壁符号微弱绿色荧光",
      "intensity": "key的15%"
    },
    "rim_light": "无",
    "ambient": "近乎全黑的深海环境，仅有潜水灯和微弱荧光",
    "shadows": "锥形光边缘形成锐利明暗分界",
    "contrast": "high",
    "special_effects": ["体积光（锥形光束中可见悬浮颗粒）"]
  },
  "camera": {
    "lens_type": "standard_35mm",
    "focal_length_mm": 35,
    "aperture": "f/2.8",
    "depth_of_field": "shallow",
    "focus_point": "人物右手与石壁之间的空间",
    "bokeh": "背景石壁符号轻微柔化",
    "perspective": "normal",
    "camera_height": "胸部",
    "movement_hint": "无（静态首帧）"
  },
  "color": {
    "palette": "冷蓝绿为主，荧光绿点缀",
    "dominant_color": "深青蓝色",
    "accent_color": "生物荧光绿",
    "saturation": "medium",
    "tone": "cool",
    "grading": "暗部偏深蓝，高光偏冷白，荧光区域偏绿"
  },
  "texture_and_quality": {
    "render_style": "cinematic",
    "surface_detail": "潜水服氯丁橡胶质感，石壁粗糙玄武岩纹理，水中悬浮颗粒",
    "grain_or_noise": "subtle_film_grain",
    "post_processing": ["暗角", "轻微胶片颗粒"],
    "quality_keywords": ["masterpiece", "cinematic", "highly detailed", "8K"]
  },
  "text_overlay": {
    "has_text": false
  },
  "depth_layers": {
    "foreground": "漂浮的沉积物颗粒，轻微虚化",
    "midground": "人物（焦点）+ 石壁近处符号",
    "background": "石壁延伸向暗处，符号渐隐于黑暗",
    "far_background": "完全黑暗",
    "depth_cues": ["光线衰减（越远越暗）", "悬浮颗粒密度递减", "焦点递减"]
  },
  "style_keywords": ["cinematic", "underwater", "cold blue-green palette", "volumetric dive light", "film grain", "9:16 vertical"],
  "negative_prompt": ["blurry", "extra fingers", "watermark", "text", "deformed hands", "anime style", "cartoon", "bright colors", "surface water"]
}
```

## 示例：角色三视图 JSON（简化版）

```json
{
  "meta": {
    "purpose": "角色三视图",
    "shot_id": "asset_林深_潜水服",
    "style_preset": "FILM.赛博朋克",
    "aspect_ratio": "16:9",
    "resolution_hint": "1920x1080"
  },
  "subject": {
    "primary": {
      "description": "30岁东亚女性，耳长黑发，肤色微白，身材纤细，锐利眼神，干净下颌线，无妆容",
      "pose": "标准站立姿态，双臂自然下垂",
      "expression": "中性、冷静",
      "clothing": "全黑潜水服，深灰色拉链线条，左腕银色潜水电脑表，左耳银色耳钉",
      "position": "三个视图并排：正面 | 右侧面 | 背面",
      "scale": "全身，占画面高度80%"
    },
    "secondary": [],
    "details": [
      "左耳银色小耳钉",
      "左腕潜水电脑表（黑色表盘）",
      "潜水服拉链为深灰色，从颈部到胸口",
      "三个视图必须是完全相同的角色，外观零差异"
    ]
  },
  "composition": {
    "shot_type": "wide",
    "angle": "eye_level",
    "framing": "symmetrical",
    "subject_placement": "三个视图等间距排列，水平居中",
    "negative_space": "上下各留10%边距",
    "foreground_element": "无",
    "background_element": "纯深灰色背景",
    "visual_flow": "水平从左到右"
  },
  "scene": {
    "environment": "纯色摄影棚",
    "time_of_day": "unspecified",
    "weather": "none",
    "atmosphere": "中性、参考用途",
    "props": [],
    "spatial_depth": "平面，无纵深"
  },
  "lighting": {
    "key_light": {
      "type": "studio_strobe",
      "direction": "front",
      "intensity": "soft",
      "color_temperature": "neutral_4500K"
    },
    "fill_light": {
      "type": "均匀补光",
      "intensity": "key的80%"
    },
    "rim_light": "无",
    "ambient": "均匀摄影棚光",
    "shadows": "极轻微柔和阴影",
    "contrast": "low",
    "special_effects": []
  },
  "camera": {
    "lens_type": "portrait_50mm",
    "focal_length_mm": 50,
    "aperture": "f/8",
    "depth_of_field": "deep",
    "focus_point": "全身均匀清晰",
    "bokeh": "无（背景为纯色）",
    "perspective": "normal",
    "camera_height": "胸部",
    "movement_hint": "无"
  },
  "color": {
    "palette": "中性",
    "dominant_color": "角色服装黑色 + 背景深灰",
    "accent_color": "银色配饰",
    "saturation": "medium",
    "tone": "neutral",
    "grading": "无特殊调色，准确还原"
  },
  "texture_and_quality": {
    "render_style": "photorealistic",
    "surface_detail": "潜水服氯丁橡胶质感，皮肤自然纹理",
    "grain_or_noise": "digital_clean",
    "post_processing": [],
    "quality_keywords": ["character design sheet", "turnaround", "consistent appearance", "highly detailed"]
  },
  "text_overlay": {
    "has_text": false
  },
  "depth_layers": {
    "foreground": "无",
    "midground": "角色（唯一层）",
    "background": "纯深灰色",
    "far_background": "无",
    "depth_cues": []
  },
  "style_keywords": ["character turnaround reference sheet", "three views in one image", "identical appearance", "neutral pose", "full body", "clean background"],
  "negative_prompt": ["different appearance between views", "different pose", "background elements", "shadow on background", "cropped", "partial body"]
}
```

## JSON → 自然语言提示词的转换

部分图像生成平台仍需要自然语言输入。JSON 到自然语言的转换规则：

```
拼接顺序：
[quality_keywords] + [subject.primary.description + pose + clothing] + 
[composition: shot_type + angle + framing] + 
[scene.environment + atmosphere] + 
[lighting: key_light.type + direction + color_temperature + special_effects] + 
[camera: focal_length + aperture + depth_of_field] + 
[color.palette + tone + grading] + 
[texture_and_quality.render_style + surface_detail + grain] + 
[style_keywords] + 
[aspect_ratio]

Negative prompt 单独传入。
```

> 在画布 `batchLook` 节点中，`looks` 字段写入转换后的自然语言提示词；
> 但 AI 在规划和展示时，始终以 JSON 格式输出（便于用户逐项审核和修改）。

## 与画布节点的对接

### batchLook 写入时的转换

```
1. AI 输出完整 JSON（用户审核）
2. 用户确认后，将 JSON 转换为自然语言提示词
3. 写入 batchLook.looks[]（每行一条自然语言提示词）
4. systemPrompt 写入 style_keywords + quality_keywords（共用）
5. negative prompt 如平台支持则写入对应字段
```

### 修改流程

用户说"把光影改暖一点"时：
1. 修改 JSON 中 `lighting.key_light.color_temperature` 为 `warm_2700K`
2. 修改 `color.grading` 相应调整
3. 重新转换为自然语言提示词
4. 更新画布节点

## 质量检查

生成 JSON 后自检：
- [ ] subject 描述是否精确到"不可替换"
- [ ] composition 的 shot_type 是否与分镜表一致
- [ ] lighting 是否与风格锚定描述一致
- [ ] camera.aperture 与 depth_of_field 是否匹配
- [ ] depth_layers 是否有至少2层（避免画面扁平）
- [ ] color 是否与全片色调一致
- [ ] style_keywords 是否从风格锚定描述中提取
- [ ] negative_prompt 是否覆盖了该风格的常见失败
- [ ] 首帧图/关键帧：是否**无任何运动词汇**
- [ ] 视觉板：是否包含该段所有角色+道具+场景
