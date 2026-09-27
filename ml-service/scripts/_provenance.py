"""Provenance recorded with every evaluation result: git commit, data hash, timestamp."""

from __future__ import annotations

import hashlib
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def git_commit() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT,
                               capture_output=True, text=True).stdout.strip()
        return out + ("-dirty" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def file_sha256(path: Path) -> str:
    """Hash with normalized line endings (stable across git autocrlf)."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def provenance(data_file: Path) -> dict:
    try:
        shown = str(data_file.resolve().relative_to(ROOT))
    except ValueError:
        shown = str(data_file)
    return {
        "git_commit": git_commit(),
        "data_file": shown,
        "data_sha256": file_sha256(data_file),
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
