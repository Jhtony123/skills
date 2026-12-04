# 换脸不换衣 · image25

写词只读本文件。图2 是脸与姿势，图1 是衣服。裁切档用下面全文。全身档删掉 `[FRAMING PRIORITY]` 和 `[AVOID]` 里的 full-body 那句，在 `[EXECUTION]` 后改成：头到脚入镜，下缘在地面，脚与地面可见，景别与图2 相同。

```
[IDENTITY LOCK · 图2 ONLY] Facial identity comes from 图2 alone. Lock every item:
<face shape; eye shape; nose; lips; jaw; skin; age; build; hairstyle and hair colour>.
All of the above come from 图2.

[REFERENCE ROLES] 图1 = garments only (<each item: colour / cut / length>). The face and the pose in 图1 are not adopted.
图2 = the person, the pose and the camera. The clothes in 图2 are not adopted.

[图1 AUTHORITY] The face in 图1 is not adopted. The output face is the face from 图2.

[GARMENT LOCK · 图1 ONLY] The garments come from 图1: <each item>. Fit them to 图2's body without changing colour, cut or length.

[EXECUTION] Pose, framing and crop all follow 图2. Framing for this look: the bottom edge falls at <mid-thigh / the upper calves>; <feet and the ground> do not appear.

[FRAMING PRIORITY] The crop follows 图2. 图1 being full body does not make this look full body. Do not pull the camera back to show parts 图2 did not photograph.

[DO NOT CHANGE] Do not adopt the face from 图1. Do not adopt the clothing from 图2. Do not add text or watermarks.

[AVOID] extra hands or feet, distorted proportions, text and watermarks.
```
