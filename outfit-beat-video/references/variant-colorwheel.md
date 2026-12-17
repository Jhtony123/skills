# 变体案例 · v1「Pantone色卡转盘」（逐帧实证 + 已复刻验收 + v1b 质量重做）

参考片：`C:\Users\贺杰\Desktop\卡点服装视频\1\1.mp4`（11.16s，2160×3840，**59.94fps=2997/50**，BGM 136BPM 已分离 1.mp3）。
**复刻成品 v1：`output/videos/v1_replica_colorwheel.mp4`；质量重做终版 v1b：`output/videos/v1b_replica_final.mp4`（11.13s/334帧，本地 comfy_local 全程零 API 费）。**
分析产物：`output/files/analysis/v1v3/`（v1）、`output/files/analysis/v1bqa/`（v1b 配对/标定/验收图）。

## 参数表（原片实测）

| 项 | 实测值 |
|---|---|
| 套数×拍 | 6套×4拍（灰度预热→蓝→红→黄→粉→粉收尾），每套2.1–2.4s |
| 实测切点 | 1.518 / 4.371 / 6.74 / 9.026s（scene@0.012 全表见 cuts_all.json） |
| 引擎道具 | 开场0–2.2s=**横向扇形Pantone卡墙**（髋部高度，印真实色号）；2.2s起=**身后斜叠悬浮拼贴卡+画面底缘地面色轮弧**（只露上半段，随段换主色） |
| 钩子 | 第一帧人物已是灰度针织+短裤（**背景卡墙仍彩色**），0–0.33s背→侧→正段首转身；0–1.5s正面微动「等上色」悬念 |
| 转场 | **段尾最后3–4帧（6fps格）转身到背身+去色成灰**→切点→**下段第一帧即正面新色亮相**（reveal闭环）；旋向一致偏顺时针 |
| 构图 | 人物居中全身占画高75–85%，机位锁定无推拉，纯白棚拍平光 |
| 信息层 | 零叠加UI（信息在色卡色号上） |
| 闭环 | 粉套正面定格（不转身）→黑场；无recap无文字 |

## v1 管线（Qwen换装编辑版，已被 v1b 取代为主推）

### ① 关键帧：单基准 + 图像编辑（不要多张独立 t2i）
- MOSS 连续 t2i 五张定妆帧脸各不相同（prompt 写 "the SAME woman" 无效）→ 违反第一不变量。
- 正解：MOSS 出 1 张基准帧 → 服务端 Qwen2.1 零偏移编辑逐套换装（中文 prompt 锁脸型/发型/眼镜/构图/道具位置）。
- 灰度钩子帧 = 基准帧 PIL `convert("L")` 去色，天然同一人零成本。
- 取图坑：`/history` 只取 `type=="output"`（temp 是 BlueBox 预览 293×512）。

### ② 表演段：H3 r2v 二采（每套一段，NO outfit change）
- prompt 骨架：IDENTICAL face + 场景道具 + 动作 + NO outfit change。
- 单卡串行约 8–12 分钟/段；批量提交后轮询 `/history`（脚本可续跑）。
- AI 自转有回摆，背身锚点须抽帧实测（6fps 格号）。

### ③④ 去色灰中转桥 + 帧精确合成
parts = `[bloom 头N帧 灰→彩]+[主体]+[desat 尾N帧 彩→灰]`；ffmpeg split+hue=s=0+blend（T 是子段本地时间）。
335帧 parts 46/85/71/69/64，切点误差≤1帧；`crop=1080:1920:4:0` 居中归一；tpad 定格+fade 黑场；BGM atrim+afade。

## v1b 质量重做管线（用户反馈"差距太大"后的根治路线，主推）

**教训：v1 的差距不在分辨率，在①自造场景丢失原片设计感②r2v 只给首帧、中间动作自由发挥导致转身相位错③背景文字逐帧重生成漂移。超分/插帧治不了这三条。**

### ① 参考帧 = 原片真实帧（不再 t2i/编辑自造）
- 抽帧公式：**原片 59.94fps**，6fps 编排格 k → 原片帧号 `round(k/6*59.94)`（按30fps算会整体错位，v1b 第一轮踩过）。
- 每段取「正面亮相帧」：hook k4 / blue k15 / red k28 / yellow k42 / pink k55；另抽背身帧 k13/26/40/53 供 QA。
- 原片帧直接作 H3 `1362 LoadImage` 参考 → 场景/构图/服装/身份全部继承原设计，织物纹理显著优于自造帧。

### ② H3 动作提示按拆解编排写（段尾转身，不是整圈自转）
- 每段：`前段正面亮相站定（微动）+ 最后0.8s ONE smooth clockwise spin ending BACK fully facing away`；粉段全程正面定格不转。
- 加 `Keep the EXACT background layout, props, colors and framing of the reference image` + 锁定机位。
- 时长参数 1488 按段给 2.0–3.2s（够正面段+尾转身）。

### ③ 钩子段背景漂移根治：SAM3 分割 + 原片帧静态背景板合成
- H3 提示词写「静态冻结背景」压不住卡墙文字/几何逐帧 morph（三版实测均失败）→ 换合成路线：
- 工作流（`scripts/v1b_hook_comp.py`）：VHS_LoadVideo(gray段) → CheckpointLoaderSimple(sam3.1_multiplex_fp16) →
  CLIPTextEncode("woman") → SAM3_VideoTrack(max_objects=1) → SAM3_TrackToMask("0") →
  GrowMaskWithBlur(expand=3, blur_radius=6) → ImageCompositeMasked(destination=RepeatImageBatch(原片hook帧×56), source=生成段, mask) → VHS_VideoCombine。
- 效果：背景像素级锁定（边缘差分≤1.5/255），人物保留呼吸级微动，无白边鬼影。**此法可移植到任何「背景必须稳定」的钩子。**
- 人物动作越小背景越稳：钩子段 prompt 用「ALMOST PERFECTLY STILL like a frozen photograph, only breathing/blink」。

### ④ 灰度桥相位按原片饱和度曲线逐帧标定（不是拍脑袋 N=8）
- 先对原片逐帧算 HSV-S 均值（30fps 缩样），定位灰谷：cut2 谷 n129–131、cut3 谷 n198–200（**切点前4帧**）、cut4 谷 n267–269；粉段是**低饱和 pastel（S≈15）不是全灰**。
- 终版参数（`scripts/v1b_compose6.py`）：G46 / B85(bloom8,desat14,窗口0.52–3.38) / R71(bloom8,desat12,**hold4全灰**) / Y66(desat12,hold4) / P67(bloom4)。
- desat 尾加 hold 段让灰谷落在切点前；粉段 bloom 短（4帧）模拟原片「切点即显色」。
- **验收方法论教训：粗采样（4–6fps）配对图会把 ±0.1s 相位差夸大成"换错衣服/朝向差90°"。仲裁必须用 0.1s 步进逐帧标定条（`scripts/v1b_calib.py`）读客观朝向/色彩状态时刻。** 标定实测：蓝段正背身锚点差 0.0s、粉装显色差 0.1s。

### ⑤ 质感锐化：RealESRGAN_x2plus 分块过采样
- SeedVR2 节点在但模型文件缺失（自动下载失败，服务器 F: 盘不可达）→ 降级用已验证在库的 RealESRGAN_x2plus：
  VHS_LoadVideo(25帧/块,skip) → UpscaleModelLoader → ImageUpscaleWithModel → ImageScale(lanczos 回1080×1920) → VHS_VideoCombine；14块串行约25分钟，concat+BGM。
- 增益：发丝/眼镜边缘/织物锐度提升；**但扩散先验的"磨皮感"只能缓解不能根除**——如实告知用户 AI 与 4K 实拍的可辨差距。

## 验收结论（v1b 终版）
- 场景设计/服装/构图继承原片（原片帧参考）；钩子背景像素级稳定；五套色相与色卡同步；切点误差≤1帧；灰谷相位与原片饱和度曲线对齐（蓝背身0.0s/粉显色0.1s）。
- 剩余可辨差距（如实声明）：皮肤/织物仍有轻度AI磨皮感；段内手势与原片不同（叉腰vs垂臂）；悬浮卡排布角度有差异；亚0.1s转身相位无法与实拍逐帧重合。
- 若需进一步根治动作逐帧重合：唯一路径是动作迁移（Wan-Animate 模型未下载，需几十GB；或 RunningHub 备选）。

## 可混搭点
色卡引擎可换：季节转盘、色温灯环、口红管阵列、面料样卡册——保留「段尾转身+去色中转+正面reveal」机制即成立。
「原片帧参考+SAM3静态背景合成+饱和度曲线标定」三件套可移植到任何复刻类卡点视频。
