from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from . import __version__
from .models import ProjectProfile

USER_AGENT = f"agent-skill-router/{__version__} (+https://github.com/xxxmmmccc/agent-skill-router)"


class HttpClient:
    def __init__(self, timeout: int = 10):
        self.timeout = min(timeout, 10)

    def get_json(self, url: str, headers: dict[str, str] | None = None) -> tuple[dict[str, Any], dict[str, str]]:
        request_headers = {"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT}
        token = os.environ.get("GITHUB_TOKEN")
        if token:
            request_headers["Authorization"] = f"Bearer {token}"
        if headers:
            request_headers.update(headers)
        request = urllib.request.Request(url, headers=request_headers)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
                return payload, {key.lower(): value for key, value in response.headers.items()}
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError) as exc:
            raise RuntimeError(str(exc)) from exc


def default_cache_path() -> Path:
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        return root / "agent-skill-router" / "cache" / "online-discovery.json"
    return Path.home() / ".cache" / "agent-skill-router" / "online-discovery.json"


def cache_key(profile: ProjectProfile) -> str:
    safe = {
        "project_type": profile.project_type,
        "languages": profile.languages,
        "frameworks": profile.frameworks,
        "test_tools": profile.test_tools,
        "task_keywords": profile.task_keywords,
    }
    encoded = json.dumps(safe, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class DiscoveryCache:
    def __init__(self, path: str | Path | None = None, ttl_seconds: int = 6 * 60 * 60, enabled: bool = True):
        self.path = Path(path) if path is not None else default_cache_path()
        self.ttl_seconds = ttl_seconds
        self.enabled = enabled

    @classmethod
    def disabled(cls) -> "DiscoveryCache":
        return cls(enabled=False)

    def read(self, key: str) -> dict[str, Any] | None:
        if not self.enabled:
            return None
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            item = data.get(key)
            if not item:
                return None
            if time.time() - float(item.get("created_at", 0)) > self.ttl_seconds:
                return None
            payload = item.get("payload")
            return payload if isinstance(payload, dict) else None
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            return None

    def write(self, key: str, payload: dict[str, Any]) -> None:
        if not self.enabled:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            data = {}
            if self.path.exists():
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    data = {}
            data[key] = {"created_at": time.time(), "payload": payload}
            self.path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
        except (OSError, json.JSONDecodeError, TypeError):
            return
