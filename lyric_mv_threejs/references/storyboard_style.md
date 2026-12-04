# 阶段 2：风格方案与分镜（含 HITL 确认门）

目标产物：`storyboard.json`。
**硬门**：风格方案与贯穿元素**必须用户点头**才能进阶段 3。这是整个流水线唯一的强制人工决策点。

## 2.1 为什么必须先确认

歌词 MV 的成本结构极度不对称：

- 风格方案写出来：**几分钟**
- 基于错误风格做完 9 个模块 + 导出成片：**几小时**

而且风格是**全局约束**，它决定 palette、贯穿元素形态、文字材质、后期调色——改风格等于重做，不像改一个镜头那样局部。所以必须前置确认。

## 2.2 风格方案怎么写（给用户的提案格式）

不要写抽象形容词（"科技感""高级"）。用户无法基于形容词做决策。要给**可想象的具体物**：

```
方案 A「电流脉络 Electric Filament」

贯穿元素：一条贯穿全片的发光细丝网络（filament），
          像电流在神经/电路里流动。它是唯一的视觉主角，
          所有段落都由它演化而来，不引入第二套视觉语言。

五段形态（对应歌曲结构）：
  intro   单根细丝在黑暗中点亮，缓慢生长
  verse   细丝分叉成网，随人声词逐个点亮节点
  chorus  全网脉冲，能量沿丝传导，文字从丝上「长」出来
  bridge  丝收束成球/螺旋，镜头俯冲穿入内部（arc_wave 模式）
  outro   丝逐个熄灭，余温冷却

配色：深蓝黑底 + 电青主色 + 白热高光；bridge 段专属金色（全片仅此一处，
      用稀缺性标记结构转折）

文字：无衬线等宽（Space Grotesk），字重 600，
      逐词点亮而非整行淡入，落字卡在拍网格上
```

关键是**贯穿元素的形态随段落演化**，而不是每段换一套视觉。这既满足「统一视觉风格与贯穿元素」的要求，也让工程量可控（一套几何体 + 五种驱动模式）。

一次给 2–3 个方案，用 `present_structured_options` 让用户选。

## 2.3 贯穿元素：arc_mode 驱动模式

本项目贯穿元素叫 `arc`（电弧/细丝网络）。它只有一个几何体系统，靠 `arc_mode` 切换行为：

| arc_mode | 行为 | 典型段落 |
|----------|------|----------|
| `arc_seed` | 单丝生长，节点稀疏 | intro |
| `arc_branch` | 分叉成网，随词点亮节点 | verse |
| `arc_pulse` | 全网脉冲，能量传导 | chorus |
| `arc_freeze` | 结构冻结（`arc.freezeStructure(t)`），镜头环绕 | 过渡/间奏 |
| `arc_wave` | 收束成波形/球，镜头俯冲穿入 | bridge |

`arc_freeze` 需要特殊处理：场景切换时调一次 `arc.freezeStructure(t)` 锁定当前结构，之后不再演化，只让镜头动。切走时要 `arc.frozen = null` 释放。

**新增模式时**：只改 `arc.js` 的模式分支，不要新建几何体。这是「统一视觉」在代码层面的落地。

## 2.4 palette 与段落交叉淡化

每个 scene 带自己的 `palette = {key, accent, bg, bloom}`，但**段间不能硬切**：

```js
// renderAt 内：段落间 0.9s 交叉淡化
const nxt = track.mv.scenes[scene.idx + 1];
let blend = 0, tgt = null;
if (nxt && t > nxt.start - 0.9 && t <= nxt.start) {
  blend = 1 - (nxt.start - t) / 0.9;
  tgt = nxt.palette;
}
const key    = tgt ? hexLerp(pal.key,    tgt.key,    blend) : pal.key;
const accent = tgt ? hexLerp(pal.accent, tgt.accent, blend) : pal.accent;
const bg     = tgt ? hexLerp(pal.bg,     tgt.bg,     blend) : pal.bg;
```

全局色另设 `palette_global`，放**全片只出现一次**的稀缺色（本项目 `gold_bridge_only`）。稀缺色是结构标记——观众会无意识记住「金色出现 = 转折」。

```js
const hot = scene.arc_mode === "arc_wave" ? G.gold_bridge_only : G.white_hot;
```

## 2.5 歌词决定动作与转场

这是需求里最容易做浅的一条。「歌词决定」不是「歌词出现时闪一下」，而是**词的语义与语音属性映射到具体视觉动作**。

### 词级 fx 字典

`storyboard.json` 里维护 `word_fx_dict`：按词义分类，每类对应一种 fx。

| 词类 | fx | 视觉 |
|------|----|------|
| 电/能量类（electric, spark, current, voltage） | `surge` | 能量沿丝爆发传导 |
| 触碰/靠近类（touch, closer, skin, feel） | `bloom_soft` | 柔光扩散，节点温和点亮 |
| 心跳/脉搏类（heartbeat, pulse, breathe） | `pulse_sync` | 全网按 BPM 同步收缩 |
| 坠落/下沉类（fall, down, dive, sink） | `dive` | 镜头俯冲 + 丝向中心收束 |
| 燃烧/热类（burn, fire, heat, flame） | `ignite` | 色温推向白热，粒子爆发 |
| 断裂/破碎类（break, shatter, crack） | `fracture` | 结构碎裂位移 |

### fx_triggers：精确到 (line, word)

字典是类别映射，但实际触发要**逐处指定**，因为同一个词在不同语境该有不同强度：

```json
{ "line": 27, "word": "touch", "s": 115.42, "e": 115.98, "fx": "surge", "priority": 2 }
```

`priority` 用于同帧多触发时的仲裁——高优先级覆盖低优先级，避免特效互相打架变成噪声。

编译时（`build_mv_data.py`）把 trigger 按 (line, word_index) 索引，逐词匹配写入 `words[].fx`。匹配用**小写去标点**的 token 比对，并按顺序消耗（`used[]` 防一个 trigger 匹配多个同词）。

### key_beats：导演标记

除了词级，还有**结构级**标记——某个词是整段的情绪顶点：

```json
{ "scene": "mv_j3_ocean", "word": "electric", "at": 119.6, "end": 121.2,
  "grid": "bar30.beat1", "effect": "全片最强脉冲 + 镜头拉远展示全网",
  "fx": "surge_max", "kick_here": 1, "snare_here": 0 }
```

`kick_here / snare_here` 记录该时刻的鼓点状态，用于校验「情绪顶点是否真的落在重拍上」。落在弱拍上的顶点会显得软。

### 转场：leave → become

段落转场不用「淡入淡出」。用**上一镜留下什么 → 下一镜从什么变成**：

```json
{ "from": "mv_j2_verse1", "to": "mv_j3_ocean", "at": 115.4,
  "leave": "电弧网收束成一条水平亮线",
  "become": "亮线扩展成波浪形网面",
  "technique": "几何体顶点插值 + 相机沿 z 轴前推" }
```

`leave` 与 `become` 必须在视觉上**共享一个中间形态**（这里是「水平亮线」），否则就是硬切。实现上由 `applyTransition(t, dt, scene, fx)` 在 `renderAt` 里驱动。

## 2.6 scene 的完整字段

```json
{
  "idx": 3, "id": "mv_j3_ocean",
  "arc_mode": "arc_wave",
  "concept": "电弧收束成波浪网面，镜头俯冲穿入",
  "arc_usage": "贯穿元素在此达到最大密度，随后为 outro 熄灭做准备",
  "timing": { "start": 115.4, "end": 128.1, "bars": "bar29-32",
              "kick": 12, "snare": 4, "hat": 48, "density": 0.82 },
  "palette": { "key": "#22d3ee", "accent": "#f59e0b", "bg": "#050a14", "bloom": 2.4 },
  "lines": [27, 28, 29, 30],
  "gaps": [{ "start": 121.2, "end": 122.0 }],
  "camera": { "rig": "dive_rise", "desc": "俯冲到 y=0.4 后拉起",
              "fov": 55, "pos": [0, 6.2, 9.0], "look": [0, 0.4, 0],
              "shake": 0.35, "move": { "roll": true } },
  "fx_triggers": [...], "key_beats": [...],
  "transition_out": {...}
}
```

`timing.density` 是该段的鼓点密度归一化值，驱动粒子数量与 bloom 强度——**让视觉密度跟随音乐密度**，这是「歌词/音乐决定动作」的另一半。

## 2.7 ⚠️ 分镜阶段就要检查运镜与排版的兼容性

本项目的 Bridge 段缺陷（歌词被推出画框）**根因在分镜阶段就埋下了**：`camera.look = [0, 0.4, 0]`，而 `arc_wave` 布局把歌词放在 `y≈1.35`。两个字段各自看着都合理，没人把它们放一起比。

规则：**每个 scene 的 camera.look 必须与该 scene 内歌词的世界坐标范围相容。**

分镜写完后立刻做一次纸面检查（不用跑渲染）：

```
scene mv_j3_ocean (arc_wave):
  歌词布局 y 范围 ≈ [1.2, 1.5]
  camera.look y = 0.4,  fov = 55,  距离 ≈ 10.8
  → 视场半高 = tan(27.5°) × 10.8 ≈ 5.6  ⇒ y 覆盖 [-5.2, 6.0]  ✓ 纸面通过
```

纸面通过不代表实际通过（还有投影、缩放、逐词偏移），所以**阶段 5 的质量门仍必须跑**。但纸面检查能提前拦掉最离谱的组合，省一轮返工。

更稳的做法：让 `camera.look` 的 y 不写死，而是**跟随当前行歌词的实际世界坐标**（取该行包围盒中心）。这样运镜与排版天然绑定，不可能错位。本项目没这么做（保留了手工 look 以保住导演意图），代价就是必须靠质量门兜底。
