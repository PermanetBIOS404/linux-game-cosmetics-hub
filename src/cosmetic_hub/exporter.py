from __future__ import annotations

import json
from pathlib import Path

from cosmetic_hub.model import GameEntry, HubConfig
from cosmetic_hub.state import HubState


def _relativize(path: Path, base: Path) -> str:
    try:
        rel = path.relative_to(base)
        return str(rel)
    except Exception:
        return str(path)


def _effective_favorite(game: GameEntry, state: HubState) -> bool:
    if game.id in state.favorites_override:
        return bool(state.favorites_override[game.id])
    return bool(game.favorite)


def _effective_style(game: GameEntry, state: HubState) -> str:
    return state.style_override.get(game.id, game.visual.style)


def _effective_subtitle(game: GameEntry, state: HubState) -> str | None:
    return state.subtitle_override.get(game.id, game.visual.subtitle)


def _effective_tags(game: GameEntry, state: HubState) -> list[str] | None:
    if game.id in state.tags_override:
        return state.tags_override[game.id]
    return game.tags


def _effective_category(game: GameEntry, state: HubState) -> str | None:
    return state.category_override.get(game.id, game.category)


def _effective_description(game: GameEntry, state: HubState) -> str | None:
    return state.description_override.get(game.id, game.description)


def write_curated_config(cfg: HubConfig, state: HubState, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = []
    lines.append("# Curated config exported by Linux Game Cosmetics Hub")
    lines.append("# Source config remains unchanged; this is a generated snapshot.")
    lines.append("")
    lines.append("[hub]")
    lines.append(f'title = "{cfg.title}"')
    lines.append("")
    lines.append("[paths]")
    lines.append(f'assets_root = "{_relativize(cfg.assets_root, cfg.base_dir)}"')
    lines.append("")

    for game in cfg.games:
        lines.append("[[game]]")
        lines.append(f'id = "{game.id}"')
        lines.append(f'name = "{game.name}"')
        lines.append(f'launch_kind = "{game.launch.kind}"')
        if game.launch.kind == "steam":
            if game.launch.steam_appid is not None:
                lines.append(f"steam_appid = {game.launch.steam_appid}")
        elif game.launch.kind == "exec":
            if game.launch.exec:
                lines.append(f'exec = "{game.launch.exec}"')
            args = game.launch.args or []
            if args:
                args_txt = ", ".join(f'"{a}"' for a in args)
                lines.append(f"args = [{args_txt}]")
            else:
                lines.append("args = []")
            if game.launch.working_dir:
                lines.append(f'working_dir = "{game.launch.working_dir}"')
            if game.launch.env:
                lines.append("env = { " + ", ".join(f'{k} = "{v}"' for k, v in game.launch.env.items()) + " }")
        elif game.launch.kind == "desktop":
            if game.launch.desktop_id:
                lines.append(f'desktop_id = "{game.launch.desktop_id}"')
            if game.launch.desktop_file:
                lines.append(f'desktop_file = "{game.launch.desktop_file}"')

        fav = _effective_favorite(game, state)
        if fav:
            lines.append("favorite = true")

        tags = _effective_tags(game, state)
        if tags:
            tags_txt = ", ".join(f'"{t}"' for t in tags)
            lines.append(f"tags = [{tags_txt}]")

        category = _effective_category(game, state)
        if category:
            lines.append(f'category = "{category}"')

        description = _effective_description(game, state)
        if description:
            lines.append(f"description = {json.dumps(description)}")

        lines.append("")
        lines.append("[game.visual]")
        lines.append(f'style = "{_effective_style(game, state)}"')
        if game.visual.accent:
            lines.append(f'accent = "{game.visual.accent}"')
        subtitle = _effective_subtitle(game, state)
        if subtitle:
            lines.append(f'subtitle = "{subtitle}"')
        lines.append(f'asset_dir = "{_relativize(game.visual.asset_dir, cfg.base_dir)}"')
        lines.append("")

    out_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
