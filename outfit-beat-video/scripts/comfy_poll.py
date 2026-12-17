# -*- coding: utf-8 -*-
"""Poll ComfyUI /history for prompt completion; download outputs when done.
Usage: python comfy_poll.py <prompt_id> [timeout_seconds] [base_url]
Exit: 0=done+saved, 2=server error, 3=timeout (still running, re-run same pid).
"""
import json, time, urllib.request, sys, os

base = sys.argv[3] if len(sys.argv) > 3 else "http://192.168.8.229:8188"
pid = sys.argv[1]
deadline = time.time() + (int(sys.argv[2]) if len(sys.argv) > 2 else 520)

while time.time() < deadline:
    try:
        h = json.loads(urllib.request.urlopen(base + "/history/" + pid, timeout=10).read().decode())
        if pid in h:
            entry = h[pid]
            st = entry.get("status", {})
            print("STATUS:", st.get("status_str"), "completed:", st.get("completed"))
            if st.get("status_str") == "error":
                for m in st.get("messages", []):
                    print("MSG:", json.dumps(m, ensure_ascii=False)[:800])
                sys.exit(2)
            outs = entry.get("outputs", {})
            files = []
            for nid, o in outs.items():
                for kind in ("gifs", "videos", "images", "audio"):
                    for f in o.get(kind, []):
                        files.append((nid, kind, f))
            print("OUTPUTS:", json.dumps(files, ensure_ascii=False)[:600])
            os.makedirs("output/videos", exist_ok=True)
            os.makedirs("output/images", exist_ok=True)
            for nid, kind, f in files:
                fn = f["filename"]; sub = f.get("subfolder", ""); typ = f.get("type", "output")
                url = base + "/view?filename=" + urllib.request.quote(fn) + "&subfolder=" + urllib.request.quote(sub) + "&type=" + typ
                dest = ("output/videos/" if kind in ("gifs", "videos") else "output/images/") + fn
                urllib.request.urlretrieve(url, dest)
                print("[SAVED]", dest, os.path.getsize(dest))
            sys.exit(0)
        q = json.loads(urllib.request.urlopen(base + "/queue", timeout=10).read().decode())
        running = [x[1] for x in q.get("queue_running", [])]
        pending = [x[1] for x in q.get("queue_pending", [])]
        pos = "running" if pid in running else ("pending#%d" % pending.index(pid) if pid in pending else "not-in-queue")
        print("waiting...", pos, flush=True)
    except Exception as e:
        print("poll err:", repr(e)[:120], flush=True)
    time.sleep(15)
print("TIMEOUT still running")
sys.exit(3)