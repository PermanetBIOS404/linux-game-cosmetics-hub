from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from cosmetic_hub.config_store import write_hub_config_atomic
from cosmetic_hub.model import GameEntry, HubConfig
from cosmetic_hub.state import HubState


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
    games: list[GameEntry] = []
    for game in cfg.games:
        visual = replace(
            game.visual,
            style=_effective_style(game, state),
            subtitle=_effective_subtitle(game, state),
        )
        games.append(
            replace(
                game,
                visual=visual,
                favorite=_effective_favorite(game, state),
                tags=_effective_tags(game, state),
                category=_effective_category(game, state),
                description=_effective_description(game, state),
            )
        )

    base_dir = out_path.parent.parent if out_path.parent.name == "config" else out_path.parent
    exported = replace(cfg, config_path=out_path, base_dir=base_dir, games=games)
    write_hub_config_atomic(
        exported,
        create_backup=False,
        header=[
            "# Curated config exported by Linux Game Cosmetics Hub",
            "# Source config remains unchanged; this is a generated snapshot.",
        ],
    )
