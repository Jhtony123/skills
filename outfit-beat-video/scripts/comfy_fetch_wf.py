# -*- coding: utf-8 -*-
"""Fetch a user workflow JSON from ComfyUI server userdata.
Usage: python comfy_fetch_wf.py <workflow_path_under_workflows/> <out.json> [base_url]
NOTE: dir/path must include the 'workflows/' prefix; URL-quote whole path with safe="".
Example path: workflows/个人工作流/Minimax_h3/MiniMaxH3-r2v-二采.json
"""
import urllib.request, urllib.parse, json, sys

base = sys.argv[3] if len(sys.argv) > 3 else "http://192.168.8.229:8188"
p = sys.argv[1]
if not p.startswith("workflows/"):
    p = "workflows/" + p
url = base + "/userdata/" + urllib.parse.quote(p, safe="")
raw = urllib.request.urlopen(url, timeout=20).read().decode("utf-8")
open(sys.argv[2], "w", encoding="utf-8").write(raw)
d = json.loads(raw)
kind = "FRONTEND (needs flatten)" if "nodes" in d else "API (ready)"
print("[OK]", sys.argv[2], kind, "nodes:", len(d.get("nodes", d)))
# also dump live object_info for validation/flatten
oi = json.loads(urllib.request.urlopen(base + "/object_info", timeout=60).read().decode("utf-8"))
json.dump(oi, open("workflows/object_info.json", "w", encoding="utf-8"))
print("[OK] workflows/object_info.json classes:", len(oi))