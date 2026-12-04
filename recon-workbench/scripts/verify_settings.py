# -*- coding: utf-8 -*-
"""Verify settings guidance chain in a fresh temp runtime (no real data touched).

Covers: get_settings needs_setup guidance -> save_settings validation
(absolute path / writable probe) -> results_root switch -> reset to default ->
template file shipped in assets/.
"""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL))

tmp = Path(tempfile.mkdtemp(prefix="settings_verify_"))
os.environ["RECON_DATA_DIR"] = str(tmp)

import actions  # noqa: E402
from core import config as cfg  # noqa: E402

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[OK] {name}")
    else:
        FAIL += 1
        print(f"[FAIL] {name} {detail}")


try:
    # 1. fresh runtime: no settings.json -> needs_setup guidance
    check("fresh runtime has no settings.json", not cfg.settings_path().exists())
    res = actions.get_settings()
    d = res.get("data") or {}
    check("get_settings ok", res.get("ok") is True, str(res))
    check("needs_setup=true on fresh", d.get("needs_setup") is True)
    check("is_custom=false on fresh", d.get("is_custom") is False)
    check("guidance in summary", "save_settings" in str(res.get("summary", "")))
    check("effective=default dir", d.get("effective_dir") == str(tmp / "results"),
          str(d.get("effective_dir")))
    check("template_file points into assets",
          str(d.get("template_file", "")).endswith("settings.example.json"))

    # 2. template shipped & valid JSON with results_dir key
    tpl = SKILL / "assets" / "settings.example.json"
    check("template exists", tpl.is_file())
    tpl_data = json.loads(tpl.read_text(encoding="utf-8"))
    check("template has results_dir", "results_dir" in tpl_data)

    # 3. save_settings rejects relative path
    bad = actions.save_settings(results_dir="relative/path")
    check("relative path rejected", bad.get("ok") is False, str(bad))
    check("settings.json not created by bad save", not cfg.settings_path().exists())

    # 4. save_settings custom dir: probe write + results_root switch
    custom = tmp / "custom_results"
    res = actions.save_settings(results_dir=str(custom))
    check("save custom ok", res.get("ok") is True, str(res))
    d = res.get("data") or {}
    check("is_custom=true after save", d.get("is_custom") is True)
    check("needs_setup=false after save", d.get("needs_setup") is False)
    check("effective_dir switched", d.get("effective_dir") == str(custom))
    check("results_root switched", cfg.results_root() == custom)
    check("custom dir created", custom.is_dir())
    check("write probe cleaned", not (custom / ".recon_write_probe.tmp").exists())
    saved = json.loads(cfg.settings_path().read_text(encoding="utf-8"))
    check("settings.json persisted", saved.get("results_dir") == str(custom))

    # 5. get_settings reflects custom, no guidance spam
    res = actions.get_settings()
    check("custom summary no needs_setup prompt",
          "save_settings" not in str(res.get("summary", "")), str(res.get("summary")))

    # 6. reset to default via empty string
    res = actions.save_settings(results_dir="")
    d = res.get("data") or {}
    check("reset ok", res.get("ok") is True and d.get("is_custom") is False, str(res))
    check("results_root back to default", cfg.results_root() == tmp / "results")
    check("needs_setup=true after reset", d.get("needs_setup") is True)

    # 7. corrupt settings.json falls back to empty (no crash)
    cfg.settings_path().write_text("{not json", encoding="utf-8")
    res = actions.get_settings()
    check("corrupt settings falls back", res.get("ok") is True
          and (res.get("data") or {}).get("needs_setup") is True, str(res))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    os.environ.pop("RECON_DATA_DIR", None)

print(f"\n==== verify_settings: PASS={PASS} FAIL={FAIL} ====")
sys.exit(1 if FAIL else 0)
