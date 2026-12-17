# 七步管线 · 命令级细则

> **路线分流**：复刻参考片 → ②关键帧走「原片真实帧」分支（v1b 实证，见 variant-colorwheel.md 与 hook-and-local-gen.md 三件套）；全新创意/混搭 → ②走 MOSS/Qwen 自造分支。①解析对复刻类必须加做「全片 6fps 编排拆解 + HSV-S 饱和度曲线」。

## ① 解析参考片

```python
# ffprobe 元数据（时长/分辨率/帧率——真实 fps 决定抽帧公式，59.94≠30）
ffprobe -v error -show_entries format=duration -show_entries stream=codec_type,width,height,r_frame_rate -of default=noprint_wrappers=1 <video>
# 场景切点（软转场用 0.035，硬切 0.12）
ffmpeg -i <video> -vf "select='gt(scene,0.035)',showinfo" -an -f null -   # stderr 里 pts_time
# 鼓点（librosa，缺包先 venv_install librosa soundfile）
tempo, beats = librosa.beat.beat_track(y=y, sr=sr); bt = librosa.frames_to_time(beats, sr=sr)
# 切点±0.6s 密集抽帧判读转场机制（36格 tile 6x6 @30fps，输出 JPEG）
ffmpeg -ss <cut-0.6> -i <video> -t 1.2 -vf "fps=30,scale=220:-1,tile=6x6" -frames:v 1 -q:v 3 out.jpg
```
把密集拼图送 multimodal_upload，问：切点发生在人物什么姿态（背身/侧身）？面板如何变化？人物水平位置占比？

**复刻类加做两项（v1b 实证，缺了必返工）**：
1. **全片 6fps 编排拆解**：`fps=6` 抽帧拼带 k 序号+时刻的 contact sheet，送审输出逐段编排表（朝向/转身时机与方向/手臂动作/道具/构图/机位）。转身通常压在**段尾最后3–4帧**，换装后第一帧即正面 reveal——不是整圈自转。
2. **HSV-S 饱和度曲线**：缩样 135x240@30fps 逐帧算 S 均值，定灰谷与显色点（v1 实测灰谷在切点前≈4帧；末套可能是低饱和 pastel 非全灰）。这是灰桥 bloom/desat/hold 帧数的唯一依据。

## ② 关键帧（两条分支）

### 分支 A：复刻 → 原片真实帧（v1b 主推，零生成费）

```python
FPS = 2997/50   # 从 ffprobe r_frame_rate 解析，勿假设 30
n = round(k/6*FPS)   # 6fps 编排格 k → 原片帧号
# ffmpeg -i orig.mp4 -vf "select='eq(n\,{n})'" -frames:v 1 ref_k.png
```
- 每段抽「正面亮相帧」作 H3 参考 +「背身锚点帧」供 QA；拼 sheet 送审核对朝向/服装色/全身完整/无运动模糊/非灰彩过渡中途帧。
- 场景/构图/服装/身份全继承原设计——自造帧丢失设计感是 v1 初版被打回的根因。

### 分支 B：全新创意 → MOSS 基准 + Qwen2.1 编辑（本地免费）

- MOSS 出 **1 张基准帧**（禁多张独立 t2i，锁不住同一人）→ 服务端 Qwen2.1 零偏移编辑逐套换装。
- 编辑 prompt（中文）：「保持图1人物脸型/五官/发型/眼镜/站姿/居中构图/背景道具位置形状完全不变，只替换服装与主色调。服装正常穿着，手臂穿进袖子。」
- 灰度钩子帧 = 基准帧 PIL `convert("L").convert("RGB")` 去色，天然同一人。
- 取图只取 `/history` outputs `type=="output"`（temp 是 BlueBox 预览 293×512）。
- RunningHub 备选（¥0.33/张）：`rh model run --endpoint alibaba/qwen-image-2.0-pro/text-to-image|image-edit --param size=1080*1920`；换装必含显式 wearing state（WORN NORMALLY, arms through sleeves, not draped）。
- 每张出图后 multimodal_upload 验收（人脸/穿着/瑕疵）。

## ③ 表演段与转身素材

### 本地 H3 r2v（默认，¥0）

- API 关键节点：`1362 LoadImage.image`=参考图（上传后 name）、`1504 String.value`=prompt、`1488 PrimitiveFloat.value`=秒数、`1502 filename_prefix`、RandomNoise.noise_seed。
- **动作提示按①的编排拆解写**（复刻类）：
```
The SAME woman as reference in EVERY frame, identical face/outfit, no change.
Keep the EXACT background layout, props, colors and framing of the reference image.
Subject CENTERED full body, locked static camera, no zoom.
FIRST <X> seconds: FRONT-facing pose, <微动/手势按拆解>.
FINAL 0.8 seconds: ONE smooth clockwise spin in place ending BACK fully facing away.
NO outfit change, same outfit every frame. Hands anatomically correct, no text, silent.
```
- 钩子段（背景须稳定）：prompt 写「ALMOST PERFECTLY STILL like a frozen photograph, only breathing/blink」，生成后走 **SAM3 静态背景合成**（hook-and-local-gen.md 三件套②）——提示词压不住背景文字漂移，三版实测失败。
- 末套（收尾）：全程正面定格不转身。
- 单卡串行 8–12 分钟/段；批量提交+轮询 `/history`（脚本可续跑，超时≠失败）。
- AI 自转有回摆，背身锚点须抽帧实测（6fps 格号），不能假设单调一圈。

### RunningHub 备选（可灵v3.0Pro，¥3.45/5s）

```
rh video -m 3 --duration 5 -i output/images/lookN.png --param sound=false --param cfgScale=0.5 --param "negativePrompt=outfit change, clothing transformation, camera shake, zoom, deformed hands, text, watermark" -p "Continuous natural fashion performance, NO outfit change. ... identical outfit and face in every frame ..." -o output/videos/perfN.mp4
```
- 双图必须走 `rh video -i 首 -i 尾`（model run --param lastImageUrl=本地路径 报 1007）。
- 12/24fps 密集抽帧定位「旧造型正背帧」与「新造型正背帧」，选姿态最接近的一对做匹配切。

## ④ 单品 flat-lay（带货变体；零UI变体省略）

```
rh model run --endpoint alibaba/qwen-image-2.0-pro/text-to-image --prompt "Flat-lay product photography grid on pure white background, exactly 2 columns x 3 rows evenly spaced, each item centered in its cell with generous margins, no text, no labels. Items in order: <6件>. Soft even studio lighting, low-saturation morandi tones, e-commerce catalog style." --param size=1024*1536 -o output/images/flatN.png
```
裁切：cell = crop(c*cw+46, r*ch+46, ...)，**勿抠白底**；levels 归一：border 环亮度中位数 bg → scale=245/bg，近白低饱和像素(lum≥242,sat<8)统一置 245。保留自然投影=有意的产品卡。本地可用 MOSS/Qwen 出图替代。

## ⑤ UI 逐帧序列（PIL；零UI变体省略）

见 `references/ui-design.md` 与 `scripts/ui_build_template.py`。要点：
- 标题/电池不参与旋转；面板区（x=100..530, y=430..1514）Y 轴旋转：width=|cos(π·ph)|，**最小宽 35%、透明度下限 80%**。
- 旋转窗口 = 切点帧-6 .. 切点帧+5（12帧）；ph<0.5 用旧 LOOK，≥0.5 用新 LOOK；标题/电池在切点帧整帧切换。
- 输出 seq/ui_%04d.png（总帧数=时长×30）。

## ⑥ 帧精确合成

```python
# 各段 trim 稳定区间，-frames:v N 精确渲染；构图按变体 E 取值
LAY = "crop=820:1920:0:0,pad=1080:1920:260:0:white"   # v2 带货：人物推到~75%宽
# v1/v3 居中变体：LAY = "crop=1080:1920:4:0"（1088→1080 归一，勿右偏）
fc = f"[0:v]trim={st}:{en},setpts=PTS-STARTPTS,fps=30,{LAY}[v]"
# ffmpeg -i perfN.mp4 -filter_complex fc -map [v] -frames:v N -c:v libx264 -crf 18 -pix_fmt yuv420p -r 30 -an parts/X.mp4
```

**去色灰中转桥（v1 类变体）**：parts = `[bloom 头N帧 灰→彩] + [主体] + [desat 尾N帧 彩→灰] + [hold 尾M帧 全灰]`
```
[0:v]trim=st:en,setpts=PTS-STARTPTS,fps=30,crop=1080:1920:4:0,split=K[b0]...[bK-1];
[b0]trim=start_frame=0:end_frame=N,setpts=PTS-STARTPTS,split=2[h1][h2];
[h2]hue=s=0[hg];[hg][h1]blend=all_expr='A*(1-T*30/N)+B*(T*30/N)'[H];   # 灰→彩
[b1]trim=start_frame=N:end_frame=F-M-D,setpts=PTS-STARTPTS[C];           # 彩色主体
[b2]trim=...desat D帧...split=2[d1][d2];[d2]hue=s=0[dg];
[d1][dg]blend=all_expr='A*(1-T*30/D)+B*(T*30/D)'[D];                     # 彩→灰
[b3]trim=start_frame=F-M:end_frame=F,setpts=PTS-STARTPTS,hue=s=0[G];     # 全灰hold
[H][C][D][G]concat=n=4:v=1:a=0[v]
```
- **N/D/M 按①饱和度曲线标定**（v1b 终版：B bloom8/desat14；R/Y bloom8/desat12/hold4；P bloom4 不 desat）；blend 的 T 是子段本地时间，分母用子段帧数；split 份数=实际子段数。
- **段窗口平移修转身相位**（改 trim st/en 即可，零生成成本）；灰谷要落在切点前≈4帧（hold 段的作用）。
- 模糊桥（无背身素材时）：旧段尾3帧 boxblur=20:2 + 新段头3帧 boxblur。
- concat parts + overlay UI 序列 + 原 BGM：`atrim=0:DUR,afade=t=out:st=DUR-0.5:d=0.5`；设计性收尾定格用 `tpad=stop_mode=clone:stop_duration=0.4,fade=t=out`（区别于凑时长）。
- 帧数规划：切点帧 = round(原片实测切点×30)；各段帧数 = 相邻切点帧差；总和 = 时长×30。段长不足用 setpts 变速（≤1.15x），**禁止 tpad 凑时长**。

**质感 polish（可选，最后一步）**：RealESRGAN_x2plus 分块过采样（25帧/块→2x→lanczos回1080x1920→concat+BGM）；先单帧探针验证模型在库；SeedVR2 节点在≠模型在（曾报下载失败）。

## 验收

```python
# 帧级校验（-ss 有取整误差，不可用）
# ffmpeg -i out.mp4 -vf "select='eq(n\,133)',scale=360:-1" -frames:v 1 -fps_mode passthrough pre.png
# 切点窗口密集拼图 + 全片 2fps 总览，成对送 multimodal_upload
```
检查：切点两侧姿态衔接/面板旋转可见/电池递减/构图符合变体/无黑帧裁切乱码。
**复刻类加验**：①背景稳定性（对原片帧边缘差分≤2/255）；②相位用 **0.1s 步进标定条**仲裁（粗采样配对图会夸大 ±0.1s 错位，不可作返工依据）；③锚点差≤0.1s 即停止亚帧级微调，如实声明 AI 与实拍固有差距。
