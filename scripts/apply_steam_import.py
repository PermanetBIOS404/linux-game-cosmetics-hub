#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

from cosmetic_hub.importers.steam_import import list_installed_steam_games, to_toml_game_entries


def _is_probably_not_a_game(name: str, appid: int) -> bool:
    if appid in {228980}:
        return True
    lowered = name.lower()
    return "redistributable" in lowered or "proton" in lowered


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Create a curated Steam-only hub config under ~/.config/linux-game-cosmetics-hub/."
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Output config TOML (default: ~/.config/linux-game-cosmetics-hub/games.steam.toml)",
    )
    parser.add_argument("--title", default="Game Cosmetics Hub (Steam)", help="Hub title")
    parser.add_argument("--style", default="phone_icon", help="Default style for generated entries")
    args = parser.parse_args(argv)

    out = (
        Path(args.out).expanduser()
        if args.out
        else (Path.home() / ".config/linux-game-cosmetics-hub/games.steam.toml")
    )
    out.parent.mkdir(parents=True, exist_ok=True)

    games = [g for g in list_installed_steam_games() if not _is_probably_not_a_game(g.name, g.appid)]

    header = [
        "# Auto-generated Steam config by scripts/apply_steam_import.py",
        "# Safe: does not overwrite your main games.toml unless you choose to.",
        "",
        "[hub]",
        f'title = "{args.title}"',
        "",
        "[paths]",
        'assets_root = "assets"',
        "",
    ]

    body = to_toml_game_entries(games, style=args.style, subtitle="Steam", add_accent=True)
    out.write_text("\n".join(header) + body, encoding="utf-8")
    print(f"Wrote {len(games)} curated Steam entries to: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

