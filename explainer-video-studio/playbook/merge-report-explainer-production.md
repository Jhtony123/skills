---
title: 合并报表教学片制片实证（v1→v4：四大风→极光浅蓝、无拖音播音、11组分录实战深度案例）
tags: [教学视频, 财务, remotion, 纯代码动效, qwen-tts, 分段渲染, 抽帧QA, 实证基线]
updated: 2026-12-03T09:04:00Z
---

# 合并报表教学片制片实证（2026-12-03，v1→v4 四轮用户反馈全记录）

会话工作区 cc9812b469e44f9dbd90077e949870d7；终版 output/videos/合并报表_v4.mp4（13.29min，1080p30，37镜头，11组工作底稿分录，QA 全 PASS，音画差 0.005s）。
管线：brief 对齐（选项卡）→ CAS33/20/2 准则原文双源调研 + 应用指南汇编2024完整例题分录提取 → facts 全链程序验算 → 写稿 → 分镜+风格样帧 HITL → 晓晓 TTS → numpy 拼轨/BGM/RMS 混音 → Remotion 纯代码动效分段渲染 → 抽帧目检修复。

## 四轮用户反馈链（教学/财务题材通用教训）
- v1（Vox纸感+Ethan男声 atempo0.85）→「视觉简陋土气；换利落女声；字幕去底色」
- v2（四大风+Cherry女声，仍 atempo0.85）→「TTS 有拖音，不是正式讲解」
- v3（四大风+晓晓播音原生+8%）→「专业深度不够、没有分录案例；视觉还是老旧，要浅蓝国际潮流」
- **v4（极光浅蓝+晓晓播音+11组分录实战案例）→ 交付**

### 教训 1：atempo 时间拉伸=拖音元凶
为压语速对 TTS 做 ffmpeg atempo<1 拉伸会拉长韵母尾音，用户判「拖音不正式」。正确：引擎原生语速参数（edge-tts rate="+8%"）；不达标先砍文案。正式讲解首选 **edge-tts zh-CN-XiaoxiaoNeural +8%**（250-256字/分，播音级）。声线先 3 候选试音 HITL。

### 教训 2：专业深度=真实分录+全链验算（v4 核心升级）
- 「讲原理」不够，财务受众要**工作底稿分录逐笔上屏**：EntryCard 组件（借左贷右双栏、科目金额逐行入场、借贷平衡胶囊校验「借1,090=贷1,090 ✓」、卡片下「为什么」原理句、右上角准则条号+指南例题号）。
- **案例数字必须程序验算三关**：①每笔分录借贷平衡 ②归母净利交叉验证（两种算法一致）③NCI 连续性（期初+损益=期末）。v4 brief 初稿曾双重扣减（把逆流未实现预扣进权益法基数又在分摊分录再扣），验算抓出后修正：权益法基数=公允口径净利485（不含内部交易抵销），未实现由⑧⑨⑩单独处理——**指南口径，顺序不能乱**。
- 顺逆流对比差额要能分解（v4：Δ28=少数分走40−分摊净回12），初稿「80×20%−20×20%」口径错误被自检抓出。
- 深度案例结构：购买日公允调整+递延税→长投抵销（商誉/NCI）→年末折旧税转回→权益法→年末长投+投资收益抵销→内部存货+递延+少数分摊→顺流对比→往来坏账→瀑布兑现+勾稽。11组分录≈3200字≈13min。

### 教训 3：视觉选型走模板库+样帧 HITL（v4 极光浅蓝）
- 四大风（暖白+藏青+酒红+金）仍被用户判「老旧」；**浅蓝系国际潮流**才是该用户偏好。从 beautiful_html_templates 选 blue-professional/cobalt-grid 做冷调移植 + 自研极光浅蓝，**3 套同内容样帧**给用户挑（A冰蓝网格被判工程感 FAIL，B云白电蓝 PASS，C极光浅蓝最现代被选定）。
- **极光浅蓝设计系统**（v4 定稿）：背景 linear-gradient(150deg,#EAF3FF,#F6FAFF,#EDF0FF) + 三个 radial 光斑（蓝/青/靛，opacity 0.11-0.16）；毛玻璃卡 rgba(255,255,255,0.78)+backdropFilter blur(12px)+border rgba(255,255,255,0.9)+柔投影 0 24px 64px rgba(56,116,255,0.14)；色板 深墨蓝#0B1B3A/电蓝#3874FF/天青#0284C7(贷方)/cyan#22D3EE/indigo#818CF8/柔玫红#E0526E(水分)/琥珀#F5A623(商誉)；渐变饰条 GRAD=linear-gradient(90deg,#3874FF,#22D3EE,#818CF8) 用于顶部品牌线/标题下划线/平衡胶囊；圆角20/胶囊100；动效 easeOutCubic+≤3%微过冲。
- 样帧用 Remotion `still` 命令（--frame=150）秒级出图，比渲段快两个数量级；风格对比样帧=同一内容组件+Theme 数组切换。

### 教训 4：财务数字动画的精确性
- **Counter 滚动小数陷阱**：easeOut 中间值 toFixed(2) 会显示「1237.25」这类错误小数（目标1236.25），财务片零容忍。修法：滚动中只显示整数中间值，p>=1 才显示精确目标小数。
- **分录卡长科目名断字**：flex 列宽不足时「未分配利润—年末」「少数股东损益」强制换行断字。修法：科目名 whiteSpace:nowrap + 按可用宽度自适应字号 nameFs=min(fs, floor(avail/len)) + 备注列收窄固定180 + 金额列 flexShrink:0。
- 侧看模型对「平衡条未入场」会误报缺失——prompt 必须声明「动画未入场属正常」；断字/错误小数是真缺陷必报。

## 换声线/换风格不换稿的重渲技巧
- 换声：备份 shots_v1.json，Film 里 scale=(v1时长)/(vN时长) 缩放动画时钟，场景 ph() 零改动（v2/v3 实证）。
- **换稿+换风格（v4）**：直接重写场景文件（scenes_v4a-d），Film 直映新 shots.json，不再用时钟缩放；组件库（style/components/EntryCard）整体换装，场景只引用组件——设计系统集中在一处，换肤成本最低。
- 渲染脚本 GPU 探活自动化：nvenc_ok() 冒烟（320x240 1s testsrc2）→可用才加 --hardware-acceleration=if-possible；本机 Intel Arc 冒烟 FAIL 自动回退 CPU x264（gpu-render.md 纪律）。

## 实证数值
- edge-tts 晓晓+8%：v3 256字/分、v4 250字/分（184单元零失败，串行0.3s）；2000字→8.3min，3200字→13.3min。
- 间隙：comma 0.28 / sent 0.55+0.15 / para 1.8 / 冷开场4s / 尾部2.5s。
- 混音：BGM RMS=人声×0.28 + cumsum O(N) ducking（np.convolve 全长会超时被kill）。
- Remotion 4.0.546：tsconfig 必须手写；--muted 音轨后混；still 命令出样帧；极光毛玻璃 backdropFilter 渲染正常。
- 渲染速度：极光风 ~10-16s视频/秒（concurrency=8），13min 全片约 22min；分10段前台逐段（Start-Process 后台会被预算kill）。
- 封装：concat -c copy + 混音wav；尾差>0.05s 用 -af apad -t <视频时长>（-shortest 会截短反超差）。

## 抽帧 QA 纪律
- 37镜头分5批×≤8张侧看；每批 prompt 声明字幕/角标/动画未入场不算缺陷。
- 修复只重渲受影响段；换风格全片重渲后仍要全镜头目检（新布局新风险）。
- 财务片重点查：分录卡断字/小数精度/平衡条/瀑布标签与字幕间距/长科目名。

## 可复用资产（本工作区）
- scripts/：merge_tts_v4.py（晓晓+8%）/ merge_voice_samples_v3.py / merge_build_audio.py / merge_shots_v4.py（37镜头映射范式）/ merge_bgm_mix.py / merge_render.py（GPU探活+断点续传）/ merge_qa.py
- video/src/：style.ts（极光设计系统）/ components.tsx（毛玻璃组件库）/ EntryCard.tsx（分录卡+平衡校验+自适应字号）/ PreviewStyles.tsx（3风格样帧范式）/ scenes_v4a-d.tsx（37镜头）/ Film.tsx
- output/files/：facts_v4.md（全链验算SSOT）/ brief_v4 / 执行方案_v4 / storyboard_v4 / review_v4

## 调研路径备注
- casc.org.cn / mof.gov.cn / gov.cn urllib 直抓（UA伪装）；应用指南汇编2024镜像 docs.maoyanqing.com/accounting/ent/casg/33.html 含完整例题分录（例(3)(4)(6)(7)(8)(9)(11)(13)(15)(16)(17)(18)），grep 定位「借：股本」「抵销内部逆流交易」等关键词提取。
- bing SERP 用 playwright-mcp navigate+evaluate 抽 h2 a（urllib 拿不到 JS 渲染结果）。
