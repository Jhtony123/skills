---
title: 爆款视频复刻闭环：量化解析→拍摄规格→Blender白模标定→H3 r2v
tags: [viral-replica, whitemodel, blender, r2v, quantitative-analysis, mask-metrics, closed-loop, camera-control, analysis-log, selfcheck-gate]
updated: 2026-12-14T05:38:00Z
---

# 爆款视频复刻闭环（白模运镜控制 + H3 r2v）

来源：2026-12-14「走，打球去」创意换装复刻实战。纯提示词驱动 H3 生成质量/遵循差 → 改用 Blender 白模视频作运镜参考。首版白模全错（段长/运镜/比例/转场全靠想象），经三轮量化标定才过检。本 playbook 沉淀完整闭环与全部坑。

## 核心原则

1. **禁止只靠抽帧拼图+视觉描述建白模**。定性描述会丢运动结构（机位静止被写成运镜、2s 段被写成 5s、走步被写成静立）。必须先量化测量，再视觉核对，写成结构化 shoot_spec.json，白模脚本只从 spec 取数。
2. **测量用同口径 mask 法，不信视觉估数**。视觉模型对比例的估计噪声极大（同一图先后给出 0.39/0.78/0.95 的人球比）。数值测量是唯一裁判，视觉只做「朝向/姿态/转场机制」这类定性判断。
3. **闭环标定**：渲染→同口径复测→按 目标/实测 比例调参→再渲染，2-3 轮收敛。每轮只改测量支持的参数。
4. **【记录】硬规则**：图像识别走独立接口（multimodal_upload 侧看），每次调用的问题+结论+产物路径**必须实时追加到 analysis_log.json**（时间线分段+vision_calls+量化数据），禁止只留在聊天——聊天会被压缩，白模标定要回溯每次视觉结论。
5. **【自检】硬规则**：白模交付前必须跑 selfcheck_wm.py 数值门禁 + 生成**左右**（单帧构图：比例/镜头距离/朝向/踩点）与**上下**（时间线：动作时序/转场）两套原视频对比图；门禁 FAIL 就按测量差调参重渲染，禁止带 FAIL 交付。

## 闭环 8 步

| 步 | 动作 | 工具/脚本（随技能分发，见 scripts/） |
|---|---|---|
| 1 | 8fps 逐帧解码，非白主体 mask 量化：面积/bbox/质心曲线 + 切点检测 | scripts/measure_original.py |
| 2 | 分段逐帧拼图（每 0.125s 一格带时间戳）送视觉，核对动作/转场机制；**每次调用结论写入 analysis_log.json** | multimodal_upload + seg_*.jpg |
| 3 | 写 shoot_spec.json：每段真实时长、机位俯仰、构图占比、人物朝向/动作循环、转场类型、漂浮元素布局 | 运行产物，不入库 |
| 4 | Blender 白模脚本按 spec 建模渲染（EEVEE，竖屏 480x864@24fps） | scripts/whitemodel_scenes_v2.py |
| 5 | 同口径 mask 复测白模：人物占高/球径占宽/球顶弧位置，与原视频逐段对表 | scripts/measure_final.py |
| 6 | **自检门禁**：数值 gate + 左右单帧对比 + 上下时间线对比，产出 selfcheck_report.json；FAIL→调参→回步4 | scripts/selfcheck_wm.py |
| 7 | 大尺寸对比图送视觉终检（朝向/跨步/踩点/转场可见性），结论追加 analysis_log | scripts/angle_pairs.py + check_floater.py |
| 8 | 门禁 PASS 后白模作 <Video 1> 运镜参考 + MOSS 参考图锁造型，提交 H3 r2v；原片 BGM 最后 ffmpeg 合成 | Ref2VA 六段式见 references/ref-en.txt |

## 自检门禁阈值（selfcheck_wm.py）

- fig_h（人物占画面高）：白模 vs 原视频 **±5% 相对误差**；
- ball_diam_w（球径占画面宽）：**±0.03 绝对**；
- ball_top（球顶弧位置）：**±0.02H 绝对**；
- 三段全 PASS 才 overall=PASS。实战案例：bowling 0.444 vs 0.422（+5.2%）被门禁拦下，ratio 0.79→0.75 重渲染后 0.419 PASS——视觉曾判「±5%内通过」，数值门禁更严更可靠。

## 量化测量要点（mask 法）

- 白底视频：`mask = frame.min(axis=2) < 235`。
- **球顶定位**：从下半幅最宽行向上走，行宽 >0.35W 连续则继续；不能从上往下找第一个宽行（会被漂浮元素骗）。
- **人物块**：球顶以上、窄中心带（0.38–0.62W）内、与球顶连通的连续非白块；**允许 ≤12px 空隙**（脚可能微悬空），更大空隙断开（防顶部漂浮人偶并入）。
- 人球比 = 人物块高 / 球最宽行宽。原片实测参考：bowling/tennis 人物占高 ~42%H、人球比 ~0.77；golf ~49.5%H、~0.90。
- 机位是否静止：看段内面积曲线是否纹丝不动（45%→45% = 完全静止，别加运镜）。

## Blender 白模硬坑（全部实测踩过）

1. **AgX 色调映射**：4.2 默认 AgX 把纯白背景压到 ~222 灰 → mask 全图命中、测量全废。必须 `view_transform="Standard"`。（与 fashion-outfit-pilot 暖光场景相反：那边 AgX 下要加灯，白底测量场景必须 Standard。）
2. **灯光过曝**：area 灯 800W 把灰球洗到 >235，球从 mask 里消失（面积 6.7% vs 原 46%）。Key 220 / Fill 80 足够。
3. **sensor_fit AUTO**：36mm 落在长边（竖屏=高），vfov=2*atan(18/50)，vis_h=0.72*dist。按宽算会差 1.8 倍。
4. **球轮廓膨胀**：屏幕上球径 ≈ 2r/cos(asin(r/d)) ≈ 1.02-1.04 倍，人球比标定要除回这个系数。
5. **人物必须有脖子**：头身断开会让连通块测量只量到躯干，低估一半。
6. **脚部沉入 0.05r**：0.10r 视觉判「埋进球里」，0（悬空）测量归零。脚加方块、人物前移 0.3r 踩到顶前面而非远侧轮廓。
7. **朝向可读性**：灰模圆柱躯干看不出朝向 → 宽扁盒躯干 + 鼻标 + 脚方块；yaw -65° 朝画面左、走步相位 phase0=π/2 让首帧即最大跨步。
8. **表面特征分球种**：棒球/网球=近水平缝线环（tilt ~30°）横跨顶面；保龄球=顶面三指孔；高尔夫=凹坑点阵。素球看不出微俯和自转。
9. **漂浮元素**：右缘微缩人偶 dx≈1.02r（部分入画被裁切，像原片），z 高于球顶避免贴球；dx 1.25 会整个出画。
10. **转场三机制**（原片实测）：球放大显现（无硬切）/ 横向擦除 ~0.25s / 旋转旋落 ~0.4s。用 SceneGrp 空物体整体 keyframe，别逐物体做。

## 视觉验收纪律

- 视觉估数只作参考，与 mask 数值冲突时**信数值**；「脚埋入/朝向/转场可见性」定性项信视觉并记录到 analysis_log。
- 对比图必须大尺寸单帧（480x864 每侧），小格拼图会看错比例。
- 每轮验收给明确通过/不通过清单，不通过项转成下一轮参数修正，禁止无测量依据的「再调调」。

## 与 blender 伞形技能的关系

blender/skills 下的 reference-analysis-validator / reference-look-calibration 是**静态图** IoU/SSIM/色彩校验；本 playbook 是**视频时间线** mask 量化 + 白模闭环 + 记录/自检硬规则，互补不重复。白模渲染坑（AgX/灯光/FOV）两边共享。

## 资产与可移植性

- 脚本随技能入库：`scripts/measure_original.py`、`measure_final.py`、`angle_pairs.py`、`check_floater.py`、`selfcheck_wm.py`、`whitemodel_scenes_v2.py`。路径经环境变量注入（DESKTOP_AGENT_ROOT / WM_WORKSPACE / WM_SOURCE_VIDEO / argv），无盘符硬编码。
- 运行产物不入库：白模 output/videos/whitemodel_v2/wm2_*.mp4、shoot_spec.json（measured_final 段为权威）、analysis_log.json、verify/selfcheck_report.json + selfcheck_lr_*/selfcheck_tb_* 对比图。
- Blender：`<Blender安装目录>\blender.exe（4.2+）`，`blender -b -P scripts/whitemodel_scenes_v2.py -- <out_dir>`。

## 恢复点（原会话）

生成已暂停（用户指令）。白模自检 overall=PASS。恢复时：用终版白模替换旧参考 → H3 r2v 六段（MOSS 图锁造型，提示词纯正面描述、零否定词）→ 轮询下载 → ffmpeg 拼接 + 原片 BGM。
