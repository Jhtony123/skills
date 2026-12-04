---
title: Playbook · pose_framing 三场景全流程（v6 · 六段骨架 + 身份锁定 + 工具化识别 + garmentswap 首跑结论）
tags: [pose_framing_keepface, pose_framing_changeface, pose_framing_garmentswap, framing, batchMultiLook, identity-lock, omni_recognize, verify-tier, promptText-sync, material_macro, filename-classification]
updated: 2026-09-20T10:11:56Z
---

# Playbook · pose_framing 三场景全流程（v6 · 六段骨架 + 身份锁定 + 工具化识别）

场景族：以「身份 / 服装 / 姿态取景」三要素的来源划分，共用六段骨架、取景分档、落画布步骤。

| 场景 | 身份 | 服装 | 姿态取景 | 实测状态 |
|---|---|---|---|---|
| `pose_framing_keepface` | 图1 | 图1 | 图2 | ✅ 画布17，用户「效果完美」 |
| `pose_framing_changeface` | 图2 | 图1 | 图2 | ✅ 画布18，5 look 一次通过，用户「完美」 |
| `pose_framing_garmentswap` | 模特图 | **用户逐件上传** | 模特图 | ✅ 画布19，10 张参考图 2 张成品，用户「效果可以」 |

**v5 已验证**：六段骨架含身份锁定段后，keepface 5 条 look 重跑「效果完美」（面部不再漂成参考图那张）。
**v6 新增**：garmentswap 首跑结论 + 素材分类规则缺陷（见 §garmentswap）。

## 镜像场景 pose_framing_changeface（换脸不换衣）

同一套流程，只把**身份源从图1 换成图2**：输出人脸 = 参考图的人，服装 = 图1，姿势取景 = 图2。

| 项 | keepface | changeface |
|---|---|---|
| 识别命令 | `omni_recognize.py --hero <id> --refs <id,…>` | 加 **`--mode pose_framing_changeface`**（hero 槽改提服装 `garment_lock_zh`，ref 槽改提 `identity_anchor_zh`） |
| 身份锁定段 | 图1 唯一 | **图2 唯一**（每 look 各取自己的脸 → N 条 look 是 N 个不同的人） |
| 权限否定段 | 【图2 权限】否定图2 面部 | 【图1 权限】否定图1 面部 |
| 服装段 | 并入不变量清单 | **独立【服装锁定 · 图1 唯一】**+点名图2 实际服装不采纳 |
| 背景光位 | 图1 | **需先问用户**（默认归图2，因图2 同时决定机位） |
| 细则 | `references/scene-pose_framing_keepface.md` | `references/scene-pose_framing_changeface.md` |

⚠️ 两场景**身份源相反**，【身份锁定】与【权限】段必须整套换，不能只改一句否定词。
有效性关键（按贡献排序）：①身份锚点写成可判别列表且**逐 look 独立** ②【权限】与【服装锁定】**双向显式划界**
③`--verify-tier` 无条件条带复核 ④背景光位归属**开工前问清**。

## 第三场景 pose_framing_garmentswap（换衣不换脸）— ✅ 已首跑验证

模特身份+姿势取景沿用参考图；服装改为**用户逐件上传的衣物素材 + 材质特写**。

CLI：`references/omni-recognize.md`（`--args-file`，禁止把中文路径写进命令行）。图号顺序与 `--looks` 以脚本 `--help` 与 scene §四为准。

**图号顺序固定**（顺序即图号，写反＝全套作废）：

```
图1        = 模特图（身份 + 姿态 + 取景 + 背景光位）
图2 .. 图K = 逐件衣物，按穿着层次：外套 → 内搭/上装 → 下装 → 鞋 → 包 → 配饰
图K+1 ..   = 材质特写（排最后）
```

**类别双路判定**：文件名关键词（`FILENAME_CATEGORY_RULES`）+ omni 的 `garment_category`；
不一致 → WARN 并**以 omni 为准**（落 `category_conflict`）。同一文件重复出现自动去重（去重失败会移位图号）。

### ⛔ 素材分类规则缺陷（本轮实跑踩坑，已修 · lesson `material_macro`）

用户给的「外套」文件夹 7 张里**只有 1 张是衣物本体**，其余 6 张是细节图
（`外套材质` / `外套袖子细节` / `外套领口细节` / `外套口袋细节` / `外套扣子近景` / `外套细节2`）。
原规则关键词只有「材质/特写/面料/纹理」→ 6 张全命中「外套」被判 **outerwear**，**凭空多出 6 件衣物**。

修复两点（缺一不可）：
1. 关键词补 **细节 / 近景 / 局部 / 微距 / detail / closeup / close-up**；
2. **`material_macro` 规则必须前置到表首** —— 细节图文件名必然包含所属衣物名，garment 类别先匹配就一定被抢走。

**通用教训**：
- **分类规则表的顺序本身是语义**，特指类别必须排在泛指类别之前。
- **分类错误不能指望 omni 事后校验**：双路校验发生在模型调用**之后**，而 prompt 的选择发生在调用**之前** —— 分错类＝直接用了错的 prompt（`garment_item` 而非 `material_macro`）。必须在 **dry-run 的 plan 阶段**发现。
- **素材文件夹先看名字，再 `Glob` 看清单**：文件夹名必须是这一套的名字，文件名必须能看出模特 / 衣物 / 特写。看不出就停手请人改名，不要代起名，不要先入库。命名门在 `canvas-native.md`。清单能看出「1 全景 + N 细节」之后再 dry-run。

同源顺带修的两个缺陷：入口校验补 garmentswap（原来只认 `--hero/--refs`，光给 `--garments` 被 `nothing to do` 拒）；材质 tag 加文件名前缀（原 `m1_material` 无区分度，产物 JSON 互相覆盖）。

### 材质归属与异质面料防线

- 文件名含某件 token → 绑该件；omni `binding_target` → 绑该类别；都不匹配 → 归**整套面料质感**。
- 特写段**只写织法/光泽/厚度/表面细节，不写款式**，并声明「特写不提供款式信息」（否则模型给特写编出一件新衣服）。
- ⚠️ **异质面料必须显式加防线**：若某件衣物的质感与特写不同（本次：大衣羊毛呢 vs 裙子细密闪光），
  必须写「图N 保持其自身质感，**不得被套用图M 的质感**」，否则特写会把全部衣物带成同一种面料。本次写了，成品正确保留。

### 未提供品类的例外条款

模特图服装写「一律不采纳」时，**必须为缺失品类加例外**。本次未给鞋素材，而模特是全身图（鞋必然入镜）→
写「例外：未提供鞋素材，鞋沿用图1 原有的黑色尖头高跟鞋」。成品鞋正确，未被换掉也没赤脚。

### 姿态文字

`image25` / `gpt_image`：keepface / changeface **不写**姿态文字。garmentswap 写穿着状态（`wearing-state-not-draped.md`），那不是姿态描述。镜像失败再按 scene 失败表加一句哪只手，默认不要写整段姿势。

`nano_banana`（含 Nano Banana 2）：三个场景都写**一句**姿势（识别 JSON 的 `pose`，译成英文，绑到姿势来源图）。不写这句，换装会被画成正面展示站姿。不要同时写「do not rewrite pose」。细则在 `model-profiles.md` §三。

### 首跑结论（2026-09-20 · 画布19 · asset 170 + 3 件衣物 + 6 张特写 = 10 张参考图）

识别 10/10、62.1 秒；成品 2 张 1086×1448（≈3:4，**非建议的 2:3**）；用户判定「效果可以」，**asset 200 完全达标**。

- **全通过**：身份（脸未漂成人台脸）、三件衣物各自颜色/版型/长度/领型/门襟、层次、
  **大衣与衬衫同为米白但未混色未合并**（最高风险项）、大衣羊毛呢哑光起绒、裙子闪光质感保留、
  无原服装残留、鞋沿用成功、全身取景完整、背景光位、无畸形手脚/文字水印。
- **`--verify-tier` 又救一次**：omni 首轮把模特170 报 cropped，条带复核纠正为 **full_body**（否则全身图会写成裁切档 → 脚被裁）。
- **偏差项（模型弱项，不要堆词修）**：
  1. **被外层遮挡的内层工艺细节丢失**：裙子「两侧各三颗纽扣」未画出（被大衣前襟遮挡+被闪光点取代）。→ 要保细节，需素材本身可见。
  2. **长度轻微漂移**：要求「及膝」，成品略过膝。
  3. **姿态左右镜像 + 微表情偏离**：提示词已写「右臂抬起」，成品1 正确、**成品2 抬成左手**，且把「低头浅笑」画成「平视冷脸」。
     → **左右侧与微表情是模型弱项，锚不住**。对策是**多跑几张挑**（2 张中 1 张达标），堆词会挤占服装锁定段的权重，得不偿失。

## 轮次预算（实测校准）

**6 轮交付**：清点+建画布 1 → 写未填模板 1 → omni_compose 1 → 只读 prompt 1 → patch looks 1 → validate 1。不要插入 omni_recognize。
**不需要「同步子节点」那一轮**（子节点 `promptText` 由上游 `looks[i]` 在「准备」时继承，见步骤 7）。
garmentswap 多 1–2 轮：素材入库（多张并行 insert_asset）+ 分类 dry-run 核对；材质不够清再 +1 轮 `asset_crop`（可并行多张）+ 仅对新 id 识别。

历史浪费点（均已写进规范，勿再犯）：
1. 主脑视觉识别 20+ 轮且串台（把参考图人物服装当成角色服装）→ 已改 omni_recognize 工具化。
2. 判档反复重传（媒体 sha 缓存命中不嵌像素）→ 已改工具一轮出 JSON。
3. 画布建 3 删 1 → 已写「canvas_current → 查到 0 张当轮立即建、只建一次」。
4. 只改上游 looks 不改子节点 promptText → 实际下发未变。**已修正（2026-09-20 证据）**：继承是真实的，但**只在「准备」时发生一次**，详见步骤 7。
5. **素材分类未 dry-run 直接实跑** → 细节图被当独立衣物（本轮踩坑，已修规则+写进红线）。
6. **workspace 裁切五金**（Bash 中文路径连撞）→ 已改 `fashion_studio__asset_crop`。

## 步骤

| # | 动作 | 要点 / 陷阱 |
|---|---|---|
| 0 | **素材结构核对** | `Glob` 文件夹看清「几张本体 + 几张细节」；分类不确定先 **dry-run 看 plan**，确认衣物数与图号序列再实跑 |
| 1 | 清点 + 入库 + 建画布 | `insert_asset`（多张**并行**）与 `canvas_current`/`query_canvases` 同轮；0 张则当轮立即 `canvas_create`（只建一次）；≥1 张才问用哪张。短表 `references/canvas-native.md` |
| 2 | 填词 | 主脑把未填模板写入 plan.json 的 `template`，跑 `omni_compose.py`。不读 `recognize.json`，不自己填槽。CLI：`omni-compose.md` |
| 2b | 成稿缺 logo/文字 | 先 `asset_crop` 补特写进参考图。提示词由主脑在成稿上补一句，不要再跑 compose |
| 3 | 贴成稿 | 读 `compose.json` 的 `looks[].prompt`。按 `omni-compose.md` fixer 四项改完再写入 `looks[i]`：逻辑、防漂移、符合模板、删重复。不要把成稿打回独立模型 |
| 4 | 加节点 | `canvas_add_node(type=batchMultiLook)` → 写 `lookRefAssetIds[i]="<全部素材 CSV，按图号顺序>"` |
| 5 | **不另跑 compose** | 成稿只生成一次。出图后要补一句，主脑改已有 `looks[i]`，再 `canvas_look_run`。一次一句 |
| 6 | 落上游 | 只 patch `looks[i]`；不写 `mediaAssetIds`；不重写整表 rows/columns |
| 7 | **不要写子节点 `promptText`** | ⚠️ 子节点确实各自持有 `promptText`（那才是实际下发内容），但它**由上游 `looks[i]` 继承**，主脑写了等于重复劳动、还可能与用户下一次「准备」冲突。<br>**继承时机分两种（关键）**：① 子节点**尚未铺出**或用户**之后会点「准备」** → 只改上游 `looks[i]` 即可，**零额外动作**（已实测：只 patch `looks[1]`，新子节点 `promptText` 自动变为新内容）；② 子节点**已存在且用户不会再点「准备」** → 旧记录里「只改上游 = 没改」成立，此时**问用户**是否重新点「准备」（推荐），或仅在用户明确要求时才直接 patch 子节点。<br>默认走 ①：**永远先改上游**。 |
| 8 | 校验 | `canvas_validate` → error 0；`batch_unconnected` 在未挂引擎时属预期 |
| 9 | 交付 | 图号→素材对照表 + 每 look 全文 + 验收清单，**只写在对话里**。不另存 md，不在画布上建报告（SKILL 硬门 14），除非用户明确要求。**本轮已授权出图：立刻代挂一台引擎并 `canvas_look_run`**；未授权才停在确认点并请用户授权。主动标出默认决策（鞋例外、异质面料、材质归属、背景归属）供用户推翻 |
| 10 | 验收（给人看） | `pose_toolkit accept` 并排。服装打分走步骤 12，不要主脑 `multimodal_upload` |
| 11 | 返工（首轮 Look） | 一次只改一个变量。脸漂见 `identity-lock.md`；左右镜像多跑几张挑 |
| 12 | **出图后评估** | `omni-compare.md`。**落库只认 final**：直接通过的当轮改名 `look{n}-final`；需复修的不起版本号名（它只是后续基准图，final 后删） |
| 13 | **一轮局部复修** | `apply=true, redraw=false, run=false`；克隆原引擎。**一次只圈一个区域**（多处同修质量下降）。`canvas-local-refine.md` |
| 14 | **抽卡封顶** | 同节点 Job ≤3；`skip_*` 不进复修。**红框/note 未移除的废片 → 原节点追加移除句抽卡，废片 `delete_asset` 删除、不落库、不占版本号**；禁止拿带标记的图当图1 再开一轮 |
| 15 | **调色（仅走过复修时）** | `post-refine-colour-match.md`：`colour_cast_fix.py` 对齐首轮基准 → `verdict=pass`。**首轮一次通过者免做**。中间产物不落库 |
| 16 | **final 交付** | 过关成品 `update_asset` 标 `look{n}-final` 入库；版本号一并交人类（v1 / v2… / final 可辨轮次） |

## ⛔ 效率与正确性红线（实测踩坑）

1. **写词与对比都不用主脑视觉**：填词走 `omni_compose`，主脑不读 `recognize.json` 来拼词。材质打分走 `omni_compare`。首轮成片只允许按 `first-pass-pose-frame.md` 看姿势、景别、穿着合理性；这三项不过关不进材质评估。`pose_toolkit accept` 只给人看。
2. **禁止把 N 张条带拼成一张再传**（单面板压到一两百像素 → 看不清 → 返工）。
3. **禁止对同一内容文件重复 `multimodal_upload`**（sha 缓存命中即不嵌像素 = 白轮）。
4. **档位只判一次**（`--verify-tier` 已内置复核）；仅用户反馈偏差或参考图被 cover 裁过才重判。
5. **画布只建一次**；查到 0 张当轮就建。
6. **不要写子节点 `promptText`**：它由上游 `looks[i]` 继承（「准备」时物化）；只改上游，见步骤 7 的两种时机判定。
7. **自报 token 表不可信**：子节点 `incomingMedia` 是整表合并的 图1…图N；实际下发是本行素材。有疑用成品图证伪。
8. **中文只从 JSON 读，不从终端转抄**（步骤 3）。
9. **素材分类先 dry-run 看 plan**（步骤 0）：分类错误无法靠事后校验兜底。
10. **模特指向不唯一时必须问**：库里多张同描述（如 5 张都「黑色吊带+短裤」）→ `present_structured_options` 让用户选，**不要猜**；选项标签写各自可区分特征（构图/姿态）。
11. **材质截图走 `asset_crop`**，不要 Bash 裁切 + 重复 insert；不要点页面裁切。
12. **换装复修禁用 `canvas_annotate_redraw` 默认三开**（会建成千问并未授权开火）。复修用一台新建 `batchMultiLook` 挂克隆引擎；第二次不够只改该行 `looks[i]` 再抽卡，不另建节点。

## 取景分档（重要）

- **裁切档**：【取景优先级】+「图1 不提供构图」+「禁止为展示未拍到部位而拉远/改全身」。
- **全身档**：**禁止**出现上面两句（反向指令，会把脚压没）；改正向锁定「头顶到脚完整入镜、下缘落在地面、脚与地面可见」。
- 判档依据：`--verify-tier` 条带复核 > omni 首轮 JSON > 主脑目视。
- 实测事故：omni 曾把 cropped 的参考E 判成 full_body（被"站姿完整、头顶留白多"带偏）→ 出图变全身；加固后判档四条硬约束 + 保守默认 cropped。**三个场景各救过一次**。

## 身份锁定（IMAGE 2.5 官方写法）

- **锁定项写成列表**才生效，揉进形容词等于没写；禁止「五官精致/气质优雅/同款角色」。
- **划界必须双向**：既写「图X 的脸/服装不采纳」，也写「图Y 的姿势与构图不采纳」。只写单向 → 模型把构图带进新镜头。
- **强参考图 + 明确参考角色 + 有限修改范围 优于 长提示词**；长提示词制造相互竞争的指令。
- **提示词不是像素锁**：重说两遍仍漂 → 停手改合成（贴回原脸）。高转换距离（同时改姿势+服装+角度+光线+环境）必须拆轮。
- 细则：`references/identity-lock.md`。

## 复用资产

指针：`omni-recognize.md` / `omni-compare.md` / `pose-toolkit.md` / 三份 `scene-*.md`。lesson：`material_macro`。
