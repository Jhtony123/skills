# omni_recognize — 结构化识别（对比 / 审计）

> **写提示词不要跑本脚本，也不要读 `recognize.json`。** 三个场景的成稿走 `references/omni-compose.md`。本脚本只在 `omni_compare` 的计划显式写了 `from_recognize`，或要审计某一张图的字段时使用。
>
> 脚本：`skills/user/image_edit/scripts/omni_recognize.py`
> 参数以 **`--help` / 脚本 docstring** 为准。本页只写调用门禁与 plan 形状，不复述 argparse 全文。
> 出图后对比走 `references/omni-compare.md`，不是本脚本。

## 怎么跑（Windows）

主机路径几乎都带空格/中文。写进 Bash 的 `--hero/--garments` 会拆错并 `TOOL_FAILURE`。

1. `Write output/files/rec/plan.json`（路径只进 JSON）
2. `python <技能包绝对路径>/scripts/omni_recognize.py --args-file output/files/rec/plan.json`
3. `Read output/files/rec/recognize.json`（中文只从这里取，不从终端抄）

不要：`cd` 仓库根、`run_py`、`& python.exe`、先 `--help` / Glob。用裸 `python`。  
素材已是 **asset id**（无空格）才允许把 id 写在命令行。

`--looks` 在 JSON 里必须是**字符串**（不是数组）。`outfit` 是 `"NAME=ids"` 的数组。

## plan 最小例

```json
{
  "mode": "pose_framing_garmentswap",
  "hero": ["C:\\\\Users\\\\…\\\\模特 拷贝.jpg"],
  "garments": ["C:\\\\Users\\\\…\\\\外套.png"],
  "materials": [],
  "looks": "modelA",
  "out": "output/files/rec",
  "verify_tier": true
}
```

| dest | 默认 | 主脑要记住的 |
|------|------|----------------|
| `mode` | `pose_framing_keepface` | 与场景 id 同名；garmentswap **必须**写 `pose_framing_garmentswap` |
| `verify_tier` | **关** | **必开**（每个模特/姿势槽无条件条带复核） |
| `gap` | 2.0 | 启动间隔（秒） |
| `max_inflight` | **1** | 批量 unique 图可设 2 |
| `timeout` | 120 | compare 脚本是 180，别混 |
| `image_budget` | 10 | 超限只 WARN |

`--refs` 在 **garmentswap 也是模特槽**（与 `--hero` 合并），不要把衣物写进 `--refs`。

## `--looks`（脚本会拒绝笛卡尔积）

- ≥2 模特 **或** ≥2 套装 → `--looks` 必填，否则 exit 2
- tag 是 `modelA`/`modelB`…（不是中文名）；写错只 WARN 并**静默丢 look** → 分类/tag 不确定先 `--dry-run`
- 一套衣服多模特：`--looks "modelA,modelB"`（省略 `:套名` = 全部 `--garments`）
- ≥2 个 `--outfit` 时不要简写，写成 `modelA:set1,modelB:set1`
- unique 图只识别一次；look 只引用 tag

## 主脑读什么

`recognize.json`：`image_order`、`looks[i].members`、各 `*_zh`、档位。出 JSON 后禁止 `multimodal_upload` 重看同批。抽检仅 JSON 自相矛盾或用户质疑时对**那一张**。

材质不够清 → `fashion_studio__asset_crop`，只再识别新 id。降级（无 key / backend 失败）：`pose-toolkit.md`。
