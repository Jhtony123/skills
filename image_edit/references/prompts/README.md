# 提示词模板

路径：`references/prompts/<场景id>/<引擎>.md`。写词只打开命中的那一份。

| 场景 id | nano_banana | image25 | qwen_image_21 |
|---|---|---|---|
| `pose_framing_garmentswap` | `pose_framing_garmentswap/nano_banana.md` | `pose_framing_garmentswap/image25.md` | `pose_framing_garmentswap/qwen_image_21.md` |
| `pose_framing_keepface` | `pose_framing_keepface/nano_banana.md` | `pose_framing_keepface/image25.md` | `pose_framing_keepface/qwen_image_21.md` |
| `pose_framing_changeface` | `pose_framing_changeface/nano_banana.md` | `pose_framing_changeface/image25.md` | `pose_framing_changeface/qwen_image_21.md` |

`nano_banana` 含 Nano Banana 2。`gpt_image` 用 `image25.md`。`qwen_image_21` 是 Qwen-Image-2.1，成稿中文一段，正文图号写 `<imageN>`。旧档 `qwen_edit`（1–3 张、写 `图N`）不要用这些文件。

局部重绘模板在 `local_refine/<场景id>/` 下。红框烧进像素之后才用，经 `omni_compose --mode local_refine`。图1 是烧过框的图，图2 是这一处特写。不要在 `omni_compare` 里写这句。
