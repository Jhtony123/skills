# 换装 · image25（全能图片 G / gpt-image-2.5-sunburst）

写词只读本文件。正文英文。图号保持 `图1`。面料词不进模板。代码块放进 `template`，尖括号留给 omni。件名和颜色用英文，例如 `dark grey coat`，不要写成「黑色外套」，也不要只写 `coat`。两件颜色接近时，各加一个能分开的特征（长度、领口或门襟）。

DETAILS 默认只有最后那一行。只有某张参考图确实有扣子、logo、印花或清楚文字时，才在那一行前面加一句英文，不要留 `Buttons (图N):` 这种空槽，不要写 has no buttons，不要写 engraving，除非字迹清楚到可以引用原文。

裁切档用下面的 Framing 行。全身档把 Framing 换成：`Framing: full body as in 图1, head to feet, the bottom edge on the ground, the feet and the ground visible.` 全身档不要写 "do not appear"。相机句两种档都留。下缘落点以这次 compose 看图1 写下的那一处为准，不要用以前 `omni_recognize --verify-tier` 的 mid-thigh / upper calves 去改它。那次复核只区分全身和裁切。

```
[REFERENCE ROLES] 图1 is the only source for the person, body, pose, camera, background and lighting. The clothes she wears in 图1 are not adopted.
图2 = <English name and colour>. 图3 = <English name and colour>.
图2 and 图3 are garment references only. Ignore any person, body, pose, background, lighting, camera or unrelated garment in them.

[EXECUTION] Dress the 图1 person in the 图2 <garment> and the 图3 <garment>.
Her facial identity, hairstyle, body proportions, pose, limb positions, hand positions, head angle, gaze and expression stay as in 图1.
The camera position, distance, angle, perspective and composition stay as in 图1.
Each garment keeps the colour, silhouette, proportions, construction, neckline, shoulder line, sleeve shape, length, hem shape and fastening placement shown in its own reference.
The garments follow her body without changing her body shape or pose.
The <outerwear> is worn: both arms are inside its sleeves from shoulder to wrist, the shoulder seams sit on her shoulder points, and the front panels lie along her torso.
The <outerwear> is the outermost layer and overlaps the <bottom>'s waistband.
Framing: the bottom edge of the frame falls at <one place only: mid-thigh or the upper calves> as in 图1; <her feet, the ground and the lower part of the skirt> do not appear.
Background and lighting stay as in 图1.

[DETAILS] 图2 and 图3 show no buttons, logos, prints or readable text — do not invent any.

[DO NOT CHANGE] Do not adopt the clothes from 图1. Do not change her identity, body shape, pose or camera. Do not take a body, pose or background from 图2 or 图3. Do not merge the garments or let their colours bleed. Do not add text or watermarks.
```

没给鞋、全身档又拍得到脚，加一句：`The shoes stay the ones already on her in 图1.`

出图后才升级。一次只补最大的那一处，主脑写进已有成稿，不要再跑 compose。例如长度不对只加：`The skirt length must match the visible length in 图3, with no shortening or extension.`
