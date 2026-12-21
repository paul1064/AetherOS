#!/usr/bin/env python3
# MIT License

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import requests
from aether_core import load_config


def api_base_url() -> str:
    cfg = load_config().raw["runtime"]
    return f"http://{cfg['api_host']}:{cfg['api_port']}"


def api_get(path: str) -> dict[str, Any] | list[dict[str, Any]]:
    response = requests.get(f"{api_base_url()}{path}", timeout=30)
    response.raise_for_status()
    return cast(dict[str, Any] | list[dict[str, Any]], response.json())


def load_api_token() -> str:
    state_dir = Path(load_config().raw["runtime"]["state_dir"])
    token_path = state_dir / "api.token"
    if not token_path.exists():
        return ""
    return token_path.read_text(encoding="utf-8").strip()


def api_post(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    url = f"{api_base_url()}{path}"
    token = load_api_token()
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    response = requests.post(url, json=payload, headers=headers, timeout=60)
    response.raise_for_status()
    return cast(dict[str, Any], response.json())
