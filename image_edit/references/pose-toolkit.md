# pose_toolkit — 像素证据（脚本层）

> `skills/user/image_edit/scripts/pose_toolkit.py` · 仅 Pillow · 无网络
> 识别走 `omni_recognize`；打分走 `omni_compare`。本脚本只拼图/量数/`accept`。

| 层 | 谁做 |
|---|---|
| 像素 | 本工具箱 |
| 视觉 | omni 脚本；降级才 `multimodal_upload` |

## 子命令

| 命令 | 产物 | 用途 |
|---|---|---|
| `resolve` | 本地副本 | 给其它脚本 |
| `sheet` | `contact_sheet.png` | 清点（给人看；降级才给视觉） |
| `band` | 下缘条带 | 判档证据；默认 `--band 0.30` |
| `measure` | 比例表 | 仅用户要求尺寸或反馈景别时 |
| `accept` | 参考∥成品 | 给人看；**不当裁判** |
| `resize-check` | 语义清单 | `fit` 探查 |

`--out` 默认 `output/files/pose_toolkit`。`--assets` 与 `--dir` 二选一。`accept` 的 `--pairs` 是 `左=右`，逗号分隔；左右都可以是素材 id 或本地文件（画布成品 id 写在右边）。多个 `"id=id"` 参数会拼成一次 `--pairs`。`--out` / `--plugin-dir` 放在子命令前后都可以。

## 降级（omni 不可用）

`sheet`/`band` + `multimodal_upload`，交付声明未走 omni。`band` 用 0.30。

## 运行

`run_py` / `cd` 仓库根 → 拒。裸 `python` + 脚本绝对路径。识别/对比：`omni-recognize.md` / `omni-compare.md`。
