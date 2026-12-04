# GPU 加速渲染与硬编选型（2026-12-03 本机实测）

> 本篇裁决「渲染+合成慢怎么办」。**先探活再选路，禁止只看编码器列表就断言可用。** 本机快照：Intel Arc Graphics（无 NVIDIA），系统 ffmpeg QSV 硬编可用，Remotion 内置 ffmpeg 仅 NVENC。

## 一、探活三步（每次新机器/新会话必做）

1. **查 GPU**：`Get-CimInstance Win32_VideoController | Select Name,DriverVersion`（nvidia-smi 可能不在 PATH，别依赖）。
2. **冒烟实测硬编**（编码器列表里有 ≠ 能用）：
   ```
   ffmpeg -y -v error -f lavfi -i testsrc2=size=1920x1080:rate=30:duration=3 -c:v h264_nvenc -preset p4 -cq 20 smoke_nv.mp4
   ffmpeg -y -v error -f lavfi -i testsrc2=size=1920x1080:rate=30:duration=3 -c:v h264_qsv -global_quality 20 smoke_qsv.mp4
   ```
   判定：输出文件 >10KB 才算可用。本机实证：nvenc 列在 `-encoders` 里但报 `Cannot load nvcuda.dll`（无 N 卡）；**QSV 实测通过**。
3. **查 Remotion 内置 ffmpeg 的硬编支持**：`--hardware-acceleration=if-possible` 试渲 90 帧（`--frames=0-89`），verbose 日志看 `Encoder: xxx, hardware accelerated: true` 与是否报错。

## 二、关键事实（v4.0.546 实测）

- Remotion CLI 有 `--hardware-acceleration disable|if-possible|required`（**默认 disable=纯 CPU x264**）与 `--gl`（Chromium 光栅化渲染器）。
- **Remotion 内置 ffmpeg 只编入了 NVENC**（h264_nvenc/hevc_nvenc），**没有 QSV/AMF**。Intel/AMD 机器上开 `if-possible` 会选中 nvenc 并**直接失败、不回退 CPU**（本机实证：`Could not open encoder before EOF`）。
- 因此：**NVIDIA 机器**才可给 Remotion 开 `--hardware-acceleration=if-possible`；**Intel/AMD 机器保持默认 CPU 编码**，GPU 用在别处（见下）。
- 代码渲染片的瓶颈通常在 **Chromium 逐帧截图（CPU/光栅化）**而非编码；`--gl=angle`（remotion.config.ts 已设）让光栅化走 GPU。先量瓶颈再优化，别盲目换编码器。

## 三、按 GPU 选路

| 机器 | Remotion 段渲染 | 最终合成/转码（系统 ffmpeg） |
|---|---|---|
| NVIDIA（nvcuda 冒烟通过） | `--hardware-acceleration=if-possible --gl=angle` | `-c:v h264_nvenc -preset p4 -cq 20` |
| Intel（QSV 冒烟通过，本机） | 默认 CPU x264 + `--gl=angle` + `--concurrency=8` | 需重编码的步骤用 `-c:v h264_qsv -global_quality 20`；concat `-c:v copy` 不涉及编码无需改 |
| AMD（AMF 冒烟通过） | 默认 CPU x264 | `-c:v h264_amf` |
| 无独显/冒烟全失败 | 全 CPU | 全 CPU（libx264） |

**Intel/AMD 想吃 GPU 编码的进阶路线**（编码确为瓶颈时）：Remotion 出**帧序列**（`--image-format=jpeg --sequence` 或 image-sequence-pattern），再用系统 ffmpeg `-framerate 30 -i frames/%05d.jpeg -c:v h264_qsv` 硬编合成。代价是磁盘 I/O 与两步管线；本项目实测瓶颈在截图不在编码，**默认不走**，先测再定。

## 四、比换编码器更有效的提速（已实证）

1. `--concurrency=8`（按 CPU 核数调）+ `--image-format=jpeg`（比 png 快）。
2. **视觉复杂度直接决定渲染速度**：四大风简洁视觉 ~10s 视频/秒，Vox 多层质感 ~5.5s 视频/秒（同机同并发）。
3. 分段渲染 + 断点续传（已存在段跳过），修复只重渲受影响段。
4. 前台逐段跑；**Start-Process 后台会被 Bash 预算 kill 连带杀掉**（bible-codes 与本项目双实证）。
5. 封装音画差 >0.05s：`-af apad -t <视频精确时长>`（`-shortest` 会截短反而超差）。

## 五、纪律

- 探活结果写进当次 brief/工程笔记（GPU 型号+冒烟结论+日期），下次同机可复用但跨机器必重探。
- 硬编失败立即回退 CPU 并记录，不在错误编码器上硬撞。
- 画质验收不变：硬编样片也要过抽帧目检与音画差 QA，速度不豁免质量门。