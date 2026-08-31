from __future__ import annotations

from pathlib import Path
from typing import Any

import tomllib

from cosmetic_hub.model import GameEntry, HubConfig, LaunchTarget, VisualSpec


def _require(d: dict[str, Any], key: str, ctx: str) -> Any:
    if key not in d:
        raise ValueError(f"Missing required key '{key}' in {ctx}")
    return d[key]


def _as_str(v: Any, ctx: str) -> str:
    if not isinstance(v, str):
        raise ValueError(f"Expected string for {ctx}, got {type(v).__name__}")
    return v


def _as_int(v: Any, ctx: str) -> int:
    if not isinstance(v, int):
        raise ValueError(f"Expected int for {ctx}, got {type(v).__name__}")
    return v


def _as_list_str(v: Any, ctx: str) -> list[str]:
    if v is None:
        return []
    if not isinstance(v, list) or any(not isinstance(x, str) for x in v):
        raise ValueError(f"Expected list[str] for {ctx}")
    return list(v)


def _as_bool(v: Any, ctx: str) -> bool:
    if not isinstance(v, bool):
        raise ValueError(f"Expected bool for {ctx}, got {type(v).__name__}")
    return v


def _as_dict_str_str(v: Any, ctx: str) -> dict[str, str]:
    if v is None:
        return {}
    if not isinstance(v, dict) or any(not isinstance(k, str) or not isinstance(val, str) for k, val in v.items()):
        raise ValueError(f"Expected dict[str,str] for {ctx}")
    return {k: val for k, val in v.items() if k.strip() and val is not None}


def load_hub_config(path: Path) -> HubConfig:
    if not path.exists():
        raise FileNotFoundError(f"Config not found: {path}")

    data = tomllib.loads(path.read_bytes().decode("utf-8"))

    hub_title = "Game Cosmetics Hub"
    hub = data.get("hub")
    if isinstance(hub, dict) and isinstance(hub.get("title"), str):
        hub_title = hub["title"]

    paths = data.get("paths") if isinstance(data.get("paths"), dict) else {}
    assets_root_raw = paths.get("assets_root") if isinstance(paths, dict) else None
    assets_root = Path(assets_root_raw) if isinstance(assets_root_raw, str) else Path("assets")

    games_raw = data.get("game", [])
    if not isinstance(games_raw, list):
        raise ValueError("Expected [[game]] array in config")

    games: list[GameEntry] = []
    seen_ids: set[str] = set()
    base_dir = path.parent
    if path.parent.name == "config":
        base_dir = path.parent.parent

    for idx, g in enumerate(games_raw):
        if not isinstance(g, dict):
            raise ValueError(f"Invalid game entry at index {idx}")

        game_id = _as_str(_require(g, "id", f"game[{idx}]"), f"game[{idx}].id")
        if game_id in seen_ids:
            raise ValueError(f"Duplicate game id '{game_id}'")
        seen_ids.add(game_id)
        name = _as_str(_require(g, "name", f"game[{idx}]"), f"game[{idx}].name")
        launch_kind = _as_str(_require(g, "launch_kind", f"game[{idx}]"), f"game[{idx}].launch_kind")

        if launch_kind == "steam":
            appid = _as_int(_require(g, "steam_appid", f"game[{idx}]"), f"game[{idx}].steam_appid")
            target = LaunchTarget(kind="steam", steam_appid=appid)
        elif launch_kind == "exec":
            exe = _as_str(_require(g, "exec", f"game[{idx}]"), f"game[{idx}].exec")
            args = _as_list_str(g.get("args"), f"game[{idx}].args")
            working_dir = g.get("working_dir")
            working_dir_path = Path(working_dir) if isinstance(working_dir, str) and working_dir else None
            env = _as_dict_str_str(g.get("env"), f"game[{idx}].env")
            target = LaunchTarget(
                kind="exec",
                exec=exe,
                args=args,
                working_dir=working_dir_path,
                env=env or None,
            )
        elif launch_kind == "desktop":
            desktop_id = g.get("desktop_id")
            desktop_file = g.get("desktop_file")
            desktop_id_str = _as_str(desktop_id, f"game[{idx}].desktop_id") if isinstance(desktop_id, str) else None
            desktop_file_path = (
                Path(desktop_file) if isinstance(desktop_file, str) and desktop_file else None
            )
            if not (desktop_id_str or desktop_file_path):
                raise ValueError(f"desktop launch_kind requires desktop_id or desktop_file for game '{game_id}'")
            target = LaunchTarget(kind="desktop", desktop_id=desktop_id_str, desktop_file=desktop_file_path)
        else:
            raise ValueError(f"Unsupported launch_kind '{launch_kind}' for game '{game_id}'")

        visual_raw = g.get("visual") if isinstance(g.get("visual"), dict) else {}
        style = _as_str(visual_raw.get("style", "phone_icon"), f"game[{idx}].visual.style")
        accent = visual_raw.get("accent")
        accent_str = _as_str(accent, f"game[{idx}].visual.accent") if isinstance(accent, str) else None
        asset_dir_raw = visual_raw.get("asset_dir")
        asset_dir = Path(asset_dir_raw) if isinstance(asset_dir_raw, str) else None
        subtitle_raw = visual_raw.get("subtitle")
        subtitle = _as_str(subtitle_raw, f"game[{idx}].visual.subtitle") if isinstance(subtitle_raw, str) else None

        visual = VisualSpec(
            style=style,
            accent=accent_str,
            asset_dir=(
                asset_dir
                if (asset_dir and asset_dir.is_absolute())
                else ((base_dir / asset_dir) if asset_dir else (base_dir / assets_root / "games" / game_id))
            ),
            subtitle=subtitle,
        )

        favorite = _as_bool(g["favorite"], f"game[{idx}].favorite") if "favorite" in g else False
        tags = _as_list_str(g.get("tags"), f"game[{idx}].tags")
        category_raw = g.get("category")
        category = _as_str(category_raw, f"game[{idx}].category").strip() if isinstance(category_raw, str) else None
        if category is not None and not category.strip():
            category = None
        description_raw = g.get("description")
        description = (
            _as_str(description_raw, f"game[{idx}].description").strip()
            if isinstance(description_raw, str)
            else None
        )
        if description is not None and not description.strip():
            description = None

        games.append(
            GameEntry(
                id=game_id,
                name=name,
                launch=target,
                visual=visual,
                favorite=favorite,
                tags=tags or None,
                category=category,
                description=description,
            )
        )

    return HubConfig(title=hub_title, config_path=path, base_dir=base_dir, assets_root=assets_root, games=games)
