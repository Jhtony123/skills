#!/usr/bin/env python
"""omni_recognize - structured image recognition via the omni utility model.

Why this exists
---------------
The main agent reading images through multimodal_upload drifts (it once reported
"black cami + black shorts" for a character actually wearing a pink coat, cream
ribbed knit, plaid mini skirt and brown knee-high boots - two independent models
disagreed with it). For the pose_framing_keepface scene the recognition step must be
deterministic and machine-readable, so this script calls the omni model directly
and returns a FIXED JSON schema per image. Look prompts are NOT built from
this JSON. omni_compose.py sends the main agent's template plus the reference
images to omni and returns the finished prompt. This script remains for audits
and for omni_compare --from-recognize.

Division of labour:
  * pose_toolkit.py  -> deterministic pixel work (sheet / band / measure / accept)
  * omni_compose.py  -> one omni call per look: template + images -> prompt
  * omni_recognize.py-> optional per-image JSON (compare / audit), not for writing prompts
  * main agent       -> picks the template, patches canvas, never re-recognises or rewrites the prompt

Backend
-------
bailian CLI (`bl omni --image <file> --text-only --output json`). Invoked as
`node <runtime>/node.exe <bailian.mjs>` because a Python subprocess does not go
through the sidecar's `bl` command rewrite. Auth comes from DASHSCOPE_API_KEY in
the environment (Settings -> 阿里百炼); this script never handles the key.

Image policy
------------
* Long edge capped at --max-edge (default 2048 = "2K"). Bigger images are slow
  and give the model no extra accuracy for garment / framing reads.
* JPEG quality --quality (default 90).
* Batch: one call per unique image (models and garments are recognised once,
  not once per look). --gap spaces *starts* (default 2.0) for QPS.
  --max-inflight (default 1 = legacy sequential; batch jobs may use 2)
  allows overlapping waits without bursting at t=0.
* Retry: --retry (default 2) extra attempts per image; JSON parse failure counts
  as a failure.

Modes
-----
  --mode pose_framing_keepface (default)
      slot1 (--hero) = identity + garment source; slot2 (--refs) = pose + framing source.
      Output keeps the character's face and clothes, changes pose only.
  --mode pose_framing_changeface
      slot1 (--hero) = GARMENT source only; slot2 (--refs) = IDENTITY + pose + framing source.
      Output wears slot1's clothes on slot2's face. Prompts and required keys are swapped
      accordingly (garment_lock_zh from slot1, identity_anchor_zh from slot2).
  --mode pose_framing_garmentswap  (dress the model in user-supplied garments)
      slot1 (--hero / --refs / --refs-dir) = MODEL image(s): identity + pose + framing + background.
      slot2..N = garments via --garments / --garments-dir, fabric/hardware close-ups via --materials.
      Missing model or missing garments -> exit 2 (deliberate: every look would be wrong).
      Image order is the fixed scene contract: model first, then garments by wearing order
      (outerwear -> inner -> bottom -> shoes -> bag -> accessory), then material macros last.

Look combos (garmentswap only)
------------------------------
  One look = one model + one outfit. NO cartesian product is ever expanded.
  * 1 model, no --looks        -> one implicit look using all garments.
  * >=2 models OR >=2 outfits  -> --looks is MANDATORY, else exit with an error.
  * --outfit "NAME=aid,aid" defines a named outfit (repeatable).
  * --looks "modelTag:outfitName,..." lists the combos explicitly. Every model that
    should appear needs its own entry, even when all models share one outfit:
    --looks "modelA:set1,modelB:set1,modelC:set1".
  * SHORTHAND: the ":outfitName" part is optional -> --looks "modelA,modelB,modelC".
    An entry without an outfit name gets ALL --garments items, so this shorthand is the
    right form for the common "one outfit, many models" case (no --outfit needed at all).
    Use the explicit form only when different models wear different outfits.
    Caveat: if you defined >=2 --outfit entries, the shorthand is ambiguous -> every
    model would receive every garment merged into one outfit. Name the outfits.
  Model tags are assigned internally as modelA, modelB, ... (letters up to 26, then
  model27, model28, ...). They are NOT the filenames and NOT Chinese labels. A tag that
  does not exist does NOT fail the run - it prints
  "[WARN] --looks: model tag X not in plan (have: ...)" and silently drops that look,
  so you would simply get fewer looks. Run --dry-run first to read the real tag list from
  the plan table (left column), or pass a dummy tag and read the "have:" list in the WARN.

Usage
-----
  # PREFERRED on Windows / any path with spaces or CJK: Write a JSON plan, then:
  python omni_recognize.py --args-file output/files/rec/plan.json
  # plan.json keys match CLI dests, e.g.
  #   {"mode":"pose_framing_garmentswap","hero":["C:\\\\...\\\\模特 拷贝.jpg"],
  #    "garments":["C:\\\\...\\\\外套.png"],"out":"output/files/rec","verify_tier":true}

  # asset ids (no spaces) can still go on the command line:
  python omni_recognize.py --hero 169 --refs 170,171,172,173,174 --out output/files/rec
  python omni_recognize.py --mode pose_framing_changeface --hero 169 --refs 170,171 --out output/files/rec_fs
  python omni_recognize.py --hero 169 --refs 170 --dry-run
  python omni_recognize.py --mode pose_framing_garmentswap --hero 262 --garments 256,261 \
      --materials 257,258,259,260 --verify-tier --out output/files/rec
  python omni_recognize.py --mode pose_framing_garmentswap --hero 262,263,264,265,266 \
      --garments 256,261 --materials 257,258,259,260 --outfit "set1=256,261" \
      --looks "modelA:set1,modelB:set1,modelC:set1,modelD:set1,modelE:set1" \
      --verify-tier --image-budget 14 --out output/files/rec

Outputs
-------
  <out>/scaled/<tag>.jpg        the <=2K image actually sent
  <out>/raw/<tag>.raw.json      verbatim model payload (audit trail)
  <out>/<tag>.json              parsed, schema-validated result
  <out>/recognize.json          combined manifest + prompt_builder hints

Conventions
-----------
* Prints are ASCII only ([OK] / [WARN] / [ERR]).
* Exit 0 when every requested image produced valid JSON; 1 if any failed.
* Never invents fields: unseen things come back as "not visible".
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))
from omni_backend import RateLimiter  # noqa: E402

try:
    from PIL import Image
except Exception:  # pragma: no cover
    print("[ERR] Pillow required: pip install pillow")
    raise SystemExit(2)

IMG_EXT = (".jpg", ".jpeg", ".png", ".webp", ".bmp")

# --------------------------------------------------------------------------
# fixed prompts - one per role, strict JSON, no free text
# --------------------------------------------------------------------------
COMMON_RULES = (
    "你是图像结构化识别器。只输出一个 JSON 对象。\n"
    "硬性要求：①禁止 Markdown 代码块（不要 ```）②禁止任何解释文字、前后缀、注释 "
    "③所有字段值用简体中文（短语，不要长句）④只描述画面中真实可见的内容，"
    "不可见或不确定的字段填 \"not visible\"，禁止推测、禁止补全、禁止套用常见穿搭 "
    "⑤布尔字段填 true/false 而非字符串 ⑥输出必须是可被 json.loads 解析的合法 JSON。\n"
)

HERO_PROMPT = COMMON_RULES + (
    "这张图是【角色原图】：后续图像编辑中，此人的身份与整套服装必须保持不变。\n"
    "身份锚点要写得**可判别**：具体到形状/颜色/位置，禁止用「五官精致」「气质好」这类无信息形容词。\n"
    "请精确提取，字段如下（键名照抄，顺序不限）：\n"
    "{\n"
    '  "role": "hero",\n'
    '  "face_shape": "脸型（鹅蛋/圆/方/心形/长…）",\n'
    '  "eyes": "眼形 + 眼皮（单/双）+ 瞳色 + 眉眼间距 + 眉形眉色",\n'
    '  "nose": "鼻梁高低 + 鼻头形状 + 鼻翼宽窄",\n'
    '  "lips": "唇形 + 厚薄 + 唇色",\n'
    '  "jaw_chin": "下颌线 + 下巴形状",\n'
    '  "skin": "肤色深浅 + 肤质 + 可见的痣/雀斑/疤痕（写清位置；没有填 none）",\n'
    '  "apparent_age": "表观年龄段",\n'
    '  "face_proportion": "三庭五眼比例特征（如 中庭偏长/眼距偏宽）",\n'
    '  "body_proportion": "头身比 + 体型（如 约7.5头身、纤细）",\n'
    '  "hair": "发型 + 发色 + 长度 + 分缝 + 发质（直/卷）+ 发际线特征",\n'
    '  "makeup": "妆容浓淡与重点部位",\n'
    '  "expression": "当前表情（仅记录；后续可改）",\n'
    '  "outfit_layers": [{"item": "单品名", "color": "颜色", "detail": "材质/款式细节"}],\n'
    '  "outfit_top": "最外层上装一句话汇总",\n'
    '  "outfit_bottom": "下装一句话汇总（含长度）",\n'
    '  "shoes": "鞋款式+颜色+跟型（脚不可见填 not visible）",\n'
    '  "accessories": ["配饰逐件（含佩戴位置）"],\n'
    '  "signature_items": ["最具识别度的 1-3 个标志性特征（用于身份锚定）"],\n'
    '  "background": "背景颜色与环境",\n'
    '  "lighting": "光位方向与软硬",\n'
    '  "pose": "当前姿态一句话（仅记录；后续会被参考图覆盖）",\n'
    '  "framing_tier": "full_body 或 cropped",\n'
    '  "bottom_edge": "画面下缘切在哪里 / 落在地面",\n'
    '  "feet_visible": true,\n'
    '  "ground_visible": true,\n'
    '  "visible_garment_scope": "画面内可见到哪些服装部件（用于限定不变量作用域）",\n'
    '  "identity_anchor_zh": "把 face_shape/eyes/nose/lips/jaw_chin/skin/hair/apparent_age/body_proportion/signature_items "\n'
    '                          "压缩成一句 80-140 字的中文身份锚点描述，只含可判别的具体特征，"\n'
    '                          "不含服装、不含背景、不含姿态、不含情绪形容词"\n'
    "}\n"
    "注意：outfit_layers 要按穿着层次逐件列出（外套/内搭/下装分开），不要合并。\n"
    "identity_anchor_zh 是本任务最关键的输出——它会被直接写进图像编辑提示词来锁定人脸，"
    "务必具体、可判别、不含服装与环境信息。"
)

REF_PROMPT = COMMON_RULES + (
    "这张图是【姿势参考图】：后续只采纳它的姿态与镜头取景，其中的人物、面容、发型、"
    "妆容、服装、背景一律不采纳。\n"
    "请精确提取，字段如下（键名照抄，顺序不限）：\n"
    "{\n"
    '  "role": "pose_ref",\n'
    '  "subject_count": 1,\n'
    '  "pose": "整体姿态一句话",\n'
    '  "weight": "重心落在哪条腿/身体轴线",\n'
    '  "arms": "双臂位置与角度",\n'
    '  "hands": "双手具体动作（是否持物、放在哪）",\n'
    '  "legs": "双腿关系（并拢/交叉/前后/弯曲）",\n'
    '  "head": "头部朝向与倾斜",\n'
    '  "gaze": "视线方向",\n'
    '  "camera_height": "机位相对人物的高度（平视/俯拍/仰拍）",\n'
    '  "framing_tier": "full_body 或 cropped",\n'
    '  "bottom_edge": "画面下缘切在身体哪个部位（如 大腿中段/膝盖/小腿/脚踝）或落在地面",\n'
    '  "feet_visible": false,\n'
    '  "ground_visible": false,\n'
    '  "head_room": "头顶留白多少（无/少量/较多）",\n'
    '  "subject_height_ratio": 0.0,\n'
    '  "ignored_outfit": "参考图人物所穿服装（仅记录，声明不采纳）",\n'
    '  "ignored_background": "参考图背景（仅记录，声明不采纳）"\n'
    "}\n"
    "framing_tier 判定规则（严格执行，先看画面最底边再下结论）：\n"
    "  - 只有当【脚或鞋完整可见】且【画面最底边是地面/阴影而非身体】两条同时成立，才允许填 \"full_body\"；\n"
    "  - 只要画面最底边切在身体上（大腿/膝/小腿/脚踝任一处），或看不到完整的脚，一律填 \"cropped\"；\n"
    "  - 人物站姿完整、头顶留白多、看起来像全身照，都**不构成** full_body 的依据；\n"
    "  - 判不准时填 \"cropped\"（宁可保守：把 cropped 误判成 full_body 会让提示词强行补出脚与地面，代价远高于反向）。\n"
    "bottom_edge 必须写明最底边切在哪个身体部位（如 \"大腿中段\" / \"小腿下段、脚踝上方\"）或 \"落在地面\"。\n"
    "tier_evidence 用一句话写明你据以判档的可见证据（看到了什么、最底边是什么）。\n"
    "subject_height_ratio 填人物头顶到脚底（或到下缘）占画面高度的比例，0~1 的小数，估不准填 0。"
)

# --------------------------------------------------------------------------
# pose_framing_changeface mode prompts: identity comes from the REFERENCE image, the "hero"
# slot is only a garment source. Prompts are swapped accordingly.
# --------------------------------------------------------------------------
GARMENT_PROMPT = COMMON_RULES + (
    "这张图是【服装参考图】：后续图像编辑中，只有它的服装会被采纳；"
    "它的人物面容、发型、妆容、肤色、体型、年龄、姿势一律不采纳（脸会换成另一张参考图的人）。\n"
    "请只提取服装与画面环境，字段如下（键名照抄）：\n"
    "{\n"
    '  "role": "garment",\n'
    '  "outfit_layers": [{"item": "单品名", "color": "颜色", "detail": "材质/版型/图案/长度"}],\n'
    '  "outfit_top": "最外层上装一句话汇总",\n'
    '  "outfit_inner": "内搭一句话汇总（无内搭填 none）",\n'
    '  "outfit_bottom": "下装一句话汇总（含长度）",\n'
    '  "shoes": "鞋款式+颜色+跟型（脚不可见填 not visible）",\n'
    '  "accessories": ["配饰逐件，含佩戴位置"],\n'
    '  "garment_style": "整套穿搭风格一句话（如 甜酷通勤/学院风）",\n'
    '  "garment_fit_note": "版型与贴合特征（如 收腰、 oversize、A 字摆）",\n'
    '  "background": "背景颜色与环境",\n'
    '  "lighting": "光位方向与软硬",\n'
    '  "visible_garment_scope": "画面内可见到哪些服装部件",\n'
    '  "ignored_identity": "本图人物的面容/发型/体型特征（仅记录，声明不采纳）",\n'
    '  "garment_lock_zh": "把上面所有服装与配饰压缩成一段 80-160 字的中文服装锁定描述，"\n'
    '                      "逐件写清款式/颜色/材质/图案/长度，不含人物身份、不含姿态、不含情绪形容词"\n'
    "}\n"
    "注意：outfit_layers 按穿着层次逐件列出（外套/内搭/下装分开），不要合并。\n"
    "garment_lock_zh 会被直接写进图像编辑提示词来锁定服装，务必逐件、具体、可判别。"
)

REF_SWAP_PROMPT = COMMON_RULES + (
    "这张图是【身份与姿势参考图】：后续图像编辑中，它的**人脸身份**与**姿势取景**都会被采纳，"
    "但它自己的服装一律不采纳（服装来自另一张服装参考图）。\n"
    "身份锚点要写得**可判别**：具体到形状/颜色/位置，禁止用「五官精致」「气质好」这类无信息形容词。\n"
    "请提取，字段如下（键名照抄）：\n"
    "{\n"
    '  "role": "identity_pose_ref",\n'
    '  "subject_count": 1,\n'
    '  "face_shape": "脸型",\n'
    '  "eyes": "眼形 + 眼皮（单/双）+ 瞳色 + 眉眼间距 + 眉形眉色",\n'
    '  "nose": "鼻梁高低 + 鼻头形状 + 鼻翼宽窄",\n'
    '  "lips": "唇形 + 厚薄 + 唇色",\n'
    '  "jaw_chin": "下颌线 + 下巴形状",\n'
    '  "skin": "肤色深浅 + 肤质 + 可见的痣/雀斑/疤痕（写清位置；没有填 none）",\n'
    '  "apparent_age": "表观年龄段",\n'
    '  "face_proportion": "三庭五眼比例特征",\n'
    '  "body_proportion": "头身比 + 体型",\n'
    '  "hair": "发型 + 发色 + 长度 + 分缝 + 发质 + 发际线",\n'
    '  "makeup": "妆容浓淡与重点部位",\n'
    '  "signature_items": ["最具识别度的 1-3 个面部/发型标志特征"],\n'
    '  "identity_anchor_zh": "把 face_shape/eyes/nose/lips/jaw_chin/skin/hair/apparent_age/body_proportion/'
    'signature_items 压缩成一句 80-140 字的中文身份锚点，只含可判别的具体特征，'
    '不含服装、不含背景、不含姿态、不含情绪形容词",\n'
    '  "pose": "整体姿态一句话",\n'
    '  "weight": "重心落在哪条腿/身体轴线",\n'
    '  "arms": "双臂位置与角度",\n'
    '  "hands": "双手具体动作（是否持物、放在哪）",\n'
    '  "legs": "双腿关系（并拢/交叉/前后/弯曲）",\n'
    '  "head": "头部朝向与倾斜",\n'
    '  "gaze": "视线方向",\n'
    '  "camera_height": "机位相对人物的高度（平视/俯拍/仰拍）",\n'
    '  "framing_tier": "full_body 或 cropped",\n'
    '  "bottom_edge": "画面下缘切在身体哪个部位（如 大腿中段/小腿下段、脚踝上方）或落在地面",\n'
    '  "feet_visible": false,\n'
    '  "ground_visible": false,\n'
    '  "head_room": "头顶留白多少（无/少量/较多）",\n'
    '  "subject_height_ratio": 0.0,\n'
    '  "ignored_outfit": "本图人物所穿服装（仅记录，声明不采纳）",\n'
    '  "ignored_background": "本图背景（仅记录）",\n'
    '  "tier_evidence": "一句话写明你据以判档的可见证据（看到了什么、最底边是什么）"\n'
    "}\n"
    "framing_tier 判定规则（严格执行，先看画面最底边再下结论）：\n"
    "  - 只有当【脚或鞋完整可见】且【画面最底边是地面/阴影而非身体】两条同时成立，才允许填 \"full_body\"；\n"
    "  - 只要画面最底边切在身体上（大腿/膝/小腿/脚踝任一处），或看不到完整的脚，一律填 \"cropped\"；\n"
    "  - 人物站姿完整、头顶留白多、看起来像全身照，都**不构成** full_body 的依据；\n"
    "  - 判不准时填 \"cropped\"（把 cropped 误判成 full_body 会让提示词强行补出脚与地面，代价远高于反向）。\n"
    "identity_anchor_zh 是本任务最关键的输出——它会被直接写进提示词来锁定输出人物的脸。"
)

HERO_REQUIRED = ("role", "hair", "outfit_top", "outfit_bottom", "shoes", "background",
                 "lighting", "framing_tier", "bottom_edge", "feet_visible", "ground_visible")
REF_REQUIRED = ("role", "pose", "framing_tier", "bottom_edge", "feet_visible", "ground_visible")
GARMENT_REQUIRED = ("role", "outfit_layers", "outfit_top", "outfit_bottom", "shoes",
                    "background", "lighting", "garment_lock_zh")
REF_SWAP_REQUIRED = ("role", "identity_anchor_zh", "pose", "framing_tier", "bottom_edge",
                     "feet_visible", "ground_visible")

# --------------------------------------------------------------------------
# pose_framing_garmentswap: model (identity+pose) + N garment items + texture macros
# --------------------------------------------------------------------------
# Filename keywords are only a HINT. The omni model returns its own
# garment_category; on disagreement we WARN and trust the model (user filenames
# are often loose, e.g. "IMG_2043.jpg" or "新到的那件.jpg").
FILENAME_CATEGORY_RULES = [
    # material_macro is checked FIRST on purpose: "外套材质" / "外套袖子细节"
    # must not be read as separate garments (that would invent extra clothing).
    ("material_macro", ("材质", "特写", "面料", "纹理", "细节", "近景", "局部", "微距",
                        "macro", "texture", "fabric", "detail", "closeup", "close-up")),
    ("outerwear", ("外套", "大衣", "风衣", "夹克", "西装", "羽绒", "棉服", "皮衣", "开衫",
                   "coat", "jacket", "blazer", "outer")),
    ("inner_top", ("内搭", "内衣", "上衣", "衬衫", "恤", "毛衣", "针织", "卫衣", "吊带", "背心",
                   "打底", "top", "shirt", "knit", "sweater", "tee")),
    ("bottom", ("裤", "裙", "半身裙", "连衣裙", "短裤", "牛仔", "西裤", "pants", "skirt",
                "jeans", "trousers", "dress", "bottom")),
    ("shoes", ("鞋", "靴", "高跟", "shoe", "boot", "sneaker", "heel")),
    ("bag", ("包", "手袋", "bag", "purse", "tote")),
    ("accessory", ("配饰", "帽", "围巾", "腰带", "皮带", "项链", "耳环", "戒指", "袜",
                   "hat", "scarf", "belt", "necklace", "earring", "ring", "sock", "accessor")),
]
# wearing order, outermost first -> becomes the 图N numbering order
CATEGORY_ORDER = ["outerwear", "inner_top", "bottom", "shoes", "bag", "accessory",
                  "material_macro"]
CATEGORY_ZH = {"outerwear": "外套", "inner_top": "内搭/上装", "bottom": "下装",
               "shoes": "鞋", "bag": "包", "accessory": "配饰", "material_macro": "材质特写",
               "unknown": "未分类"}

GARMENT_ITEM_PROMPT = COMMON_RULES + (
    "这张图是【单件衣物素材】（平铺图 / 挂拍图 / 人台图 / 局部图均可能）。"
    "后续图像编辑中，模特会穿上这件衣物，因此必须精确到可复现。\n"
    "请提取，字段如下（键名照抄）：\n"
    "{\n"
    '  "role": "garment_item",\n'
    '  "garment_category": "outerwear / inner_top / bottom / shoes / bag / accessory 之一（按图中实物判断，不要照抄文件名）",\n'
    '  "item_name": "单品名称（如 长款翻领大衣）",\n'
    '  "color": "主色 + 辅色/拼接色",\n'
    '  "material": "材质（如 羊毛、针织、牛仔、皮革；不确定填 疑似XX）",\n'
    '  "silhouette": "版型（如 宽松直筒 / 收腰A字 / oversize / 修身）",\n'
    '  "length": "长度描述（如 及膝、及踝、短款至腰）",\n'
    '  "closure": "门襟与扣合方式（如 单排扣、双排扣、拉链、系带、无扣敞开；不可见填 not visible）",\n'
    '  "collar": "领型（如 翻领、高领、圆领、V领；不适用填 none）",\n'
    '  "sleeve": "袖型与袖长（如 长袖落肩、无袖；不适用填 none）",\n'
    '  "pattern": "图案（如 格纹、纯色、条纹、印花；写清图案构成与配色）",\n'
    '  "details": ["工艺细节逐条（如 袖口蕾丝边、领口褶边、开衩、口袋、明线）"],\n'
    '  "shot_type": "flat_lay / hanger / mannequin / on_body / close_up",\n'
    '  "visible_scope": "图中实际可见的部位（如 仅上半身、完整、仅袖口局部）",\n'
    '  "garment_lock_zh": "把这件衣物压缩成 40-90 字的中文锁定描述：名称+颜色+材质+版型+长度+领型袖型+图案+关键工艺细节。"\n'
    '                      "只描述这件衣物本身，不含模特、不含背景、不含搭配建议"\n'
    "}\n"
    "注意：只描述**这一件**；若图中出现多件衣物，以画面主体（占比最大/居中）那件为准，并在 details 里注明还有其它衣物未采纳。"
)
GARMENT_ITEM_REQUIRED = ("role", "garment_category", "item_name", "color", "material",
                         "silhouette", "pattern", "garment_lock_zh")

MATERIAL_PROMPT = COMMON_RULES + (
    "这张图是【面料/工艺近距离特写】：会被采纳的是**面料质感**与**五金配件结构**两类信息；\n"
    "图中出现的任何人物、模特、服装整体款式、背景一律不采纳。\n"
    "⚠️ 特写的主体**可能是五金件而不是面料**（纽扣/拉链头/锁眼/铆钉/日字扣等）。\n"
    "这类信息一旦漏掉，出图就画不出孔洞与刻字，且**无法靠提示词补救**，必须如实提取。\n"
    "请提取，字段如下（键名照抄）：\n"
    "{\n"
    '  "role": "material_macro",\n'
    '  "macro_subject": "fabric（面料为主）/ hardware（五金配件为主）/ mixed",\n'
    '  "material_name": "材质名称（如 羊毛呢、罗纹针织、真丝、牛仔、灯芯绒）",\n'
    '  "weave_texture": "织法与纹理（如 斜纹、罗纹竖条、平纹、绒面、颗粒感）",\n'
    '  "sheen": "光泽（哑光 / 微光 / 亮面 / 金属光泽）",\n'
    '  "thickness_drape": "厚度与垂坠感（如 厚实挺括、轻薄垂顺、有骨架感）",\n'
    '  "surface": "表面细节（起绒、磨毛、压褶、刺绣、涂层；没有填 none）",\n'
    '  "color_read": "特写下读到的颜色（可能与整体图略有差异，如实描述）",\n'
    '  "scale_hint": "画面里可见的纹理尺度（如 罗纹间距约1cm、格纹单元约3cm；估不准填 unknown）",\n'
    '  "hardware_count": "画面中可见的五金件数量（纽扣/拉链头等；没有填 0）",\n'
    '  "hardware_shape_color": "五金件形状 + 颜色 + 花纹（如 圆形、玳瑁纹棕黄相间、哑光树脂）",\n'
    '  "hardware_holes": "孔洞**数量**与**排列**（如 四孔、2x2 方阵；两孔、横向一排；无孔填 none）",\n'
    '  "hardware_hole_shape": "单个孔洞的形状与孔缘（圆形实心穿孔/椭圆/长条形；孔缘是否有倒角或凹陷；孔内是否有深色阴影）",\n'
    '  "hardware_material": "五金件材质与光泽（树脂/牛角/贝壳/金属/木质；哑光/微光/亮面/半透明）",\n'
    '  "hardware_edge": "扣缘/件缘形态（外圈圆润凸缘、平边、有凹槽；扣面平/微内凹/凸起）",\n'
    '  "hardware_thread": "缝线：有无、**线色**、走线方向（纵向/横向/十字交叉）；无可见缝线填 none，不要推测",\n'
    '  "hardware_marking": "表面刻字/logo/压印：**有则原文照抄**（大小写与空格照原样），并写明位置（左半/右半/居中）、行数与刻法（阴刻凹陷/阳刻凸起/印刷）；没有填 none",\n'
    '  "hardware_other": "其它结构：锁眼形状与绕线、拉链齿、铆钉、金属光泽等（没有填 none）",\n'
    '  "hardware_lock_zh": "30-80 字中文五金锁定描述：数量+形状+颜色花纹+孔洞数与排列+缝线+刻字原文。'
    '只写真实可见项，无该项写「无」；macro_subject=fabric 且无五金时整段填 none",\n'
    '  "binding_target": "若特写明显属于某类衣物则填 outerwear/inner_top/bottom/shoes/bag/accessory，判不出填 unknown",\n'
    '  "material_lock_zh": "30-70 字的中文材质锁定描述：材质名+织法纹理+光泽+厚度垂坠+表面细节。不含款式、不含人物、不含背景"\n'
    "}\n"
    "特写的作用是**让面料质感与五金结构可复现**，不要把它当成一件新衣物来描述款式。\n"
    "hardware_* 各字段只在**画面里真的看得见**时填写；看不见的填 none，**禁止按常见大衣纽扣推测**（如默认四孔/默认有刻字）。"
)
MATERIAL_REQUIRED = ("role", "macro_subject", "material_name", "weave_texture", "sheen",
                     "material_lock_zh", "hardware_lock_zh")


def filename_category(name: str) -> str:
    """Classify by filename keywords. Returns category id or 'unknown'."""
    low = (name or "").lower()
    for cat, kws in FILENAME_CATEGORY_RULES:
        for kw in kws:
            if kw.lower() in low:
                return cat
    return "unknown"


# mode -> (hero-slot role, ref-slot role). The two scenes are mirror images:
#   pose_framing_keepface : identity+garment from slot1, pose+framing from slot2
#   pose_framing_changeface    : garment from slot1, identity+pose+framing from slot2
MODE_ROLES = {
    "pose_framing_keepface": ("hero", "pose_ref"),
    "pose_framing_changeface": ("garment", "identity_pose_ref"),
    # garmentswap: slot1 = model (identity+pose, same as changeface's ref slot),
    # slot2..N = garment items + material macros supplied via --garments/--materials
    "pose_framing_garmentswap": ("identity_pose_ref", "garment_item"),
}
# historical aliases (pre-rename). Accepted and normalised so old commands and
# old session notes keep working; the manifest always reports the new name.
MODE_ALIASES = {
    "pose_framing": "pose_framing_keepface",
    "face_swap": "pose_framing_changeface",
}
PROMPT_BY_ROLE = {"hero": HERO_PROMPT, "garment": GARMENT_PROMPT,
                  "pose_ref": REF_PROMPT, "identity_pose_ref": REF_SWAP_PROMPT,
                  "garment_item": GARMENT_ITEM_PROMPT, "material_macro": MATERIAL_PROMPT}
REQUIRED_BY_ROLE = {"hero": HERO_REQUIRED, "garment": GARMENT_REQUIRED,
                    "pose_ref": REF_REQUIRED, "identity_pose_ref": REF_SWAP_REQUIRED,
                    "garment_item": GARMENT_ITEM_REQUIRED, "material_macro": MATERIAL_REQUIRED}
REF_ROLES = ("pose_ref", "identity_pose_ref")

# --------------------------------------------------------------------------
# tier double-check (second, independent model reads ONLY the bottom band)
# --------------------------------------------------------------------------
# Why: framing_tier=full_body is the expensive mistake. A cropped reference
# mis-labelled full_body makes the prompt demand feet + ground, and the model
# obeys -> the look is wrong. The omni model has been observed to answer
# "full_body" from the overall vibe (complete standing pose, lots of head room)
# instead of checking where the bottom edge actually lands. So every full_body
# claim gets re-examined by a different model on a bottom-band crop only.
VERIFY_TIER_PROMPT = (
    "This image is the BOTTOM 30% strip of a photo. Answer in English, one line per item, "
    "no hedging:\n"
    "1) BODY_PARTS: which body parts are visible in this strip\n"
    "2) BOTTOM_EDGE: does the bottom edge of the frame cut through the body, or land on the ground\n"
    "3) FEET: are feet or shoes fully visible? yes/no\n"
    "4) GROUND: is the ground or a floor shadow visible? yes/no\n"
    "5) COMPOSITION: one word, either \"cropped\" or \"full_body\"\n"
    "Rule for item 5: answer \"full_body\" ONLY if FEET=yes AND BOTTOM_EDGE lands on the ground. "
    "Otherwise answer \"cropped\"."
)


def crop_tail(scaled: str, dst: Path, band: float) -> Path | None:
    """Crop the bottom `band` fraction of an image for tier re-check."""
    try:
        im = Image.open(scaled).convert("RGB")
    except Exception as e:
        print("[WARN] verify-tier: cannot open %s (%s)" % (scaled, e))
        return None
    w, h = im.size
    b = im.crop((0, int(h * (1.0 - band)), w, h))
    if b.width > 900:                       # keep it readable but small
        b = b.resize((900, max(1, int(b.height * 900 / b.width))), Image.Resampling.LANCZOS)
    dst.parent.mkdir(parents=True, exist_ok=True)
    b.save(dst, quality=93)
    return dst


def call_vision_band(backend: tuple[str, list[str]], image_path: str,
                     timeout: int) -> str:
    """Second opinion via `bl vision describe` (a different model family)."""
    node, mjs = backend
    cmd = [node] + mjs + ["vision", "describe", "--image", image_path,
                          "--prompt", VERIFY_TIER_PROMPT,
                          "--output", "json", "--timeout", str(timeout)]
    try:
        cp = subprocess.run(cmd, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=timeout + 60)
    except subprocess.TimeoutExpired:
        return ""
    if cp.returncode != 0:
        return ""
    try:
        payload = json.loads(cp.stdout)
        ch = payload.get("choices") or []
        if ch:
            return str((ch[0].get("message") or {}).get("content", "")).strip()
        return str(payload.get("content", "")).strip()
    except Exception:
        return (cp.stdout or "").strip()


def judge_band(text: str) -> str:
    """Map the second model's answer to full_body / cropped / unknown."""
    if not text:
        return "unknown"
    s = text.lower()
    comp = None
    m = re.search(r"composition\s*[:：]?\s*\**\s*(full[_ ]body|cropped|full|crop)", s)
    if m:
        v = m.group(1).replace(" ", "_")
        comp = "full_body" if v.startswith("full") else "cropped"
    feet_yes = bool(re.search(r"feet\s*[:：]?\s*\**\s*yes", s))
    feet_no = bool(re.search(r"feet\s*[:：]?\s*\**\s*no", s))
    ground_yes = bool(re.search(r"ground\s*[:：]?\s*\**\s*yes", s))
    if comp:
        # trust the explicit word, but never accept full_body without feet
        if comp == "full_body" and feet_no:
            return "cropped"
        return comp
    if feet_yes and ground_yes:
        return "full_body"
    if feet_no:
        return "cropped"
    return "unknown"



# --------------------------------------------------------------------------
# backend discovery
# --------------------------------------------------------------------------
def find_backend() -> tuple[str, list[str]] | None:
    """Locate node.exe + bailian.mjs (a subprocess does not get the `bl` rewrite)."""
    roots = []
    here = Path(__file__).resolve()
    for parent in here.parents:
        roots.append(parent)
        if parent.name == "AI_RPA" or (parent / "runtime" / "node").is_dir():
            break
    # also try the well-known agent runtime root
    extra = os.environ.get("AGENT_RUNTIME_ROOT")
    if extra:
        roots.insert(0, Path(extra))
    for r in roots:
        node = r / "runtime" / "node" / "node.exe"
        mjs = r / "skills" / "bailian" / "bailian-cli" / "node_modules" / "bailian-cli" / "dist" / "bailian.mjs"
        if node.is_file() and mjs.is_file():
            return str(node), [str(mjs)]
    return None


def call_omni(backend: tuple[str, list[str]], image_path: str, prompt: str,
              model: str, timeout: int) -> tuple[bool, str, str]:
    """Return (ok, text_content, stderr). Never raises."""
    node, mjs = backend
    cmd = [node] + mjs + ["omni", "--image", image_path, "--message", prompt,
                          "--text-only", "--output", "json", "--model", model,
                          "--timeout", str(timeout)]
    try:
        cp = subprocess.run(cmd, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=timeout + 60)
    except subprocess.TimeoutExpired:
        return False, "", "subprocess timeout"
    if cp.returncode != 0:
        return False, cp.stdout or "", (cp.stderr or "")[:400]
    text = ""
    try:
        payload = json.loads(cp.stdout)
        if isinstance(payload, dict):
            text = payload.get("content") or payload.get("text") or ""
            if not text:  # OpenAI-style envelope
                ch = payload.get("choices") or []
                if ch:
                    text = (ch[0].get("message") or {}).get("content", "")
        elif isinstance(payload, str):
            text = payload
    except Exception:
        text = cp.stdout  # maybe the model already printed bare JSON
    if not text.strip():
        return False, cp.stdout[:400], "empty content"
    return True, text, (cp.stderr or "")[:200]


def parse_json(text: str) -> dict | None:
    """Tolerant JSON extraction: strip fences, then first {...} block."""
    s = text.strip()
    s = re.sub(r"^```(?:json)?\s*", "", s)
    s = re.sub(r"\s*```$", "", s).strip()
    try:
        obj = json.loads(s)
        return obj if isinstance(obj, dict) else None
    except Exception:
        pass
    m = re.search(r"\{.*\}", s, re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


# --------------------------------------------------------------------------
# plugin DB access (same conventions as pose_toolkit)
# --------------------------------------------------------------------------
def find_plugin_dir(explicit: str | None = None) -> Path | None:
    """Locate data/extensions/fashion_studio (same order as pose_toolkit).

    explicit arg -> env FASHION_STUDIO_DIR -> walk up from CWD -> walk up from
    THIS SCRIPT's own location. The script-relative probe matters: this file
    lives in the skill package (outside the session workspace), so a cold start
    must not depend on the shell's current directory.
    """
    if explicit:
        p = Path(explicit)
        return p if p.is_dir() else None
    env = os.environ.get("FASHION_STUDIO_DIR")
    if env and Path(env).is_dir():
        return Path(env)

    def probe(base: Path) -> Path | None:
        cand = base / "data" / "extensions" / "fashion_studio"
        if cand.is_dir() and (cand / "plugin.db").exists():
            return cand
        return None

    here = Path.cwd()
    for base in [here, *here.parents]:
        hit = probe(base)
        if hit:
            return hit
    script = Path(__file__).resolve()
    for base in [script, *script.parents]:
        hit = probe(base)
        if hit:
            return hit
    return None


def plugin_db(plugin_dir: Path) -> sqlite3.Connection:
    con = sqlite3.connect(str(plugin_dir / "plugin.db"))
    con.row_factory = sqlite3.Row
    return con


def asset_path(pdir: Path, aid: int) -> str | None:
    """Resolve a real file for an asset row (table is ext_fs_assets, not assets)."""
    try:
        con = plugin_db(pdir)
        row = con.execute("select * from ext_fs_assets where id=?", (aid,)).fetchone()
        con.close()
    except Exception as e:
        print("[WARN] db read failed for %s: %s" % (aid, e))
        return None
    if row is None:
        return None
    keys = set(row.keys())
    cands: list[str] = []
    fp = str(row["file_path"] or "") if "file_path" in keys else ""
    if fp:
        if os.path.isabs(fp):
            cands.append(fp)
        cands.append(str(pdir / fp))
        cands.append(fp)
    if "origin_path" in keys and row["origin_path"]:
        cands.append(str(row["origin_path"]))
    for c in cands:
        try:
            if c and os.path.isfile(c):
                return c
        except OSError:
            continue
    return None


# --------------------------------------------------------------------------
# scaling
# --------------------------------------------------------------------------
def scale_to(src: str, dst: Path, max_edge: int, quality: int) -> tuple[int, int, int, int]:
    im = Image.open(src).convert("RGB")
    w0, h0 = im.size
    r = min(1.0, float(max_edge) / float(max(w0, h0)))
    if r < 1.0:
        im = im.resize((max(1, int(w0 * r)), max(1, int(h0 * r))), Image.Resampling.LANCZOS)
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, quality=quality)
    return w0, h0, im.size[0], im.size[1]


# --------------------------------------------------------------------------
# plan building
# --------------------------------------------------------------------------
def resolve_target(tok: str, pdir: Path | None) -> str | None:
    """A plan entry is either an asset id (library) or a filesystem path."""
    tok = tok.strip().strip('"').strip("'")
    if not tok:
        return None
    if tok.isdigit():
        if pdir is None:
            print("[ERR] asset id %s given but plugin dir not found; pass --plugin-dir" % tok)
            return None
        p = asset_path(pdir, int(tok))
        if p is None:
            print("[WARN] asset %s not readable (source_missing?)" % tok)
        return p
    p = Path(tok)
    if not p.is_absolute():
        p = Path.cwd() / p
    return str(p) if p.is_file() else None


def add_material(plan: list[dict], src: str, aid, tag: str, forced: bool) -> None:
    """Append a garment/material entry with its filename-derived category hint."""
    name = os.path.basename(src)
    cat = filename_category(name)
    role = "material_macro" if (forced or cat == "material_macro") else "garment_item"
    plan.append({"role": role, "tag": tag, "src": src, "aid": aid,
                 "filename": name, "filename_category": cat})


def build_plan_garmentswap(args, pdir: Path | None) -> list[dict]:
    """garmentswap plan: models (slot1) first, then garments by wearing order,
    then material macros last. Order == 图N numbering, so it must be stable."""
    plan: list[dict] = []
    # slot1 (model = identity + pose + framing) may legitimately arrive via any of
    # --hero / --refs / --refs-dir. Historically only --hero was read, so passing
    # --refs silently produced a plan with ZERO models (identity_pose_ref=0) and
    # still exited 0 -> 图1 missing == every look wrong. Accept all three, dedupe,
    # and let main() hard-fail when the count is still zero.
    model_toks: list[str] = list(normalize_multi(args.hero)) + list(normalize_multi(args.refs))
    model_toks += collect_dir_images(args.hero_dir, "--hero-dir")
    model_toks += collect_dir_images(args.refs_dir, "--refs-dir")

    seen_model: set = set()
    n_model = 0
    for tok in model_toks:
        p = resolve_target(tok, pdir)
        if not p:
            print("[WARN] skip unresolved model %s" % tok)
            continue
        key = os.path.normcase(p)
        if key in seen_model:
            print("[WARN] skip duplicate model image: %s" % os.path.basename(p))
            continue
        seen_model.add(key)
        plan.append({"role": "identity_pose_ref",
                     "tag": "model%s" % chr(ord("A") + n_model) if n_model < 26
                            else "model%d" % (n_model + 1),
                     "src": p, "aid": int(tok) if tok.strip().isdigit() else None,
                     "filename": os.path.basename(p), "filename_category": "model"})
        n_model += 1
    if n_model == 0:
        print("[WARN] no model image resolved; 图1 will be missing (see main() guard)")

    items: list[dict] = []
    mats: list[dict] = []
    n_g = 0

    def push(src: str, aid, forced: bool):
        nonlocal n_g
        n_g += 1
        name = os.path.basename(src)
        cat = filename_category(name)
        role = "material_macro" if (forced or cat == "material_macro") else "garment_item"
        entry = {"role": role, "src": src, "aid": aid, "filename": name,
                 "filename_category": cat, "tag": None}
        (mats if role == "material_macro" else items).append(entry)

    outfits = parse_outfits(args.outfit)
    if outfits:
        # every outfit member must be recognised (union, deduped) so any combo
        # can be assembled later without a second pass
        seen_tok: set = set()
        for oname, toks in outfits.items():
            for tok in toks:
                if tok in seen_tok:
                    continue
                seen_tok.add(tok)
                p = resolve_target(tok, pdir)
                if p:
                    push(p, int(tok) if tok.strip().isdigit() else None, False)
                else:
                    print("[WARN] outfit %s: skip unresolved garment %s" % (oname, tok))
    for tok in normalize_multi(args.garments):
        p = resolve_target(tok, pdir)
        if p:
            push(p, int(tok) if tok.strip().isdigit() else None, False)
        else:
            print("[WARN] skip unresolved garment %s" % tok)
    for tok in normalize_multi(args.materials):
        p = resolve_target(tok, pdir)
        if p:
            push(p, int(tok) if tok.strip().isdigit() else None, True)
        else:
            print("[WARN] skip unresolved material %s" % tok)
    if args.garments_dir:
        d = Path(args.garments_dir)
        if d.is_dir():
            for f in sorted(d.iterdir()):
                if f.suffix.lower() in IMG_EXT:
                    push(str(f), None, False)
        else:
            print("[WARN] --garments-dir not a folder: %s" % args.garments_dir)

    # wearing order: outerwear -> inner -> bottom -> shoes -> bag -> accessory
    items.sort(key=lambda e: (CATEGORY_ORDER.index(e["filename_category"])
                              if e["filename_category"] in CATEGORY_ORDER else 99,
                              e["filename"]))
    # dedupe: the same file may arrive via --garments and --garments-dir, or be
    # reused as the model image. Recognising it twice wastes a call and would
    # shift the 图N numbering, so drop exact path duplicates (first wins).
    seen = {os.path.normcase(p["src"]) for p in plan}
    kept: list[dict] = []
    for e in items + mats:
        k = os.path.normcase(e["src"])
        if k in seen:
            print("[WARN] skip duplicate of an already-planned image: %s" % e["filename"])
            continue
        seen.add(k)
        kept.append(e)
    items = [e for e in kept if e["role"] == "garment_item"]
    mats = [e for e in kept if e["role"] == "material_macro"]
    for i, e in enumerate(items):
        e["tag"] = "g%d_%s" % (i + 1, e["filename_category"])
        plan.append(e)
    for i, e in enumerate(mats):
        e["tag"] = "m%d_%s" % (i + 1, Path(e["filename"]).stem[:18])
        plan.append(e)
    return plan


def build_looks(args, plan: list[dict], pdir: Path | None) -> list[dict]:
    """Assemble explicit look combos: one look = one model + one outfit.

    Returns [{look, model_tag, model_src, outfit, members:[{token,tag,...}]}].
    Token numbering follows the fixed scene contract:
      图1 = model, 图2..图K = garments by wearing order, 图K+1.. = materials.
    """
    models = [p for p in plan if p["role"] == "identity_pose_ref"]
    garments = [p for p in plan if p["role"] == "garment_item"]
    materials = [p for p in plan if p["role"] == "material_macro"]
    outfits = parse_outfits(args.outfit)
    combos = parse_looks(args.looks)

    by_src = {os.path.normcase(p["src"]): p for p in plan}
    by_aid = {str(p["aid"]): p for p in garments if p.get("aid") is not None}

    def member_lines(entries: list[dict]) -> list[dict]:
        out = []
        for i, e in enumerate(entries):
            out.append({"token": "图%d" % (i + 1), "tag": e["tag"], "role": e["role"],
                        "aid": e.get("aid"), "filename": e.get("filename"),
                        "category": e.get("filename_category")})
        return out

    looks: list[dict] = []
    if combos:
        for idx, (mtag, oname) in enumerate(combos):
            model = next((m for m in models if m["tag"] == mtag), None)
            if model is None:
                print("[WARN] --looks: model tag %s not in plan (have: %s)"
                      % (mtag, ",".join(m["tag"] for m in models) or "-"))
                continue
            if outfits:
                toks = outfits.get(oname)
                if toks is None:
                    print("[WARN] --looks: outfit %s not defined by --outfit" % oname)
                    continue
                picked = []
                for tok in toks:
                    p = resolve_target(tok, pdir)
                    hit = by_src.get(os.path.normcase(p)) if p else by_aid.get(tok)
                    if hit is None:
                        print("[WARN] outfit %s: %s not in plan" % (oname, tok))
                        continue
                    if hit["role"] != "garment_item":
                        print("[WARN] outfit %s: %s is %s, not a garment item"
                              % (oname, tok, hit["role"]))
                        continue
                    picked.append(hit)
                picked.sort(key=lambda e: sort_key_for(e.get("filename_category") or "unknown",
                                                       e.get("filename") or ""))
            else:
                picked = sorted(garments, key=lambda e: sort_key_for(
                    e.get("filename_category") or "unknown", e.get("filename") or ""))
            seq = [model] + picked + materials
            looks.append({"look": idx + 1, "model_tag": model["tag"], "outfit": oname or None,
                          "members": member_lines(seq)})
    else:
        # single implicit look: all models x all garments is NOT expanded
        seq = (models[:1] + sorted(garments, key=lambda e: sort_key_for(
            e.get("filename_category") or "unknown", e.get("filename") or "")) + materials)
        if models:
            looks.append({"look": 1, "model_tag": models[0]["tag"], "outfit": None,
                          "members": member_lines(seq)})
    return looks


def guard_slots(args, plan: list[dict]) -> str | None:
    """Hard-fail on empty slots instead of emitting a plan that cannot work.

    Rationale: an empty slot used to pass silently (exit 0) while the resulting
    prompt was unusable -- e.g. garmentswap with zero models means 图1 is missing,
    and every look would keep the wrong face/pose. Failing loud is cheaper than a
    wasted generation round.
    Returns an error message, or None when the plan is usable.
    """
    if args.mode == "pose_framing_garmentswap":
        models = [p for p in plan if p["role"] == "identity_pose_ref"]
        garments = [p for p in plan if p["role"] == "garment_item"]
        if not models:
            return ("no model image (图1) resolved. garmentswap needs the model/"
                    "pose image as slot1: pass it via --hero (or --refs/--refs-dir). "
                    "Without 图1 the identity+pose source is missing and every look is wrong.")
        if not garments:
            return ("no garment items resolved: nothing to dress the model in. "
                    "Pass --garments / --garments-dir (materials alone are not garments).")
        return None
    hero_role, ref_role = MODE_ROLES[args.mode]
    if not [p for p in plan if p["role"] == hero_role]:
        return "no --hero image resolved (%s slot is empty)" % hero_role
    if not [p for p in plan if p["role"] == ref_role]:
        return "no --refs image resolved (%s slot is empty)" % ref_role
    return None


def warn_image_budget(looks: list[dict], budget: int) -> None:
    """Warn when a look ships more reference images than the engine is known to take.

    image25 (= gpt-image-2.5-sunburst) is tested at 10 images per look; beyond that
    the 图N numbering still works but the engine may drop or mix images. Warn only --
    the caller decides whether to split garments across looks.
    """
    over = [(lk.get("look"), len(lk.get("members") or [])) for lk in looks
            if len(lk.get("members") or []) > budget]
    for n, c in over:
        print("[WARN] look%s ships %d reference images (> budget %d): engine may drop/mix images; "
              "consider fewer garments per look or a higher-capacity engine" % (n, c, budget))


def guard_look_combos(args, plan: list[dict]) -> str | None:
    """Refuse to guess a cartesian product. Returns an error message or None."""
    if args.mode != "pose_framing_garmentswap":
        return None
    models = [p for p in plan if p["role"] == "identity_pose_ref"]
    outfits = parse_outfits(args.outfit)
    combos = parse_looks(args.looks)
    if len(models) > 1 and not combos:
        return ("%d model images given but no --looks: refusing to expand a cartesian "
                "product. Pass --looks 'modelA:outfit1,modelB:outfit2'" % len(models))
    if len(outfits) > 1 and not combos:
        return ("%d outfits defined but no --looks: refusing to expand a cartesian "
                "product. Pass --looks 'modelA:outfit1,modelA:outfit2'" % len(outfits))
    if combos:
        if outfits and not args.outfit:
            return "--looks references outfits but none were defined via --outfit"
    return None


def parse_outfits(specs) -> dict:
    """--outfit NAME=id1,id2 (repeatable) -> {name: [tokens]}."""
    out: dict = {}
    for spec in specs or []:
        if "=" not in spec:
            print("[WARN] --outfit expects NAME=ids, skipped: %s" % spec)
            continue
        name, ids = spec.split("=", 1)
        name, toks = name.strip(), split_ids(ids)
        if name and toks:
            out[name] = toks
        else:
            print("[WARN] --outfit %s has no usable ids" % name)
    return out


def parse_looks(spec: str | None) -> list[tuple[str, str]]:
    """--looks "modelA:套1,modelB:套2" -> [(model_tag, outfit_name)]."""
    combos: list[tuple[str, str]] = []
    for part in re.split(r"[,;]+", (spec or "").strip()):
        if not part:
            continue
        if ":" in part:
            m, o = part.split(":", 1)
        else:
            m, o = part, ""
        combos.append((m.strip(), o.strip()))
    return combos


def sort_key_for(cat: str, name: str):
    return (CATEGORY_ORDER.index(cat) if cat in CATEGORY_ORDER else 99, name)


def build_plan(args, pdir: Path | None) -> list[dict]:
    if args.mode == "pose_framing_garmentswap":
        return build_plan_garmentswap(args, pdir)
    plan: list[dict] = []
    hero_role, ref_role = MODE_ROLES[args.mode]

    def add(tok: str, role: str, tag: str):
        p = resolve_target(tok, pdir)
        if p:
            plan.append({"role": role, "tag": tag, "src": p,
                         "aid": int(tok) if tok.strip().isdigit() else None})
        else:
            print("[WARN] skip unresolved %s (%s)" % (tok, role))

    hero_toks = normalize_multi(args.hero) + collect_dir_images(args.hero_dir, "--hero-dir")
    for i, tok in enumerate(hero_toks):
        add(tok, hero_role, "hero" if i == 0 else "hero%d" % (i + 1))
    for i, tok in enumerate(normalize_multi(args.refs)):
        add(tok, ref_role, "ref%s" % chr(ord("A") + i) if i < 26 else "ref%d" % (i + 1))
    if args.refs_dir:
        d = Path(args.refs_dir)
        if d.is_dir():
            files = sorted(f for f in d.iterdir() if f.suffix.lower() in IMG_EXT)
            base = len(plan)
            for j, f in enumerate(files):
                idx = base + j
                tag = "ref%s" % chr(ord("A") + idx) if idx < 26 else "ref%d" % (idx + 1)
                plan.append({"role": ref_role, "tag": tag, "src": str(f), "aid": None})
        else:
            print("[WARN] --refs-dir not a folder: %s" % args.refs_dir)
    return plan


def split_ids(s: str) -> list[str]:
    """Split asset-id lists. Spaces are delimiters (ids never contain spaces)."""
    return [x for x in re.split(r"[,;\s]+", (s or "").strip()) if x]


def split_tokens(s: str, *, allow_paths: bool = False) -> list[str]:
    """Split a CLI token list.

    Asset ids may be comma/space separated. Filesystem paths on Windows commonly
    contain spaces (and occasionally an ASCII comma in the filename). Splitting
    those on whitespace was the live failure mode: a path like
    ``C:\\...\\8745454 拷贝.jpg`` became two broken tokens, PowerShell then
    surfaced TOOL_FAILURE(platform/Bash), and the agent spent several turns
    rewriting quotes. When *allow_paths* is set we only split on ``,`` / ``;``,
    and if the unsplit string is an existing file we keep it whole.
    """
    raw = (s or "").strip().strip('"').strip("'")
    if not raw:
        return []
    if not allow_paths:
        return split_ids(raw)
    if os.path.isfile(raw):
        return [raw]
    parts = [x.strip().strip('"').strip("'") for x in re.split(r"[,;]+", raw) if x.strip()]
    if len(parts) <= 1:
        return parts or [raw]
    if all(p.isdigit() or os.path.isfile(p) for p in parts):
        return parts
    return [raw] if os.path.isfile(raw) else parts


def normalize_multi(val) -> list[str]:
    """Flatten None | str | list[str] from nargs='*' or --args-file JSON."""
    if val is None:
        return []
    if isinstance(val, (list, tuple)):
        out: list[str] = []
        for item in val:
            text = str(item).strip()
            if not text:
                continue
            if os.path.isfile(text):
                out.append(text)
            else:
                out.extend(split_tokens(text, allow_paths=True))
        return out
    return split_tokens(str(val), allow_paths=True)


def _argv_flag_names(argv: list[str]) -> set[str]:
    """Dest names the user actually passed on the CLI (so they win over --args-file)."""
    names: set[str] = set()
    for a in argv:
        if not a.startswith("--"):
            continue
        names.add(a.split("=", 1)[0].lstrip("-").replace("-", "_"))
    return names


def load_args_file(path: str) -> dict:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError("args-file not found: %s" % path)
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("args-file must be a JSON object")
    return data


def apply_args_file(ns: argparse.Namespace, data: dict, argv: list[str]) -> None:
    """Fill unset CLI fields from a JSON object. CLI flags always win.

    Preferred Windows invocation: Write the JSON (paths stay in the file) then
    ``python omni_recognize.py --args-file output/files/rec/plan.json``.
    That command is short, ASCII-only, and eligible for sidecar direct-argv
    rewrite — no PowerShell quoting of CJK / spaces / commas.
    """
    provided = _argv_flag_names(argv)
    provided.discard("args_file")
    provided.discard("plan_json")
    aliases = {"plan_json": "args_file", "refsdir": "refs_dir", "herodir": "hero_dir",
               "garmentsdir": "garments_dir"}
    list_keys = {"hero", "refs", "garments", "materials", "outfit"}
    for raw_key, val in data.items():
        key = aliases.get(str(raw_key).replace("-", "_"), str(raw_key).replace("-", "_"))
        if key in {"args_file", "plan_json"} or not hasattr(ns, key):
            continue
        if key in provided:
            continue
        if key in list_keys:
            if val is None:
                setattr(ns, key, None)
            elif isinstance(val, list):
                setattr(ns, key, [str(x) for x in val])
            else:
                setattr(ns, key, [str(val)])
        else:
            setattr(ns, key, val)


def collect_dir_images(folder: str | None, label: str) -> list[str]:
    if not folder:
        return []
    d = Path(folder)
    if not d.is_dir():
        print("[WARN] %s not a folder: %s" % (label, folder))
        return []
    return [str(f) for f in sorted(d.iterdir()) if f.suffix.lower() in IMG_EXT]


def fetch_omni_json(p: dict, backend, args, out: Path, limiter: RateLimiter):
    """Rate-limited omni call + schema check. Thread-safe except p mutation by caller."""
    prompt = PROMPT_BY_ROLE[p["role"]]
    data, attempts = None, 0
    for attempt in range(args.retry + 1):
        attempts = attempt + 1
        limiter.wait()
        ok, text, err = call_omni(backend, os.path.abspath(p["scaled"]),
                                  prompt, args.model, args.timeout)
        (out / "raw" / ("%s.raw.json" % p["tag"])).write_text(
            text or "", encoding="utf-8")
        if not ok:
            print("[WARN] %s attempt %d failed: %s" % (p["tag"], attempts, err[:160]))
            continue
        data = parse_json(text)
        if data is None:
            print("[WARN] %s attempt %d: unparsable JSON" % (p["tag"], attempts))
            continue
        missing = [k for k in REQUIRED_BY_ROLE[p["role"]] if k not in data]
        if missing:
            print("[WARN] %s attempt %d: missing keys %s" % (p["tag"], attempts, ",".join(missing)))
            data = None
            continue
        break
    return data, attempts


# --------------------------------------------------------------------------
def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(prog="omni_recognize",
                                 description="structured image recognition via omni model")
    ap.add_argument("--args-file", "--plan-json", dest="args_file", default=None,
                    help="JSON object with the same keys as CLI flags. Preferred on "
                         "Windows: Write the file (keep CJK/space paths inside JSON) "
                         "then pass only --args-file. CLI flags override the file.")
    ap.add_argument("--hero", nargs="*", default=None,
                    help="character/model image(s): asset id(s) or path(s). "
                         "Repeat tokens or comma-separate ids. Do NOT comma-join "
                         "paths that contain spaces — use --args-file instead.")
    ap.add_argument("--refs", nargs="*", default=None,
                    help="pose reference image(s): asset ids or paths")
    ap.add_argument("--refs-dir", default=None, help="a folder of pose references (alternative to --refs)")
    ap.add_argument("--hero-dir", default=None,
                    help="a folder of hero/model images (alternative to --hero)")
    ap.add_argument("--mode", default="pose_framing_keepface",
                    choices=sorted(MODE_ROLES) + sorted(MODE_ALIASES),
                    help="pose_framing_keepface: identity+garment from --hero, pose from --refs. "
                         "pose_framing_changeface: garment from --hero, identity+pose from --refs. "
                         "(legacy aliases pose_framing / face_swap are accepted and normalised)")
    ap.add_argument("--garments", nargs="*", default=None,
                    help="garmentswap: garment item images (ids or paths). "
                         "Prefer --args-file when paths contain spaces/CJK")
    ap.add_argument("--garments-dir", default=None,
                    help="garmentswap: a folder of garment/material images (classified by filename)")
    ap.add_argument("--materials", nargs="*", default=None,
                    help="garmentswap: fabric close-up images (forced material_macro)")
    ap.add_argument("--looks", default=None,
                    help='garmentswap: explicit look combos "modelTag:outfitName,..." '
                         '(no cartesian product by design)')
    ap.add_argument("--outfit", action="append", default=None, metavar="NAME=IDS",
                    help='garmentswap: define one outfit, repeatable, e.g. --outfit "set1=170,171,172" '
                         '(ASCII name preferred: non-ASCII shows up mangled in Windows console)')
    ap.add_argument("--plugin-dir", default=None, help="data/extensions/fashion_studio")
    ap.add_argument("--out", default=None, help="output dir (default output/files/omni_recognize)")
    ap.add_argument("--max-edge", type=int, default=2048, help="cap long edge in px (2K default)")
    ap.add_argument("--quality", type=int, default=90, help="jpeg quality after scaling")
    ap.add_argument("--gap", type=float, default=2.0, help="seconds between call STARTS (QPS guard)")
    ap.add_argument("--max-inflight", type=int, default=1,
                    help="max concurrent omni calls. Default 1 (legacy sequential). "
                         "Batch unique-image jobs may use 2.")
    ap.add_argument("--retry", type=int, default=2, help="extra attempts per image")
    ap.add_argument("--model", default="qwen3-omni-flash", help="omni model id")
    ap.add_argument("--timeout", type=int, default=120, help="per-call timeout seconds")
    ap.add_argument("--dry-run", action="store_true", help="print the plan, call nothing")
    ap.add_argument("--verify-tier", action="store_true",
                    help="re-check the framing tier of EVERY ref-slot image: crop the bottom "
                         "band and ask a second model; disagreement -> the band wins "
                         "(unconditional on purpose: the same image was seen flipping "
                         "feet_visible between runs, so a conditional gate misses borderline refs)")
    ap.add_argument("--verify-band", type=float, default=0.30,
                    help="bottom fraction used by --verify-tier (default 0.30)")
    ap.add_argument("--image-budget", type=int, default=10,
                    help="max reference images per look before warning (image25/gpt-image-2.5-sunburst "
                         "is tested at 10; qwen_edit=3, nano_banana=14, seedream=10)")
    args = ap.parse_args(argv)
    if args.args_file:
        try:
            apply_args_file(args, load_args_file(args.args_file), argv)
        except Exception as e:
            print("[ERR] --args-file: %s" % e)
            return 2

    if args.mode in MODE_ALIASES:
        new = MODE_ALIASES[args.mode]
        print("[WARN] --mode %s is a legacy alias; using %s" % (args.mode, new))
        args.mode = new

    has_input = (normalize_multi(args.hero) or normalize_multi(args.refs)
                 or args.refs_dir or args.hero_dir
                 or normalize_multi(args.garments) or args.garments_dir
                 or normalize_multi(args.materials))
    if not has_input:
        print("[ERR] nothing to do: pass --hero / --refs / --refs-dir / --hero-dir "
              "(or --garments / --garments-dir / --materials for garmentswap), "
              "or put them in --args-file")
        return 2

    pdir = find_plugin_dir(args.plugin_dir)
    plan = build_plan(args, pdir)
    if not plan:
        print("[ERR] no resolvable images")
        return 2

    err = guard_slots(args, plan) or guard_look_combos(args, plan)
    if err:
        print("[ERR] %s" % err)
        return 2
    looks = build_looks(args, plan, pdir) if args.mode == "pose_framing_garmentswap" else []
    if looks:
        warn_image_budget(looks, args.image_budget)

    out = Path(args.out) if args.out else Path("output") / "files" / "omni_recognize"
    (out / "scaled").mkdir(parents=True, exist_ok=True)
    (out / "raw").mkdir(parents=True, exist_ok=True)

    hero_role, ref_role = MODE_ROLES[args.mode]
    print("[OK] plan: %d image(s)  mode=%s  %s=%d %s=%d  max_edge=%d gap=%.1fs inflight=%d model=%s"
          % (len(plan), args.mode, hero_role, sum(1 for p in plan if p["role"] == hero_role),
             ref_role, sum(1 for p in plan if p["role"] == ref_role),
             args.max_edge, args.gap, getattr(args, "max_inflight", 1), args.model))
    for p in plan:
        print("     %-7s aid=%-5s %s" % (p["tag"], p["aid"], p["src"]))

    # scale first (cheap, local) - also proves every file is readable
    for p in plan:
        dst = out / "scaled" / ("%s.jpg" % p["tag"])
        try:
            w0, h0, w1, h1 = scale_to(p["src"], dst, args.max_edge, args.quality)
            p.update({"scaled": str(dst), "src_wh": [w0, h0], "sent_wh": [w1, h1],
                      "bytes": dst.stat().st_size})
            print("[OK] scaled %s %sx%s -> %sx%s (%d KB)"
                  % (p["tag"], w0, h0, w1, h1, p["bytes"] // 1024))
        except Exception as e:
            p.update({"scaled": None, "error": "scale failed: %s" % e})
            print("[ERR] scale %s: %s" % (p["tag"], e))

    if args.dry_run:
        write_manifest(out, plan, args, dry_run=True, looks=looks)
        print("[OK] dry-run only, no model call")
        return 0

    backend = find_backend()
    if backend is None:
        print("[ERR] bailian CLI backend not found (runtime/node/node.exe + bailian.mjs). "
              "Set AGENT_RUNTIME_ROOT or pass --plugin-dir near the agent root.")
        write_manifest(out, plan, args, dry_run=False, backend_missing=True)
        return 3
    if not os.environ.get("DASHSCOPE_API_KEY"):
        print("[WARN] DASHSCOPE_API_KEY not in env; the CLI may still use its stored config")

    t_start = time.time()
    limiter = RateLimiter(args.gap)
    workers = max(1, int(getattr(args, "max_inflight", 1) or 1))

    def fetch(p: dict) -> None:
        if not p.get("scaled"):
            p["status"] = "skipped"
            return
        data, attempts = fetch_omni_json(p, backend, args, out, limiter)
        p["attempts"] = attempts
        if data is None:
            p["status"] = "failed"
            print("[ERR] %s: no valid JSON after %d attempt(s)" % (p["tag"], attempts))
            return
        data.setdefault("role", p["role"])
        p["status"] = "ok"
        p["result"] = data
        (out / ("%s.json" % p["tag"])).write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    if workers == 1:
        for p in plan:
            fetch(p)
    else:
        from concurrent.futures import ThreadPoolExecutor
        print("[OK] recognize inflight=%d (starts spaced by gap=%.1fs)" % (workers, args.gap))
        with ThreadPoolExecutor(max_workers=workers) as ex:
            list(ex.map(fetch, plan))

    for p in plan:
        if p.get("status") != "ok":
            continue
        data = p["result"]
        # category double-read: filename hint vs what the model actually sees
        if p["role"] == "garment_item":
            fn_cat = p.get("filename_category") or "unknown"
            omni_cat = str(data.get("garment_category") or "unknown").strip().lower()
            if fn_cat != "unknown" and omni_cat in CATEGORY_ORDER and omni_cat != fn_cat:
                p["category_conflict"] = {"filename": fn_cat, "omni": omni_cat}
                data["filename_category"] = fn_cat
                print("[WARN] %s category conflict: filename says %s, model says %s "
                      "-> using the MODEL's answer" % (p["tag"], fn_cat, omni_cat))
            data["resolved_category"] = omni_cat if omni_cat in CATEGORY_ORDER else fn_cat
            print("[OK] %s category=%s item=%s"
                  % (p["tag"], data["resolved_category"], str(data.get("item_name"))[:40]))
        elif p["role"] == "material_macro":
            data["resolved_category"] = "material_macro"
            print("[OK] %s material=%s binding=%s"
                  % (p["tag"], str(data.get("material_name"))[:30],
                     str(data.get("binding_target"))[:20]))

        tier = data.get("framing_tier")

        # ---- tier double-check ------------------------------------------------
        # When --verify-tier is on, the band re-check runs for EVERY ref-slot
        # image, unconditionally. The trigger used to be conditional on the
        # model's own flags (full_body claim, or cropped-but-feet+ground), but
        # the same image was observed flipping between feet=True/False across
        # runs -> a borderline ref could skip verification and keep a wrong
        # tier. The band is the authoritative evidence, so always ask it.
        need_verify, verify_reason = False, ""
        if args.verify_tier and p["role"] in REF_ROLES:
            need_verify = True
            if str(tier) == "full_body":
                verify_reason = "full_body claim"
            elif data.get("feet_visible") and data.get("ground_visible"):
                verify_reason = "tier=cropped but feet+ground visible"
            else:
                verify_reason = "routine band re-check"
        if need_verify:
            print("[OK] %s verify-tier: %s -> re-checking bottom band" % (p["tag"], verify_reason))
            band_path = out / "scaled" / ("%s_tail%d.jpg"
                                          % (p["tag"], int(args.verify_band * 100)))
            cropped = crop_tail(p["scaled"], band_path, args.verify_band)
            if cropped:
                limiter.wait()          # QPS guard on the extra call too
                answer = call_vision_band(backend, os.path.abspath(cropped), args.timeout)
                verdict = judge_band(answer)
                p["tier_verify"] = {"band": str(cropped), "verdict": verdict,
                                    "reason": verify_reason, "answer": answer[:600]}
                (out / "raw" / ("%s.tier_verify.txt" % p["tag"])).write_text(
                    answer, encoding="utf-8")
                if verdict == "unknown":
                    print("[WARN] %s verify-tier inconclusive; keeping %s "
                          "(check the band image manually)" % (p["tag"], tier))
                elif verdict != str(tier):
                    old = tier
                    # bottom_edge was described for the OLD tier, so it now
                    # contradicts the corrected verdict (seen live: tier flipped
                    # cropped -> full_body while bottom_edge still said "切在脚踝
                    # 上方，未见完整脚部"). Copying it into a prompt would inject a
                    # cropped-tier reverse instruction into a full-body look.
                    # Preserve the evidence, but mark it stale and restate the edge.
                    stale_edge = data.get("bottom_edge")
                    data["bottom_edge_pre_verify"] = stale_edge
                    data["bottom_edge_stale"] = True
                    data["bottom_edge"] = (
                        "画面下缘落在地面，脚与地面完整可见" if verdict == "full_body"
                        else stale_edge)
                    data["framing_tier"] = verdict
                    data["feet_visible"] = (verdict == "full_body")
                    data["ground_visible"] = (verdict == "full_body")
                    data["tier_corrected_by"] = "verify_tier"
                    data["tier_note"] = ("omni said %s (%s) but the bottom-band re-check "
                                         "by a second model says %s; band wins"
                                         % (old, verify_reason, verdict))
                    print("[WARN] %s tier CORRECTED %s -> %s by band re-check"
                          % (p["tag"], old, verdict))
                else:
                    print("[OK] %s tier %s CONFIRMED by band re-check" % (p["tag"], verdict))
                tier = data.get("framing_tier")
                (out / ("%s.json" % p["tag"])).write_text(
                    json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

        print("[OK] %s tier=%s feet=%s ground=%s bottom_edge=%s"
              % (p["tag"], tier, data.get("feet_visible"),
                 data.get("ground_visible"), str(data.get("bottom_edge"))[:40]))

    elapsed = round(time.time() - t_start, 1)
    ok_n = sum(1 for p in plan if p.get("status") == "ok")
    failed = [p["tag"] for p in plan if p.get("status") == "failed"]
    write_manifest(out, plan, args, dry_run=False, elapsed=elapsed, looks=looks)
    print("[OK] recognize.json  ok=%d/%d  elapsed=%ss%s"
          % (ok_n, len(plan), elapsed, ("  failed=" + ",".join(failed)) if failed else ""))
    return 0 if ok_n == len(plan) else 1


def write_manifest(out: Path, plan: list[dict], args, *, dry_run: bool,
                   elapsed: float = 0.0, backend_missing: bool = False,
                   looks: list[dict] | None = None) -> Path:
    hero_role, ref_role = MODE_ROLES[args.mode]
    heroes = [p for p in plan if p["role"] == hero_role and p.get("result")]
    refs = [p for p in plan if p["role"] == ref_role and p.get("result")]
    garments = [p for p in plan if p["role"] == "garment_item" and p.get("result")]
    materials = [p for p in plan if p["role"] == "material_macro" and p.get("result")]
    conflicts = [p for p in plan if p.get("category_conflict")]
    tiers = {}
    for p in refs:
        t = (p["result"].get("framing_tier") or "?")
        tiers[t] = tiers.get(t, 0) + 1
    payload = {
        "kind": "omni_recognize",
        "dry_run": dry_run,
        "backend_missing": backend_missing,
        "model": args.model,
        "max_edge": args.max_edge,
        "gap_sec": args.gap,
        "max_inflight": getattr(args, "max_inflight", 1),
        "elapsed_sec": elapsed,
        "counts": {"total": len(plan),
                   "ok": sum(1 for p in plan if p.get("status") == "ok"),
                   "failed": sum(1 for p in plan if p.get("status") == "failed")},
        "ref_tiers": tiers,
        "garments": [{"tag": p["tag"], "aid": p.get("aid"), "filename": p.get("filename"),
                      "category": (p["result"].get("resolved_category") or "?"),
                      "item_name": p["result"].get("item_name"),
                      "garment_lock_zh": p["result"].get("garment_lock_zh")}
                     for p in garments],
        "materials": [{"tag": p["tag"], "aid": p.get("aid"), "filename": p.get("filename"),
                       "material_name": p["result"].get("material_name"),
                       "binding_target": p["result"].get("binding_target"),
                       "material_lock_zh": p["result"].get("material_lock_zh")}
                      for p in materials],
        "category_conflicts": [{"tag": p["tag"], **p["category_conflict"]} for p in conflicts],
        "looks": looks or [],
        "image_order": [{"token": "图%d" % (i + 1), "tag": p["tag"], "role": p["role"],
                         "aid": p.get("aid"), "filename": p.get("filename")}
                        for i, p in enumerate(plan)],
        "images": [{k: v for k, v in p.items() if k != "src"} | {"src": p["src"]} for p in plan],
        "mode": args.mode,
        "next": (
            "pose_framing_keepface: identity+garment invariants from hero.result "
            "(identity_anchor_zh/outfit_layers/shoes/accessories/hair/background/lighting); "
            "pose+framing from ref.result. | "
            "pose_framing_changeface: GARMENT lock from hero.result (garment_lock_zh/outfit_layers/shoes/accessories) "
            "and IDENTITY lock from ref.result (identity_anchor_zh); background+lighting follow ref.result "
            "unless the user assigned them to hero; framing tier from ref.result.framing_tier "
            "(full_body -> 全身档段落; cropped -> 裁切档段落 + 取景优先级). "
            "pose_framing_garmentswap: IDENTITY+pose+framing from the model image "
            "(identity_anchor_zh / framing_tier / ignored_outfit); GARMENTS from each "
            "garment_item.garment_lock_zh (one block per item, never merge items); "
            "fabric feel from material_macro.material_lock_zh (bind by binding_target or "
            "filename token, else apply to the whole outfit); image_order gives the exact "
            "图N mapping - follow it, a wrong token invalidates the whole batch. "
            "Do NOT re-recognise with multimodal_upload unless a result looks wrong."),
    }
    p = out / "recognize.json"
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[OK] manifest %s" % p.as_posix())
    # ASCII-only on stdout BY DESIGN: PowerShell decodes UTF-8 as GBK and CJK
    # turns into mojibake, which is dangerous because the agent may copy the
    # garbled text into a prompt. The authoritative CJK content (garment_lock_zh,
    # identity_anchor_zh, outfit names, 图N tokens) lives in recognize.json and
    # must be read from there with the Read tool, never transcribed from stdout.
    for lk in (looks or []):
        toks = " ".join("t%d=%s" % (i + 1, m["tag"]) for i, m in enumerate(lk["members"]))
        oname = lk["outfit"]
        osafe = (oname if oname and oname.isascii() else
                 ("outfit#%s" % (lk.get("outfit_index") or "-") if oname else "-"))
        print("[OK] look%d model=%s outfit=%s | %s"
              % (lk["look"], lk["model_tag"], osafe, toks))
    return p


if __name__ == "__main__":
    sys.exit(main())
