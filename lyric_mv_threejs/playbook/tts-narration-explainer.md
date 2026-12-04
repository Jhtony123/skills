---
title: TTS 口播 + three.js 方案讲解视频（v1 管线 + v2 Vox 风重制实证）
tags: [tts, 口播, 方案讲解, threejs, cosyvoice, 16x9]
updated: 2026-11-23T08:54:32Z
---

# TTS 口播方案讲解视频（v1 实证 2026-11-23 + v2 Vox 风重制同日）

与歌词 MV 的差异：**无歌曲/拍网格**，音频来自 TTS 分段合成；场景做成**纯函数式**（位置=f(t)），天然确定性。

## 创作指导（v2 起必读）
先读伞状技能包 `explainer-video-studio`（skills/user/）：vox-explainer 评审硬门 + 动画十二原则 + remotion 工程规范。v1 被判「质量较差」根因：简单几何体直线平移、无质感层、无配乐、开场平淡、全片平滑缓动无性格。**规格全绿≠好看**——目检必须带审美问题清单（冲击力/质感/压字/断词），不只查裁切。

## 流水线
1. 文案分段（每段 15~25s）→ `bl speech synthesize --text-file … --model cosyvoice-v3-flash --voice longxiaochun_v3 --format wav --sample-rate 24000`。**403 Endpoint.AccessDenied**：同一 Bash 内先 `Remove-Item Env:DASHSCOPE_API_KEY; Remove-Item Env:DASHSCOPE_BASE_URL` 再 bl（设置注入 Key 走 maas 网关不支持语音）。
2. wave+numpy 段间 0.45s 静音拼接；faster-whisper small（vad_filter=False, word_timestamps, initial_prompt 带业务词）→ difflib 对齐已知文案（93%+），缺口插值记 uncertain。
3. **配乐必做**（vox 硬门）：numpy 合成低音床+每镜头 thump/tick+结尾大调扬起+关键词轻音；口播 0.92 压顶，soft limiter。见 scripts/build_score.py。
4. three.js vendor 从 npmmirror 直下；中文用系统微软雅黑 canvas 纹理。Vox 质感：tornCard 撕边多边形+纸纹噪点+网点角饰+drop shadow；全屏后期=vignette+halftone+边缘色散+8 张预烘焙 grain 按帧号循环（确定性）。动效=step12 量化（on twos）+sBackOut 顿挫弹入+预备反向。
5. 预览服务器 `mv_server.py <port> <绝对root>`（PTY；terminal cwd 不在工作区）。
6. playwright run-code 必须 `async page => {}` 格式。质量门：字幕墨迹+3D 文字投影出框；入场动画物体 userData.exempt；相机推近会顶出大字标题→拉远 z。
7. **字幕 CJK 禁词间空格**：v1 词组间加空格把「月底」「财务」物理切断，目检判必修。sep 必须为 0，靠高亮块区分词。
8. **导出连接会周期性断**（fetch Failed to fetch 成批出现）：恢复三步=查 /export-info 磁盘帧数→重载页面→从磁盘帧数续传（export 脚本已内置）；尾段缺口用 check_frames.py 扫 missing→mv_export_fill.js 定点补导。**页面状态 i 可能虚走，磁盘帧数才是真值**。
9. /mux 合成；ffprobe 验音画差<0.05s；抽帧 multimodal_upload 审美目检；修复后**对此前缺陷时刻真值复核**再交付。

## 产物
output/files/recon_video/{mv,mv2}；成片 output/videos/。v2 最终=recon_workbench_vox_v2_final.mp4（81MB，颗粒纹理高码率）。
