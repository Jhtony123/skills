# 换脸不换衣 · nano_banana（含 Nano Banana 2）

写词只读本文件。图2 是人与姿势，图1 只是衣服。代码块放进 `template`。两句镜头只留一套。没有 logo、文字、图案就删掉 marks 那一行。带袖件保留穿上那一句。`forbid`：`drape`、`hang`、`cape`。

背景若用户指定沿用图1，把 `Background and light stay as in 图2` 改成 `as in 图1`。

```
Using 图2 as the person and the body, and 图1 as the clothes only, make one photograph.
The person is the person in 图2. Her body matches 图2: <pose, one sentence>.
The camera is a <cropped: medium-full shot matching 图2, the frame ending at <mid-thigh / the upper calves> / full-body: full-length shot matching 图2, head to feet, the ground visible, the same camera distance as 图2>.
Background and light stay as in 图2.
Dress her in the clothes from 图1. The clothes and their cloth are the clothes in 图1.
She wears each sleeved garment with both arms inside the sleeves from shoulder to wrist, and the shoulder seams sit on her shoulder points.
<marks on 图1, only when visible>.
```
