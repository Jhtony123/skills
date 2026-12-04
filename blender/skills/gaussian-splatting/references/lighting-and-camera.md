# 影棚脚本参数与内部机制（studio_shots.py / render_studio.py）

原版 CC0 脚本在 `../assets/`。本文是参数全表 + 代码机制速查，调参前读。

## studio_shots.py（建场：生成可编辑 .blend）

前提：打开的 .blend 里有**已校正朝向和底面**的原生 GAUSSIAN_SPLAT 产品；Blender 必须 5.3。

| 参数 | 默认 | 合法范围 | 说明 |
|---|---|---|---|
| `--output` | 必填 | `.blend` 后缀，路径不得已存在 | 新工程输出（含同名 .json 元数据） |
| `--shot` | 全部四种 | softbox/halo/orbit/scan，可重复 | 每种生成一个独立场景，场景下拉框切换 |
| `--product` | 自动 | 完整对象名 | 源场景多个高斯时指定唯一产品 |
| `--size` | 1920x1080 | 320–3840 且偶数 | 渲染分辨率 |
| `--duration` | 3.0 | 1.5–12 秒 | 每镜时长；帧数 = duration×24 |
| `--samples` | 40 | 1–512 | Cycles 采样（自适应阈值 .045） |
| `--threads` | 2 | 1–16 | CPU 线程（共享电脑保持 2） |
| `--front-deg` | 0 | 任意浮点 | 源工程正面方位角：-Y 为 0°，向 +X 为正 |
| `--max-arc` | 29 | 0–45° | 每侧允许摆幅；初次用 12–22° |
| `--max-elevation` | 18 | 3–27° | 高机位上限（负仰角最低 -7°） |
| `--detail-height` | .69 | .30–.90 | 特写目标高度（产品基底到顶部 0–1） |
| `--contact-offset` | .001 | abs ≤ .1 | 展台接触垂直微调（归一化舞台单位） |

### 内部机制要点

- `fit_capture()`：读点云 position（foreach_get→numpy），按 opacity 29 分位过滤散点，
  取 0.35/99.65 分位包围盒 → 归一化缩放 `1/max(h, w*.69, d*.83)`，落到 BASE=0.29 展台上。
  **不改几何**（geometry_changed=False），只摆 pose。
- `cloud_material()`：Attribute("radiance") → Emission ∥ Diffuse(rough .45) → Mix。
  各 shot 初始混合量：softbox .33 / halo .72 / orbit .40 / scan .54。
  halo 与 scan 对 Mix fac 打关键帧（halo: .065→.96 渐入；scan: .49→.80）。
- `camera()`：相机 keys 十元组 `(t, az, el, focal, fill, aim_h, focus_h, foreground, fstop, roll)`；
  距离由焦距/画幅占比反推，DOF 焦点绑空物体独立打关键帧；orbit 末段 focal 41→58 实现 dolly-zoom。
- 每 shot 场景独立：Cycles + AgX (Medium High Contrast) + 降噪 + persistent data；
  halo 加 Fog Glow 合成（strength .17 / threshold 1.45）。
- 建场会**删除原有场景**只留所选 shot 场景，并 orphans_purge——务必输出到新路径保留原工程。
- 时间线标记：halo「Full front light」@74%；scan「Scan and pull focus to hero」@50%。

## render_studio.py（渲染：不改工程）

| 参数 | 说明 |
|---|---|
| `--out` | 输出目录（每 shot 子目录，不得已存在） |
| `--shot` | 空格分隔多个：`--shot halo scan` |
| `--proof` | 只渲 start(5%)/mid(50%)/end(95%) 三帧 |
| `--light-check` | proof 时追加 49% 帧的 light-on/light-off 对照（halo 切 `Reveal \|*` 灯，scan 切 `Scanner \|*` 灯） |
| `--percent` | 分辨率百分比；proof 默认 50，整段默认 100 |
| `--samples` | 覆盖采样 |
| `--backend` | auto/CPU/OPTIX/METAL/CUDA/HIP/ONEAPI（auto 按序探测，无 GPU 回退 CPU） |
| `--no-persistent` | 显存紧张时逐帧释放缓存 |
| `--threads` | 默认 2 |

- 整段渲染后校验每帧 PNG 存在且非空，缺帧直接 raise。
- 每次输出 `render.json`：blender 版本/引擎/backend/设备/采样/帧区间/实际宽高/fps。

## 逐帧验收清单（来自原指南）

1. 首轮输出开场/中段/终点三帧：正在拍有意义的特征？视野内无缺面悬浮？主要信息清晰？
2. 做一次看得见的修正：机位抖动/边缘散点 → 压角域与最近景别；窄光过曝 → 减条灯功率；
   金属彩光盖字 → 减弱色灯补中性白光。复看问题帧再渲整段。
3. 前景背景随相机运动有视差；逐帧看 0.5s 局部：移动方向连贯、光圈稳定、高光与主运动同步、末段有剪辑停留点。
4. ffprobe 核尺寸/帧率/帧数（2 秒 24fps = 48 帧）；ffmpeg `-xerror -f null -` 全段解码。
5. 交付附同机位同曝光开关灯对照 ≥1 组；写明识别面、灯位、视觉发现、修过的一个参数。

## 本机执行注意（Desktop sidecar）

- **`-P` 替代 `--python`**：sidecar 会把 `--python` token 误改写为宿主 Python 路径。
  `--python-exit-code 37` 不含 python token，可保留。
- 传脚本参数用 `--` 分隔：`blender.exe -b --disable-autoexec src.blend -P script.py -- --shot halo ...`
- 长渲染走 CLI 不走 MCP（MCP socket 会超时）；print 只用 ASCII。
- PowerShell 变量示例：`$BLENDER_EXE = "D:\Blender\blender-5.3.x-windows-x64\blender.exe"`（安装后填实际路径）。