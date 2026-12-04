#!/usr/bin/env python
"""omni_compose - fill an image-edit prompt template by looking at the references.

The main agent supplies the unfilled template (scene + engine). This script
sends that template and the look's reference images to the omni model and
writes back only the finished prompt. The main agent copies looks[].prompt
onto the canvas. It does not read a recognition dump and it does not rewrite
the prompt.

Plan JSON (preferred on Windows)::

    {
      "mode": "pose_framing_garmentswap",
      "engine": "nano_banana",
      "template": "Edit 图1. ... <pose, one sentence>. ...",
      "hero": ["C:\\\\...\\\\model.jpg"],
      "garments": ["C:\\\\...\\\\coat.png"],
      "out": "output/files/compose",
      "forbid": ["drape", "hang", "cape"]
    }

One look = one omni call. Image order is 图1, 图2, ...
keepface / changeface: 图1 = --hero, 图2 = one --refs image, one look per ref.
garmentswap: same look assembly as omni_recognize (no cartesian product).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import omni_recognize as rec  # noqa: E402
from omni_backend import RateLimiter, call_omni, find_backend, parse_json  # noqa: E402

PROMPT_KEYS = ("prompt", "look_prompt", "text")


def _is_qwen21(engine: str) -> bool:
    return (engine or "").strip() == "qwen_image_21"


def _prompt_binds_first_image(prompt: str, engine: str) -> bool:
    text = prompt or ""
    if _is_qwen21(engine):
        return "<image1>" in text
    return "图1" in text


def fit_template(template: str, n_images: int) -> str:
    """Drop lines that name a 图N or <imageN> this look does not have."""
    kept = []
    for line in (template or "").splitlines():
        nums = [int(n) for n in re.findall(r"(?:图|<image)(\d+)", line, flags=re.I)]
        if nums and max(nums) > n_images:
            continue
        kept.append(line)
    return "\n".join(kept).strip()


_IMAGE_TAG = re.compile(r"<image\d+>", re.I)


def prompt_defects(prompt: str) -> list[str]:
    """Reject drafts that look filled but still contain empty or contradictory detail lines."""
    raw = prompt or ""
    text = _IMAGE_TAG.sub("", raw)
    hits: list[str] = []
    if "<" in text or ">" in text:
        hits.append("unfilled-slot")
    if '""' in text or "''" in text:
        hits.append("empty-quotes")
    if re.search(r"(?m):\s*\.\s*$", text):
        hits.append("empty-placeholder")
    bullet = bool(re.search(r"(?m)^\s*[·•]\s+\S", text))
    if bullet and "do not invent any" in text.lower():
        hits.append("bullet-and-do-not-invent")
    if re.search(r"\b(has no|no visible|not visible)\b", text, re.I):
        hits.append("negative-detail")
    return hits


def _is_local_refine(members: list[dict]) -> bool:
    roles = {str(m.get("role") or "") for m in members}
    return "marked_result" in roles or "closeup" in roles


def _compose_rules(members: list[dict], engine: str = "") -> str:
    if _is_local_refine(members):
        if _is_qwen21(engine):
            return (
                "这是局部重绘。<image1>是已经画了红框的成品，<image2>只是这一处特写。\n"
                "只写红框里要改的那一件事，用中文。框外不要重绘。\n"
                "字迹不清楚就不要加引号。不要写没有、看不清、不要编造。\n"
                "不要留空占位，不要写坐标。\n"
            )
        return (
            "这是局部重绘。图1是已经画了红框的成品，图2只是这一处特写。\n"
            "位置和改动各用一句英文。只写图2里看得见、而图1红框里做错的那一件事。\n"
            "字迹不清楚就不要写 text、engraving 或引号。不要写 has no、no visible、do not invent。\n"
            "不要留空占位，不要写坐标。\n"
        )
    if _is_qwen21(engine):
        return (
            "没有的衣物整句删掉。画面下缘只写一处。\n"
            "要保住的脸、姿态和衣服不要写成外观细节，只点对应的 <imageN>。\n"
        )
    return (
        "没有扣子、logo、印花或清楚文字时，DETAILS 只留 do not invent any 那一行，"
        "不要留空的 Buttons/Logo 行，不要写 has no buttons。\n"
        "镜头下缘只写你在姿势来源图上看到的一处，不要写两个身体部位。\n"
    )


def _fill_rules(engine: str) -> str:
    if _is_qwen21(engine):
        return (
            "这是 Qwen-Image-2.1。成稿用中文，收成一段，不要换行，不要把画幅比例写进 prompt。\n"
            "附件第1张=图1=<image1>，第2张=图2=<image2>，以此类推。"
            "prompt 正文只写 <imageN>，不要写成图1或 image 1。\n"
            "只改点名的属性，并写足。没点名的内容按角色保住，不要把脸、衣服、背景的外观再描写一遍。\n"
            "看得清的文字和 logo 用英文直引号照抄。不要写织法、光泽、垂坠。\n"
        )
    return (
        "图号必须写成图1、图2这种中文 token，不要写成 image 1 或 Image 1。\n"
        "只根据画面里真实可见的内容填写。件名和颜色用英文。\n"
    )


def composer_message(template: str, members: list[dict], engine: str, forbid: list[str]) -> str:
    roles = "\n".join(
        "%s = %s (%s)" % (m.get("token"), m.get("role") or "", m.get("filename") or "")
        for m in members
    )
    ban = ""
    if forbid:
        ban = "prompt 里不要出现这些词：%s。\n" % ", ".join(forbid)
    return (
        "你是图像编辑提示词填写器。附件图片的顺序就是图号：第1张=图1，第2张=图2，以此类推。\n"
        "角色：\n%s\n"
        "引擎档：%s\n"
        "看着这些图，把下面模板中的尖括号槽位填成一条可直接发给图像模型的提示词。\n"
        "只输出一个 JSON 对象，键名 prompt。不要 Markdown，不要解释。\n"
        "%s"
        "%s"
        "%s"
        "不要把模板以外的说明抄进 prompt。\n"
        "模板如下：\n%s\n"
    ) % (roles, engine or "unspecified", ban, _fill_rules(engine), _compose_rules(members, engine), template.strip())


def extract_prompt(data: dict | None) -> str:
    if not isinstance(data, dict):
        return ""
    for key in PROMPT_KEYS:
        val = data.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def forbid_hits(prompt: str, words: list[str]) -> list[str]:
    low = (prompt or "").lower()
    hits = []
    for word in words:
        token = str(word or "").strip()
        if token and token.lower() in low:
            hits.append(token)
    return hits


def _filename(entry: dict) -> str:
    name = entry.get("filename")
    if name:
        return str(name)
    src = entry.get("src") or ""
    return os.path.basename(src) if src else ""


def pair_looks(args, plan: list[dict]) -> list[dict]:
    """keepface / changeface: one look per pose ref. 图1 is the hero slot."""
    hero_role, ref_role = rec.MODE_ROLES[args.mode]
    heroes = [p for p in plan if p["role"] == hero_role]
    refs = [p for p in plan if p["role"] == ref_role]
    if not heroes or not refs:
        return []
    hero = heroes[0]
    if len(heroes) > 1:
        print("[WARN] using the first hero as 图1; extra hero images are not separate looks")
    looks = []
    for i, ref in enumerate(refs):
        members = []
        for token_i, entry in enumerate((hero, ref)):
            members.append({
                "token": "图%d" % (token_i + 1),
                "tag": entry["tag"],
                "role": entry["role"],
                "aid": entry.get("aid"),
                "filename": _filename(entry),
            })
        looks.append({
            "look": i + 1,
            "model_tag": hero["tag"],
            "outfit": None,
            "members": members,
        })
    return looks


def assemble_looks(args, plan: list[dict], pdir) -> list[dict]:
    if args.mode == "pose_framing_garmentswap":
        return rec.build_looks(args, plan, pdir)
    return pair_looks(args, plan)


def _by_tag(plan: list[dict]) -> dict:
    return {p["tag"]: p for p in plan}


def write_compose(out: Path, payload: dict) -> Path:
    path = out / "compose.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[OK] manifest %s" % path.as_posix())
    return path


def run_local_refine(args, template: str, forbid: list[str], plan_data: dict) -> int:
    """After the red box is burned. 图1 = marked result, 图2 = the one closeup."""
    items = plan_data.get("images") or []
    if not isinstance(items, list) or len(items) != 2:
        print("[ERR] local_refine needs images: [marked result, one closeup]")
        return 2
    pdir = rec.find_plugin_dir(args.plugin_dir)
    members = []
    paths = []
    out = Path(args.out) if args.out else Path("output") / "files" / "omni_refine"
    (out / "scaled").mkdir(parents=True, exist_ok=True)
    (out / "raw").mkdir(parents=True, exist_ok=True)
    for i, item in enumerate(items):
        if isinstance(item, str):
            tok, role = item, ""
        elif isinstance(item, dict):
            tok = item.get("path") or item.get("src") or item.get("id") or item.get("asset")
            role = str(item.get("role") or "")
        else:
            print("[ERR] bad images[%d]" % i)
            return 2
        if tok is None:
            print("[ERR] images[%d] has no path or id" % i)
            return 2
        tok_text = str(tok).strip()
        src = rec.resolve_target(tok_text, pdir)
        if not src:
            print("[ERR] unresolved image %s" % tok_text)
            return 2
        token = "图%d" % (i + 1)
        dst = out / "scaled" / ("%s.jpg" % token)
        try:
            rec.scale_to(src, dst, args.max_edge, args.quality)
        except Exception as e:
            print("[ERR] scale %s: %s" % (token, e))
            return 2
        aid = int(tok_text) if tok_text.isdigit() else None
        members.append({
            "token": token,
            "role": role or ("marked_result" if i == 0 else "closeup"),
            "aid": aid,
            "filename": os.path.basename(src),
        })
        paths.append(os.path.abspath(str(dst)))
    fitted = fit_template(template, 2)
    row = {
        "look": 1,
        "members": members,
        "prompt": "",
        "status": "dry_run" if args.dry_run else "pending",
        "forbid_hits": [],
    }
    if args.dry_run:
        write_compose(out, {
            "kind": "omni_compose",
            "dry_run": True,
            "mode": "local_refine",
            "engine": args.engine or "",
            "looks": [row],
        })
        print("[OK] dry-run only, no model call")
        return 0
    backend = find_backend()
    if backend is None:
        print("[ERR] bailian CLI backend not found")
        return 3
    message = composer_message(fitted, members, str(args.engine or ""), forbid)
    prompt = ""
    hits: list[str] = []
    limiter = RateLimiter(args.gap)
    for attempt in range(args.retry + 1):
        limiter.wait()
        ask = message
        if hits:
            ask += "\n上次输出含禁止词：%s。重写，去掉这些词。\n" % ", ".join(hits)
        ok, text, err = call_omni(backend, paths, ask, args.model, args.timeout)
        (out / "raw" / "look1.raw.json").write_text(text or "", encoding="utf-8")
        if not ok:
            print("[WARN] local_refine attempt %d failed: %s" % (attempt + 1, (err or "")[:160]))
            continue
        prompt = extract_prompt(parse_json(text))
        defects = prompt_defects(prompt)
        binds = "<image1>" in prompt and "<image2>" in prompt if _is_qwen21(str(args.engine or "")) else ("图1" in prompt and "图2" in prompt)
        extra = bool(re.search(r"<image([3-9]|\d{2,})>", prompt)) if _is_qwen21(str(args.engine or "")) else bool(re.search(r"图[3-9]", prompt))
        if not prompt or not binds or defects:
            print("[WARN] local_refine attempt %d: %s" % (
                attempt + 1, ",".join(defects) or "prompt not usable"))
            prompt = ""
            continue
        if extra:
            print("[WARN] local_refine attempt %d: prompt names a figure this look does not have" % (attempt + 1))
            prompt = ""
            continue
        hits = forbid_hits(prompt, forbid)
        if not hits:
            break
    if not prompt:
        row["status"] = "failed"
        write_compose(out, {"kind": "omni_compose", "mode": "local_refine", "looks": [row]})
        return 1
    row["prompt"] = prompt
    row["forbid_hits"] = hits
    row["status"] = "ok" if not hits else "forbid"
    write_compose(out, {
        "kind": "omni_compose",
        "dry_run": False,
        "mode": "local_refine",
        "engine": args.engine or "",
        "looks": [row],
        "next": "图1 is the burned-box image, 图2 is the one closeup. "
                 "The main brain may edit looks[0].prompt as fixer. Do not call local_refine again to polish wording.",
    })
    return 0 if row["status"] == "ok" else 1


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(prog="omni_compose", description=__doc__)
    ap.add_argument("--args-file", "--plan-json", dest="args_file", default=None)
    ap.add_argument("--mode", default="pose_framing_keepface",
                    choices=sorted(rec.MODE_ROLES) + sorted(rec.MODE_ALIASES) + ["local_refine"])
    ap.add_argument("--engine", default="", help="nano_banana / image25 / seedream / qwen_edit / qwen_image_21")
    ap.add_argument("--template", default="", help="unfilled prompt template; prefer --args-file")
    ap.add_argument("--template-file", default=None, help="UTF-8 file whose body is the template")
    ap.add_argument("--forbid", nargs="*", default=None,
                    help="substrings the finished prompt must not contain")
    ap.add_argument("--hero", nargs="*", default=None)
    ap.add_argument("--refs", nargs="*", default=None)
    ap.add_argument("--refs-dir", default=None)
    ap.add_argument("--hero-dir", default=None)
    ap.add_argument("--garments", nargs="*", default=None)
    ap.add_argument("--garments-dir", default=None)
    ap.add_argument("--materials", nargs="*", default=None)
    ap.add_argument("--looks", default=None)
    ap.add_argument("--outfit", action="append", default=None)
    ap.add_argument("--plugin-dir", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--max-edge", type=int, default=1536)
    ap.add_argument("--quality", type=int, default=90)
    ap.add_argument("--gap", type=float, default=2.0)
    ap.add_argument("--retry", type=int, default=2)
    ap.add_argument("--model", default="qwen3-omni-flash")
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--image-budget", type=int, default=8)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    plan_data = {}
    args_file = vars(args).get("args_file")
    if isinstance(args_file, str) and args_file:
        try:
            plan_data = rec.load_args_file(args_file)
            rec.apply_args_file(args, plan_data, argv)
        except Exception as e:
            print("[ERR] --args-file: %s" % e)
            return 2
    if args.mode in rec.MODE_ALIASES:
        args.mode = rec.MODE_ALIASES[args.mode]
    if args.template_file and not str(args.template or "").strip():
        path = Path(args.template_file)
        if not path.is_file():
            print("[ERR] template-file not found")
            return 2
        args.template = path.read_text(encoding="utf-8")
    template = str(args.template or "").strip()
    if not template:
        print("[ERR] template is empty: put the unfilled scene template in plan.json "
              "\"template\" (or --template-file). Do not fill the slots yourself.")
        return 2
    raw_forbid = args.forbid or []
    if isinstance(raw_forbid, str):
        forbid = [x.strip() for x in raw_forbid.split(",") if x.strip()]
    else:
        forbid = [str(x).strip() for x in raw_forbid if str(x).strip()]

    if args.mode == "local_refine":
        return run_local_refine(args, template, forbid, plan_data)

    has_input = (rec.normalize_multi(args.hero) or rec.normalize_multi(args.refs)
                 or args.refs_dir or args.hero_dir
                 or rec.normalize_multi(args.garments) or args.garments_dir
                 or rec.normalize_multi(args.materials))
    if not has_input:
        print("[ERR] nothing to do: pass hero/refs/garments in --args-file")
        return 2

    pdir = rec.find_plugin_dir(args.plugin_dir)
    plan = rec.build_plan(args, pdir)
    if not plan:
        print("[ERR] no resolvable images")
        return 2
    err = rec.guard_slots(args, plan) or rec.guard_look_combos(args, plan)
    if err:
        print("[ERR] %s" % err)
        return 2
    looks = assemble_looks(args, plan, pdir)
    if not looks:
        print("[ERR] no looks assembled")
        return 2
    rec.warn_image_budget(looks, args.image_budget)

    out = Path(args.out) if args.out else Path("output") / "files" / "omni_compose"
    (out / "scaled").mkdir(parents=True, exist_ok=True)
    (out / "raw").mkdir(parents=True, exist_ok=True)
    by_tag = _by_tag(plan)
    for entry in plan:
        dst = out / "scaled" / ("%s.jpg" % entry["tag"])
        try:
            rec.scale_to(entry["src"], dst, args.max_edge, args.quality)
            entry["scaled"] = str(dst)
        except Exception as e:
            entry["scaled"] = None
            print("[ERR] scale %s: %s" % (entry["tag"], e))

    rows = []
    for lk in looks:
        members = []
        for m in lk.get("members") or []:
            src = by_tag.get(m["tag"]) or {}
            members.append({
                "token": m.get("token"),
                "tag": m.get("tag"),
                "role": m.get("role"),
                "aid": m.get("aid"),
                "filename": m.get("filename") or _filename(src),
            })
        rows.append({
            "look": lk.get("look"),
            "members": members,
            "prompt": "",
            "status": "dry_run" if args.dry_run else "pending",
            "forbid_hits": [],
        })

    if args.dry_run:
        write_compose(out, {
            "kind": "omni_compose",
            "dry_run": True,
            "mode": args.mode,
            "engine": args.engine or "",
            "model": args.model,
            "looks": rows,
        })
        print("[OK] dry-run only, no model call")
        return 0

    backend = find_backend()
    if backend is None:
        print("[ERR] bailian CLI backend not found")
        write_compose(out, {
            "kind": "omni_compose",
            "dry_run": False,
            "backend_missing": True,
            "mode": args.mode,
            "engine": args.engine or "",
            "looks": rows,
        })
        return 3

    limiter = RateLimiter(args.gap)
    t0 = time.time()
    failed = 0
    for row, lk in zip(rows, looks):
        paths = []
        missing = False
        for m in lk.get("members") or []:
            src = by_tag.get(m["tag"]) or {}
            scaled = src.get("scaled")
            if not scaled:
                missing = True
                break
            paths.append(os.path.abspath(scaled))
        if missing or not paths:
            row["status"] = "failed"
            failed += 1
            print("[ERR] look%s: image missing after scale" % row["look"])
            continue
        message = composer_message(
            fit_template(template, len(row["members"])),
            row["members"], str(args.engine or ""), forbid,
        )
        prompt = ""
        hits: list[str] = []
        for attempt in range(args.retry + 1):
            limiter.wait()
            ask = message
            if hits:
                ask += "\n上次输出含禁止词：%s。重写这条 prompt，去掉这些词。\n" % ", ".join(hits)
            ok, text, err = call_omni(backend, paths, ask, args.model, args.timeout)
            (out / "raw" / ("look%s.raw.json" % row["look"])).write_text(text or "", encoding="utf-8")
            if not ok:
                print("[WARN] look%s attempt %d failed: %s" % (row["look"], attempt + 1, (err or "")[:160]))
                continue
            prompt = extract_prompt(parse_json(text))
            defects = prompt_defects(prompt)
            if not prompt or not _prompt_binds_first_image(prompt, str(args.engine or "")) or defects:
                print("[WARN] look%s attempt %d: %s" % (
                    row["look"], attempt + 1, ",".join(defects) or "prompt missing"))
                prompt = ""
                continue
            hits = forbid_hits(prompt, forbid)
            if not hits:
                break
            print("[WARN] look%s attempt %d forbid: %s" % (row["look"], attempt + 1, ",".join(hits)))
        if not prompt:
            row["status"] = "failed"
            failed += 1
            print("[ERR] look%s: no prompt" % row["look"])
            continue
        row["prompt"] = prompt
        row["forbid_hits"] = hits
        row["status"] = "ok" if not hits else "forbid"
        if hits:
            failed += 1
        print("[OK] look%s status=%s chars=%d" % (row["look"], row["status"], len(prompt)))

    write_compose(out, {
        "kind": "omni_compose",
        "dry_run": False,
        "mode": args.mode,
        "engine": args.engine or "",
        "model": args.model,
        "elapsed_sec": round(time.time() - t0, 1),
        "looks": rows,
        "next": "Copy each looks[].prompt into canvas looks[i]. "
                 "lookRefAssetIds must follow members order. "
                 "The main brain fixes logic, drift, template fit, and duplicate sentences once. "
                 "Do not call compose again to polish wording.",
    })
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
