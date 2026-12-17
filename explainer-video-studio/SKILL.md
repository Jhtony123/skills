---
name: explainer-video-studio
description: 整合视频制作技能包（伞形单入口）：需求对齐+题材深度调研（research-brief）+ 口播视频四路线选型门（图像+代码/纯代码/实拍剪辑/生成视频+代码）+ TTS 无拖音纪律（tts-voice）+ Vox 导演方法论 + 写稿方法论（lead-media-script）+ humanizer-zh 文案润色 + 迪士尼十二原则 + OpenMotion 动效运行时（492 工具/141 模板/MCP）+ Remotion 官方工程规范（vendor 镜像）+ GPU 加速渲染选型（gpu-render）+ 独立审片打分（review-scoring），覆盖对齐调研→路线确认→写稿→分镜→动效→渲染 QA 全流程。触发词：口播视频、讲解视频、explainer、Vox 风格、motion graphics、open-motion、OpenMotion、动效、Remotion、视频质量升级、口播文案、写口播稿、逐字稿、文案去AI感、humanizer、审片打分、选题调研、需求对齐、事实清单、爆款拆解、爆款对标、B站高播放分析、TTS拖音、GPU渲染、视频路线、发布抖音、抖音投稿、成片发布、douyin-open-cli。治愈系插画微动画/白日梦画师风格短视频 → 独立技能 healing-video-studio。
---

# 整合视频制作技能包（伞形单入口）

**做视频先读本篇，再按路由表 load 对应文档，不要整包通读。** 本包由创作指导/open-motion/remotion 三技能合并，2026-11-30 增补对齐调研、写稿、润色、审片四单元；2026-12-03 增补**四路线选型门、TTS 无拖音纪律、GPU 渲染选型**三单元（沿革详见 `playbook/README.md`）。

分层：⓪前置（对齐+**路线确认**+调研 → brief.md + facts.md）→ ①导演（写稿+润色+Vox 分镜+事实纪律+硬门）→ ②动效（十二原则+OpenMotion）→ ③工程渲染（Remotion vendor+本地管线+**GPU 探活选路**）→ ④QA（帧确定性+独立审片+实证 playbook）。

## 标准流水线（口播/讲解视频）

0. **对齐+路线+调研** → `references/research-brief.md`：先看再问、只问会改变成片的问题、复述确认+叙事切入方案选择；题材拆 3–5 个子问题多源调研（web_skill/scrapling），产出 **brief.md + facts.md**（已证实/单源待证/传说/已证伪分区）。**HARD-GATE：brief 未确认不写稿。** 续作且 facts.md 已存在可跳过；新题材必过。**HARD-GATE：开工前六项选择门（`references/preproduction-hitl.md`，无条件过，不靠 AI 判断"用户是否已明确"）——①路线组合（含混合路线，四基线见 `references/video-route-selection.md`）②时长/画幅 ③图片风格 ④代码模板风格 ⑤TTS 音色 ⑥BGM/音效。第一波（①②）在 brief 阶段选；第二波（③④⑤⑥）在定稿后、全量资产前选，且必须附真实样本（样图/标题页预览/试音/BGM 混音小样）挂选项卡 deliverables，禁止纯文字描述让用户选。六项选择记录表写入 brief.md，缺项禁止全量开工。** 路线 B 的风格板优先从 `beautiful_html_templates` 模板库选 3 候选做标题页预览给用户挑（html_report 是薄路由，模板实体在该技能），移植其设计系统而非从零配色。选题/钩子/叙事引擎对标 `references/bilibili-hit-teardown.md`。
1. **写稿（产出候选稿）** → 从 0 写稿走 `references/lead-script-methodology.md`（任务句→事实底稿→结构库→3 开头候选+承诺审计→逐字稿→四轮自检；交付纯口播 txt + 执行方案 md）。**写稿篇产出的 txt 是候选稿，不是 TTS 输入稿**；已有旧稿直接从第 1b 步进入。
1b. **去 AI 感 + 用户定稿（HARD-GATE，新稿旧稿一律过）** → 必须真正 load `references/humanizer-zh.md` 并执行 **31 条模式 + 口播场景补充 + 交付前核对**全量流程（写稿篇自检里那一行只是线索，不能替代本步）；逐句对照 facts.md 不新增断言；改后朗读/TTS 试听验收；定稿给用户确认，另存 `定稿_标题.txt`。**HARD-GATE：humanizer 未过或用户未确认定稿，禁止进入 TTS 合成与分镜。** 历史实证：多个项目写完稿直接 TTS，成片被判「文案 AI 感重」返工（见 `playbook/narration-deai-humanizer.md`）。
2. **第二波视听选择 + 立项分镜** → 分镜前先过 `references/preproduction-hitl.md` 第二波四项门：图片风格（真实样图）/模板风格（标题页预览）/TTS 音色（真实试音）/BGM（试听+混音小样），样本并行准备、一次汇总选项卡（deliverables 挂预览实体），选择回写 brief 六项表。分镜走 `references/vox-explainer.md`（先读文件头本机适配注）：四问（问题/事实+来源/色板/尺寸），一行一镜头选 shot type。**分镜+风格板先给用户确认（HITL）再动手。** 长视频先读 `playbook/longvideo-image-richness.md`（一句一景预算=句数×0.8~1.0）。专业/财务/商务题材默认四大咨询风（克制配色/细线卡片/无底色字幕），Vox 纸感只用于泛知识编辑风——详见 `references/video-route-selection.md`。
3. **资产生成（含配音）** → 配图 `playbook/image-route-local-comfyui.md`（本机 MOSS 优先）；动态 B-roll `playbook/video-route-local-h3.md`（本机 H3，3-10s）。两篇的外部盘符/目录/服务**先探活再用**，不在即按各篇兜底路线。**TTS 一律走 `references/tts-voice.md`，输入稿必须是第 1b 步用户确认的定稿（候选稿禁止直接合成）：禁止 atempo<1 时间拉伸（拖音元凶，用户两轮实证否决）；语速只用引擎原生参数（edge-tts rate）；正式讲解首选晓晓播音级女声；声线先出 3 候选试音 HITL 再全量。** 批量出图前图片风格样图门、混音前 BGM 试听门同属第二波（preproduction-hitl.md），未过不得全量。间隙/转场数值基线以 h3 §复盘为默认。
4. **动效设计** → `references/openmotion/guide.md`：探活→建项目→模板选底→MCP 精修→`analyze_motion`。参数见 `references/animation-principles.md`（禁 linear、预备 2-4 帧、跟随 4-8 帧；Vox 风 overshoot 120-150%，四大商务风改克制 easeOut+≤3% 微过冲）。
5. **工程组装** → `vendor/remotion-best-practices/SKILL.md`（官方总路由，再 load 子技能 REFERENCE.md）。OpenMotion 桥接 `references/openmotion/remotion-bridge.md`；three.js/HTML 管线走 `references/desktop-pipeline.md`。
6. **渲染+QA** → **渲染前先按 `references/gpu-render.md` 探活 GPU 并冒烟实测硬编**（编码器列表里有≠能用）：NVIDIA 可用→Remotion `--hardware-acceleration=if-possible`；Intel/AMD→Remotion 保持 CPU 编码（内置 ffmpeg 仅 NVENC，if-possible 会失败不回退），系统 ffmpeg 重编码步骤用 QSV/AMF；无独显→全 CPU。官方 render 规范 + 实证 QA：`references/desktop-pipeline.md` §8（ffprobe 音画差 <0.05s、逐镜头抽帧目检）与 `playbook/remotion-longvideo-pitfalls.md`（逐段音画差 <0.02s、抽帧复检）。封装尾差超标用 `-af apad -t <视频时长>`（-shortest 会截短反超差）。
7. **终审** → 10 条硬门逐镜头过（任一不过重做该镜头）→ `references/review-scoring.md` 12 项打分，**每项 ≥8 才交付成片**（草稿渲染不受限）。
8. **发布（可选，用户提出才走）** → `references/douyin-publish-bridge.md`：成片经官方 douyin-open-cli 投稿抖音。前置探活（CLI/登录态/终审/目标账号）→ 发布方案 HARD-GATE（文件+账号+最终文案+封面+可见范围逐项列给用户确认，确认前禁上传）→ upload → (upload-image) → publish → 只读核对。**未过终审禁投稿；写操作超时/结果不明禁自动重试**；参数 SSOT 在官方技能 `skills/user/douyin-open-cli`，本篇只管编排。其他平台不走此桥接。

## 按任务快速路由

| 任务 | 入口 |
|---|---|
| 需求对齐/选题调研/事实清单/brief | `references/research-brief.md` |
| **开工前六项选择门（路线组合/时长/图片风格/模板风格/TTS音色/BGM）+ 样本先行预览** | `references/preproduction-hitl.md`（六项选择表+brief 过门凭证；样本必附实体禁纯文字） |
| **口播视频路线确认（四基线+混合组合）/代码渲染风格模板推荐** | `references/video-route-selection.md`（模板实体 `beautiful_html_templates` index.json + AGENTS.md） |
| **TTS 声线选型/无拖音纪律/试音 HITL/换声重渲管线** | `references/tts-voice.md` |
| **GPU 探活/硬编冒烟/Remotion 硬编参数/按 GPU 选路** | `references/gpu-render.md` |
| B站爆款对标/钩子·节奏·画面·声音实证基线/恰饭位设计 | `references/bilibili-hit-teardown.md` |
| 拆解新的爆款视频（转写/场景检测/抽帧/音频量化管线） | `playbook/bilibili-hit-teardown-pipeline.md` + `tools/teardown/` 脚本 |
| 从想法写口播稿/结构库/开头候选/审稿复盘 | `references/lead-script-methodology.md` |
| 文案去AI感/润色（**新稿旧稿必经，TTS 前置硬门**） | `references/humanizer-zh.md`（流水线第 1b 步，须全量执行非仅自检引用） |
| 口播节奏/片尾/句数预算项目实证 | `playbook/narration-deai-humanizer.md` |
| 立项/分镜 | `references/vox-explainer.md` |
| 独立审片打分/病症搜查/修改纪律 | `references/review-scoring.md` |
| 动画原则/动效参数 | `references/animation-principles.md` |
| OpenMotion 用法/工具/导出 | `references/openmotion/guide.md` |
| OpenMotion 安装/补丁/启动 | `references/openmotion/setup.md`；实例被清理 → `playbook/openmotion-reinstall-proxy.md` |
| OpenMotion × Remotion 桥接 | `references/openmotion/remotion-bridge.md` |
| Remotion 工程（create/markup/render/captions/…） | `vendor/remotion-best-practices/SKILL.md` → 子目录 REFERENCE.md |
| Remotion 脚手架（代理环境） | `playbook/scaffold-behind-proxy-windows.md` |
| 本地 TTS+three.js/HTML 逐帧管线（含 §8 实证 QA） | `references/desktop-pipeline.md` |
| 工程纪律/workflow 原则参考 | `references/remotion-video-agent.md` |
| 本机 ComfyUI 配图（MOSS）+提示词纪律 | `playbook/image-route-local-comfyui.md` |
| 本机 H3 动态镜头 + TTS/间隙/转场基线 | `playbook/video-route-local-h3.md` |
| 长视频配图丰富度/运镜 SSOT/FAIL 模式库 | `playbook/longvideo-image-richness.md` |
| 长视频全管线避坑（TTS 对齐/分段渲染） | `playbook/remotion-civ-documentary.md` |
| Remotion 工程侧避坑速查（含抽帧质检参数） | `playbook/remotion-longvideo-pitfalls.md` |
| 合并报表片全管线实证（四路线 B/四大风/换声时钟缩放/QSV 探活） | `playbook/merge-report-explainer-production.md` |
| 截图+动效宣传片纯 PIL 管线（免 Remotion；账单技能片 v1–v6 实证，含抖音合规/音画对齐） | `playbook/screenshot-promo-pil-pipeline.md` |
| **成片发布到抖音/投稿（官方 CLI 桥接，方案确认硬门）** | `references/douyin-publish-bridge.md`（参数 SSOT：`skills/user/douyin-open-cli` 官方 Skill） |

## 关键约定（详情在对应文档，此处只留裁决）

- **环境断言须探活**：文档中的本机路径/盘符/实例/服务/GPU 均为**带日期的历史快照**，不是永久事实。使用前 Test-Path / health / 硬编冒烟探活；不在即走对应兜底，禁止照旧断言直接执行。
- **路线门**：口播视频未明确生成方式→先确认四路线（`references/video-route-selection.md`）；用户已明确则跳过。路线 B 风格板优先移植 HTML 模板库设计系统（3 候选标题页预览 HITL），禁从零拍脑袋配色。
- **TTS 无拖音**：禁 `atempo<1` 拉伸压语速（拖音元凶）；语速用引擎原生参数；不达标先砍文案；声线 3 候选试音 HITL；正式讲解首选 edge-tts 晓晓+8%。详见 `references/tts-voice.md`。
- **GPU 优先但须实证**：有 GPU 先探活+冒烟（nvenc 需 nvcuda.dll 实测；QSV/AMF 同理），可用才开硬编；Remotion 内置 ffmpeg 仅 NVENC，Intel/AMD 机开 if-possible 会失败不回退→保持 CPU 编码+`--gl=angle`，系统 ffmpeg 重编码用 QSV/AMF。详见 `references/gpu-render.md`。
- **事实 SSOT**：facts.md（research-brief 产出）是硬门第 6 条的依据。稿中/屏幕断言只能取自其分区：「单源待证」带限定词、「传说」只能传说表述、「已证伪」禁入稿；开头数字只取「钩子候选」区。新事实回写 facts.md。
- **文案裁决**：文风与事实冲突时**保事实弃文风**，限定词是事实的一部分不许删。文案须过写稿篇「四轮自检」+ **真正 load humanizer-zh 执行 31 条+口播补充+交付前核对**（第 1b 步 HARD-GATE，自检里的引用不算过门）+ 用户确认定稿，才进分镜与 TTS。稿面句长起伏按 humanizer-zh（8–35 字）；TTS 拼接层拆句 ≤25 字、逗号拆句插静音按 h3 §复盘——前者管稿子，后者管拼接，不冲突。
- **数值基线**：TTS 语速/句间隙/段间隙/淡化时长以 `playbook/video-route-local-h3.md` §复盘为默认（**其中任何「拉伸变速」做法已被 tts-voice.md 废止**）；`playbook/narration-deai-humanizer.md` 存六道轮回 v3 项目实证值，同类项目可作起点，有本项目实证后以实证为准并记录。旧 playbook 数值仅历史记录。
- **审片裁决**：10 条硬门是通过/不通过底线；review-scoring 12 项打分是量化补充，最差 3 项修掉重打，每项 ≥8 才交付成片；独立审片子代理**须用户/编排者同意后派发**（自评虚高约 10%，以独立结论为准；无派发条件时自查并下调声明）。只吸收方法论，不引入上游渲染引擎。
- **seek 单位**：`export_html_composition` 的 `window.__om.seek()` 收**帧号**（2026-11-28 实证）；接入前看导出 HTML 是 `__om.totalFrames`（帧号）还是 duration（毫秒），以导出物为准。
- **OpenMotion 实例**：无「永久现行实例」。最近记录（2026-11-28）为 workspace 765982be…（PORT=7010），**该 workspace 可能已被清理**；使用前 Test-Path + `/api/health` 探活，MCP `openmotion` 注册状态以当次会话环境为准。不在即按 `references/openmotion/setup.md` / `playbook/openmotion-reinstall-proxy.md` 重装。MP4 直接导出需 puppeteer（默认未装）→ seek-HTML 路线等价。
- **vendor 镜像纪律**：`vendor/remotion-best-practices/` = 官方 v4.0.546 镜像（2026-11-24），**工程实现以 vendor 为 SSOT**。升级经 jsDelivr/GitHub API 镜像重拉覆盖并注明日期，不改写上游观点。已知镜像瑕疵（vendor/playbook 本地副本、remotion-maps 双重嵌套）待下次重拉清理。

## 硬评审门（逐镜头执行，审美/叙事层终审）

1. **Stunning or it's not done**：前 3 秒抓不住拇指就重做开场。
2. **卡片与实物，不是线条**：每镜头有卡片/图像/物体在**纵深**运动；线条平移=FAIL。
3. **声音不是可选项**：低音床+每镜头一击+结尾扬起；口播清晰压在音效之上，**无拖音**（tts-voice.md）。
4. **开场承诺**：大问题大字说出口，5 秒内第一个惊喜；小标题开场=FAIL。
5. **网格对称**：等宽卡片等间距。
6. **事实有源**：屏幕上每个数字/名称逐字符核对 facts.md，不许编造。
7. **质感层**：纸纹/网点/颗粒/边缘色散/暗角至少两种；纯色平涂=廉价。**四大商务风例外**：克制颗粒+暗角两种即可，纸纹/网点/色散与该气质冲突（用户定策优先）。
8. **动效有性格**：一种运动语言全片一致（Vox=stepped on twos+弹性 overshoot；四大商务=克制 easeOut+≤3% 微过冲），禁混用。
9. **规格全绿≠内容正确**：逐镜头抽帧目检（裁切/压字/拼写），带审美清单。
10. **结尾 takeaway ≤5 词**（中文≤10字）。

v1 实证教训（recon-workbench 被判「质量较差」）：违反门 1/2/3/4/7/8/9——直线平移、干声无配乐、开场平淡、无预备跟随、只测不出框不测好不好看。`analyze_motion` 是技术层 QA，与硬门、审片打分**三道都要过**。

## 纪律

- 先 brief+路线确认、再分镜+风格板 HITL 确认、再渲染；重制保留上一版成片直到新版验收通过。
- 交付物放 `output/videos|files/`；OpenMotion 工具 schema 在实例 repo `src/shared/tools.ts`，按需 Grep 不整读。
- 本包顶层是创作指导（指令型）；OpenMotion 经 HTTP/MCP 调用，cli_contract.yaml 豁免的是 `openmotion` / `npx tsx` 启动命令（CLI argv 白名单）。