# 取景分档（framing tiers）— 跨场景参考

> 来源：2026-09-20 实测（1 人物图 + 4 参考图，全能图片G IMAGE 2.5 Sunburst / RunningHub，印象画布 batchMultiLook）。
> 结论：**同一批 look 里混有不同取景档位时，必须逐条分档套段落；一份模板套全部必然翻车。**
>
> 相关分册：`reference-resize-prep.md`（参考图尺寸，**可选排查工具**）。⚠️ 预处理**若含裁切**会改变参考图下缘位置 → **档位要重判**（详见该分册 §三）。

## 一、为什么要分档

「取景」不是一个变量，而是**两套互斥的指令**：

| 档位 | 参考图长什么样 | 模型要做的 | 写错会怎样 |
|---|---|---|---|
| **裁切档** | 下缘落在大腿 / 膝 / 小腿，**不含脚与地面** | **压住**「把服装拍全」的强先验，不许拉远 | 不写压制 → 人物被拉成全身 |
| **全身档** | 下缘落在地面，**含脚（可能含地面阴影）** | **要求**拍全，头顶与脚都不许裁 | 照抄裁切档的压制措辞 → 脚被裁掉 |

**关键**：裁切档那句「禁止为了展示图2 未拍到的部位而拉远镜头或改为全身」对全身档是**反向指令**。它会让模型主动避开脚——因为脚正是「图2 未拍到的部位」之外的例外，文字与图2 打架。

## 二、开工前先给每条 look 判档

1. 逐张看参考图**下缘落在身体哪个部位**（头顶/肩/胸/腰/胯/大腿中段/膝/小腿/脚踝/脚/地面）。
2. 记录**是否拍到脚、是否有地面**。这两项决定档位，不靠文字描述替代。
3. 宽高比**不必在这步量**（软提示）：只在用户反馈景别偏差需要排查时，才量它并与输出画幅比对（见 §四）。

### 自动测量不可靠时的处理

棚拍图（近白墙 + 地面阴影 + 墙面渐变）上，**背影/背景分割类自动测量常整体失效**——本次 5 张图全部测出「下缘 = 99.8%」这类无意义值（背景估计被地面吃掉了）。

- 两次独立方法不一致（或结果明显荒谬）→ **不写数字**，回到「以图2 为准」，改用**目视判档**。
- 目视不能只看缩略拼图：缩略图分辨率不足以下取景判断。要看**下缘条带**（把每张图最下 20%–25% 放大到等宽并排），脚/地面在不在里面一目了然。

## 三、两套段落（逐条 look 只套其中一套）

> ⛔ 正文用英文（SKILL.md 硬规则 12）；图号 token 保留 `图1`/`图2`。
> `seedream` / `qwen_edit` 档例外 → 写中文，见 `model-profiles.md` §四 第 8 条。
> **`nano_banana` 不要抄下面的 `[EXECUTION]`。** 那句 `do not rewrite or add pose` 会把姿势从推理步骤里拿掉。本档的镜头句见 `model-profiles.md` §三 第 4 条：裁切写 `the frame ending at …`，全身写 `full-length shot … the ground visible`。两套不要叠在同一条 look 里。下面 A/B 仍给 `image25` 等档使用。

### A. 裁切档

```
[EXECUTION] Pose, framing and crop all follow 图2 exactly; do not rewrite or add pose and composition
details in words. Framing for this look: the bottom edge of the frame falls at <the thigh above the
knees / the upper calves (knees visible, feet out of frame)>; <knees, lower legs, feet and ground>
do not appear.

[FRAMING PRIORITY] The subject's size and crop position in the frame follow 图2 exactly. 图1 supplies no
composition: 图1 being a full-body photo does not mean this look should be full body. Do not pull the
camera back or switch to a full-body shot in order to reveal parts 图2 did not photograph (skirt hem /
boot shaft / feet / headroom).

[MUST MATCH 图1 EXACTLY] <invariant list, item by item>. (Scope: keep consistent only within the area
visible in 图2; parts 图2 did not photograph retain 图1's true appearance, but this must not be used as
a reason to change the framing.)
```

### B. 全身档

```
[EXECUTION] Pose, framing and crop all follow 图2 exactly; do not rewrite or add pose and composition
details in words.

[FULL-BODY FRAMING] 图2 is a full-body composition: head to feet fully in frame, bottom edge on the
ground, feet and ground visible, a little headroom. Output the complete full-body frame per 图2: do not
crop the head or the feet, keep everything visible between the feet and the ground as in 图2; the
subject's height ratio in frame matches 图2. Do not come closer or crop tighter than 图2, and do not
pull further back.

[MUST MATCH 图1 EXACTLY] <invariant list, item by item>. (Scope: keep consistent only within the area
visible in 图2.)
```

**全身档禁止出现**（英文同义句）：`Do not pull the camera back to reveal parts 图2 did not photograph`、
`do not switch to a full-body shot`、`parts 图2 did not photograph … must not be used as a reason to change the framing`。
这几句是裁切档专用；全身档照抄会把脚压没。

**正向锁定写法**（全身档专用的替代）：与其写「不要裁脚」，不如写**确切要什么**——「从头顶到脚完整入镜」「画面下缘落在地面」「脚部不裁切」，再加上双向兜底「**不得比图2 更近…也不得更远**」。肯定式描述比否定式禁令对强先验有效。

## 四、画幅比例：偏差排查线索（软提示，非开工门槛）

> **默认不必量、不必对齐。** 本节的实测只作为「脚被裁」时的一条**候选原因**。用户没反馈偏差、也没要求统一尺寸时，**不要**引入画幅操作。

**这是「姿态对了但脚没了」的候选根因之一，与提示词无关。**

| 本次实测 | 参考图 | 输出 |
|---|---|---|
| 全身档 look | 5000×7500 = **2:3 (0.667)** | 1086×1448 = **3:4 (0.75)** |
| 结果 | 全身含脚 | **脚被机械裁掉** |

窄画幅里塞同一构图，底边会被切。**排查时画幅比提示词更靠前**（但仍在提示词之后：先确认取景段没写错）。

### 排查顺序（仅当用户反馈景别/姿势偏差时）

1. **先查提示词**：取景段是否用了反向措辞（全身档混进压制句）/ 是否残留裁切档压制句。
2. **再查画幅**：量该 look 参考图宽高比（`宽/高`，如 2:3 ≈ 0.667、3:4 = 0.75），与输出画幅比对。
3. 确认相关 → 请用户把生成节点画幅设成**与该 look 参考图一致**；一批 look 参考图比例不一致时逐 look 单独设。
4. 与画幅无关 → **不要动尺寸**，回到提示词继续调。

> 用户明确要求「统一尺寸/画幅」时，等于点名走这条路，可直接按 2–3 步做。

### 主脑的边界（重要）

生成节点的**画幅字段不在 `canvas_patch_node` 可写白名单**里。以 RunningHub 节点为例，白名单只有：

| 可写 | 不可写（只读） |
|---|---|
| `label`、`prompt`、`promptText`、`appName` | `mediaAssetIds`、`mediaSlotLabels`、`mediaSlotKinds`、以及应用自己的字段（如 `14:aspectRatio`、`14:resolution`） |

→ **主脑只能提示用户在节点 Dock 里改画幅，不要硬写、不要伪造成功。** 提示时给出「哪条 look → 哪个比例」的对照表。

## 五、图号契约（batch 家族的坑）

`batchMultiLook` 的 look 子节点，其 `canvas_get_node` 自报的 `incomingMedia[].token` 是**整表合并去重后的全局编号**，不是「该行自己的编号」。

实测：4 行 × 每行 2 张（图1=人物，图2=各参考）→ 子节点自报 `图1..图5`（图1=153、图2=152、图3=151、图4=150、图5=121）。而**实际下发**走的是 `refsForBatchLook(lookIndex)`，即**本行那 2 张**。

**因此**：

- 写提示词时**按实际下发的本行参考**判断图号（默认「图1 = 人物，图2 = 本行参考」），**不要盲信子节点自报的 token 表**。
- 若怀疑不一致，**用实测证伪**：跑一条、看结果跟的是哪张参考（本次就是用「下缘条带比对」证明 look3 跟的不是自报的图2）。
- 表节点（`dataTable`）没有 `incomingMedia`，行内参考按该行 `asset[]` 的 kind 从 1 编号。

## 六、返工判定（一条 look 的取景不对）

首轮成片必须先过 `playbook/first-pass-pose-frame.md`（姿势、景别、穿着合理性）。景别不过关时用下表改该条 `looks[i]` 再抽卡，不要等用户反馈才查。

**一次只改一个变量**，按下表定位：

| 症状 | 先查 | 对应修法 |
|---|---|---|
| 该全身的没全身（脚被裁） | ①提示词是否残留裁切档的压制句 ②（候选）输出画幅是否窄于参考 | 换全身档段落；若仍不对再量宽高比、改画幅 |
| 该裁切的被拉成全身 | ①不变量是否写了长靴/裙摆 ②有无「图1 不提供构图」 | 换裁切档段落 + 限定不变量作用域 |
| 姿态对了、构图完全没动 | 提示词里是否用文字复述了姿态/取景 | 删文字，只留「以图2 为准」 |
| 判断不了跟了哪张图 | 自报 token 与真实下发可能不一致 | 做下缘条带比对，用实测定图号 |

**验收只看实测**：缩略拼图不足以判取景；下缘条带 + 宽高比对照才是证据。自动测量与目视冲突时以目视（条带）为准。

> 注：宽高比对照属于**证据**，不等于开工必做；按 §四 的排查顺序按需取用。