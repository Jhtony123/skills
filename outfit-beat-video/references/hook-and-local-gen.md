# 开头钩子方法论 + comfy_local 免费生成通道（2026-12-09 实证，含 v1b 质量重做三件套）

## 一、开头钩子公式（3 条参考片逐帧实测）

**爆款换装视频不是上来就换装**——第一次换装压在钩子末尾（2.3–4.5s）才兑现：

1. **第一帧即动作+直视镜头**：开场不静止。v2=对镜微笑挥手；v1=灰度人物段首背→正转身（背景卡墙仍彩色）；v3=从衣柜走出+标志性手势。
2. **可见的状态条/遮挡物制造期待**：v2=电池图标从满格逐段掉电（视觉化「低能量」）；v1=旋转 PANTONE 色卡+人物灰度（等「上色」）；v3=衣柜门（等「关门消失」）。
3. **前 3 秒给一次小兑现+大换装悬念**：v2=镜头匀速推近（全身→半身）+表情由笑转疲惫；小变化先奖励注意力，真换装+标题/清单 UI 压在钩子末尾兑现，形成「铺垫→触发→揭晓」闭环。

**UI 时机铁律（v2 实测）**：开头 0–4.45s **只有电池 UI，无标题无清单面板**；标题+LOOK 面板在第一次换装切点才出现（面板做 scale-in 入场）。复刻时勿把标题从第 0 帧就挂上。

**钩子段表演 prompt 骨架**（H3 r2v 验证通过）：
```
Same woman as reference image, IDENTICAL in every frame: <外貌+配件逐项，眼镜等配件写明 FROM THE VERY FIRST FRAME>.
Pure white seamless studio, vertical 9:16. OPENING HOOK, NO outfit change:
waves hello smiling → camera slowly pushes in full body to medium → small OK gesture →
smile fades to tired deadpan with MOUTH CLOSED, shoulders slouch, hand drops as if battery ran out.
Slow dolly-in, photorealistic, no text, silent.
```
踩坑：配件不写「第一帧就在」会中途凭空出现（眼镜第 9 格突现穿帮）；疲惫不写「闭嘴」会生成说话口型。

## 二、comfy_local 免费通道（替代 RunningHub，零 API 费）

服务端：`http://192.168.8.229:8188`（RTX 3090，ComfyUI 0.47.0，5333 节点类）。本机 127.0.0.1:8188 无服务时直接走局域网。

| 用途 | 工作流/模型 |
|---|---|
| 图片（关键帧/换装/flat-lay） | MOSS：`moss_t2i_v1.json` 模板（comfy_local 技能 references/workflows/），UNET moss_image_sft_bf16 + CLIP type=moss_image + flux2-vae；flux2 系管线（EmptyFlux2LatentImage+Flux2Scheduler+SamplerCustomAdvanced） |
| 换装编辑 | Qwen2.1 零偏移编辑：UNET qwen_image_2.1_turbo_int8 + consistency-2000 LoRA(1.0) + CutQwenImage21(stretch) + TextEncodeQwenImage21 + KSampler(steps=9,cfg=1,lcm,simple,denoise=1) + ColorCalibratorBlueBox(manual)；中文 prompt 锁脸型/发型/眼镜/构图/道具位置 |
| 视频（表演段/钩子段） | **用户工作流 `workflows/个人工作流/Minimax_h3/MiniMaxH3-r2v-二采.json`**（服务端 userdata）：ref2va UNET + pika turbo 8step LoRA + MysticX 0.4 + 语义桥 T8 + 一采 lcm ManualSigmas + 二采 euler latent 3D 放大 + RTX VSR 超分，参考图锁身份。API 关键节点：`1362 LoadImage.image`=参考图、`1504 String.value`=prompt、`1488 PrimitiveFloat.value`=秒数、`1502 filename_prefix`、RandomNoise.noise_seed |
| **背景锁定合成（v1b）** | SAM3 分割+静态板合成，见下节 |
| **质感锐化（v1b）** | RealESRGAN_x2plus 分块过采样，见下节 |

### 拉取与展平用户工作流（可复用脚本已沉淀会话 scripts/）

1. 列工作流：`GET /userdata?dir=workflows&recurse=true`（**dir 参数要带 `workflows/` 前缀**，直接 `dir=个人工作流` 返回空）。
2. 下载：`GET /userdata/workflows%2F个人工作流%2F...json`（路径整体 quote，safe=""）。
3. 前端格式（nodes/links/definitions.subgraphs）→ API 格式展平要点：
   - SetNode/GetNode 是前端虚拟节点：按 name 解析回真实源；bypass(mode=4) 节点穿透到其输入源。
   - 子图（definitions.subgraphs）内节点加前缀注册；`-10` 边界输入/`-20` 边界输出按 slot 映射回外层连线。
   - widgets_values 按 object_info required+optional 中 widget 型输入顺序赋值；**被转成 link 的 widget 仍占值位**（先全量赋值再用 link 覆盖）；DYNAMICCOMBO 的 key 后跟子输入值（`mode.megapixels` 等）；seed 后跟 control_after_generate 字符串要跳过。
   - 无 setter 的 GetNode（如 帧率）直接填常量；prompt 链 bypass 时直连 String 节点。
   - 展平后逐 link 对 object_info 做类型校验，0 错误再提交。
4. 参考图上传：`POST /upload/image`（multipart，name=image，overwrite=true），LoadImage.image 填返回 name。视频文件同接口可传（name 任意，Content-Type 用 application/octet-stream）。
5. 提交：`POST /prompt {"prompt": api_json}` 拿 prompt_id；或 `comfy --json run --workflow <abs> --host 192.168.8.229 --port 8188`（**该 CLI 1.29.0 无 job 子命令**，轮询用 `GET /history/<pid>` + `/queue`，完成后 `/view?filename=&subfolder=&type=output` 下载）。
6. H3 r2v 5s 段（124帧@24fps，0.4MP 生成+1MP 二采+2MP VSR）单卡约 8–12 分钟；排队另计。轮询脚本超时≠失败，续查同一 prompt_id。
7. **object_info 的 COMBO 列表≠磁盘有模型**：新格式 `['COMBO',{'options':[...]}]` 要正确解析；SeedVR2 曾列 10 个模型但执行报下载失败——先用单帧探针验证再批量提交。

### 与 RunningHub 的分工

- 默认走本地免费通道；本地缺模型/节点或排队过长时再回 RunningHub（先 probe 余额）。
- 本地 H3 r2v 输出 1088×1920@24fps 含音轨（合成时丢弃音轨用已分离 BGM）；ffmpeg 合成统一转 30fps。
- 钩子段与正片段色调一致性验收：成对抽帧送审「有无割裂」。

## 三、v1b 复刻三件套（质量重做实证，命令级）

### ① 原片真实帧作 H3 参考（替代自造关键帧）

```python
# 先 ffprobe 读真实 fps（v1 原片 2997/50=59.94，不是 30！）
FPS = 2997/50
# 6fps 编排拆解格 k → 原片帧号
n = round(k/6*FPS)
# 精确抽帧（勿用 -ss）
ffmpeg -i orig.mp4 -vf "select='eq(n\,{n})'" -frames:v 1 ref_k.png
```
- 每段抽「正面亮相帧」（hook k4 / blue k15 / red k28 / yellow k42 / pink k55 式）+「背身锚点帧」供 QA。
- 抽完拼 contact sheet 送 multimodal 核对：朝向/服装色与标签匹配/全身完整/无运动模糊/非灰彩过渡中途帧。
- H3 prompt 加 `Keep the EXACT background layout, props, colors and framing of the reference image` + 锁定机位；动作按编排拆解写（段尾转身，非整圈自转）。

### ② SAM3 分割 + 原片帧静态背景板合成（钩子/空镜背景锁定）

提示词「frozen static plate」压不住背景文字 morph（三版实测失败）→ 合成路线：

```
VHS_LoadVideo(生成段, force_rate=24, 1088x1920)
CheckpointLoaderSimple(sam3.1\sam3.1_multiplex_fp16.safetensors)
CLIPTextEncode(clip=ckpt.CLIP, text="woman")
SAM3_VideoTrack(images=视频, model=ckpt.MODEL, conditioning=文本, detection_threshold=0.4, max_objects=1, detect_interval=8)
SAM3_TrackToMask(track_data, object_indices="0")
GrowMaskWithBlur(mask, expand=3, tapered_corners=true, blur_radius=6.0)
LoadImage(原片帧) → ImageScale(1088x1920) → RepeatImageBatch(amount=帧数)
ImageCompositeMasked(destination=静态板批, source=生成段, mask=羽化mask, x=0,y=0)
VHS_VideoCombine(frame_rate=24, crf=17)
```
- 效果：背景像素级锁定（对原片帧边缘差分≤1.5/255），人物保留呼吸级微动，无白边鬼影。
- 生成段本身动作要小：prompt 用「ALMOST PERFECTLY STILL like a frozen photograph, only breathing/blink」——动作越小分割越稳。
- 可移植：任何「背景必须稳定」的镜头（钩子、关门空镜、定格收尾）。

### ③ 饱和度曲线相位标定 + 0.1s 标定条仲裁

```python
# 原片/成片各缩样到 135x240@30fps，逐帧 HSV-S 均值
im = Image.open(f).convert("HSV"); s = np.asarray(im)[:,:,1].mean()
```
- 定灰谷（S 最低点）与显色点（S 回升点）：v1 实测 cut2 谷 n129–131、cut3 谷 n198–200（**切点前4帧**）、cut4 谷 n267–269；**粉段是低饱和 pastel（S≈15）不是全灰**。
- 合成参数对齐：desat 尾加 hold 全灰段让灰谷落在切点前；末套 bloom 缩短（4帧）模拟「切点即显色」；段窗口平移修转身相位（改 ffmpeg trim 参数即可，**零生成成本**）。
- **相位争议仲裁**：0.1s 步进抽帧上下排标定条（orig/final 同窗口），送 multimodal 只读客观朝向/色彩状态时刻；粗采样(4–6fps)配对图会把 ±0.1s 夸大成「换错衣服/朝向差90°」，不可作返工依据。
- 锚点差≤0.1s 即停止亚帧级微调；AI 动作与实拍逐帧重合是 r2v 天花板，如实声明。

### ④ 质感 polish：RealESRGAN 分块过采样（SeedVR2 缺模型时降级）

```
VHS_LoadVideo(成片, force_rate=30, frame_load_cap=25, skip_first_frames=N)
UpscaleModelLoader(RealESRGAN_x2plus.pth) → ImageUpscaleWithModel
ImageScale(lanczos, 回1080x1920) → VHS_VideoCombine(crf=16)
```
- 334帧=14块串行约25分钟；块间 concat + 原 BGM atrim/afade。
- 先单帧探针验证模型在库（4x-UltraSharp 亦可）；增益=发丝/边缘/织物锐度，**磨皮感只能缓解不能根除**。
- SeedVR2 节点在但模型文件缺失（自动下载失败）；Wan-Animate 动作迁移模型未下载（几十GB）——都要先探再承诺。

## 四、钩子版合成结构（v2 13.2s 实证）

```
H(钩子134帧,居中构图,尾3帧blur) → S1b(新造型blur入20帧) → P2 → S2a/S2b → P3 → B3a/B3b → P4 → B4a/B4b → P5
UI: 0–133帧=仅电池掉电(100→20%)；134–139帧=标题+LOOK2面板scale-in；140+=面板旋转翻页
```
钩子段**不做右偏裁切**（原片开头人物居中，推近后首次换装才切到右偏构图+面板）。

## 五、v1b 合成结构（11.16s 实证，去色灰中转）

```
G(钩子46帧,SAM3静态背景合成) → B(85帧,bloom8+desat14) → R(71帧,bloom8+desat12+hold4全灰)
→ Y(66帧,bloom8+desat12+hold4) → P(67帧,bloom4,不desat)
灰桥: split+hue=s=0+blend(all_expr按子段本地T)；hold段=纯hue=s=0
切点=帧数累加46/131/202/268；crop=1080:1920:4:0居中；tpad定格+fade黑场；BGM atrim+afade
```
