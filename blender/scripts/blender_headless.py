"""无头 Blender 执行封装（Desktop 环境高可用路径）。

用法（run_py 中 import，或直接命令行）：
    python blender_headless.py <scene.py> [--blend <file.blend>] [--factory] \
        [--timeout 1800] [-- <传给 bpy 脚本的参数...>]

要点：
- 一律用 `-P`（禁用 `--python`：sidecar 会把 python token 误改写为宿主解释器路径）。
- 成功判定：退出码 0 且 stdout 含 `[OK] DONE` 哨兵（约定 bpy 脚本末尾打印）。
- print 全 ASCII，避免 Windows 控制台编码假失败。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time

DEFAULT_BLENDER = r"D:\Blender\blender-5.3.0-windows-x64\blender.exe"
SENTINEL = "[OK] DONE"


def find_blender(explicit: str | None = None) -> str:
    if explicit:
        if os.path.isfile(explicit):
            return explicit
        raise FileNotFoundError(f"[ERR] blender not found: {explicit}")
    env = os.environ.get("BLENDER_EXE")
    if env and os.path.isfile(env):
        return env
    if os.path.isfile(DEFAULT_BLENDER):
        return DEFAULT_BLENDER
    for cand in ("blender", "blender.exe"):
        found = subprocess.run(
            ["where", cand] if os.name == "nt" else ["which", cand],
            capture_output=True, text=True,
        )
        if found.returncode == 0:
            return found.stdout.strip().splitlines()[0]
    raise FileNotFoundError("[ERR] blender not on PATH; set BLENDER_EXE")


def run(scene_script: str, blend: str | None = None, factory: bool = True,
        timeout: int = 1800, extra: list[str] | None = None,
        blender_exe: str | None = None) -> dict:
    exe = find_blender(blender_exe)
    scene_script = os.path.abspath(scene_script)
    if not os.path.isfile(scene_script):
        raise FileNotFoundError(f"[ERR] scene script missing: {scene_script}")

    argv = [exe, "--background"]
    if factory:
        argv.append("--factory-startup")
    if blend:
        argv.append(os.path.abspath(blend))
    argv += ["-P", scene_script]
    if extra:
        argv.append("--")
        argv += extra

    print(f"[INFO] argv: {' '.join(argv)}")
    t0 = time.time()
    proc = subprocess.run(argv, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)
    elapsed = time.time() - t0

    out = proc.stdout or ""
    err = proc.stderr or ""
    ok = proc.returncode == 0 and SENTINEL in out
    print(f"[INFO] elapsed={elapsed:.1f}s rc={proc.returncode} sentinel={'yes' if SENTINEL in out else 'no'}")
    if not ok:
        print("[WARN] tail stdout:")
        print(out[-4000:])
        print("[WARN] tail stderr:")
        print(err[-4000:])
    else:
        print("[OK] blender finished")
    return {"ok": ok, "rc": proc.returncode, "elapsed": elapsed,
            "stdout": out, "stderr": err}


def main() -> int:
    ap = argparse.ArgumentParser(description="Headless Blender runner (-P based)")
    ap.add_argument("scene", help="bpy python script to run")
    ap.add_argument("--blend", default=None, help="optional .blend to open first")
    ap.add_argument("--factory", action="store_true", default=True,
                    help="use --factory-startup (default on)")
    ap.add_argument("--no-factory", dest="factory", action="store_false")
    ap.add_argument("--timeout", type=int, default=1800, help="seconds")
    ap.add_argument("--exe", default=None, help="blender executable path")
    ap.add_argument("rest", nargs=argparse.REMAINDER,
                    help="args after `--` forwarded to the bpy script")
    a = ap.parse_args()

    extra = a.rest[1:] if a.rest and a.rest[0] == "--" else a.rest
    try:
        res = run(a.scene, blend=a.blend, factory=a.factory,
                  timeout=a.timeout, extra=extra, blender_exe=a.exe)
    except Exception as exc:  # noqa: BLE001
        print(f"[ERR] {type(exc).__name__}: {exc}")
        return 2
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
