from __future__ import annotations

import argparse
import os
from pathlib import Path

from cosmetic_hub.config import load_hub_config


def _default_config_path() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "linux-game-cosmetics-hub" / "games.toml"
    return Path.home() / ".config" / "linux-game-cosmetics-hub" / "games.toml"


def _pick_default_config() -> Path:
    primary = _default_config_path()
    if primary.exists():
        return primary

    base_dir = primary.parent
    for name in ["games.curated.toml", "games.steam.toml"]:
        p = base_dir / name
        if p.exists():
            return p

    repo_fallback = Path("config/games.toml")
    if repo_fallback.exists():
        return repo_fallback

    return primary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cosmetic-hub")
    parser.add_argument(
        "--config",
        default=None,
        help="Path to TOML config (default: ~/.config/linux-game-cosmetics-hub/games.toml, with fallbacks)",
    )
    args = parser.parse_args(argv)

    config_path = Path(args.config) if args.config else _pick_default_config()
    hub_config = load_hub_config(config_path)

    try:
        from cosmetic_hub.ui.gtk_app import run_gtk_app
    except Exception as exc:  # noqa: BLE001
        print("ERROR: GTK UI failed to import. Are GTK bindings installed?")
        print("Details:", repr(exc))
        return 2

    return run_gtk_app(hub_config)
