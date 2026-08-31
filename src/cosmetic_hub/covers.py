from __future__ import annotations

import re
import urllib.error
import urllib.request
from pathlib import Path

from cosmetic_hub.model import GameEntry


COVER_DISPLAY_NAMES = [
    "cover_custom.png",
    "cover_custom.jpg",
    "cover_custom.jpeg",
    "icon_custom.png",
    "icon_custom.jpg",
    "icon.png",
    "icon.jpg",
    "icon.jpeg",
    "cover.png",
    "cover.jpg",
    "cover.jpeg",
    "library_600x900.jpg",
]


def first_existing_image(asset_dir: Path, names: list[str] | None = None) -> Path | None:
    for name in names or COVER_DISPLAY_NAMES:
        candidate = asset_dir / name
        if candidate.is_file():
            return candidate
    return None


def placeholder_cover_png(asset_dir: Path) -> Path | None:
    cover = asset_dir / "cover.png"
    if not cover.exists():
        return None
    try:
        return cover if cover.stat().st_size < 50_000 else None
    except OSError:
        return cover


def has_cover(asset_dir: Path) -> bool:
    return first_existing_image(
        asset_dir,
        [
            "cover_custom.png",
            "cover_custom.jpg",
            "cover.png",
            "cover.jpg",
            "cover.jpeg",
            "library_600x900.jpg",
        ],
    ) is not None


def has_real_cover(asset_dir: Path) -> bool:
    if first_existing_image(
        asset_dir,
        [
            "cover_custom.png",
            "cover_custom.jpg",
            "cover_custom.jpeg",
            "library_600x900.jpg",
            "library_600x900_2x.jpg",
            "cover.jpg",
            "cover.jpeg",
        ],
    ):
        return True
    return (asset_dir / "cover.png").exists() and placeholder_cover_png(asset_dir) is None


def first_cover_source(asset_dir: Path) -> Path | None:
    return first_existing_image(
        asset_dir,
        [
            "icon.png",
            "icon.jpg",
            "icon.jpeg",
            "header.jpg",
            "header.png",
            "cartridge_label.png",
            "cartridge_label.jpg",
            "logo.png",
            "logo.jpg",
        ],
    )


def steam_appid_for_entry(entry: GameEntry) -> int | None:
    if entry.launch.kind == "steam" and entry.launch.steam_appid is not None:
        return entry.launch.steam_appid
    if entry.launch.kind != "desktop" or not entry.launch.desktop_file:
        return None
    try:
        text = entry.launch.desktop_file.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    match = re.search(r"steam://rungameid/(\d+)", text)
    return int(match.group(1)) if match else None


def _try_download(url: str) -> bytes | None:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "linux-game-cosmetics-hub/1.0 (cover fetch)",
            "Accept": "image/avif,image/webp,image/*,*/*;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=12) as response:  # noqa: S310
            content_type = (response.headers.get("Content-Type") or "").lower()
            data = response.read()
            return data if "image" in content_type and len(data) >= 1024 else None
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError):
        return None


def download_steam_cover(appid: int, asset_dir: Path) -> Path | None:
    bases = [
        "https://steamcdn-a.akamaihd.net/steam/apps",
        "https://cdn.cloudflare.steamstatic.com/steam/apps",
    ]
    leaves = ["library_600x900_2x.jpg", "library_600x900.jpg", "library_600x900.png"]
    asset_dir.mkdir(parents=True, exist_ok=True)
    for base in bases:
        for leaf in leaves:
            data = _try_download(f"{base}/{appid}/{leaf}")
            if not data:
                continue
            extension = ".png" if leaf.endswith(".png") else ".jpg"
            destination = asset_dir / f"cover{extension}"
            temporary = destination.with_suffix(destination.suffix + ".tmp")
            try:
                temporary.write_bytes(data)
                temporary.replace(destination)
                placeholder = placeholder_cover_png(asset_dir)
                if placeholder and placeholder != destination:
                    placeholder.unlink(missing_ok=True)
                return destination
            except OSError:
                temporary.unlink(missing_ok=True)
                return None
    return None
