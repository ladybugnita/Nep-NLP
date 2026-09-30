"""Shared I/O for the annotation scripts: talk to /api/annotation or read an export file."""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

DEFAULT_API = os.getenv("NEPNLP_API", "http://localhost:8080")


def _headers() -> dict:
    h = {"Content-Type": "application/json"}
    if os.getenv("NEPNLP_ANNOTATION_TOKEN"):
        h["X-Annotation-Token"] = os.environ["NEPNLP_ANNOTATION_TOKEN"]
    return h


def api_get(path: str, api: str = DEFAULT_API):
    req = urllib.request.Request(api.rstrip("/") + path, headers=_headers())
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def api_post(path: str, body, api: str = DEFAULT_API):
    req = urllib.request.Request(api.rstrip("/") + path, data=json.dumps(body).encode("utf-8"),
                                 headers=_headers(), method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def load_export(file: Path | None, api: str = DEFAULT_API) -> list[dict]:
    """Annotation export: from a saved JSON file, or live from the API."""
    if file:
        return json.loads(Path(file).read_text(encoding="utf-8"))
    return api_get("/api/annotation/export", api)
