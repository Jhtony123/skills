"""Shared omni backend helpers for image_edit scripts.

Used by omni_compare (multi-image fidelity) and optionally omni_recognize
(rate-limited inflight). No model calls happen at import.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

try:
    from PIL import Image, ImageDraw, ImageFont
except Exception:  # pragma: no cover
    Image = None  # type: ignore
    ImageDraw = None  # type: ignore
    ImageFont = None  # type: ignore

DISPOSITIONS = (
    "pass",
    "local_refine",
    "skip_resolution",
    "skip_occlusion",
    "skip_model_weak",
)
SCORE_KEYS = (
    "identity",
    "pose_framing",
    "garment_structure",
    "fabric",
    "hardware",
    "color_bleed",
)
MIN_BOX_FRAC = 0.05
MAX_DIFFS = 8


class RateLimiter:
    """Space *starts* of calls by `gap` seconds. Safe across threads.

    In-flight overlap is allowed: a 20s omni call can run while the next
    start waits only for the remaining gap. Burst-at-t0 is not allowed.
    """

    def __init__(self, gap: float) -> None:
        self.gap = max(0.0, float(gap))
        self._lock = threading.Lock()
        self._next = 0.0

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            delay = max(0.0, self._next - now)
            self._next = max(now, self._next) + self.gap
        if delay:
            time.sleep(delay)


def find_backend() -> tuple[str, list[str]] | None:
    """Locate node.exe + bailian.mjs (subprocess does not get the `bl` rewrite)."""
    roots: list[Path] = []
    here = Path(__file__).resolve()
    for parent in here.parents:
        roots.append(parent)
        if parent.name == "AI_RPA" or (parent / "runtime" / "node").is_dir():
            break
    extra = os.environ.get("AGENT_RUNTIME_ROOT")
    if extra:
        roots.insert(0, Path(extra))
    for r in roots:
        node = r / "runtime" / "node" / "node.exe"
        mjs = (
            r / "skills" / "bailian" / "bailian-cli" / "node_modules"
            / "bailian-cli" / "dist" / "bailian.mjs"
        )
        if node.is_file() and mjs.is_file():
            return str(node), [str(mjs)]
    return None


def call_omni(
    backend: tuple[str, list[str]],
    image_paths: list[str],
    prompt: str,
    model: str,
    timeout: int,
) -> tuple[bool, str, str]:
    """One omni call with 1..N --image flags. Return (ok, text, stderr). Never raises."""
    import subprocess

    node, mjs = backend
    if not image_paths:
        return False, "", "no images"
    cmd = [node] + mjs + ["omni"]
    for p in image_paths:
        cmd += ["--image", os.path.abspath(p)]
    cmd += [
        "--message", prompt,
        "--text-only", "--output", "json",
        "--model", model,
        "--timeout", str(timeout),
    ]
    try:
        cp = subprocess.run(
            cmd, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout + 60,
        )
    except subprocess.TimeoutExpired:
        return False, "", "subprocess timeout"
    if cp.returncode != 0:
        return False, cp.stdout or "", (cp.stderr or "")[:400]
    text = ""
    try:
        payload = json.loads(cp.stdout)
        if isinstance(payload, dict):
            text = payload.get("content") or payload.get("text") or ""
            if not text:
                ch = payload.get("choices") or []
                if ch:
                    text = (ch[0].get("message") or {}).get("content", "")
        elif isinstance(payload, str):
            text = payload
    except Exception:
        text = cp.stdout
    if not str(text).strip():
        return False, (cp.stdout or "")[:400], "empty content"
    return True, str(text), (cp.stderr or "")[:200]


def parse_json(text: str) -> dict | None:
    """Tolerant JSON extraction: strip fences, then first {...} block."""
    s = (text or "").strip()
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


def scale_to(src: str, dst: Path, max_edge: int, quality: int) -> tuple[int, int, int, int]:
    if Image is None:
        raise RuntimeError("Pillow required")
    im = Image.open(src).convert("RGB")
    w0, h0 = im.size
    r = min(1.0, float(max_edge) / float(max(w0, h0)))
    if r < 1.0:
        im = im.resize(
            (max(1, int(w0 * r)), max(1, int(h0 * r))),
            Image.Resampling.LANCZOS,
        )
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, quality=quality)
    return w0, h0, im.size[0], im.size[1]


def stamp_grid(src: str, dst: Path, cells: int = 10, quality: int = 90) -> tuple[int, int]:
    """Burn a 10x10 grid + axis labels onto a copy. Boxes stay 0-1 on this image."""
    if Image is None or ImageDraw is None or ImageFont is None:
        raise RuntimeError("Pillow required")
    im = Image.open(src).convert("RGB")
    draw = ImageDraw.Draw(im)
    w, h = im.size
    lw = max(1, min(w, h) // 700)
    color = (170, 170, 170)
    font = ImageFont.load_default()
    for i in range(cells + 1):
        x = int(round(i * (w - 1) / cells))
        y = int(round(i * (h - 1) / cells))
        draw.line([(x, 0), (x, h - 1)], fill=color, width=lw)
        draw.line([(0, y), (w - 1, y)], fill=color, width=lw)
        lab = str(i)
        draw.text((min(w - 10, x + 2), 2), lab, fill=(90, 90, 90), font=font)
        draw.text((2, min(h - 12, y + 2)), lab, fill=(90, 90, 90), font=font)
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, quality=quality)
    return w, h


def clamp01(v: object) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        raise TypeError("not numeric")
    return max(0.0, min(1.0, float(v)))


def sanitize_box(raw: dict | None) -> dict | None:
    if not isinstance(raw, dict):
        return None
    try:
        x = clamp01(raw.get("x"))
        y = clamp01(raw.get("y"))
        w = clamp01(raw.get("w"))
        h = clamp01(raw.get("h"))
    except (TypeError, ValueError):
        return None
    if x + w > 1.0:
        w = 1.0 - x
    if y + h > 1.0:
        h = 1.0 - y
    if w < MIN_BOX_FRAC or h < MIN_BOX_FRAC:
        # enlarge around center, keep on canvas
        cx, cy = x + w / 2.0, y + h / 2.0
        w = max(w, MIN_BOX_FRAC)
        h = max(h, MIN_BOX_FRAC)
        x = clamp01(cx - w / 2.0)
        y = clamp01(cy - h / 2.0)
        if x + w > 1.0:
            x = 1.0 - w
        if y + h > 1.0:
            y = 1.0 - h
    return {
        "x": round(x, 4),
        "y": round(y, 4),
        "w": round(w, 4),
        "h": round(h, 4),
    }


def boxes_overlap(a: dict, b: dict) -> bool:
    return not (
        a["x"] + a["w"] < b["x"]
        or b["x"] + b["w"] < a["x"]
        or a["y"] + a["h"] < b["y"]
        or b["y"] + b["h"] < a["y"]
    )


def merge_box(a: dict, b: dict) -> dict:
    x1 = min(a["x"], b["x"])
    y1 = min(a["y"], b["y"])
    x2 = max(a["x"] + a["w"], b["x"] + b["w"])
    y2 = max(a["y"] + a["h"], b["y"] + b["h"])
    return sanitize_box({"x": x1, "y": y1, "w" : x2 - x1, "h": y2 - y1}) or a


def sanitize_diffs(raw_diffs) -> list[dict]:
    out: list[dict] = []
    if not isinstance(raw_diffs, list):
        return out
    for item in raw_diffs[:MAX_DIFFS * 2]:
        if not isinstance(item, dict):
            continue
        dim = str(item.get("dim") or item.get("dimension") or "garment_structure").strip()
        if dim not in SCORE_KEYS:
            dim = "garment_structure"
        sev = str(item.get("severity") or "fail").strip().lower()
        if sev not in ("fail", "warn", "skip"):
            sev = "fail"
        note = str(item.get("note_zh") or item.get("note") or "").strip()
        ref = str(item.get("ref") or item.get("ref_tag") or "").strip()
        refine_prompt = str(item.get("refine_prompt") or "").strip()
        box = sanitize_box(item.get("box") if isinstance(item.get("box"), dict) else None)
        row: dict[str, Any] = {"dim": dim, "severity": sev, "ref": ref, "note_zh": note}
        if refine_prompt:
            row["refine_prompt"] = refine_prompt
        if box:
            merged = False
            for prev in out:
                if prev.get("box") and prev["dim"] == dim and boxes_overlap(prev["box"], box):
                    prev["box"] = merge_box(prev["box"], box)
                    if note and note not in prev["note_zh"]:
                        prev["note_zh"] = (prev["note_zh"] + "; " + note).strip("; ")
                    if refine_prompt and not prev.get("refine_prompt"):
                        prev["refine_prompt"] = refine_prompt
                    merged = True
                    break
            if merged:
                continue
            row["box"] = box
        out.append(row)
        if len(out) >= MAX_DIFFS:
            break
    return out


def clamp_score(v) -> int:
    try:
        n = int(round(float(v)))
    except (TypeError, ValueError):
        return 3
    return max(1, min(5, n))


def derive_disposition(scores: dict, diffs: list[dict], raw: str | None) -> str:
    """70/100 is a pass on structure, fabric, and hardware.

    The 1-5 scale maps as 5=100, 4=80, 3=60, 2=40, 1=20.
    A 4 is 80 and clears the line. A harsh local_refine does not override that.
    """
    stated = str(raw or "").strip()
    skip_dims = {d["dim"] for d in diffs if d.get("severity") == "skip"}
    notes = " ".join(d.get("note_zh") or "" for d in diffs)
    material_ok = all(int(scores.get(k, 5)) >= 4 for k in ("garment_structure", "fabric", "hardware"))
    if material_ok:
        if stated in ("skip_resolution", "skip_occlusion", "skip_model_weak"):
            return stated
        if skip_dims and "hardware" in skip_dims and stated == "skip_resolution":
            return "skip_resolution"
        return "pass"
    if stated in ("skip_resolution", "skip_occlusion", "skip_model_weak"):
        return stated
    if any(k in notes for k in ("亚毫米", "刻字", "缝线", "分辨率")) and not any(
        d.get("severity") == "fail" and d.get("dim") in ("garment_structure", "fabric", "hardware")
        for d in diffs
    ):
        return "skip_resolution"
    if "遮挡" in notes and not any(
        d.get("severity") == "fail" and d.get("dim") in ("garment_structure", "fabric", "hardware")
        for d in diffs
    ):
        return "skip_occlusion"
    return "local_refine"
