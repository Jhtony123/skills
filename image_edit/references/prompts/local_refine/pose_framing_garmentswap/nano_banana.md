# 局部重绘 · 换装 · nano_banana

红框烧进像素之后，把代码块放进 `omni_compose --mode local_refine` 的 `template`。图1 是烧过框的成品，图2 是这一处特写。一次只修一个框。`forbid`：`drape`、`hang`、`cape`。尖括号由 omni 填成英文。

```
Change only the marked region at <English place on the garment, one place>.
In that region, match 图2: <one visible difference, in English>.
图2 supplies that region only. Do not copy 图2's light or background onto the frame.
The person, the pose, the camera, the unmarked clothes, the light, and the background stay as in 图1.
The red rectangle and the note on 图1 are editor marks. Remove them and restore the covered pixels to the surrounding cloth, skin, or backdrop.
```
