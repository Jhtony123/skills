"""分发前安全自检（bill-organizer：只读扫描，不改文件不发网络请求）。

本技能零凭据架构（无外部系统依赖），扫描目标：
  · 硬编码口令样赋值 / PEM 私钥块
  · 混入技能目录的运行时文件（settings/results/logs/jobs 等）
返回 verdict（safe/caution/blocked）+ findings + 打包排除清单。
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .config import plugin_dir

_TEXT_SUFFIXES = {".py", ".md", ".json", ".txt", ".sql", ".yaml", ".yml",
                  ".html", ".js", ".css", ".csv", ".ini", ".cfg", ".toml"}
_RUNTIME_NAMES = {"settings.json", "history_cleared.json", "jobs.jsonl"}
_RUNTIME_DIRS = {"results", "downloads", "logs", "extracted", "jobs"}

PACKAGING_EXCLUDES = [
    ".git/", "__pycache__/", "*.pyc",
    "results/", "downloads/", "logs/", "extracted/", "jobs/",
    "*.db", "*.parquet",
    "settings.json", "history_cleared.json",
    ".venv/", ".vscode/", ".idea/",
]

_ASSIGN_RE = re.compile(
    r"""(?i)\b(password|passwd|pwd|secret|api_?key|access_?key|token)\b"""
    r"""\s*[=:]\s*["']([^"'\n]{6,})["']""")
_PLACEHOLDER_RE = re.compile(
    r"(?i)^(TEST|test.*|\*+|x+|your[_-].*|<.*>|\{\{.*\}\}|placeholder.*|"
    r"changeme|None|null|env\(.*|os\.environ.*)$")
_PRIVATE_KEY_RE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")


def _mask(s: str) -> str:
    s = str(s)
    return s[:2] + "***" + s[-2:] if len(s) > 6 else "***"


def scan_workspace(root: Path | str | None = None) -> dict[str, Any]:
    root = Path(root) if root else plugin_dir()
    findings: list[dict] = []
    runtime_files: list[str] = []
    scanned = 0
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        parts = set(p.relative_to(root).parts)
        if ".git" in parts or "__pycache__" in parts:
            continue
        if p.name in _RUNTIME_NAMES or (parts & _RUNTIME_DIRS):
            runtime_files.append(rel)
        if p.suffix.lower() not in _TEXT_SUFFIXES:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        scanned += 1
        for i, line in enumerate(text.splitlines(), 1):
            if _PRIVATE_KEY_RE.search(line):
                findings.append({"file": rel, "line": i, "kind": "private_key",
                                 "detail": "PEM 私钥块"})
            for m in _ASSIGN_RE.finditer(line):
                val = m.group(2)
                if _PLACEHOLDER_RE.match(val.strip()):
                    continue
                findings.append({"file": rel, "line": i, "kind": "hardcoded_credential",
                                 "detail": f"{m.group(1)} 硬编码赋值", "masked": _mask(val)})
    return {"root": str(root), "files_scanned": scanned,
            "findings": findings, "runtime_files_in_plugin_dir": runtime_files}


def dist_check(*, include_git: bool = False) -> dict[str, Any]:
    ws = scan_workspace()
    cred_hits = [f for f in ws["findings"]
                 if f["kind"] in ("hardcoded_credential", "private_key")]
    if cred_hits:
        verdict, note = "blocked", "发现凭据/私钥命中，清理后再分享（见 findings）"
    elif ws["runtime_files_in_plugin_dir"]:
        verdict, note = "caution", "技能目录混入运行时文件/残留，按 packaging_excludes 打包剔除后可分享"
    else:
        verdict, note = "safe", "未发现凭据泄露面，可分享"
    return {
        "verdict": verdict, "note": note, "workspace": ws,
        "packaging_excludes": PACKAGING_EXCLUDES,
        "credential_architecture": {
            "storage": "本技能零凭据：纯本地、不推送外部系统、无任何外部系统密钥",
            "runtime_data_location": "BILL_DATA_DIR 或 DESKTOP_AGENT_HOME/data/skills/bill-organizer 或 ~/.bill-organizer（技能目录外）",
        },
    }
