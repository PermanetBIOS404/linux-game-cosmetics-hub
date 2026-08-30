#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

from cosmetic_hub.config import load_hub_config


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create per-game asset folders for a config.")
    parser.add_argument("--config", default=None, help="Config path (default: app default)")
    parser.add_argument("--touch", action="store_true", help="Create .gitkeep in each asset dir")
    args = parser.parse_args(argv)

    if args.config:
        cfg_path = Path(args.config).expanduser()
    else:
        from cosmetic_hub.app import _default_config_path

        cfg_path = _default_config_path()

    cfg = load_hub_config(cfg_path)

    created = 0
    for g in cfg.games:
        d = g.visual.asset_dir
        d.mkdir(parents=True, exist_ok=True)
        if args.touch:
            (d / ".gitkeep").touch(exist_ok=True)
        created += 1

    print(f"Ensured {created} asset dirs under config: {cfg_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

