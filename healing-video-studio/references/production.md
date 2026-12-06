# 五步生产流水线（模型端点 + 提示词模板 + 成本实证）

> 依赖：`runninghub` 技能（先 `runninghub_probe_api` 探活；rh CLI 已预装）+ workspace + 本机 ffmpeg。
> 投放：抖音、B站、视频号移动端；**默认 9:16（1080×1920）@30fps，时长 30–60s**（用户定策 2026-12-06）。
> **前置硬门**：进入本流水线前必须已过 `references/preproduction-hitl.md` 四项确认门（①主题讨论 ②视频时长 ③图片试看 ④背景音乐）并完成开工汇总。本文各 Step 的 HITL 标注均指该四门。
> 首次全片实证（2026-12-06「周一加油」20s 试产片，早于 30–60s 定策）：总成本 ≈¥11，QA 全 PASS。详见 `playbook/first-production.md`。

## Step 1 · 金句 + 分镜（承接①主题门 + ②时长门）

- 按①门确认的主题/情绪基调/金句方向写 **5–10 句金句**（每景 4–7s，一句一景，总时长=②门确认值），每句 8–20 字，口语、有画面感、去 AI 感；末句为 takeaway。金句初稿已在①门给用户过目，此处只做分镜细化。
- 每句配一个**动物隐喻场景**（大象举杠铃=「生活不能KO你」；水豚泡澡=「顺其自然」），隐喻一眼读懂。
- 分镜表：`句文案 | 角色 | 场景动作 | 微动态描述 | 时长(4–7s)`，落 `output/files/<project>/storyboard.md`；核对总时长与②门一致。
- 金句数 = 出图数 = i2v 段数；预算已在②门报过，景数变化超预算须回到用户确认。

## Step 2 · 生图（MiniMax H3 文生图，RunningHub AI 应用；承接③图片试看门）

- **正确入口 = AI 应用 webappId `2120358727885877250`（minimax_h3_image_t2i）**。
  ⚠️ RH 标准模型 registry **无 H3 生图端点**；`minimax/hailuo-h3/context-ir-image` 是提示词增强不出图，勿混淆。
- 节点：`23:24|value`=提示词（**中文描述效果好**）、`14|aspect_ratio`=枚举（默认 `9:16 (Portrait Widescreen)`；复刻原画幅用 `3:4 (Portrait Standard)`）、`14|megapixels`=FLOAT（1.5–2）。
- **rh CLI `--node` 不支持复合 nodeId**（"23:24=value" 被拆成 nodeId=23/field=24 → 803）。用本技能 `scripts/rh_app_run.py`（复制到会话 scripts/ 后 run_py）：

```
python scripts/rh_app_run.py --webapp 2120358727885877250 \
  --prompt-file output/files/<p>/prompts/s1.txt \
  --set "14|aspect_ratio=9:16 (Portrait Widescreen)" --set "14|megapixels=2" \
  --out output/images/<p>_s1.png
```

- 备选标准模型：`bytedance/jimeng-4.6/text-to-image`、`alibaba/qwen-image-3.0/text-to-image`；本机 ComfyUI 探活通过可用 MOSS 免费兜底。
- **风格变体 v3A「大师融合」**（梵高旋涡天空+鸟山明墨线+吉卜力水彩，2026-12-06 十二月项目用户定策）：模板与边界见 `style-dna.md` 第四节；⚠️ v3A **不做纸色后处理**（厚涂天空近白像素会被误校正）。③门可给 v2/v3A 两档样图让用户选型。
- **中文风格提示词模板 v2**（2026-12-06 量化校准版：原作主体彩色区饱和度 0.56–0.62、背景明度 0.76–0.92/饱和 0.03–0.08；v1「低饱和淡雅/褪色感」措辞导致主体寡淡发灰+背景纯白悬浮，已废弃）：

```
水彩与彩铅手绘插画，儿童绘本风格，手绘细墨线勾勒轮廓（深棕色非纯黑），彩铅排线清晰可见、
笔触有颗粒感，多层水彩晕染叠加，颜色浓郁饱满但保持水彩透明感。
一只Q版拟人[动物]（约2.5头身，豆豆眼，腮红）[场景动作]。
[动物]身体用浓郁的[主色]水彩上色、暗部有环境色层次，[关键道具]是饱满的[道具色]，脸颊腮红是温暖的珊瑚粉。
背景是带明显纸张颗粒纹理的米白色水彩纸（浅米黄暖纸色，不是纯白），
画面底部约五分之一有暖米黄色[地面类型]水彩晕染色块和淡淡接地阴影，让主体稳稳落在地面上，地面散落[一两件小物]。
主体位于画面中下方、占画面高度约45%，画面上方留出大面积米白纸色空白用于排版文字。
极简构图，平视微俯视角，温暖复古绘本质感。
画面中不要出现任何文字、水印，不要3D渲染感，不要写实照片感，不要扁平矢量插画感，不要纯白背景，不要颜色寡淡发灰。
```

- **色彩量化 QA + 纸色后处理（必做）**：H3 即使写了米黄纸色，背景仍常偏纯白（实测 bg_val 0.985）。出图后用 numpy/PIL 量化：主体彩色区（s>0.12）饱和度目标 **0.50–0.62**、背景（顶部25%）明度目标 **0.85–0.92**。背景偏白时做确定性纸色校正：仅对近白低饱和像素（v>0.88 且 s<0.18，平滑权重）向暖米纸色 RGB(0.902,0.878,0.827) 乘法渐变，主体颜色不动。实证 v2→v3：bg_val 0.985→0.894、bg_sat 0.009→0.081，主体饱和仅 0.513→0.502。脚本模式见会话 scripts/（whistle 项目）。
- 构图三要素缺一不可：**主体占高约45%居中偏下 + 底部1/5地面色块接地 + 顶部大留白**；缺地面色块=主体悬浮，是 v1 版最大构图缺陷。
- **眼睛一致性纪律（2026-12-06 实证坑）**：提示词中眼部描述**只能有一种状态**，禁止「圆圆的大眼睛」+「闭眼微笑」并存——矛盾描述会生成巨大空白无瞳孔眼球。闭眼幸福=「眼睛是两条向下弯的细弧线（开心的眯眯眼）」+负面词「不要睁开的大眼睛/不要空白眼球/不要眼白/不要大而空洞的眼睛」；睁眼=原作基线**豆豆眼**（小黑豆点）。视觉 QA 不得把空洞白眼当「风格化表达」放过（曾误判 PASS，用户肉眼发现）。

- 金句**不写进生图提示词**，Step 5 后期叠加。
- **③门已过**：样图经用户确认后才批量；批量 ≤3 并发（ThreadPoolExecutor max_workers=3），>3 会 421。批量后逐张 QA，FAIL 景重出（风格已锁定不必再过用户门；重出后风格明显偏离须再给用户看）。
- 成本实证：¥0.08–0.18/张，50–110s。

## Step 3 · 图生视频（MiniMax H3，标准模型）

- 端点：`minimax/hailuo-h3/image-to-video`；参数 `resolution=768P`（低价档，输出 768×1344@24fps 带 aac 音轨）或 `2K`；`duration=5`（5–15，按分镜每景时长选）；首帧 `-i 本地图`（自动上传）。

```
python -m rh_cli --json model run -e minimax/hailuo-h3/image-to-video \
  -p "<运动提示词>" -i output/images/<p>_s1.png \
  --param resolution=768P --param duration=5 -o output/videos/<p>_s1.mp4
```

- **运动提示词模板（英文，只写微动态）**：

```
Subtle gentle animation only: [角色] breathing softly / blinking slowly / [表情渐变],
[物体] floating upward slowly / steam rising / flowers swaying slightly.
Camera completely static, no zoom, no pan. Keep the hand-drawn watercolor and
colored pencil texture perfectly stable, no style drift, no new objects,
no morphing, no text appearing.
```

- **音视频分离**：运动提示词不写任何音乐/音效描述。
- FAIL 模式：剧烈运动/风格漂移（水彩变3D）/角色变形 → 降低运动幅度重生成该景。
- 成本实证：768P/5s ¥2.4/段；**i2v 是全片成本大头**（30–60s ≈ 6–10 段 ≈ ¥14–24+），预算已在②门报给用户。

## Step 4 · 配乐（承接④背景音乐门：用户自有音频 / AI 生成 双通道）

④门已确定通道与音频，本步只做适配剪辑；通道流程 SSOT 见 `references/preproduction-hitl.md` ④节。

### 通道 A · 用户自有音频（④门已收文件+版权确认+试听）
- ffprobe 核对时长/采样率；截取完整乐段对齐视频时长（跳过前奏，从乐句起点截）；短于视频时循环拼接（crossfade 0.3s）。
- 淡入 0.8s/淡出 1.2s；重采样统一 44.1kHz（`-ar 44100`）。

### 通道 B · AI 生成（MiniMax Music 2.6，④门已歌词过目+试听通过）
- 端点：`minimax/music-2.6`；`--param lyrics=@结构歌词`（[Verse]/[Chorus]/[Outro]）、`format=mp3`；纯音乐用 `isInstrumental=true`。
- **版权纪律**：一律 AI 原创，禁提取对标账号音轨商用。
- 提示词模板（30–60s 片写完整 verse+chorus 结构，成品通常 60–90s 足够覆盖）：

```
Gentle healing acoustic folk-pop song, 80 BPM, 4/4. Warm fingerpicked acoustic guitar,
soft piano arpeggios, music box and ukulele accents, very light shaker, no drums,
no electronic sounds. Soft warm female vocal singing simple heartwarming Chinese
lyrics about [主题], with light humming between lines. Mood: tender, comforting,
childlike, hopeful morning sunshine. Clean acoustic production, steady quiet
dynamics, simple loopable verse-chorus structure, about 60 seconds.
```

- 歌词按金句主题写（中文，口语温柔，[Verse]叙事+[Chorus]升华+啦啦啦哼唱段）；金句可化进歌词。
- **截取完整乐段**对齐视频总时长（30–60s）：跳过前 ~4s 口哨铺垫，从乐句起点截，淡入 0.8s/淡出 1.2s；长乐段不够时同曲两段拼接（crossfade 0.3s）或重生成长版。
- 成本实证：¥0.8/首；重生成按④门流程再试听。

### 通用
- 音效点缀每片 ≤3 个（孩童笑/叮咚/翻页），卡情绪点；可来自用户素材或生成。
- **最终合成用的音频必须经用户试听确认**（④门凭证在 brief.md）。

## Step 5 · 合成（ffmpeg）

1. 每景：`scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,fps=30` + drawtext 金句 + drawtext 签名，`-an -t <景时长> -c:v libx264 -crf 18`。
2. 金句：华文行楷 `C:/Windows/Fonts/STXINGKA.TTF`（或霞鹜文楷），**≤13 字 64px，>13 字降 56px**（2026-12-06 实证：长句 64px 会出框），深灰 0x4a4a4a（暖色画面可用 0x4a3f35），居中 y=150，`alpha='if(lt(t,0.6),t/0.6,1)'` 逐景淡入；**textfile 用 UTF-8 实体文件**（L0 Write 预写；run_py 禁动态路径 open）。
3. 签名：华文楷体 STKAITI.TTF 34px 0x8a7f72 右下角（自有品牌，不冒用「白日梦画师」）。
4. concat 硬切拼接（`-f concat -safe 0 -c copy`）。
5. 配乐：`atrim=start=<乐段起点>:duration=<视频时长>,asetpts=PTS-STARTPTS,afade=in/out`，`-c:a aac -b:a 192k -t <时长>`（禁 -shortest）。
6. QA：ffprobe 音画差 <0.05s、总时长与②门一致（30–60s）；**先建目录再抽帧**（ffmpeg -v quiet 目录缺失时静默失败），逐景中段抽帧 multimodal_upload 目检金句/签名/风格。**视觉模型不可用（404 model_not_found 等）时禁止静默 PASS**：技术 QA（ffprobe/尺寸/时长/抽帧文件存在）照做，如实告知用户「未经机器看图质检」，图/成片交用户肉眼把关（2026-12-06 实证：侧看模型持续 404，用户肉眼选型兜底）。

## 交付与发布

- 成片 `output/videos/`，share_deliverable 交付；附各平台标题/简介/标签文案（抖音/B站/视频号口吻略异：B站可加创作过程说明，视频号偏熟人转发语）。
- 抖音 → **创作服务平台浏览器自动化**（SSOT：`references/publish-douyin.md`；投稿前确认文案/封面/账号。⚠️ douyin-open-cli 投稿接口已下线，勿再尝试 CLI upload/publish）；B站/视频号暂无通道，交付成片+文案由用户手动上传（或复用浏览器自动化模式探索）。
- 批量/定时生产：探索成功后 `script_manager create_task` 固化（见 runninghub 技能 exploration-vs-solidify.md）；**固化任务的四门确认可在任务参数里预置**（主题/时长/风格样图/音频路径），运行时不再逐项打断。
- 成功后回写本技能 `playbook/first-production.md`。

## 预算速算（768P 档，实证单价）

| 片长 | 景数(5s/景) | 图 | i2v | 音乐 | 合计约 |
|---|---|---|---|---|---|
| 30s | 6 | ¥0.9 | ¥14.4 | ¥0.8 | **¥16** |
| 45s | 9 | ¥1.4 | ¥21.6 | ¥0.8 | **¥24** |
| 60s | 12 | ¥1.8 | ¥28.8 | ¥0.8 | **¥31** |

（含 ~10% FAIL 重出余量；用户自有音频可省音乐生成费；2K 档更贵，提交前以 registry 报价为准。）