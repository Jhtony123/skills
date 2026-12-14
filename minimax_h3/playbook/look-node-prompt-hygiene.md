---
title: Look 节点提示词卫生：systemPrompt 污染负面案例 + Ref2VA 六段式落地
tags: [negative-case, systemPrompt-pollution, batchLook, batchMultiLook, fashion_studio, ref2va, lip-sync, hallucinated-dialogue]
updated: 2026-09-17T17:24:33Z
---

# Look 节点提示词卫生（含 systemPrompt 污染负面案例）

适用：在 `ext:fashion_studio` 的 `batchLook` / `batchMultiLook` 节点里写**视频**提示词（MiniMax-H3 Ref2VA 等）。
来源：2026-09-17《石眼》EP01（画布 id=11）真实返工，L02 生成视频开口念「高昂，异能气体铁律……」。

## 负面案例：把规则条文写进 systemPrompt

**做法（错）**：为了统一全片约束，在 `batchMultiLook.systemPrompt` 里写了一大段中文规则：

```
【异能气体铁律】气体只在陈屿的主观视角镜头出现……
【对白铁律】只有被点名的角色在指定时间段开口，其余角色一律嘴唇闭合……
【全片禁止】插画、CG 感、美颜滤镜……
```

**结果**：生成的视频在开场就有角色对着镜头念「高昂，异能气体铁律……」——把 systemPrompt 的条文当成了台词。

**根因**：
1. `systemPrompt` 不是「系统角色设定」，它会**原样拼接**到每条 look 的最终 prompt 前面，成为待描述内容的一部分。模型没有「这是规则、不要念」的概念。
2. 提示词整体不是 Ref2VA 规范结构，台词没有 `<d>…</d>` 这个**唯一硬边界**。当整篇都是中文说明文字时，模型无法区分「要念的话」和「要遵守的规则」，于是就近抓一段念出来。
3. 中文规则里还出现了角色名（「陈屿」「高昂」），进一步被当成说话人提示。

**规则（硬）**：
- 视频 look 节点的 `systemPrompt` **一律留空**。全片级约束必须**拆进每条 look 自己的英文描述句和负向句**里，随该条一起下发。
- look 节点上**只写镜头本身**：一条 look = 一个镜头的完整 Ref2VA 六段式，自包含，不依赖任何外部共享段。
- 规则条文禁止以「铁律／禁止／不要……」的清单体出现在 prompt 正文；要转写成**正向英文画面描述**（`His lips stay firmly closed.` / `no face and no lips are visible at all`）＋ `detailed_description` 里的一句风格/约束句。
- 角色名只在 `subject_definitions` 里出现一次；台词块只允许 `<Subject N> (S1) says … <d>[Chinese] …</d>`。

## 正确落地：Ref2VA 六段式

每条 look 严格六段、顺序固定（见 `references/ref-en.txt`）：

```
subject_definitions:   <Subject 1> … from <Picture 1>: 要保留的特征
summary:               [reference generation] 一段英文概述本镜
retention_analysis:    逐标签 fully_preserved / attribute_transfer
detailed_description:  风格句 → [Shot 1] … → At 00:0X.000 切镜 …
overall_soundscape:    环境声与物理声
non_diegetic_music:    N/A
```

要点：
- 描述段**英文**；台词/歌词保**原文**，只写在 `<d>[Chinese] …</d>` 内。
- 单镜时间码从 `00:00` 起算，切镜用 `At 00:04.000 the shot cuts to …`。
- `<Picture N>` 的 N 必须与该条 look 的 `lookRefAssetIds` **顺序一一对应**（`batchMultiLook` 一行 CSV，如 `275,273,277` → Picture 1/2/3）。
- 画外音写 `off-screen … narrates`，并紧跟一句 `while his lips remain completely closed and he performs no mouth movement at all`。

## 口播时长审计（写之前先算）

中文自然口播 ≈ **4 字/秒**。每句台词按字数给窗口，宁松勿挤；挤不下就删句，不要让模型赶。

| 反例 | 症状 |
|---|---|
| 16 字台词给 3 秒 | 溢出 → 胡言乱语、口型对不上 |
| 三句共 42 字塞进 8 秒 | 必崩 → 删到两句 |
| 11 字报价给 1 秒 | 必崩 → 至少给 3 秒 |

配套写法：
- 明确「本镜总共几句人声」，并给每句留白边界（`At 00:03.000 … neither man speaks and both keep their lips closed for one second.`）。
- 收口句写「念完最后一个字立刻闭嘴」：`The instant he finishes the final syllable he closes his lips and says nothing more, adding no extra words, no exclamations and no laughter.`
- 无人脸段落显式声明：`no face and no lips are visible at all`。
- 独处内心戏 → **画外第一人称旁白**，画内无人开口。

## 验收清单（跑小样后逐条看）

- [ ] 开场没有念任何规则文字 / 角色名 / 段落标题
- [ ] 出现的人声全部能在 `<d>` 里找到原文，无即兴、无外语、无含糊音节
- [ ] 口型不早于台词、不在台词结束后继续开合
- [ ] 无人声段落里没有人开口
- [ ] 画外旁白期间画内人物嘴唇闭合
- [ ] `<Picture N>` 与参考图顺序一致，身份/场景未串
- [ ] 特效（气体等）颜色形态与道具样片一致，不铺满全屏、不过曝

## 排查顺序（视频出问题时）

1. 先 `canvas_get_node` 看 `systemPrompt` 是否非空 —— 非空即首要嫌疑。
2. 再看该条 look 是否为六段式、台词是否只在 `<d>` 内。
3. 再算口播时长（字数 ÷ 4）。
4. 最后才怀疑参考图或引擎参数。
