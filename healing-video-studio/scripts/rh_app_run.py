"""RH AI-app run with compound nodeId support (rh CLI --node splits '23:24' wrongly).
Copy to session scripts/ then run_py. Key from RH env/config (never hardcode).
Usage: python scripts/rh_app_run.py --webapp ID --prompt-file F --out OUT [--set nodeId|field=value ...]
Synchronous submit+poll+download via rh_cli library.
"""
import argparse, json, sys
from rh_cli.config import require_api_key
from rh_cli.http import RhHttpClient
from rh_cli.app.client import NODE_INFO_URL, SUBMIT_URL
from rh_cli.poll import poll_task
from rh_cli.output import resolve_output_path
from pathlib import Path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--webapp", required=True)
    ap.add_argument("--prompt-file", default=None)
    ap.add_argument("--prompt-node", default="23:24|value")
    ap.add_argument("--out", required=True)
    ap.add_argument("--set", action="append", default=[], help="nodeId|fieldName=value")
    a = ap.parse_args()
    key = require_api_key(None).value
    with RhHttpClient(key) as client:
        resp = client.get_json(NODE_INFO_URL, params={"apiKey": key, "webappId": a.webapp})
        assert resp.get("code") == 0, resp
        nodes = resp["data"]["nodeInfoList"]
        mods = list(a.set)
        if a.prompt_file:
            prompt = open(a.prompt_file, encoding="utf-8").read().strip()
            mods.append(f"{a.prompt_node}={prompt}")
        for m in mods:
            head, val = m.split("=", 1)
            nid, fname = head.split("|", 1)
            tgt = next((n for n in nodes if str(n.get("nodeId")) == nid and n.get("fieldName") == fname), None)
            if tgt is None:
                print("[FAIL] node not found:", nid, fname); sys.exit(2)
            tgt["fieldValue"] = val
        payload = {"apiKey": key, "webappId": int(a.webapp), "nodeInfoList": nodes}
        sub = client.post_json(SUBMIT_URL, payload, headers={"Content-Type": "application/json"})
        if sub.get("code") != 0:
            print("[FAIL] submit:", json.dumps(sub, ensure_ascii=False)[:800]); sys.exit(3)
        task_id = str(sub["data"]["taskId"])
        print("[SUBMITTED] taskId:", task_id, flush=True)
        final = poll_task(client, task_id)
        results = final.get("results") or []
        usage = final.get("usage") or {}
        urls = [(r.get("url") or r.get("outputUrl"), r.get("outputType") or "png") for r in results if r.get("url") or r.get("outputUrl")]
        files = []
        for i, (url, ext) in enumerate(urls, 1):
            p = resolve_output_path(a.out, output_dir=None, default_name=f"app_result.{ext}", ext=ext, index=i if len(urls) > 1 else None)
            client.download(url, str(p))
            files.append(str(Path(p).resolve()))
        print(json.dumps({"task_id": task_id, "files": files, "cost": usage.get("consumeMoney"), "duration": usage.get("taskCostTime")}, ensure_ascii=False))
        print("[OK]")

if __name__ == "__main__":
    main()