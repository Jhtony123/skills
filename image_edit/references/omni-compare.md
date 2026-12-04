# omni_compare — 成品 vs 衣物/特写（固定 JSON）

> 脚本：`skills/user/image_edit/scripts/omni_compare.py`
> 识别 CLI 不在本页：`references/omni-recognize.md`。
> 主脑只写 plan、只读 `compare.json`，不要 `multimodal_upload` 打分。`accept` 不当裁判。

## 一次调用

每 look **一次**多图 omni：图1=成品（10×10 网格，框仍 0–1）；图2 起=衣物然后特写（`--ref-budget` 默认 4，多的丢掉）。

## 批量

unique 衣物只缩放一次。`from_recognize` + `results` 与 looks **按下标对齐**（脚本不做笛卡尔积）。`--max-inflight` 默认 **2**（识别脚本默认 1，别混）。`--gap` 卡启动间隔。抽卡只把 `local_refine` 放进新 plan，可加 `focus`。

```json
{
  "from_recognize": "output/files/rec/recognize.json",
  "results": [244, 245],
  "focus": ["garment_structure", "fabric", "hardware"],
  "max_inflight": 2,
  "out": "output/files/cmp"
}
```

或 `pairs` + `shared.garments` / `shared.materials`。无 CLI `--mode` / `--looks` / `--garments`。

```bash
python <技能包绝对路径>/scripts/omni_compare.py --args-file output/files/cmp/plan.json
```

## 读 JSON

`disposition`：`pass` / `local_refine` / `skip_*`。这次调用只出分数和框，不写重绘提示词。重绘提示词在红框烧进像素之后，用 `omni_compose --mode local_refine`（图1=烧过框的图，图2=这一条 `ref_asset_id`）。`garment_structure` / `fabric` / `hardware` 都 ≥4（80 分，通过线 70）时脚本把 disposition 收成 `pass`，模型写了 `local_refine` 也不改回去。`diffs[].box` 是生成图上的 0–1 坐标（`box_space=result_image_0_1`），直接写入标注。`diffs[].ref_asset_id` 是该条对照的参考素材 id。fail 条缺 box 时带 `box_missing=true`，不要目估补框。`skip_*` 不建节点。二次重绘另要一次授权，开头的出图授权不算。

| 旗标 | 默认 |
|------|------|
| `--gap` | 2 |
| `--max-inflight` | 2 |
| `--ref-budget` | 4 |
| `--timeout` | 180 |
| `--verify-box` | off |
| `--dry-run` | off |
