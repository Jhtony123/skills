# OpenMotion × Remotion 配合方案

## 分工

| 环节 | 工具 | 说明 |
|---|---|---|
| 单场景动效设计/打磨 | OpenMotion | 对话调缓动/关键帧/节拍量化，Motion DNA 评审、变体探索、可达性自愈 |
| 多场景时间线/音轨/渲染 | Remotion | Sequence 编排、TTS 对齐、`npx remotion render` 批量出片 |

## 路线 A（首选）：seek-HTML → Remotion IFrame 逐帧驱动

`export_html_composition`（MCP 工具或 REST）产出自包含 HTML，内建 `window.__om.seek()`（WAAPI 帧精确 seek）。**单位以导出物为准**：当前版收**帧号**（HTML 内有 `__om.totalFrames`，后室 2026-11-28 实证）；早期文档的 timeMs 写法已过时。接入前先看一眼导出 HTML 的 seek 实现。

```tsx
// Remotion 组件：当前版 seek 直接收帧号
import { useCurrentFrame, useVideoConfig, IFrame } from "remotion";
import { useEffect, useRef, useState } from "react";

export const OmScene: React.FC<{ html: string }> = ({ html }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const ref = useRef<HTMLIFrameElement>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const w = ref.current?.contentWindow as any;
    // 帧号版（当前）：seek(frame)；若导出物是毫秒版则改 seek((frame / fps) * 1000)
    if (ready && w?.__om?.seek) w.__om.seek(frame);
  }, [frame, fps, ready]);
  return (
    <IFrame ref={ref} srcDoc={html} onLoad={() => setReady(true)}
      style={{ width: "100%", height: "100%", border: "none" }} />
  );
};
```

要点：
- 用 `delayRender/continueRender` 等 iframe onLoad + `__om` 就绪后再放行渲染，避免首帧空白。
- HTML 经 MCP 返回在 JSON `data.html` 字段（或 REST export/html 的 `html`），落盘为 srcDoc 或静态文件均可。
- 每个 OpenMotion 项目 = 一个 Remotion `<Sequence>`，from/durationInFrames 按项目 globalTiming 换算。
- 渲染并发时 iframe 数量 = concurrency，内存可控（单 HTML 通常 <100KB）。

## 路线 B：React/CSS 导出 → 改写为 frame 驱动

`export_react` / `export_css` 产物是 CSS @keyframes 实时动画。**直接嵌入 Remotion 不可 seek**（渲染逐帧截图时 CSS 动画按墙钟走，会错位）。两种改造：
1. 读 `export_json` 的 MotionSpec，把每个 component 的 keyframes/easing/delayMs/durationMs 翻译成 Remotion `interpolate(frame, ...)` + easing 映射（17 种 preset → Remotion Easing）。适合简单变换动画。
2. 保留 CSS，但注入 `animation-play-state: paused` + 每帧设 `animation-delay: -timeMs`（负 delay seek 技巧）。兼容性不如路线 A 的 WAAPI。

## 路线 C：MP4 素材 → OffthreadVideo

OpenMotion `export_video`（需 puppeteer+ffmpeg，见 setup.md §4）直接出 MP4/GIF/WebM，Remotion 里 `<OffthreadVideo src={staticFile("om-scene.mp4")} />` 当素材用。最简单，但动效改动需重新导出，失去帧级联动。

## 音频注意

OpenMotion 组件可带 `_tag: audio/_src` 音轨（export_video 时 ffmpeg adelay/amix 混音）。走路线 A/B 时音频**不会**进 Remotion——把音轨单独提取，用 Remotion `<Audio>` 按 delayMs 换算 from 帧放置，与既有 TTS 管线（逐句实测时长对齐）合流。

## 推荐流水线（科普/讲解视频）

1. 脚本分句 → 每场景在 OpenMotion 建项目（`POST /api/projects`）。
2. `match_template` / `set_template` 选底 → MCP 工具对话精修（set_easing/set_keyframe/stagger_components/quantize_to_tempo）。
3. `analyze_motion` + 可达性自愈过 QA。
4. `export_html_composition` → 路线 A 接入 Remotion Sequence。
5. TTS/配乐走既有 Remotion 管线；`npx remotion render` 出片；ffprobe 时长校验 + 关键帧截图 QA（沿用 remotion-longvideo-pitfalls playbook）。
