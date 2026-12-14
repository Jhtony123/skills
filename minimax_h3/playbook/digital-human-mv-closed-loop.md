---
title: 数字人 MV 完整闭环（歌曲→分镜表→首帧→H3视频→成片）
tags: [digital-human-mv, closed-loop, fashion_studio, dataTable, batchMultiLook, minimax-h3, comfyui, duration-overflow, lookIndex-mapping, ffmpeg-assemble]
platform: Desktop Agent + ext:fashion_studio + ComfyUI(Krea/MiniMax H3)
updated: 2026-09-15T15:09:04Z
---

# 数字人 MV 完整闭环

一次成功交付 22 镜 / 261.6 秒港风 City Pop MV（画布 id=9《霓虹未熄》）的可复用流程。
工具链：`ext:fashion_studio`（dataTable + batchLook + batchMultiLook + comfyui）+ ComfyUI（Krea 生图 / MiniMax H3 Ref2VA 生视频）+ ffmpeg。

## 闭环 8 步

| 步 | 动作 | 关键工具 |
|---|---|---|
| s1 | 建画布 + `dataTable` 分镜表节点 | `canvas_create` / `canvas_add_node(type=dataTable)` |
| s2 | 歌曲分析：时长 / BPM / 段落 / 歌词时间轴 | `multimodal_upload`(omni) 优于本地 ASR |
| s3 | 设计分镜，`table_insert_rows` 批量写行 | 列：镜号/时间轴/时长秒/段落/剧情画面/首帧提示词/视频提示词/音轨素材/首帧素材/视频素材 |
| s4 | 按分镜时间轴 ffmpeg 切音轨 → `insert_asset` 入库 → 写「音轨素材」列 | 每镜独立 mp3，命名 `mv_shotNN.mp3` |
| s5 | `batchLook` 注入全部首帧提示词（`looks[i]` 一行一条，加 `ShotNN:` 前缀），连 Krea comfyui 节点，**用户点生成** | `canvas_patch_node` |
| s6 | 回填「首帧素材」列 + 改名打标归档 + 目检 | `query_tasks` / `table_set_cells` / `update_asset` |
| s7 | `batchMultiLook` 注入 H3 六段式提示词，`lookRefAssetIds[i]="图id,音轨id"`、`lookRefKinds[i]="image,audio"` | `canvas_patch_node` |
| s8 | 用户点生成 → 回填「视频素材」列 → ffmpeg 裁剪拼接混音出成片 | `scripts/mv_assemble.py` |

## 铁律：产出物→镜号映射（踩过坑）

**ComfyUI 产出的文件名序号 ≠ 镜号。** 失败重跑的镜头不会补位——首轮 N 个成功任务按 look 顺序产出，重跑的两个追加在最后。

- ❌ 错：按 `..._00021_.png` 的序号当 Shot21
- ✅ 对：以 `query_tasks` 的 `output_asset_ids` + 任务创建时间，或素材 `ai_metadata.generation.lookIndex` 为准

视频产物自带 `lookIndex`（0-based）和 `nodeLabel: "Look N"`，最可靠。图像产物若无 lookIndex，用任务时序 + `selected` 范围推断，并**目检验证**（`multimodal_upload` 逐张比对构图）。

错配后果：首帧与提示词张冠李戴，视频阶段整批返工。修正时要同步三处：素材 title/tags、表格「首帧素材」列、视频节点 `lookRefAssetIds[i]`。

## 铁律：帧数栅格导致时长溢出（必须处理）

H3 工作流帧数公式 `max(5, round(sec*24)) + (5-(f%17))%17`，帧数须落在 **17 的倍数栅格**：

| 设定 | 实际帧数 | 实际时长 | 溢出 |
|---|---|---|---|
| 12s | 294 | 12.250s | +0.25s |
| 9.6s | 243 | 10.125s | +0.525s |

22 镜直接拼接 = 267.4s，比歌曲长 5.8s，且每镜尾部溢出会让**口型逐镜累积漂移**。

解法（二选一）：
1. 工作流 `VHS_VideoCombine.trim_to_audio` 改 `true`（Author UI，须用户自己勾，主脑不能代点）——实测本次未生效
2. **后期按歌曲实际长度反算目标时长再裁**（推荐，可靠）：
   - `unit = (song_dur - tail) / 21`，`tail = 9.6/261.6*song_dur`
   - 每段 `ffmpeg -t <target>` 裁切 + 统一重编码（`scale=1920:1080:force_original_aspect_ratio=decrease,pad=...,setsar=1,fps=24`、`libx264 crf=18`、`-an` 丢原声）
   - concat 后混入完整歌曲：`-map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -shortest`
   - 成片 261.583s vs 歌曲 261.613s，差 30ms 可忽略

裁切前必须 `ffprobe` 实测每段真实时长，不要信表格设定值。

## 提示词要点

**首帧（Krea）防分身**：玻璃/车窗类场景极易在反射里再生成一个主体。必须三重约束——
`windows completely EMPTY with no passengers inside, windows dark and only reflecting neon signs` + `Exactly ONE person in the whole frame` + `No other people anywhere, no figures inside the vehicle, no reflections of the woman in the glass`。

**角色一致性**：**图像** `batchLook.systemPrompt` 可放一句极简统一锚点（年龄段/发色/服装/调色/film grain/画幅），各 look 只写场景。Krea 若支持参考图，先生成一张定妆照写进 `refAssetIds` 全局参考，比纯文字锚点稳。

⚠️ **视频 Look 节点（`look_vid` 等接 H3 的 `batchMultiLook`）`systemPrompt` 必须留空**：它会被原样拼进每条 look 的最终 prompt，规则条文/角色名会被当成台词念出来（曾生成「高昂，异能气体铁律……」）。全片约束一律拆进每条 look 自己的 Ref2VA 六段式。详见 playbook `look-node-prompt-hygiene`。

**H3 Ref2VA 六段式**：`subject_definitions` / `summary` / `retention_analysis` / `detailed_description` / `overall_soundscape` / `non_diegetic_music`。token 用 `<Picture 1>`=首帧、`<Audio 1>`=音轨、`<Subject 1>`=人物；dataTable 单元格内 token 按该行 asset kind 从 1 编号。副歌镜头在 `detailed_description` 写明口型歌词（`mouthes 这首歌唱给所有未睡的人`）。

**首帧与提示词必须同改**：若生成图与分镜设定有偏差（如"天桥奔跑"出成"雨夜栏杆凝视"），二选一——重跑图，或按实际画面改写剧情+H3提示词+运镜。**不要只改一边**，否则视频会要求从静止帧跑出奔跑动作，画面撕裂。`retention_analysis` 里要显式保留新画面的关键元素。

## 工具纪律（本插件）

- 分镜表读写只用 `table_get` / `table_set_cells` / `table_insert_rows`；**禁止** `canvas_patch_node` 传 `rows`/`columns`
- `table_set_cells` 稀疏改格安全；但 `canvas_patch_node` 写 `looks[i]` 是**数组元素级**安全的，写 `rows[i].cells.x` 这类结构会**整行覆盖清空其他列**（本项目曾因此丢数据）
- 每次批量改表后 `table_export` 刷 xlsx 备份
- Look / dataTable 节点**不挂** `mediaInput`；只有其他生成节点才 `mediaInput` + `connect_to(kind=media)`
- 生成动作（`fs-gen-run`）与 Author UI（导入/勾选映射/保存超市）**主脑一律不代点**，只能备好 `selected` / `runStrategy` / `runLimit` 让用户点
- 试跑省算力：`selected=["0"]` 只跑一条验证映射，确认后再 `runLimit=all`

## 验收清单

1. `ffprobe` 实测音轨时长之和 = 歌曲时长
2. 首帧逐张目检：主体数（防分身）、构图符合分镜、人脸无变形
3. 视频参数快照（`query_tasks.params_json.field_values`）确认 `9:image`=首帧 id、`77:audio`=音轨 id、时长/画幅正确
4. 成片抽帧目检（开头/中段/结尾）：无黑边、无拉伸、调色统一、终镜符合设定
5. 成片时长 vs 歌曲时长差 < 100ms

## 坑位速查

| 症状 | 原因 | 解法 |
|---|---|---|
| 分镜对应素材错位 | 按文件名序号当镜号 | 用 `lookIndex` / `output_asset_ids` 建映射 |
| 成片比歌长数秒、口型漂移 | 17 帧栅格上取整 | 后期按歌曲实长反算裁切 |
| 车窗/玻璃里多出一个人 | 提示词未排他 | 三重否定约束（见上） |
| 音轨在 UI 显示无后缀/不可播 | DB `mime_type` 为 null（文件本身正常） | 显示层缺陷，不影响生成；可补 `audio/mpeg` |
| 素材库文件"消失" | 会话工作区跨 Bash 调用被清 | 直接写到插件持久目录或 `output/`，勿用 `output/tmp` 类临时路径 |
| Bash 多行 python -c 被拒 | `BASH_UNVERIFIED_WRITE` | 写 `scripts/*.py` 再 `run_py`/Bash 调用 |
| `cd` 到插件目录被拒 | `BASH_ZONE_DENIED` | 不 cd，用绝对路径变量传参 |
| 大视频无法 share_deliverable | `inbox_too_large`（~240MB 超限） | 改用 `Reveal` 打开文件夹 |
| ffmpeg 抽帧找不到文件 | 相对路径落到 `output/images/` 而非预期 | 先 `Glob` 核实再 `multimodal_upload` |

## 参考产物

- 成片脚本：`scripts/mv_assemble.py`（hash→shot 映射 + 裁切 + concat + 混音）
- 帧数计算：`scripts/h3_frames.py`
- 分镜表备份：`output/tables/storyboard_mv_backup.xlsx`
