"""阶段 3：把 timing.json + storyboard.json 编译成运行时数据。

  python scripts/build_mv_data.py [--timing P] [--storyboard P] [--base P]

缺省：
  --timing     audio/analysis/timing.json
  --storyboard audio/analysis/storyboard.json
  --base       output/files/mv

产物（写到 <base>/data/）：
  mv.json                 运行时数据（压缩，separators=(",",":")）
  cameras.json            可编辑镜头（界面热保存的目标）
  cameras.default.json    镜头基线（「还原」按钮读这个）

这是阶段 1/2 与阶段 4 之间的唯一契约层。改动画逻辑不用动这里；
改歌词文本只需改输入的词文本后重跑这里（动画逻辑完全不必重做）。
"""
import argparse, json, os, sys

ap = argparse.ArgumentParser()
ap.add_argument("--timing", default=os.path.join("audio", "analysis", "timing.json"))
ap.add_argument("--storyboard", default=os.path.join("audio", "analysis", "storyboard.json"))
ap.add_argument("--base", default=os.path.join("output", "files", "mv"))
A = ap.parse_args()

DATA = os.path.join(A.base, "data")
os.makedirs(DATA, exist_ok=True)

for p in (A.timing, A.storyboard):
    if not os.path.isfile(p):
        print(f"[ERR] missing {p}")
        sys.exit(1)

timing = json.load(open(A.timing, encoding="utf-8"))
sb = json.load(open(A.storyboard, encoding="utf-8"))


def norm_word(s):
    """trigger 与词文本的匹配键：小写 + 去首尾标点。"""
    return str(s).strip().strip(",.!?;:\"'").lower()


# ---------- 1. 索引 fx 触发：line -> [trigger] ----------
fx_by_line = {}
for sc in sb["scenes"]:
    for t in sc.get("fx_triggers", []):
        fx_by_line.setdefault(t["line"], []).append({
            "word": norm_word(t["word"]),
            "s": round(float(t["s"]), 3),
            "e": round(float(t["e"]), 3),
            "fx": t["fx"],
            "priority": int(t.get("priority", 0)),
        })

# ---------- 2. 扁平词表（全局索引 i，行内索引 wi）----------
words = []
n_fx = 0
for L in timing["lines"]:
    li = L["idx"]
    trigs = fx_by_line.get(li, [])
    used = [False] * len(trigs)          # 防一个 trigger 匹配多个同词
    for wi, w in enumerate(L["words"]):
        tok = norm_word(w["w"])
        fx, pri = None, 0
        for k, t in enumerate(trigs):
            if used[k] or t["word"] != tok:
                continue
            used[k] = True
            fx, pri = t["fx"], t["priority"]
            break
        if fx:
            n_fx += 1
        words.append({
            "i": len(words), "line": li, "wi": wi,
            "w": w["w"],
            "s": round(float(w["s"]), 3),
            "e": round(float(w["e"]), 3),
            "dur": round(float(w["dur"]), 3),
            "p": round(float(w.get("p", 0)), 3),
            "sus": bool(w.get("sus", False)),      # 长音 → 拖尾而非瞬时闪
            "sec": L["section"],
            "fx": fx, "pri": pri,
            "beat_pos": w.get("beat_pos"),          # 0..1，决定落字是否卡拍
            "grid": w.get("grid"),                  # 如 "bar12.beat3"
        })

# ---------- 3. 导演标记（结构级，区别于词级 fx）----------
key_beats = []
for sc in sb["scenes"]:
    for kb in sc.get("key_beats", []):
        key_beats.append({
            "scene": sc["id"], "word": norm_word(kb["word"]),
            "at": round(float(kb["at"]), 3),
            "end": round(float(kb.get("end", kb["at"])), 3),
            "grid": kb.get("grid", ""), "effect": kb.get("effect", ""),
            "fx": kb.get("fx"),
            "kick": int(kb.get("kick_here", 0)),    # 校验情绪顶点是否落在重拍
            "snare": int(kb.get("snare_here", 0)),
        })

# ---------- 4. scenes 瘦身（丢掉分镜期的长描述，只留运行时字段）----------
scenes = []
for sc in sb["scenes"]:
    tm = sc["timing"]
    scenes.append({
        "idx": sc["idx"], "id": sc["id"],
        "arc_mode": sc["arc_mode"],                 # 贯穿元素的驱动模式
        "concept": sc.get("concept", ""),
        "arc_usage": sc.get("arc_usage", ""),
        "start": round(float(tm["start"]), 3),
        "end": round(float(tm["end"]), 3),
        "bars": tm.get("bars", ""),
        "kick": int(tm.get("kick", 0)),
        "snare": int(tm.get("snare", 0)),
        "hat": int(tm.get("hat", 0)),
        "density": round(float(tm.get("density", 0.0)), 3),   # 驱动粒子数与 bloom
        "palette": sc["palette"],
        "lines": sc.get("lines", []),
        "gaps": sc.get("gaps", []),
        "transition_out": sc.get("transition_out"),
    })

mv = {
    "meta": {
        "title": sb["meta"]["title"],
        "duration": float(timing["meta"]["duration"]),
        "bpm": float(sb["meta"]["bpm"]),
        "beat_duration": float(sb["meta"]["beat_duration"]),
        "bar_duration": float(sb["meta"]["bar_duration"]),
        "grid_origin": float(sb["meta"]["grid_origin"]),      # downbeat 相位，错了运镜错位半拍
        "style": sb["meta"]["style"],
        "element": sb["meta"]["element"],                     # 贯穿元素名
        "font": sb["meta"]["font"],
        "loop": sb["meta"].get("loop", True),
        "palette_global": sb["meta"]["palette_global"],       # 含全片稀缺色
        "n_words": len(words), "n_lines": len(timing["lines"]), "n_scenes": len(scenes),
    },
    "words": words,
    "lines": [{"i": L["idx"], "text": L["text"],
               "s": round(float(L["start"]), 3), "e": round(float(L["end"]), 3),
               "sec": L["section"], "conf": L.get("conf", "mid")}
              for L in timing["lines"]],
    "beats": [{"i": b["i"], "t": round(float(b["time"]), 3),
               "d": bool(b.get("is_downbeat", False))} for b in timing["beats"]],
    "downbeats": [{"bar": d["bar"], "t": round(float(d["time"]), 3)} for d in timing["downbeats"]],
    "drums": {k: [round(float(x), 3) for x in v["times"]] for k, v in timing["drums"].items()},
    "sections": [{"id": s["id"], "name": s["name"],
                  "start": round(float(s["start"]), 3), "end": round(float(s["end"]), 3)}
                 for s in timing["sections"]],
    "scenes": scenes,
    "transitions": [{"from": t["from"], "to": t["to"], "at": round(float(t["at"]), 3),
                     "leave": t["leave"], "become": t["become"], "technique": t["technique"]}
                    for t in sb["transitions"]],
    "arc_modes": [{"idx": a["idx"], "mode": a["mode"], "scene": a["scene"], "usage": a["usage"]}
                  for a in sb["arc_modes"]],
    "word_fx_dict": sb["word_fx_dict"],
    "key_beats": key_beats,
    # 存疑歌词必须一路带到交付报告——这是对用户的诚实交代
    "uncertain": [{"line_idx": u["line_idx"], "text": u["text"],
                   "start": u["start"], "end": u["end"], "reasons": u.get("reasons", [])}
                  for u in sb.get("uncertain_lyrics", [])],
}

mv_path = os.path.join(DATA, "mv.json")
with open(mv_path, "w", encoding="utf-8") as f:
    json.dump(mv, f, ensure_ascii=False, separators=(",", ":"))

# ---------- 5. cameras.json：镜头可单独修改 ----------
cameras = {
    "_note": "每个镜头可单独修改。改完点界面『保存镜头』写回本文件；"
             "『还原』读取 cameras.default.json 恢复分镜原始镜头。"
             "也可直接编辑本文件后刷新页面（Ctrl+F5）。",
    "version": 1, "shots": [],
}
for sc in sb["scenes"]:
    c = sc["camera"]
    mv_move = c.get("move") or {}
    cameras["shots"].append({
        "id": sc["id"], "idx": sc["idx"],
        "enabled": True,                          # 关掉可让该镜退回默认机位（调试用）
        "rig": c["rig"], "desc": c.get("desc", ""),
        "fov": c["fov"], "pos": c["pos"], "look": c["look"],
        "shake": c["shake"], "move": c.get("move"),
        "extra": {
            "roll_on_snare": bool(mv_move.get("roll")),
            "exposure": 1.0,
            "bloom": sc["palette"].get("bloom", 2.0),
        },
    })

cam_path = os.path.join(DATA, "cameras.json")
def_path = os.path.join(DATA, "cameras.default.json")
for p in (cam_path, def_path):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(cameras, f, ensure_ascii=False, indent=1)

# ---------- 6. 自检（阶段 3 硬门）----------
errs = []
n_timing_words = sum(len(L["words"]) for L in timing["lines"])
if len(words) != n_timing_words:
    errs.append(f"词数不符：mv.words={len(words)} vs timing={n_timing_words}")
if len(scenes) != len(sb["scenes"]):
    errs.append(f"scene 数不符：{len(scenes)} vs {len(sb['scenes'])}")
for i, sc in enumerate(scenes):
    if i and sc["start"] < scenes[i - 1]["start"]:
        errs.append(f"scene 时间倒序：{scenes[i-1]['id']} → {sc['id']}")
    if sc["end"] <= sc["start"]:
        errs.append(f"scene 时长非正：{sc['id']}")
# 运镜注视点 vs 歌词布局的纸面相容性提示（真检测在阶段 5 质量门）
for sh in cameras["shots"]:
    if not isinstance(sh.get("look"), list) or len(sh["look"]) != 3:
        errs.append(f"shot {sh['id']} look 非法：{sh.get('look')}")

print(f"[OK] mv.json      {os.path.getsize(mv_path)//1024}KB  "
      f"words={len(words)} beats={len(mv['beats'])} scenes={len(scenes)}")
print(f"[OK] cameras.json {os.path.getsize(cam_path)//1024}KB  "
      f"shots={len(cameras['shots'])} (+ cameras.default.json 基线)")
print(f"[OK] words with fx: {n_fx}/{len(words)}   key_beats={len(key_beats)}   "
      f"transitions={len(mv['transitions'])}")
print(f"[OK] drum onsets: kick={len(mv['drums'].get('kick',[]))} "
      f"snare={len(mv['drums'].get('snare',[]))} hat={len(mv['drums'].get('hat',[]))}")
print(f"[OK] uncertain lines: {len(mv['uncertain'])} → 必须交用户核对（见 audio_alignment.md 1.5）")

if errs:
    print("[FAIL] 阶段3 自检未过：")
    for e in errs:
        print("   - " + e)
    sys.exit(2)
print("[PASS] 阶段3 自检通过。下一步：node --check js/*.js，再起预览跑阶段5质量门。")
