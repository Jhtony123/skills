# 来源、附件包与许可

## 原文档

- 《小天fotos 的数字摄影棚｜豆包工作 3D 高斯产品拍摄指南》（B站 up 主 小天fotos）
- 公开飞书文档（无需登录，浏览器直接可读）：
  https://jis9vinf2br.feishu.cn/docx/WbIrdZZMMoqa7vxSOWKcNmENnCc
- 抓取方式备忘：requests 直取 HTML 只有壳（clientVars undefined）；
  用 playwright 打开后滚动 `.bear-web-x-container` 容器逐屏收集 `[data-block-id]` innerText 可得全文（约 14.5k 字）。

## 三个附件包（文档内附件卡片下载）

| 包 | 大小 | 内容 | SHA-256 |
|---|---|---|---|
| `product-splat-studio-v2.zip` | 9.73 MB | 重建全流程：scripts/workflow.py（frames/masks/poses/train/score/film/encode/verify）、可编辑空展亭、references/operate.md（资源预算）、references/camera.md（弧形揭幕/滑动变焦/微距拉焦/前景遮挡四种插镜）、references/upscale.md（SwinIR 超分） | `0ea20379b853844e31dc968705499b52db8617ac4a041a4da42a33b0fc410c32` |
| `product-studio-lighting-v1.zip` | 13.16 KB | **已内置本单元 `../assets/`**：studio_shots.py + render_studio.py + Studio-Lighting-Guide.md，四套影棚灯位 | `f564effbb74b331e8a25feb1b03e4093db4bb294273e7da2dcda0e927f2ea911` |
| `light-gallery-v1.zip` | 8.88 MB | 24 秒六镜开场：通用建筑、灯光、六镜建场与渲染脚本、可替换声音；README.md 起步 | `e15885d087d1073767d627dea7c8e10d15ba237c6ac90e1b4e1c032d48b16677` |

- 本单元只内置了 lighting-v1（用户提供的 zip）。需要**从原片重建**或**24 秒六镜完整开场**时，
  在已获阅读权限的浏览器中打开原文，从附件卡片下载对应包（v2 / light-gallery），解压到任务工作目录后按其 SKILL.md / README.md 操作。
- v2 包 workflow 命令形态：`python "$WF" --project . frames|masks|poses --hero|train|score|film proof|film ab|film animate|encode|verify`；
  WF=包内 scripts/workflow.py，BRUSH/BLENDER 环境变量指向本机可执行文件。
- v2 默认预算：3 CPU 工作线程；配准特征最长边 2048px，训练图用原始分辨率；共享电脑错开多产品配准与整段渲染。

## 上游工具与许可

- Brush v0.3.0（固定版本的高斯训练器）· COLMAP/PyCOLMAP（相机配准）· SwinIR-S（展示超分，官方权重见 v2 包 references/upscale.md）
- Blender 5.3 原生高斯渲染（GAUSSIAN_SPLAT pointcloud + radiance attribute）
- 环境光摄影：Poly Haven（CC0）；原创建筑与脚本：CC0 1.0；第三方工具与权重按各自上游许可。
- 产品数据由任务提供，使用许可沿用其原授权。
- 诊断参考：BAGS · Deblurring 3DGS（成像模糊模拟训练器，用于源片混有运动/离焦的项目）。