from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class HubState:
    # Explicit per-game favorite overrides.
    # - If a game id is absent, fallback to config value.
    # - If present, it overrides config favorite on/off.
    favorites_override: dict[str, bool]
    style_override: dict[str, str]
    subtitle_override: dict[str, str]
    tags_override: dict[str, list[str]]
    category_override: dict[str, str]
    description_override: dict[str, str]


def default_state_path() -> Path:
    # Prefer XDG_STATE_HOME when present.
    xdg_state = os.environ.get("XDG_STATE_HOME")
    if xdg_state:
        return Path(xdg_state) / "linux-game-cosmetics-hub" / "state.json"
    return Path.home() / ".local" / "state" / "linux-game-cosmetics-hub" / "state.json"


def load_state(path: Path | None = None) -> HubState:
    p = path or default_state_path()
    if not p.exists():
        return HubState(
            favorites_override={},
            style_override={},
            subtitle_override={},
            tags_override={},
            category_override={},
            description_override={},
        )
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return HubState(
            favorites_override={},
            style_override={},
            subtitle_override={},
            tags_override={},
            category_override={},
            description_override={},
        )

    def _clean_bool_dict(key: str) -> dict[str, bool]:
        raw = data.get(key, {})
        if not isinstance(raw, dict):
            return {}
        out: dict[str, bool] = {}
        for k, v in raw.items():
            if isinstance(k, str) and isinstance(v, bool):
                out[k] = v
        return out

    def _clean_str_dict(key: str) -> dict[str, str]:
        raw = data.get(key, {})
        if not isinstance(raw, dict):
            return {}
        out: dict[str, str] = {}
        for k, v in raw.items():
            if isinstance(k, str) and isinstance(v, str) and v.strip():
                out[k] = v.strip()
        return out

    def _clean_tags_dict(key: str) -> dict[str, list[str]]:
        raw = data.get(key, {})
        if not isinstance(raw, dict):
            return {}
        out: dict[str, list[str]] = {}
        for k, v in raw.items():
            if not isinstance(k, str):
                continue
            if not isinstance(v, list) or any(not isinstance(x, str) for x in v):
                continue
            cleaned = [x.strip() for x in v if x.strip()]
            if cleaned:
                out[k] = cleaned
        return out

    def _clean_category_dict(key: str) -> dict[str, str]:
        raw = data.get(key, {})
        if not isinstance(raw, dict):
            return {}
        out: dict[str, str] = {}
        for k, v in raw.items():
            if isinstance(k, str) and isinstance(v, str) and v.strip():
                out[k] = v.strip()
        return out

    def _clean_description_dict(key: str) -> dict[str, str]:
        raw = data.get(key, {})
        if not isinstance(raw, dict):
            return {}
        out: dict[str, str] = {}
        for k, v in raw.items():
            if isinstance(k, str) and isinstance(v, str) and v.strip():
                out[k] = v.strip()
        return out

    return HubState(
        favorites_override=_clean_bool_dict("favorites_override"),
        style_override=_clean_str_dict("style_override"),
        subtitle_override=_clean_str_dict("subtitle_override"),
        tags_override=_clean_tags_dict("tags_override"),
        category_override=_clean_category_dict("category_override"),
        description_override=_clean_description_dict("description_override"),
    )


def save_state(state: HubState, path: Path | None = None) -> None:
    p = path or default_state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {"favorites_override": state.favorites_override}
    payload["style_override"] = state.style_override
    payload["subtitle_override"] = state.subtitle_override
    payload["tags_override"] = state.tags_override
    payload["category_override"] = state.category_override
    payload["description_override"] = state.description_override
    p.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
