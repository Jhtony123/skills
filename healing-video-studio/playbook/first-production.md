---
title: 首次全片生产实证「周一加油」20s + 「十二月」40s 全链路（含抖音浏览器发布）+ RH/H3 坑
tags: [治愈系, 白日梦画师, 实证基线, runninghub, minimax-h3, minimax-music, 复合nodeId, ffmpeg合成]
updated: 2026-12-06T07:48:52Z
---

---
title: 首次全片生产实证「周一加油」20s + 「十二月」40s 全链路 + 白日梦画师拆解管线 + RH/H3 坑
tags: [治愈系, 白日梦画师, 实证基线, runninghub, minimax-h3, minimax-music, 复合nodeId, ffmpeg合成, 抖音发布, v3A融合画风]
updated: 2026-12-06T08:00:00Z
---

# 首次全片生产实证（2026-12-06「周一加油」20s 试产片，QA 全 PASS）+ 画质校准 v2

风格/流水线 SSOT：`references/style-dna.md` + `references/production.md`。本篇存实证数字与坑。
⚠️ 试产片 20s 早于用户定策（**平台：抖音/B站/视频号；默认 9:16；时长 30–60s**），仅作管线与成本实证；正式生产按 30–60s（5–10 景）执行。

## 拆解基线（@白日梦画师 4 样本）
- ffprobe：均 1080×1440(3:4)@30fps，18.6–33.5s；场景检测每条 2–4 切点，每景 4–7s。
- 帧差实测：切点 34.9 vs 平时基线 2.2–2.7 → **硬切+镜头内持续微动态**（非静图运镜）。
- 配乐是带人声演唱的歌曲（非纯BGM非口播）；AI听辨 BPM/乐器为估计值，「是否同一首」结论可能自相矛盾，以歌词差异为准。
- 用户定策（2026-12-06）：**投放抖音、B站、视频号；默认 9:16（1080×1920）；时长 30–60s**；3:4 仅点名复刻原画幅时用。技能中文名「治愈系视频创作」。

## 画质校准 v2（2026-12-06 用户反馈「颜色饱满度/构图与原作者有差距」后量化修正，重要）
- **量化方法**：PIL+numpy 对原帧与仿作分区统计 HSV——主体区（y40–85%,x20–80%）彩色像素（s>0.12）饱和度、背景（顶部25%）明度/饱和度。
- **原作基线**：主体彩色饱和 0.56–0.62；背景饱和 0.03–0.08、明度 0.76–0.92（米黄纸色）。
- **v1 模板缺陷**：「低饱和淡雅/褪色感」措辞 → 仿作主体饱和仅 0.36（寡淡发灰）、背景明度 0.98（纯白悬浮）、无地面色块。
- **v2 模板修正**：改「颜色浓郁饱满但保持水彩透明感」+ 指定主体主色/道具色 + 「底部约1/5地面晕染色块+接地阴影」+ 「主体占高约45%」+ 负面词「不要纯白背景/不要颜色寡淡发灰/不要扁平矢量感」。实测主体饱和 0.36→0.51、彩色占比 0.45→0.84、接地 PASS。
- **纸色后处理（H3 背景仍偏白时必做，仅限 v2 水彩风）**：仅对近白低饱和像素（v>0.88 且 s<0.18 平滑权重）向暖米纸色 RGB(0.902,0.878,0.827) 乘法渐变；主体不动。实测 bg_val 0.985→0.894、bg_sat 0.009→0.081，主体饱和 0.513→0.502 几乎无损。⚠️ **v3A 厚涂天空禁用此校正**（油画近白像素会被污染）。
- 教训：**风格描述词会被模型放大**——「淡雅/褪色」直接导致全局发灰；要「浓主体×淡背景」分层描述，且用量化 QA 兜底而非只靠视觉自评（视觉 QA 曾给 v1 全 PASS，量化才暴露差距）。

## 「十二月，对自己好一点」40s 全链路实证（2026-12-06，首条正式 30–60s 片，已发布抖音）
- **规格**：8景×5s=40s，1080×1920@30fps；S6 两态反转（企鹅发抖→自抱）；配乐用户自有「12月6日.mp3」40s 循环版（whistle 项目产物复用）。
- **v3A 融合画风定策**：用户观感原作=梵高+鸟山明+宫崎骏融合（《哈尔的移动城堡》作者即宫崎骏）。③门出 v3A（梵高主导）/v3B（吉卜力主导）两档样图，用户选 v3A。模板与分工见 style-dna.md 第四节。
- **成本实测**：样图2张¥0.26 + 全套9图¥0.93（¥0.09–0.14/张）+ i2v 8段¥19.2（¥2.4/段）≈ **¥20.4**，与②门预算≈¥20 吻合。
- **两态反转省钱做法**：S6 出 a/b 两态图仅供用户预览，i2v 只用首帧（困境态）+「从A到B自然渐变」运动提示词，5s 内完成反转，省尾帧参数。
- **长金句字号**：>13 字降 56px（S5「慢一点，冬天本来就是用来休息的」15字），否则 64px 出框。
- **视觉 QA 模型 404 降级**：multimodal_upload 侧看模型持续 model_not_found；技术 QA（ffprobe 1080×1920@30、音画均40.0s、抽帧文件存在）照做，**如实告知用户未经机器看图**，图/成片交用户肉眼把关——用户「ok」放行。禁止静默 PASS。
- **抖音发布（CLI 投稿已下线 → 浏览器自动化）**：douyin-open-cli 1.0.6 upload 返回 28001056；install.ps1 -Force 升级 1.0.12 后 upload/publish 命令组整体移除。改走 creator.douyin.com（playwright-cli --profile=creator.douyin.com 持久化登录），全流程与坑见 `references/publish-douyin.md`。发布成功：@飞翔的猫 2026-12-06 15:42 公开，内容管理 15→16 核验。
- 产物：output/videos/december_final.mp4 + output/files/december/（brief/storyboard/prompts v3a_s1–s8/motion/qa）；脚本 scripts/december_v3_test.py、december_v3a_batch.py、december_i2v.py、december_compose.py（会话工作区 cc9812b469e44f9dbd90077e949870d7）。

## 成本实测（4景20s试产片 ≈¥11）
| 环节 | 单价 | 用量 |
|---|---|---|
| H3 文生图（AI应用 2120358727885877250） | ¥0.08–0.19/张（megapixels 1.5–2，50–112s） | 5张≈¥0.69 |
| H3 i2v 768P/5s（minimax/hailuo-h3/image-to-video） | ¥2.4/段 | 4段=¥9.6 |
| MiniMax Music 2.6 | ¥0.8/首（72s成品） | 1首 |

30–60s 正式片预算速算（768P 档）：30s≈¥16 / 45s≈¥24 / 60s≈¥31（i2v 是大头，开工前报预算）。40s/8景实证≈¥20（用户自有音频省¥0.8）。

## 用户自有音频通道实证（whistle 项目「吹着口哨出发」40s）
- 用户音频 19.7s 口哨纯器乐（120BPM）；ffmpeg `acrossfade=d=0.3` 循环2遍 + afade + apad=whole_dur=40 适配 40s，听感自然。
- 版权确认走选项卡一并勾选，记录进 brief.md。
- 已适配好的 40s 循环版可跨项目复用（december 项目直接复用 whistle_bgm_40s.mp3，④门用户明示「配乐不变」）。

## 关键坑（已解）
1. **RH 标准模型无 H3 生图端点**；H3 文生图真实入口=AI 应用 webappId `2120358727885877250`（minimax_h3_image_t2i），节点 `23:24|value`/`14|aspect_ratio`/`14|megapixels`。`context-ir-image` 是提示词增强不出图。
2. **rh CLI `--node` 不支持复合 nodeId**（"23:24=value"→803 NODE_INFO_MISMATCH）。用本技能 `scripts/rh_app_run.py`（直调 rh_cli 库，nodeId|field 精确匹配）。
3. **中文生图提示词优于英文**；v2 模板见 production.md（浓郁主体+接地+纸色）；v3A 融合模板见 style-dna.md 第四节。
4. i2v 768P 输出 768×1344@24fps 带 aac 音轨（合成 -an 丢弃）；lanczos 放大 1080×1920@30 观感可接受。
5. 音乐成品前 ~4s 常为口哨铺垫，截乐段+afade；30–60s 片需长乐段或循环 crossfade。
6. drawtext textfile 必须 UTF-8 实体文件（L0 Write 预写；run_py 禁动态路径 open）；字体华文行楷 STXINGKA.TTF 64px@y150（>13字降56px）+ 楷体签名 34px 右下。
7. **ffmpeg -v quiet 输出目录缺失时静默失败**——先建目录再抽帧，抽完 Glob 验证。
8. RH 并发 ThreadPoolExecutor max_workers=3，无 421；批量脚本带「失败等45–60s重试一次」更稳（december 9/9、8/8 均一次过）。
9. **抖音开放平台搜索/观看历史/投稿 API 均已下线**（err_no=28001056，2026-12-06）：search video/all/users、history video、video upload/publish 全不可用；CLI 1.0.12 已移除投稿命令组。发布走创作服务平台浏览器自动化（references/publish-douyin.md）。comment list 仍在但需作品 ID。audience-insights.md 为 v1 内容侧推断版。
10. **Windows CLI 自升级不支持**：install.ps1 -Force 沿用原 -BinDir/-SkillsDir（安装记录 bin/.douyin-open-cli-install）；升级会同时覆盖 skills/user/douyin-open-cli 技能文档。
11. **视觉 QA 模型可能 404**（model_not_found）：技术 QA 照做+如实告知用户+交用户肉眼把关，禁止静默 PASS（详见 december 实证节）。

## 产物索引（会话工作区 cc9812b469e44f9dbd90077e949870d7）
- monday：output/videos/monday_final.mp4 + output/files/monday/。
- whistle：output/files/whistle/（brief/storyboard/prompts/ref 原帧）；样图 v1→v3 output/images/whistle_s1*.png；40s 配乐 output/audio/whistle_bgm_40s.mp3。
- december：output/videos/december_final.mp4（已发布抖音）+ output/files/december/ + output/images/december_v3a_s*.png。
- 可复用脚本：scripts/rh_app_run.py、monday_images/av/compose.py、december_v3a_batch/i2v/compose.py。
