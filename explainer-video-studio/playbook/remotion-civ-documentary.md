---
title: 长视频科普纪录片全管线避坑手册（文明九级 + 地球未解之谜 v1→v2 实证）
tags: [remotion, 口播, 科普, 纪录片, TTS对齐, 分段, 避坑, RunningHub, 按句配图, 交叉淡化]
updated: 2026-11-28T09:13:25Z
---

# 长视频科普纪录片全管线避坑手册

实证一：《文明九级》v1→v5（2026-11-24）。8集×~1分钟、1080p30、逐句TTS实测对齐、合成配乐。
实证二：《地球未解之谜》v1→v2（2026-11-25）。10分钟目标、7段91句、实测567s=9分27秒、千问3.0-Pro出图79张。v2按用户反馈重做画面连续性。

> ⚠️ 数值基线更新（2026-11-28）：本篇 §2 的语速/句间隙/段间隙与 §4 的交叉淡化数值为当时实录，**已被后室成片用户反馈修订**——新基线（语速 +0%~+8%、句间隙 0.4-0.5s、段间隙 1.5-2.0s、淡化 0.6-0.8s+预加载）以 playbook `video-route-local-h3` §复盘为准。出图引擎默认已改本机 MOSS（见 `image-route-local-comfyui`），千问降为备选。

## 0. 需求对齐（先问再做）
- 必问：观众年龄/口味、时长、是否分集/分段。
- 每轮大改先改脚本给用户过目（HITL）再动资产；重资产尽量复用。
- 事实清单先行（facts.md）：每个数字/名称带来源；「已证实/主流解释/仍存争议」三档徽标。
- 候选清单 Canvas 表格 + present_structured_options 多轮收敛选题；用户会追加题材，每轮追加后重新联网核实；网传热点先核真伪，编造内容标[禁用]。
- 存疑数值复核后用模糊表述（「约3600年前」）。

## 1. 插图生成
- RunningHub CN 合规下线名单持续扩大（Nano Banana Pro、Dola-Seedream-5.5，错误码40310）。先出1张测试图验证通路再批量。
- 国内可用：千问3.0-Pro（size=2048*1152，0.45元/张，seed复现，promptExtend=false）。`rh --json model run -e <endpoint> -p <prompt> --param size=2048*1152 --param seed=N -o out.png`。
- 并发≤3+退避重试；统一 style_suffix；提示词全英文、禁图内文字。
- **v2核心教训：每句口播配专属插图**。多句共用一张图+句内重置运镜=用户观感「抖动/画面不连续」。按句设计提示词（一句一场景），批量脚本缓存跳过已有文件。
- 文物类显式写结构约束（纵目面具 BOTH eyes identical cylindrical tubes symmetric；神树 full-body on pedestal nothing cropped）。
- **高频FAIL模式与修法**（v2实测5类）：a)古代数字刻痕像现代字母→提示词限定 only dots and bars no letters；b)人群混入石像质感→all figures real humans no statues；c)期刊/书籍封面乱码→completely blank cover only embossed pattern；d)split mood 提示词产生黑色分割线→single continuous scene without split screen；e)手机/电脑屏幕UI文字顽固残留（失焦/背对镜头两版都FAIL）→**彻底换构图**：抽象点阵地图+涟漪扩散，无设备无屏幕。
- 逐批 multimodal_upload 质检（≤8张/次），prompt先声明文物纹理属设计内；FAIL改提示词+换seed重出，Delete旧文件跑缓存脚本只补缺。

## 2. TTS 与音画对齐（SSOT）
- 逐句合成≤40字；句间0.22s段间0.7s（**历史数值，新基线见顶部⚠️**）；字幕窗口=实测wav时长零估算。
- 深空男声 cosyvoice-v3-flash longtian_v3 --rate 0.85 --pitch 0.95。
- bl 输出 wav 是流式占位头（RIFF size=0x7FFFFFBF），wave.getnframes()误读10亿帧。修法：按文件真实大小重写RIFF/data头，时长=(filesize-44)/(SR*2)。
- 改文案必须删旧wav重录（cached跳过）。时长不足按既有事实扩写句，不引入新事实。

## 3. 配乐（numpy合成）
- Am-F-C-G垫15s轮换+41Hz脉冲+arp+段首thump+终段lift；配乐0.42口播0.97，soft limiter≤0.98。

## 4. Remotion 工程
- 手写 package.json（remotion 4.0.546+react 19），npmmirror安装~28s。
- 每段一个Composition+EM-FULL Series总览；场景纯f(frame)。
- **BG运镜SSOT（v2修复）**：zoom/pan 必须是**全段全局时间的函数**（zoom=1.05+0.11*t/total，pan=sin曲线），绝不按句内local时间计算——否则每换句缩放跳回起点=抖动。换图只做opacity交叉淡化，前图垫底、新图fade in，两层共用同一camera transform。**注意（后室复盘）：单层fade-in+新图边界帧才mount会闪黑，图片须预加载/常驻挂载+双向淡化**，详见 video-route-local-h3 §复盘A。
- Overlay内联徽标用inline-block，禁绝对定位Badge嵌内容流（会飞到右上遮挡数字）。
- 工程副本-Force刷新：video/public/{img,audio}+src/data/timeline.json。

## 5. 渲染与预算
- 多段连渲一条Bash必超600s软预算被kill。正确：逐段循环脚本+日志后台跑，主脑轮询；已完成段按大小>1MB跳过（幂等）。**注意脚本段列表别漏S0**（v2漏了单独补渲）。后台批产可靠方案见 video-route-local-h3（Bash直接Start-Process立即返回；node直调remotion-cli.js）。
- 先 remotion still 抽帧质检再全量。全片交付 ffmpeg concat -c copy（秒级）。
- 重做版本：旧成片 Move-Item 到 v1_backup 再重渲，保留到新版验收。

## 6. QA 目检
- prompt先声明两类误判：底部白字是设计内字幕；按口播进度入场的元素抽帧早缺失属正常。
- **第三类误判（v2新增）：验证「按句换图」必须先从timeline查句子实际起始帧，抽真正跨边界的帧**；同句内两帧同图是正确行为，别误判FAIL。
- ffprobe逐段音画差<0.02s；全片每段抽1帧终检；share全片+分段。

## 7. 复用资产（地球未解之谜；锚定 workspace cc9812b469e44f9dbd90077e949870d7，取用前先 Test-Path）
- ✔ 仍在（2026-11-30 核实）：`data/workspaces/cc9812b4…/scripts/` 下 earth_data.py（91句+按句图映射+overlay）/ gen_images_earth_v2.py（58张按句图）/ gen_tts_earth.py（wav头修复）/ build_audio_earth.py / render_rest.ps1。
- ✘ 已丢失（同次核实）：video/src/{fx,captions,scenes,index}.jsx、output/files/earth-mysteries/{facts,script,timeline}、成片 EM-*.mp4。**BG 连续运镜+交叉淡化的方法论已在正文 §3/§4，不依赖丢失文件即可重建**；会话工作区随时可能被清理，勿把这些路径当永久资产。
- 配套：本包 playbook remotion-longvideo-pitfalls（Remotion 工程侧速查）。
