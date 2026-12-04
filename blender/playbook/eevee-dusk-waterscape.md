---
title: EEVEE Next 黄昏水景生产流程与 4.5 坑表
tags: [blender, eevee-next, raytracing, water-reflection, camera, animation, ffmpeg, 4.5]
updated: 2026-10-08T10:28:31Z
---

# EEVEE Next 黄昏水景（湖+塔+倒影）生产流程

适用：程序化建湖景/水景 → 静帧验收 → 相机动画 → 分段渲染 → ffmpeg 成片。
参考实现：`scripts/westlake_build_v2.py` + `westlake_expo_sweep.py` + `westlake_anim_v13.py`（workspace cc9812b4…）。

## 流程（严格按序，每步都要数值验收）

1. **建场脚本**存 `.blend`（不要只在内存里建），静帧 `hero.png` + 顶视 `wire.png` 一起出。
2. **曝光扫参**：低分辨率（640×360 / 16 samples）跑 6~8 组配置，打印 `mean/p50/p90/clip/dead/sky_std/water`，用打分函数自动选最优 → 写回 `.blend`。**禁止肉眼猜曝光**。
3. **像素射线定位穿帮**：从可疑像素反算射线 `ray_cast` 全场景，拿到真实对象名，再决定删谁。
4. **动画脚本**：相机轨道加"净空带自检"（半径下限>岛、上限<树环，高度下限），越界直接 `raise SystemExit`。
5. **预览门槛**：先渲 5 帧（1/60/120/180/240）跑 `pixel_gate`（clip/dark/tower_col/water/sky_std），PASS 才渲全片。
6. **分段渲染**：`-- --frames a b` 每段 ≤90 帧（约 4 分钟），规避 Bash 600s 预算；每段结束校验帧数。
7. **ffmpeg 合成** → `ffprobe` 校验 → **抽帧做数值 MAD 对比**证明镜头在动。

## Blender 4.5 EEVEE Next 坑表（全部实测踩过）

| 坑 | 正确做法 |
|----|----------|
| **水面完全没有倒影** | `scene.eevee.use_raytracing = False` 是默认值！必须设 `True` + `ray_tracing_method='SCREEN'`。4.5 **已无** `use_ssr` / `use_bloom` / `use_ssr_halfres`，`hasattr` 会静默跳过 → 以为开了其实没开 |
| 相机朝向完全反了（主体不入画） | **禁止**手写 `atan2` 欧拉角公式；用 `(target-loc).to_track_quat('-Z','Y').to_euler()`。自检 `fwd.dot(want_dir) > 0.98`，否则 fatal |
| 设完 `rotation_euler` 读到 `fwd=[0,0,-1]` | `matrix_world` 未刷新 → 必须先 `bpy.context.view_layer.update()` 再读 |
| Nishita 天空整幅死白（mean=0.99） | 天空输出物理 HDR（万级 nits），AgX 下压不住。在 Sky→World Output 间插 `MixRGB(MULTIPLY)` 闸门，闸门值靠扫参定（本例 0.050） |
| `view_transform='Filmic'` + `look` 枚举 | 4.5 用 `AgX`；`look` 旧值会 TypeError。**`view_settings` 没有 `use_curve` 属性** |
| AREA 补光把场景洗白 | 300m 外面光 `energy=90000` → 死白。黄昏补光 1000~2000 量级 |
| 合成器暗角被误读成"穿帮几何体" | `EllipseMask` 在画面角部形成亮度接缝，视觉评审会报"灰白圆弧穿帮物"。`ray_cast` 命中的是水面 → 证明是遮罩不是几何。直接移除暗角 |
| 远山呈"悬浮伞状" | 锥体 `depth=2h` 时 `location.z` 必须算好：只沉水下 ~12%，且 `rad ≤ dist*0.55`，否则水下侧壁穿过湖面露出锥面 |
| `CompositorNodeMix` undefined | 4.5 叫 `CompositorNodeMixRGB`（Mix(Legacy)）。用候选名循环 + 按 `socket.type` 接线，不写死索引 |
| `ShaderNodeBlur.size_x` / `EllipseMask.width` | 只接受 **int**，传 float 报 TypeError |
| `sorted(bpy.data.objects 过滤结果)` | Object 不可比较 → `sorted(..., key=lambda o: o.name)` |
| `light.data.energy.keyframe_insert(...)` | float 无此方法 → `light.data.keyframe_insert("energy", frame=f)` |
| `primitive_cone_add(radius2=...)` 存在，但 `cylinder` 无 `radius1/radius2` | 锥台用 cone；圆柱只有 `radius`+`depth` |
| `primitive_cylinder_add` 后想改顶点 | 需 `bmesh.from_edit_mesh` + `bmesh.update_edit_mesh`，改完 `mode_set('OBJECT')` |

## ffmpeg / 验收坑

- **抽帧命令写两个 `-i`** → 第二次 `-ss` 作用于第二个输入但输出被首个覆盖，两帧 `sha12` 相同 → 误判"视频是静帧"。要**分三次独立调用** `-ss t -i mp4 -frames:v 1 out`。
- `-vf "select='eq(n\,12)'"` 在 PowerShell 下转义失效（无输出）。改用 `-ss` 时间定位。
- 镜头是否在动，用 **MAD（平均绝对差）** 判定：源帧相邻段 MAD 应递增（本例 0.033→0.173），MP4 抽帧 vs 源帧 MAD<0.03 说明编码保真。

## 性能基线（本机 Blender 4.5.14 / EEVEE Next / 1280×720 / 64 samples + raytracing）

约 **2.6 秒/帧**，240 帧 ≈ 10.4 分钟（分 3 段跑）。开 raytracing 后比纯 SSR 慢但倒影正确，值得。
