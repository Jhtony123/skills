# Desktop 本地管线（实证：recon-workbench 2分02秒成片，2026-11-23）

零外部付费 API 的口播讲解视频落地路线。与 Remotion 等价：**一切画面 = f(帧号)**，确定性逐帧导出。

## 管线八步

1. **文案分段**（每段 15~25s，一行一镜头）→ 事实清单先行（vox 纪律）。
2. **TTS**：`bl speech synthesize --text-file … --model cosyvoice-v3-flash --voice longxiaochun_v3 --format wav --sample-rate 24000`。
   - 403 Endpoint.AccessDenied：设置注入的 DASHSCOPE_API_KEY 走 maas 专属网关不支持语音；同一 Bash 内先 `Remove-Item Env:DASHSCOPE_API_KEY; Remove-Item Env:DASHSCOPE_BASE_URL` 再 `bl …` 改用本机 CLI 配置凭据。
3. **拼接+词级对齐**：wave+numpy 段间 0.45s 静音 → narration.wav；faster-whisper small（vad_filter=False, word_timestamps=True, initial_prompt 带业务词）→ difflib.SequenceMatcher 对齐 ASR 字符流到已知文案（93%+ 命中），缺口插值记 uncertain。字幕行按标点 ≤20 字，词=2~3 字组。
4. **渲染工程**：three.js vendor 从 npmmirror 直下（先建目录）；中文用系统 Microsoft YaHei 画 canvas 纹理。**场景纯函数式**（位置=f(t)）天然确定性，无需积分器重播种。
5. **预览服务器**：复用 lyric_mv_threejs 的 `assets/mv_server.py <port> <绝对root>`（PTY 承载；terminal 默认 cwd 不在工作区，root 必须绝对路径）。该技能若被卸载，等价兜底=任意静态文件 HTTP 服务器（`python -m http.server <port> --directory <绝对root>` 亦可）。
6. **冒烟+质量门**：playwright run-code 脚本必须 `async page => {…}` 格式。质量门测字幕墨迹边界+3D 文字投影出框；字幕相邻行窗口按间隙中点收敛；运镜离画物体提前 opacity 淡出或 userData.exempt。
7. **逐帧导出**：轻量场景 1080p ~4ms/帧，瓶颈在 PNG 编码+POST（~8 帧/s）。分块 400 帧/次，状态存 window.__exp，续传前先查状态，**绝不中途重载页面**。
8. **合成+验收**：/mux ffmpeg 合成；ffprobe 验音画差 <0.05s；**逐镜头**抽帧 multimodal_upload 真值目检（带审美问题清单，不只查裁切）。

## v2 质量升级要点（对照硬评审门）

- **质感层**：纸纹/网点/颗粒/暗角/边缘色散用 canvas 噪声纹理+全屏后期 quad 实现，至少两种。
- **纵深运动**：卡片/物体走弧线+Z 轴推拉+视差背景层，禁直线平移。
- **动效性格**：商务风=弹性 overshoot（120-150%）+预备 2-4 帧反向+跟随滞后 4-8 帧+stagger 0.1s；或 Vox=stepped on twos（24fps 每姿态持 2 帧）。全片一致。
- **声音设计**：代码合成配乐（WebAudio 离线渲染或 numpy 合成 wav）：低音床+每镜头一击+结尾扬起；口播响度压过配乐（配乐 -18~-24 LUFS 相对口播）。
- **开场**：大问题大字 kinetic statement，5 秒内第一个惊喜。
- **镜头类型**：kinetic statement / paper cards / before-after / label call-out / counter / grid 六种混搭，每段口播配得上一种。

## 产物结构

output/files/<project>/{tts_text,tts_audio,mv/{js,data,audio,vendor,frames,export},verify}；成片 output/videos/。