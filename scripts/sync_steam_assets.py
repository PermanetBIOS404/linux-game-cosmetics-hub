#!/usr/bin/env python3
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from cosmetic_hub.config import load_hub_config


def _steam_librarycache_dirs() -> list[Path]:
    home = Path.home()
    candidates = [
        home / ".steam/steam/appcache/librarycache",
        home / ".steam/root/appcache/librarycache",
        home / ".local/share/Steam/appcache/librarycache",
    ]
    return [p for p in candidates if p.is_dir()]


def _copy_if_exists(src: Path, dst: Path, *, overwrite: bool) -> bool:
    if not src.exists():
        return False
    if dst.exists() and not overwrite:
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Populate per-game assets from local Steam librarycache (no downloads)."
    )
    parser.add_argument("--config", required=True, help="Config TOML path (e.g. ~/.config/.../games.steam.toml)")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing assets")
    args = parser.parse_args(argv)

    cfg = load_hub_config(Path(args.config).expanduser())
    cache_dirs = _steam_librarycache_dirs()
    if not cache_dirs:
        raise SystemExit("No Steam librarycache found (expected under ~/.steam/steam/appcache/librarycache).")

    copied = 0
    skipped = 0

    for game in cfg.games:
        if game.launch.kind != "steam" or game.launch.steam_appid is None:
            continue
        appid = game.launch.steam_appid

        src_dir = None
        for base in cache_dirs:
            cand = base / str(appid)
            if cand.is_dir():
                src_dir = cand
                break
        if not src_dir:
            skipped += 1
            continue

        dst_dir = game.visual.asset_dir
        dst_dir.mkdir(parents=True, exist_ok=True)

        # Convention used by templates:
        # - cover.(jpg/png) : tile image
        # - icon.(png/jpg)  : small icon
        # - cartridge_label.(jpg/png) : used by cartridge templates
        # Also keep original Steam names for reference.
        mapping: list[tuple[str, str]] = [
            ("library_600x900.jpg", "cover.jpg"),
            ("header.jpg", "cartridge_label.jpg"),
            ("logo.png", "icon.png"),
            ("logo.png", "logo.png"),
            ("header.jpg", "header.jpg"),
            ("library_hero.jpg", "library_hero.jpg"),
        ]

        for src_name, dst_name in mapping:
            did = _copy_if_exists(src_dir / src_name, dst_dir / dst_name, overwrite=args.overwrite)
            if did:
                copied += 1

    print(f"Steam asset sync complete. Copied files: {copied}. Steam games missing cache: {skipped}.")
    print("Tip: run with --overwrite if you want to refresh existing art.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

