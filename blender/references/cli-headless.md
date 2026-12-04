# 无头 CLI 通道（默认，高可用）

本机 Blender：`D:\Blender\blender-5.3.0-windows-x64\blender.exe`（5.3.0；4.5.14 已卸载。PATH 若仍指旧目录需更新）。
CLI 契约：`cli_contract.yaml`（resolve.kind=path）——Bash 中 `blender …` 会解析到绝对路径。

## 基本调用

```powershell
# 空场景跑脚本（推荐 --factory-startup 避免用户插件干扰）
blender --background --factory-startup -P D:\path\to\scene.py

# 打开既有 .blend 再跑脚本
blender --background D:\path\scene.blend -P D:\path\render.py

# 传参给脚本（-- 之后为脚本 argv）
blender -b --factory-startup -P D:\path\render.py -- --frames 240 --out D:\out
```

**铁律：必须用 `-P`，禁止 `--python`。** Desktop sidecar 的 python token 替换正则会把 `--python` 误改写为宿主解释器路径（`--D:\…\python.exe`），Blender 报 `unknown argument` / `Cannot read file`；`--python=绝对路径` 同样被改写。`-P` 是等价短参且不被改写。

## 推荐封装

用 `scripts/blender_headless.py`（技能内）包一层，规避 Bash 一行式引号地狱，并统一收集 stdout/stderr + 退出码：

```python
# run_py 直接调用（示例）
from scripts_path import blender_headless  # 或 Read 后参考其用法
# 等价：
# blender -b --factory-startup -P <scene.py> [-- <extra args>]
```

脚本约定：
- bpy 脚本内 `print()` 只用 ASCII（`[OK] scene built` / `WARN: no camera`），中文可能触发 Windows 控制台编码假失败。
- 渲染输出走绝对路径 `scene.render.filepath = r"D:\...\output\images\frame_"`。
- 脚本末尾 `print("[OK] DONE")` 作为成功哨兵，外层用它判定成功而非仅退出码。

## 渲染性能基准（本机实测，2026-10）

| 场景 | 引擎 | 参数 | 结果 |
|------|------|------|------|
| 10 秒 / 240 帧动画 | EEVEE Next | 32 采样 | 8.3 分钟 |
| 同场景 | Cycles | — | 显著更慢（数倍） |

结论：
- **动画、预览、风格化 → EEVEE Next**；**静帧写真、玻璃/焦散/SSS → Cycles**。
- 长渲染一律走 CLI，**不要**走 MCP（socket 执行会超时/挂死）。
- 先做 1 帧基准测试再决定全量参数：`blender -b -P bench.py -- --frame 1`。

## 常见 4.5 API 坑（历史踩坑汇总）

| 坑 | 正确做法 |
|----|----------|
| `--python` 被 sidecar 改写 | 用 `-P` |
| Filmic `look` 枚举变更 | 用 View Transform 名称（`Standard`/`AgX`/`Filmic`），别写旧 look 值 |
| `ShaderNodeTree` 无 `outputs` | 节点树用 `nodes`/`links`，`outputs` 只存在于 node 对象 |
| `cylinder` 无 `radius1/radius2` | 只有 `radius` + `depth`；锥台需建后编辑顶点 |
| ColorRamp 索引越界 | 先 `element.add()` 加够数量再按索引赋值 |
| 对象已被移出集合导致 unlink 失败 | 先判断 `obj.name in col.objects` 或用 `try/except` |
| MCP 渲染超时 | 改无头 CLI |

更多细节见 `../skills/text-to-blender/references/blender-version-compat.md`。

## 交付约定

- 图片 → `output/images/`，视频 → `output/videos/`，.blend/模型 → `output/files/`。
- 完成后 `share_deliverable` 或 `register_deliverable` 注册，勿只留 workspace 路径。
