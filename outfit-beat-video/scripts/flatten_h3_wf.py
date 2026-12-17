# -*- coding: utf-8 -*-
"""Flatten MiniMaxH3-r2v-二采 frontend workflow into ComfyUI API format (verified 2026-12-09).
Prereq: workflows/h3_r2v_raw.json (via comfy_fetch_wf.py) + workflows/object_info.json.
Output: workflows/h3_r2v_api.json (49 nodes, 0 link errors).
Handles: subgraphs (definitions.subgraphs, -10/-20 boundaries), SetNode/GetNode virtual
nodes, bypass(mode=4) pass-through, widget ordering incl. DYNAMICCOMBO sub-inputs and
seed control_after_generate companions, linked-widget value slots.
H3-specific fixups at bottom (prompt direct-wire, frame_rate=24, preview node removal).
For other workflows: reuse the generic machinery, replace fixups per node inspection.
"""
import json

d = json.load(open("workflows/h3_r2v_raw.json", encoding="utf-8"))
oi = json.load(open("workflows/object_info.json", encoding="utf-8"))
nodes = {n["id"]: n for n in d["nodes"]}
links = {l[0]: l for l in d["links"]}  # id -> [id, from_node, from_slot, to_node, to_slot, type]
subs = {s["id"]: s for s in d["definitions"]["subgraphs"]}

def widget_inputs(cls):
    n = oi.get(cls)
    if not n: return None
    out = []
    for sect in ("required", "optional"):
        for k, v in n.get("input", {}).get(sect, {}).items():
            t = v[0]
            if isinstance(t, list) or t in ("INT", "FLOAT", "STRING", "BOOLEAN", "COMBO",
                                            "COMFY_DYNAMICCOMBO_V3"):
                out.append((k, v))
    return out

def assign_widgets(cls, wvals, linked_names):
    res = {}
    if wvals is None: return res
    if isinstance(wvals, dict):
        for k, v in wvals.items():
            if k in ("videopreview",): continue
            res[k] = v
        return res
    specs = widget_inputs(cls)
    if specs is None: return res
    vals = list(wvals)
    i = 0
    for name, v in specs:
        # frontend keeps widget values even when converted to link; assign all in order,
        # links overwrite afterwards
        t = v[0]
        if i >= len(vals): break
        if t == "COMFY_DYNAMICCOMBO_V3":
            key = vals[i]; i += 1
            res[name] = key
            opt = next((o for o in v[1].get("options", []) if o["key"] == key), None)
            if opt:
                for subk, subv in opt.get("inputs", {}).get("required", {}).items():
                    if i < len(vals):
                        res[f"{name}.{subk}"] = vals[i]; i += 1
        elif t == "COMFY_AUTOGROW_V3":
            break
        else:
            res[name] = vals[i]; i += 1
            if name in ("noise_seed", "seed") and i < len(vals) and vals[i] in ("fixed","increment","decrement","randomize"):
                i += 1
    return res

api = {}
meta = {}

def add_inner(sub, prefix):
    inner_nodes = {n["id"]: n for n in sub["nodes"]}
    inner_links = {l["id"]: l for l in sub["links"]}
    for n in sub["nodes"]:
        nid = f"{prefix}_{n['id']}"
        meta[nid] = n
        if n.get("mode") == 4: continue
        api[nid] = {"class_type": n["type"], "inputs": {}}
    def resolve_inner_src(link_id):
        l = inner_links.get(link_id)
        if not l: return None
        src = inner_nodes.get(l["origin_id"])
        if src is None: return None
        sid = f"{prefix}_{src['id']}"
        if src.get("mode") == 4:
            for inp in src.get("inputs", []):
                if inp.get("link") is not None:
                    r = resolve_inner_src(inp["link"])
                    if r: return r
            return None
        return (sid, l["origin_slot"])
    for n in sub["nodes"]:
        if n.get("mode") == 4: continue
        nid = f"{prefix}_{n['id']}"
        for inp in n.get("inputs", []):
            lk = inp.get("link")
            if lk is None: continue
            l = inner_links.get(lk)
            if l and l["origin_id"] == -10: continue
            r = resolve_inner_src(lk)
            if r: api[nid]["inputs"][inp["name"]] = [r[0], r[1]]
        w = assign_widgets(n["type"], n.get("widgets_values"), set())
        for k, v in w.items():
            if not isinstance(api[nid]["inputs"].get(k), list):
                api[nid]["inputs"][k] = v
    in_consumers = {}
    for n in sub["nodes"]:
        if n.get("mode") == 4: continue
        nid = f"{prefix}_{n['id']}"
        for inp in n.get("inputs", []):
            lk = inp.get("link")
            if lk is None: continue
            l = inner_links.get(lk)
            if l and l["origin_id"] == -10:
                in_consumers.setdefault(l["origin_slot"], []).append((nid, inp["name"]))
    out_producers = {}
    for l in sub["links"]:
        if l["target_id"] == -20:
            r = resolve_inner_src(l["id"])
            if r: out_producers[l["target_slot"]] = r
    return in_consumers, out_producers

def outer_src(link_id):
    l = links.get(link_id)
    if not l: return None
    src = nodes.get(l[1])
    if src is None: return None
    if src.get("mode") == 4:
        for inp in src.get("inputs", []):
            if inp.get("link") is not None:
                r = outer_src(inp["link"])
                if r: return r
        return None
    if src["type"] == "SetNode":
        lk = src["inputs"][0].get("link")
        return outer_src(lk) if lk is not None else None
    if src["type"] == "GetNode":
        return get_src(src["widgets_values"][0])
    if src["type"] in subs:
        sm = sub_maps.get(str(src["id"]))
        if sm:
            prod = sm[1].get(l[2])
            if prod: return prod
        return None
    return (str(src["id"]), l[2])

def get_src(name):
    for n in d["nodes"]:
        if n["type"] == "SetNode" and n.get("widgets_values", [None])[0] == name:
            lk = n["inputs"][0].get("link") if n.get("inputs") else None
            if lk is not None: return outer_src(lk)
    return None

sub_instances = {}
for n in d["nodes"]:
    nid = str(n["id"])
    meta[nid] = n
    if n.get("mode") == 4: continue
    t = n["type"]
    if t in ("SetNode", "GetNode"): continue
    if t in subs:
        sub_instances[nid] = n
        continue
    api[nid] = {"class_type": t, "inputs": {}}

sub_maps = {}
for nid, n in sub_instances.items():
    sub_maps[nid] = add_inner(subs[n["type"]], f"s{nid}")

for n in d["nodes"]:
    if n.get("mode") == 4: continue
    nid = str(n["id"])
    t = n["type"]
    if t in ("SetNode", "GetNode"): continue
    if t in subs:
        in_consumers, _ = sub_maps[nid]
        for slot, inp in enumerate(n.get("inputs", [])):
            lk = inp.get("link")
            if lk is None: continue
            r = outer_src(lk)
            if not r: continue
            for (cid, cname) in in_consumers.get(slot, []):
                api[cid]["inputs"][cname] = [r[0], r[1]]
        continue
    for inp in n.get("inputs", []):
        lk = inp.get("link")
        if lk is None: continue
        r = outer_src(lk)
        if r: api[nid]["inputs"][inp["name"]] = [r[0], r[1]]
    w = assign_widgets(t, n.get("widgets_values"), set())
    for k, v in w.items():
        if not isinstance(api[nid]["inputs"].get(k), list):
            api[nid]["inputs"][k] = v

for lid, l in links.items():
    src_node = nodes.get(l[1])
    if not src_node or str(src_node["id"]) not in sub_maps: continue
    if src_node.get("mode") == 4: continue
    _, out_producers = sub_maps[str(src_node["id"])]
    prod = out_producers.get(l[2])
    if not prod: continue
    dst = nodes.get(l[3])
    if not dst or dst.get("mode") == 4: continue
    dnid = str(dst["id"])
    if dst["type"] in ("SetNode", "GetNode"): continue
    if dst["type"] in subs:
        in_consumers, _ = sub_maps[dnid]
        for (cid, cname) in in_consumers.get(l[4], []):
            api[cid]["inputs"][cname] = [prod[0], prod[1]]
    else:
        inp_name = dst["inputs"][l[4]]["name"] if l[4] < len(dst.get("inputs", [])) else None
        if inp_name and dnid in api:
            api[dnid]["inputs"][inp_name] = [prod[0], prod[1]]

# ---- H3-specific fixups ----
if "1431" in api:
    api["1431"]["inputs"]["prompt"] = ["1504", 0]   # Get_prompt chain bypassed -> String node direct
if "1502" in api:
    api["1502"]["inputs"]["frame_rate"] = 24        # Get_帧率 has no setter
    api["1502"]["inputs"]["save_output"] = True
    api["1502"]["inputs"]["filename_prefix"] = "h3_r2v_hook"
for nid in list(api.keys()):
    if api[nid]["class_type"] in ("ModelPreviewOverrideKJ", "ShowAnything|Mie"):
        del api[nid]
prod_1390 = sub_maps["1390"][1].get(0, ["1390", 0])
for nid, node in api.items():
    for k, v in list(node["inputs"].items()):
        if isinstance(v, list) and v and v[0] == "1363":
            node["inputs"][k] = list(prod_1390)
missing = [nid for nid, n in api.items() if n["class_type"] not in oi]
for nid in missing:
    print("DROP missing class:", nid, api[nid]["class_type"])
    del api[nid]

errors = []
for nid, node in api.items():
    spec = oi[node["class_type"]]["input"]
    for k, v in node["inputs"].items():
        if isinstance(v, list) and (not v or v[0] not in api):
            errors.append(f"{nid}.{k} -> dangling {v}")
    for k in spec.get("required", {}):
        if k not in node["inputs"] and k not in ("ref_images","ref_videos","ref_video_audios","ref_audios","values"):
            errors.append(f"{nid}({node['class_type']}) missing required {k}")
print("NODES:", len(api), "ERRORS:", len(errors))
for e in errors[:40]: print(" ", e)
json.dump(api, open("workflows/h3_r2v_api.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("[OK] workflows/h3_r2v_api.json")