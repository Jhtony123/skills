# 阶段 3–4：three.js 工程结构与数据 schema

目标产物：`data/mv.json` + `data/cameras.json` + `js/` 9 个 ES 模块。
**硬门**：`node --check` 全通过；`mv.words` 数 == timing 词数；预览可播放且 `seekDeterministic` 可复现。

## 3.1 目录结构

```
output/files/mv/
  index.html            预览页（含 HUD、时间轴、镜头面板、质量开关）
  css/app.css           面板样式
  js/
    data.js       118   加载 mv.json/cameras.json → Track 对象（sceneAt/shotAt/lineIndexAt）
    rng.js         21   确定性 LCG（seedForFrame 的种子源）
    arc.js        361   贯穿元素：细丝网络几何 + 5 种 arc_mode 驱动
    text.js       262   文字：字形网格、逐词材质、变形与点亮
    camera.js     220   运镜 rig：pos/look/fov/shake/move 插值
    fx.js         348   FxState 积分器 + FxEngine 词事件扫描
    timeline.js   133   时间轴 UI（canvas 绘制，点击 seek）
    shotpanel.js  170   镜头面板：逐镜编辑 + 保存/还原
    main.js       718   装配、renderAt、tick、window.__mv 钩子
  data/
    mv.json             运行时数据（压缩，separators=(",",":")）
    cameras.json        可编辑镜头（用户改后热保存）
    cameras.default.json 镜头基线（「还原」按钮读这个）
    timing.json         阶段 1 产物
    storyboard.json     阶段 2 产物
  audio/                歌曲（mp3，预览用）
  vendor/               three.module.js + jsm/*（必须本地化）
  fonts/                本地 woff2（必须本地化）
  frames/               逐帧 PNG（导出中间产物，约 2.4GB/1080p）
  export/               成片 + verify/ 抽帧
```

**vendor 与 fonts 必须本地化**。逐帧导出跑十几分钟，中途任何网络抖动都会让帧变成方框字或黑屏，且**静默失败**。

vendor 清单（本项目实测）：
```
three.module.js
jsm/controls/OrbitControls.js
jsm/postprocessing/{EffectComposer,MaskPass,OutputPass,Pass,RenderPass,ShaderPass,UnrealBloomPass}.js
jsm/shaders/{CopyShader,LuminosityHighPassShader,OutputShader}.js
```

启动时等字体：`await document.fonts.ready` 再开始渲染。

## 3.2 模块职责与依赖方向

```
main.js ──┬──> data.js ──> mv.json / cameras.json
          ├──> rng.js       （被 arc/text/fx 调用，无依赖）
          ├──> fx.js        （读 track，写 FxState）
          ├──> arc.js       （读 ctx，改几何）
          ├──> text.js      （读 ctx，改字形材质/位置）
          ├──> camera.js    （读 shot，改 camera）
          ├──> timeline.js  （UI）
          └──> shotpanel.js （UI）
```

**单向依赖，禁止环**。`arc/text/camera/fx` 之间不互相 import，只通过 `main.js` 组装的 `ctx` 通信：

```js
const ctx = {
  t, dt, scene, shot, arcMode: scene.arc_mode,
  key, accent, hot,                              // THREE.Color
  temp, energy, morph,                           // fx 标量
  freezeAmt, vibration, phaseAlign, arcOpacity, exposure,
  fxState: fx,
};
arc.update(ctx);  text.update(ctx);  camera.update(ctx);
```

这个 `ctx` 是**唯一的耦合点**。加新特效就加字段，不要让模块直接互相引用——否则确定性会被隐式状态破坏。

## 3.3 renderAt：单帧纯函数式渲染

这是整个工程最重要的函数。预览与导出**共用同一个**，保证所见即所得：

```js
function renderAt(t, dt, opts) {
  const noDraw = !!(opts && opts.noDraw);
  seedForFrame(t);                        // ① 第一件事：按帧号重播种
  const scene = track.sceneAt(t);
  const shot  = track.shotAt(t);
  // ② palette 段间交叉淡化（见 storyboard_style.md 2.4）
  // ③ fx 状态机
  fxEng.applyScene(scene);
  const fx = fxEng.update(t, dt, scene);
  // ④ 转场链：上一镜 leave → 下一镜 become
  applyTransition(t, dt, scene, fx);
  // ⑤ 场景切换时清一次性事件
  if (scene.id !== lastSceneId) {
    lastSceneId = scene.id;
    if (scene.arc_mode === "arc_freeze") arc.freezeStructure(t);
    else arc.frozen = null;
  }
  // ⑥ 组装 ctx → arc.update → text.update → camera.update → particles
  // ⑦ composer.render()（noDraw 时跳过）
}
```

**`seedForFrame(t)` 必须是第一行**。`rng.js` 是个 LCG：

```js
export function seedForFrame(t) {
  _s = (Math.floor(t * 1000) * 2654435761) >>> 0;   // 帧号 → 种子
}
export function rand() { _s ^= _s << 13; ...; return (_s >>> 0) / 4294967296; }
```

之后本帧内所有 `rand()` 调用序列只由 t 决定，与历史无关。**这是确定性的基础**（另两层见 pitfalls.md 第 2 条）。

## 3.4 FxState：积分器，不是纯函数

`fx.js` 的 `FxState` 累积 `energy / temp / morph / vibration / freezeAmt` 等标量，每帧 `+= f(dt)` 演化。这带来两个必须处理的后果：

1. **导出必须顺序步进**，不能逐帧 seek（否则积分状态跳变，画面断裂）
2. **暂停时不得重渲染**（变化的 dt 会污染积分器，且 rAF 会插进 toBlob）

`seekDeterministic(t)` 是给「跳转到任意 t 也要正确」用的（预览点击时间轴）：

```js
function seekDeterministic(t) {
  hardReset();
  const WARM_DT = 1 / 60;
  const steps = Math.ceil(t / WARM_DT);
  for (let i = 0; i < steps; i++) renderAt(i * WARM_DT, WARM_DT, { noDraw: true });
  renderAt(t, WARM_DT);            // 最后一帧真正合成到屏幕
}
```

预热用 `noDraw` 跳过 GPU 合成，只推进状态。跳到 t=160s 要跑 9600 步预热——**慢但正确**。所以导出不用它，导出是顺序步进天然连续。

`fxEng.resync(t)` 用于音频拖动后重同步，**必须重置 `_lastScanT = t`**（见 pitfalls.md 2.1）。

## 3.5 mv.json schema

由 `build_mv_data.py` 从 `timing.json` + `storyboard.json` 编译。压缩输出（`separators=(",",":")`），本项目 100KB。

```jsonc
{
  "meta": {
    "title": "...", "duration": 167.101, "bpm": 96.0,
    "beat_duration": 0.625, "bar_duration": 2.5, "grid_origin": 0.412,
    "style": "...", "element": "...", "font": "Space Grotesk",
    "loop": true,
    "palette_global": { "white_hot": "#ffffff", "gold_bridge_only": "#f59e0b" },
    "n_words": 412, "n_lines": 39, "n_scenes": 13
  },
  "words": [                       // 扁平词表，全局索引
    { "i": 0, "line": 0, "wi": 0, "w": "Can", "s": 4.12, "e": 4.38,
      "dur": 0.26, "p": 0.91, "sus": false, "sec": "intro",
      "fx": null, "pri": 0, "beat_pos": 0.42, "grid": "bar2.beat2" }
  ],
  "lines": [ { "i": 0, "text": "...", "s": 4.12, "e": 6.8, "sec": "intro", "conf": "mid" } ],
  "beats":     [ { "i": 0, "t": 0.412, "d": true } ],        // d = is_downbeat
  "downbeats": [ { "bar": 1, "t": 0.412 } ],
  "drums": { "kick": [4.16, 4.79, ...], "snare": [...], "hat": [...] },
  "sections": [ { "id": "intro", "name": "Intro", "start": 0, "end": 8.4 } ],
  "scenes": [ /* 见 storyboard_style.md 2.6 的瘦身版 */ ],
  "transitions": [ { "from": "...", "to": "...", "at": 115.4,
                     "leave": "...", "become": "...", "technique": "..." } ],
  "arc_modes": [ { "idx": 0, "mode": "arc_seed", "scene": "...", "usage": "..." } ],
  "word_fx_dict": { "surge": ["electric","spark",...], "dive": ["fall","down",...] },
  "key_beats": [ { "scene":"...","word":"...","at":119.6,"end":121.2,
                   "grid":"bar30.beat1","effect":"...","fx":"surge_max",
                   "kick":1,"snare":0 } ],
  "uncertain": [ { "line_idx": 27, "text": "...", "start": 115.4, "end": 118.2,
                   "reasons": ["min_prob 0.42", "邻接人声空隙"] } ]
}
```

`uncertain` 必须一路带到交付报告里——**这是给用户的诚实交代**，说明哪些词是 ASR 猜的。

## 3.6 cameras.json：镜头可单独修改

需求「镜头可单独修改」的落地。每个 scene 一个 shot：

```jsonc
{
  "_note": "每个镜头可单独修改。改完点界面『保存镜头』写回本文件；『还原』读取 cameras.default.json 恢复分镜原始镜头。也可直接编辑本文件后刷新页面（Ctrl+F5）。",
  "version": 1,
  "shots": [
    { "id": "mv_j3_ocean", "idx": 3, "enabled": true,
      "rig": "dive_rise", "desc": "俯冲到 y=0.4 后拉起",
      "fov": 55, "pos": [0, 6.2, 9.0], "look": [0, 0.4, 0],
      "shake": 0.35, "move": { "roll": true },
      "extra": { "roll_on_snare": true, "exposure": 1.0, "bloom": 2.4 } }
  ]
}
```

三条编辑路径，**都必须可用**：

1. **界面面板**（`shotpanel.js`）：拖滑块改 pos/look/fov/shake → 点「保存镜头」→ `POST /save-cameras` 热写回
2. **直接编辑 JSON** → `Ctrl+F5` 刷新
3. **「还原」** → 读 `cameras.default.json` 恢复基线

`enabled` 字段可临时关掉某镜，让它退回默认机位——调试时很有用。

`/save-cameras` 服务端要**校验后写入并留 .bak**：

```python
shots = obj.get("shots")
if not isinstance(shots, list) or not shots: raise ValueError("shots[] missing or empty")
for s in shots:
    if not isinstance(s.get("idx"), int) or "pos" not in s or "look" not in s:
        raise ValueError(f"shot {s.get('id')} 缺 idx/pos/look")
if os.path.exists(target): shutil.copy2(target, target + ".bak")
```

不校验就会把坏 JSON 写进去，刷新后整个预览起不来。

## 3.7 文字变形实现要点

`text.js`（262 行）：

- **逐词一个 mesh**，不是整行一个。这样才能逐词点亮与逐词变形
- 字形用 canvas 烘焙到纹理，或用 `TextGeometry`；本项目用**每词独立材质 + uniform 驱动**
- 关键 uniform：`uOpacity`（淡入淡出）、`uProgress`（点亮进度 0..1）、`uMorph`（变形量）、`uGlow`
- **质量门靠 `uOpacity` 过滤**：`< 0.12` 的词视为不可见，不计入出框检测（否则会误报淡入中的词）
- 布局模式（如 `arc_wave`）决定每词世界坐标；布局与运镜是**两个独立模块**，这正是 Bridge 段错位的结构性原因

词级点亮时序：

```
s ──── s+0.08 ──────────── e-0.15 ──── e
   淡入    完全点亮          开始淡出   消失
```

长音（`sus: true`）用不同曲线：慢淡入 + 持续发光 + 拖尾，不做瞬时闪。

## 3.8 后期链

```
RenderPass → UnrealBloomPass → ShaderPass(grade) → OutputPass
```

- `bloomPass.resolution` 要在 `setSize` 时**显式重设**，不能只依赖 `composer.setSize`（mip 链会留旧分辨率）
- grade pass 做色调映射 + 暗角 + 轻微色差，参数由 `fx.exposure` 驱动
- 两个 pass 都要能被 `setQuality({bloom:false, grade:false})` 关掉——这是性能隔离测量的前提

## 3.9 语法自检

写完立刻跑，别等到浏览器里才发现：

```powershell
Get-ChildItem output/files/mv/js/*.js | ForEach-Object {
  node --check $_.FullName
  if ($LASTEXITCODE -eq 0) { "[OK] $($_.Name)" } else { "[FAIL] $($_.Name)" }
}
```

`node --check` 只验语法不执行，ES module 也能过。这一步能拦掉 90% 的低级错误，成本几秒。
