#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

from cosmetic_hub.importers.desktop_import import list_desktop_launchers, to_toml_game_entries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate a games-only Desktop-entry config under ~/.config/linux-game-cosmetics-hub/."
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Output config TOML (default: ~/.config/linux-game-cosmetics-hub/games.desktop-games.toml)",
    )
    parser.add_argument("--title", default="Game Cosmetics Hub (Desktop Games)", help="Hub title")
    parser.add_argument("--style", default="phone_icon", help="Default style for generated entries")
    parser.add_argument(
        "--include-user-desktop",
        default=True,
        action=argparse.BooleanOptionalAction,
        help="Also scan your user Desktop folder (e.g. ~/Desktop) for .desktop files",
    )
    args = parser.parse_args(argv)

    out = (
        Path(args.out).expanduser()
        if args.out
        else (Path.home() / ".config/linux-game-cosmetics-hub/games.desktop-games.toml")
    )
    out.parent.mkdir(parents=True, exist_ok=True)

    entries = list_desktop_launchers(games_only=True, include_user_desktop=bool(args.include_user_desktop))
    header = [
        "# Auto-generated desktop-games config by scripts/apply_desktop_games_import.py",
        "# Safe: does not overwrite your main games.toml unless you choose to.",
        "",
        "[hub]",
        f'title = "{args.title}"',
        "",
        "[paths]",
        'assets_root = "assets"',
        "",
    ]
    body = to_toml_game_entries(entries, style=args.style, subtitle="Desktop", desktop_file_mode="auto")
    out.write_text("\n".join(header) + body, encoding="utf-8")
    print(f"Wrote {len(entries)} desktop-game entries to: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
