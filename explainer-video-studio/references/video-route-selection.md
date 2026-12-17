# 口播视频四路线选型门 + HTML 模板风格推荐（2026-12-03 增补）

> **HARD-GATE：路线选择是开工前六项选择门之一（SSOT `references/preproduction-hitl.md`），每个新项目无条件过，不再以「用户未明确」为触发条件。** 用选项卡（present_structured_options）给 2–4 条真实可行**组合路线**（含混合路线，见 preproduction-hitl 组合表）+ 各自代价 + 推荐；用户已点名（如「纯代码动效」「用我拍的素材」）则记为用户决定写入 brief 六项选择表，不重开候选。图片风格/模板风格/TTS 音色/BGM 四项视听选择在定稿后过门，且必须附真实样本预览。

## 四条路线

| 路线 | 画面来源 | 适用题材 | 入口文档 | 代价/风险 |
|---|---|---|---|---|
| **A 生成图像 + 代码渲染** | AI 配图（本机 MOSS / RH / 千问）+ Remotion 运镜/信息层 | 历史/科普/故事/氛围叙事，需要「实景感」画面 | `playbook/image-route-local-comfyui.md` + `playbook/longvideo-image-richness.md`（一句一景预算=句数×0.8~1.0） | 出图成本+FAIL 重出（~10%）；抽象概念易画错 |
| **B 直接代码渲染** | 纯代码 motion graphics（Remotion / OpenMotion / three.js） | **抽象概念/流程/数据/财务/软件教学**——卡片、图表、过程动画比 AI 配图更准确 | `vendor/remotion-best-practices/SKILL.md`；OpenMotion `references/openmotion/guide.md`；风格推荐见下节 | 零出图成本零 FAIL；视觉上限取决于设计系统，**必须先定风格板** |
| **C 实际视频 + 剪辑** | 用户提供实拍/录屏素材，ffmpeg 剪辑 + 字幕 + 口播混音 | 实操演示/软件录屏/Vlog 式讲解/用户已有素材 | ffmpeg 剪辑管线（`references/desktop-pipeline.md` §8 QA 适用）；素材先 multimodal_upload 看内容再排时间轴 | 依赖素材质量与授权；剪辑点须对口播句窗 |
| **D 生成视频 + 代码渲染** | AI 动态镜头（本机 H3 二采 / RH 视频）+ Remotion 信息层叠加 | 需要电影感 B-roll 的科普/叙事片 | `playbook/video-route-local-h3.md`（先探活）+ remotion-bridge | 本机 H3 依赖 F 盘/ComfyUI 探活；生成慢、可控性低 |

**推荐裁决**（用户没主意时）：抽象概念/专业教学 → B；氛围叙事 → A（静图运镜）或 D（动态 B-roll，探活通过时）；用户有素材 → C。混合路线合法（如 B 为主 + 少量 A 配图），但须在 brief 写明各段路线。

治愈系插画微动画（白日梦画师风、金句配图、无 TTS）不在本包四路线内 → 独立技能 `healing-video-studio`（2026-12-06 用户定策拆分）。

## 路线 B 的风格推荐：结合 html_report / beautiful_html_templates 模板库

代码渲染视频最大的风险是「设计系统简陋土气」（合并报表 v1 实证被否）。**风格板阶段优先从 HTML 模板库选型移植，而不是从零拍脑袋配色**：

1. `skill_find load beautiful_html_templates ref=index.json`——28 个模板的 mood/tone/formality/density/scheme 元数据。
2. 按 brief 的**受众气质**（不是行业）匹配 **3 个候选**：如专业财务/商务 → `blue-professional`、`cobalt-grid`、`monochrome`（高 formality）；编辑感科普 → `neo-grid-bold`、`editorial-tri-tone`；温暖叙事 → `soft-editorial`、`vellum`。tone-first：用户要的感觉优先于行业惯例。
3. **给 3 个候选各做一页「标题页预览」**：克隆模板首屏 HTML，填入本片真实标题/副题，落 `output/files/style_previews/`，share_deliverable 让用户挑（同 AGENTS.md Step 3–4 的预览纪律，本机用文件抽屉代替 open 命令）。
4. 用户选定后**移植设计系统到 Remotion 组件**：字体族/色板（:root 变量）/网格间距/装饰语汇（角标、细线、颗粒）/组件语法（大数字→标签→说明）照搬；**不改字体、不改色板、不混两个模板**。视频组件 = 模板设计系统的动效化，不是把 HTML 截图进视频。
5. 模板库操作手册：`skill_find load beautiful_html_templates ref=references/AGENTS.md`（preserve/replace/extend 规则同样适用于移植）。html_report 技能是薄路由，模板实体都在 beautiful_html_templates。

**专业题材默认气质**（2026-12-03 用户定策）：国际四大咨询报告风——暖白底、白面细线卡片+柔投影、深藏青/哑光酒红/香槟金克制配色、字重 700–800、easeOutCubic+≤3% 微过冲（禁弹跳）、字幕无底色深字+白描边。Vox 纸感（撕纸边/硬阴影/网点/overshoot 弹跳）只用于泛知识/编辑风题材，专业受众慎用。

## 与流水线的衔接

- 路线确认放在 **brief 对齐阶段**（research-brief A3 清单加一行「视频生成路线」），与叙事切入一起让用户选。
- 路线 B：分镜 HITL 时附风格板（模板预览选定结果）；路线 A/D：分镜 HITL 时附 1–2 张样图/样镜头。
- 路线 C：先要素材（附件/路径），multimodal_upload 看内容 → 按口播句窗排剪辑点 → 粗剪给用户确认再精剪。