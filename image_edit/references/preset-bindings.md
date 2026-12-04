# 预设绑定（专家 / 工作流 / 技能）— 引用入口

> 目的：用户**选技能**或 **@专家**，主脑就能一次性拿到必要上下文（系统提示词 + 绑定技能 + 待确认信息 + 工作流程），不必每次口头交代。

## 一、入口对照

| 用户入口 | 触发后主脑得到什么 | 适用 |
|---|---|---|
| `/image_edit`（选本技能） | 冷启动 0–5 + 硬门 + 指针表 | 写提示词 / 定规范 |
| `@pose-framing`（专家） | 人设 + 边界 + 逐步指针（不是第二份 SKILL） | 全程按人设 |
| `@workflow:pose_framing.v1` | 顺序 + 门禁（现行 **v22**，`data/workflows/pose_framing.v1.yaml`） | 按图走一遍 |
| 专家 + 工作流同时 | 人设 + 逐步流程（推荐组合） | 正式交付 |

三者**互补**：技能是知识，专家是角色与边界，工作流是顺序与确认门。

## 二、专家：`pose-framing`（姿势调整专家 · 现行以档案 version 为准）

| 字段 | 值 |
|---|---|
| id | `pose-framing` |
| 名称 | 图像编辑专家（档案 `name`） |
| 绑定技能 | `image_edit` / `workspace` |
| 不绑生成类技能 | 出图走印象画布 MCP（`generate_run`）。用户已点名或本轮已授权则主脑代挂一台已上架引擎；不要点页面按钮，故不把 `runninghub` 当独立技能绑进专家 |
| 推荐工作流 | `pose_framing.v1` |

人设要点（完整见专家档案）：

- **标准作业**：先按 SKILL 第 1 步补完缺口 → 清点 → 只打开一份场景模板 → `omni_compose` 看图出词 → 落地 → 已授权则开火 → **首轮姿势/景别/穿着** → **出图后只出分数和框** → 用户另行授权后烧框，再 `local_refine` 出重绘词。
- **画布插件接入**（见 §四）：activate → 读当前分册 → 调插件 tools。
- **硬边界**：禁未授权 `startJob` / 代点生成 / 代点 `resize`；换装复修禁用 `canvas_annotate_redraw` 默认三开；复修用一台新建 `batchMultiLook`，一行一处。
- **反例清单**：全身档出现反压制措辞；混档套同一模板；照抄 batch 子节点自报的 token 表；把尺寸/比例当开工门槛；用千问节点去修 RH 换装图。

## 三、工作流：`pose_framing.v1`（姿势调整 · 多参考图图像编辑）

```
intake 按 SKILL.md 第 1 步连续补完。任务只在三个模式里选。已点名的不重复问
  → assess 确认场景 id 与模板文件，不跑识别
  → align  画幅与尺寸：可选排查
  → write  omni_compose 填词；lookRefAssetIds 按 members 顺序
  → deliver 对话交付；已授权则立刻开火
  → first_pass_pose_frame 姿势/景别/穿着；不过关则主脑在已有成稿上补一句再抽卡，不重跑 compose
  → eval_detail 只出分数和框，不写重绘词
  → local_refine 另行授权后烧框，再 omni_compose mode=local_refine（图1=烧过框的图，图2=ref）
  → colour_match 仅走过复修者
  → final_deliver 标 look{n}-final
```

每步 `experts: [pose-framing]`、`skills: [image_edit, workspace]`。

**v14 起本工作流已瘦身：节点只写「目的 + 唯一真源指针 + ⛔ 门禁 + 完成判据」，不再复述模板、命令行、参数表与事故叙述。**
各步细则的唯一真源：

| 步 | 细则去哪查（本表不复述内容） |
|---|---|
| `intake` | SKILL.md 第 0–1 步 + `canvas-native.md` + `model-profiles.md` §二 |
| `assess` | SKILL.md 场景表 + `references/prompts/README.md`（只用来定位文件） |
| `align` | `canvas-native.md` + `reference-resize-prep.md`（仅尺寸/景别触发） |
| `write` | `references/omni-compose.md` + 一份 `prompts/<场景id>/nano_banana.md` 或 `image25.md` |
| `deliver` | SKILL.md「交付」 |
| `first_pass_pose_frame` | playbook `first-pass-pose-frame.md` |
| `eval_detail` | playbook `garment-detail-refine` 步骤 1 + `references/omni-compare.md` |
| `local_refine` | 烧框后 `omni-compose.md` 的 local_refine + `prompts/local_refine/<场景id>/` + `canvas-local-refine.md` |
| `colour_match` | playbook `post-refine-colour-match`（触发条件表 / 算子 / 验收门 / §8 逐图决策表）+ 脚本 `scripts/colour_cast_fix.py --help` |
| `final_deliver` | playbook `garment-detail-refine`「命名与落库」表 + `post-refine-colour-match` §一落库规则 + `pose-toolkit.md` |

> ⚠️ **为什么这样设计**：同一套知识曾在 SKILL.md、references、playbook、本文件、工作流节点 prompt 里存 5–6 份手工同步的副本，改一处（如 `--looks` 语法）漏改其余处即成下次的坑。
> **禁止再把细则抄回工作流节点或本表**；要改内容只改对应 reference，工作流节点与本表只维护「顺序 + 门禁 + 指针」。
> 就地保留在节点里的只有 **⛔ 门禁/禁止项**（引擎未确认不得写词、不写 `systemPrompt` / 子节点 `promptText` / 派生字段、未授权不铺引擎、已授权必须代挂并 MCP 开火、中文字段不从 stdout 转抄）——这类内容靠「去翻 reference」会被跳过，必须出现在执行点上。

## 四、如何找到画布插件、读它的技能与 tools

印象画布是**扩展（extension）**，不是普通技能；落地前必须先接入：

1. **找到插件**
   `skill_find(list)` → 列表中 `ext:fashion_studio [extension]` 即印象画布（用户输入 `/ext:fashion_studio` 也是它）。
2. **激活 ToolGroup**
   `skill_find(activate, name="ext:fashion_studio")` → 解锁 `fashion_studio__*` 工具。
   ⚠️ **未激活时全部不可用**：不要在未激活时硬调，也不要臆造工具名。
3. **读插件的技能**
   激活后先读**目录 skill** `ext_fashion_studio__handbook`（`skill_find read`）→ `list_refs` 看分册树 → `load references/<分册>.md`（如 `30-canvas-ops.md` / `31-assets.md` / `22-generate-runninghub.md`）。
   再按需读**操作 skill**：`ext_fashion_studio__canvas_edit` / `__asset_library` / `__model_config`。
   ⚠️ **不要**用 Glob+Read 兜底技能包；插件技能走 `skill_find` 的 read/load。**只 load 当前 1 份分册**，不要把 handbook 全树塞进上下文。
4. **调插件的 tools**
   常用（不要枚举全部）：
   `canvas_current` / `query_canvases` / `canvas_get_node` / `canvas_patch_node` / `canvas_validate` / `insert_asset` / `get_asset` / **`asset_crop`** / `canvas_apply_annotate` / `canvas_result` / `canvas_run_generate`。
   **写任何字段前先 `canvas_get_node` 看 schema**，按白名单改（未知键会被拒）。
   材质不够清：`get_asset` 看图 → `asset_crop({asset_id,x,y,w,h})` → 新 id 进 `lookRefAssetIds`。不需生成授权。禁止点页面裁切 / `fs-gen-run`。短表：技能内 `references/canvas-native.md`；复修 `references/canvas-local-refine.md`；插件分册 `31-assets.md`。

## 五、给主脑的用法

1. **用户只选 `/image_edit`**：按本技能流程走，但要**自己记得**补确认门（清点 + 画布）。
2. **用户 `@pose-framing`**：叠加专家人设（含 §四 插件接入四步）与硬边界。
3. **用户 `@workflow:pose_framing.v1`**（推荐）：按图推进，`intake` 步**必须停下确认**，未确认不得 `complete_step` 进入后续。
4. 三入口**任一**都不得代点生成（`startJob` / `fs-gen-run`）。`asset_crop` 不是生成，可在未授权「帮我生成」时调用。

## 六、维护

- 改专家：`agent_edit(update, id="pose-framing", expected_version=…)`。
- 改工作流：`workflow_library(open_edit, workflow_id="pose_framing.v1")` → `patch` → 用户批准 → `confirm`。
- 改完专家或工作流，**回来同步本文件**的对照表（避免文档漂移）。
- ⚠️ **同步范围只到「指针 + 门禁」**：细则改了只动对应 reference，不要把新细则抄进工作流节点或本文件 §三 的表格（v14 起工作流已瘦身为指针式，抄回去等于重建漂移源）。
- 写词 CLI 真源：`references/omni-compose.md`。对比 CLI：`references/omni-compare.md`。`omni_recognize` 不用于写词，也不在对比阶段写重绘提示词。