# 避坑全表（五轮实战迭代：v2 三轮打回 + v1 质量重做）

## 质量类（成片被判「差距太大」的根因）

| # | 坑 | 后果 | 正解 |
|---|---|---|---|
| 1 | tpad/clone 定格凑时长 | PPT 感，一眼假 | 每套独立 5s 连续表演段，trim 稳定区间；不够长 setpts ≤1.15x 变速 |
| 2 | AI 段内转身换装糊帧进成片 | 布料混合/穿模穿帮 | 换装全靠硬切：背身匹配切（首选）或 3帧模糊出+3帧模糊入桥 |
| 3 | 只做文字清单卡 | 「没有服装拆解」被打回 | 千问 flat-lay 2×3 网格出真实单品图，每板 2 件+1x+竖排SKU |
| 4 | 标题居中小字无设计 | 「没有设计感」被打回 | 超粗黑体左对齐大标题+首字上双黑圆点+大写英文副标题 |
| 5 | 人物居中（v2 带货变体） | 与原片构图不符 | crop 右侧+左 pad 白边推到 ~75% 宽，左侧留面板；**v1/v3 设计感变体反而必须居中** |
| 6 | 面板不随切点变化 | 「穿搭详情要跟着旋转」 | 面板区 Y 轴旋转翻页，与人物切点同帧 |
| 7 | 面板旋转过渡完全消失 | 被判穿帮 | 最小宽度 35% + 透明度下限 80%（14%/59% 仍被判消失） |
| 8 | 像素级抠白底单品 | 白T被抹成轮廓线/灰影删不净，三轮全失败 | 保留均匀浅灰底+自然投影，levels 归一读作产品卡 |
| 9 | 切点自创不用原片实测 | 卡点感弱 | scene detect 实测切点→帧号；抢拍 30–100ms |
| 10 | overlay enable 用秒与 concat 实际帧错位 | 画面 UI 不同帧 | 各段 -frames:v N 渲染 parts，切点=帧数累加，UI 序列逐帧对齐 |
| 11 | **复刻自造场景/关键帧**（v1 初版） | 丢失原片设计感：织物塑料色块、白棚模板化、姿态错位——用户判「差距太大」 | **原片真实帧直接作 H3 参考**，场景/构图/服装/身份全继承；先逐拍拆解编排再写动作提示 |
| 12 | **把质量差距归因于分辨率，先提议超分插帧** | 治标不治本，用户澄清核心是编排设计 | 诊断分层：编排/场景设计 > 姿态相位 > 织物质感 > 分辨率；超分只作最后 polish |
| 13 | **r2v 只给首帧，动作提示写「整圈自转」** | 中间动作自由发挥，转身相位与原片错开 | 按拆解写结构化动作：「前段正面站定微动 + 尾0.8s ONE smooth clockwise spin ending BACK fully facing away」 |
| 14 | **抽帧按 30fps 算原片帧号** | 原片 59.94fps(2997/50)，帧号整体错位、抽到转场中途帧 | ffprobe 先读 r_frame_rate；6fps 格 k → `round(k/6*真实fps)` |
| 15 | **灰桥 bloom/desat 帧数拍脑袋（N=8）** | 灰谷/显色相位与原片错 0.3–0.5s，被读成「换错衣服」 | 对原片逐帧算 HSV-S 均值定灰谷与显色点；desat 尾加 hold 全灰段、bloom 头缩短对齐；粉段可能是低饱和 pastel 非全灰 |

## 平台/模型类

| 坑 | 现象 | 正解 |
|---|---|---|
| Nano Banana Pro CN 停服 | errorCode 40310 合规下线 | 千问2.0Pro text-to-image / image-edit |
| seedream-v5-pro 停服 | errorCode 1026 | 同上 |
| V3.1 fast/pro start-end 停服 | errorCode 1026 | 可灵v3.0Pro image-to-video（支持 lastImageUrl） |
| model run --param lastImageUrl=本地路径 | errorCode 1007 Invalid image format | 双图走 `rh video -m 3 -i 首 -i 尾`（自动上传） |
| --negativePrompt 当选项 | No such option | `--param negativePrompt=...` |
| 换装 prompt 无 wearing state | 外套披挂/袖子外翻 | 显式 "WORN NORMALLY, arms through sleeves, not draped" |
| 余额不足硬撞生成 | 浪费/失败 | 先 runninghub_probe_api 看余额；UI/剪辑迭代零生成成本，优先复用素材 |
| MOSS 连续 t2i 锁人物 | prompt 写 "same woman" 无效，五张脸各不同 | 1 张基准帧 + Qwen2.1 零偏移编辑逐套换装 |
| **H3 背景文字/几何逐帧 morph** | 提示词「frozen static plate/NO hue shift」三版均压不住 | **SAM3_VideoTrack 分割人物 → GrowMaskWithBlur(expand=3,blur=6) → ImageCompositeMasked 叠原片帧静态板（RepeatImageBatch）**；背景像素级锁定 |
| **SeedVR2 节点在但模型缺失** | object_info 列出模型≠磁盘有文件；执行报 Failed to download required model files | 先用单帧探针验证模型真实可用（UpscaleModelLoader+ImageUpscaleWithModel 试一张）；降级 RealESRGAN_x2plus 分块过采样（25帧/块→2x→lanczos回原尺寸） |
| /history 取图混入 temp | BlueBox 预览 293×512 webp 被当成品 | 只取 `type=="output"`，下载后 PIL 核对尺寸 |
| Wan-Animate 节点在但模型未下载 | 动作迁移不可用 | 需几十 GB 模型下载或 RunningHub 备选；先与用户对齐成本再动 |

## 工具/验收类

| 坑 | 现象 | 正解 |
|---|---|---|
| -ss 抽帧做帧级校验 | 时间戳取整误差±1帧，误判切点 | `select='eq(n\,帧号)'` 精确抽帧 |
| 大 PNG 拼图送审 | side-look 返回空白误判 | 输出 `-q:v 3` JPEG |
| tile 格数 < 帧数 | ffmpeg image2 多文件报错 | 格数≥帧数或 `-frames:v 1` |
| 长 Python 塞 run_inline | unpack/转义错、难调试 | 落 scripts/*.py + run_py |
| 0.25s 拼图网格判 0.04s 抢拍 | 分辨率不够误判 | 帧级单帧校验 |
| multimodal 缓存命中同像素 | 重复送审浪费 | 同 sha 命中=同帧内容已验，直接引用 |
| **粗采样(4–6fps)配对图判相位** | ±0.1s 错位被夸大成「朝向差90°/换错衣服」，引发无效返工 | **0.1s 步进逐帧标定条（上下排 orig/final 同窗口）仲裁**；读客观朝向/色彩状态时刻，不给投放结论 |
| **视觉验收反复「不通过」循环** | 每轮粗配对都报新阻塞，无限微调 | 先分辨「真错位」vs「采样伪影」；标定确认锚点差≤0.1s 后停止亚帧级微调，如实声明 AI 与实拍的固有差距 |
| run_inline 写文件用变量/f-string 路径 | BASH_UNVERIFIED_WRITE / 路径门拒绝 | 落盘 scripts/*.py 用字面量路径，或循环遍历字面量元组 |
| visual_library 多词长 query | search_cards 返回 0 误判入库失败 | 单关键词或 category 过滤验证 |

## 成本纪律

- 13.2s 五造型全片 ≈ ¥27.5（关键帧1.65+表演段17.25+转身段6.90+flat-lay1.65）。
- 每轮迭代先问：能否零生成成本复用已有素材？（v3/v4 轮只花 ¥0/¥1.65）
- **相位/合成窗口问题改 ffmpeg 参数即可，勿重新生成视频段**（v1b 六轮 compose 迭代零生成费）。
- 生成前 probe 余额；单段失败按平台备选顺序换模型，不原样重试。
