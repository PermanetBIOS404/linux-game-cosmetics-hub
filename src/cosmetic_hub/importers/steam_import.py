from __future__ import annotations

import json
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SteamGame:
    appid: int
    name: str


_RE_MANIFEST_APPID = re.compile(r"\"appid\"\s+\"(?P<appid>\d+)\"")
_RE_MANIFEST_NAME = re.compile(r"\"name\"\s+\"(?P<name>[^\"]+)\"")
_RE_LIBRARY_PATH = re.compile(r"\"path\"\s+\"(?P<path>[^\"]+)\"")


def _steam_candidate_roots() -> list[Path]:
    home = Path.home()
    return [
        home / ".local/share/Steam",
        home / ".steam/steam",
        home / ".steam/root",
    ]


def _steamapps_dirs() -> list[Path]:
    steamapps: set[Path] = set()
    for root in _steam_candidate_roots():
        cand = root / "steamapps"
        if cand.is_dir():
            steamapps.add(cand)

    # Follow libraryfolders.vdf if present in any discovered steamapps dir
    extra_libraries: set[Path] = set()
    for sa in list(steamapps):
        vdf = sa / "libraryfolders.vdf"
        if not vdf.exists():
            continue
        try:
            txt = vdf.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for m in _RE_LIBRARY_PATH.finditer(txt):
            p = Path(m.group("path"))
            # library path contains steamapps/
            extra = p / "steamapps"
            if extra.is_dir():
                extra_libraries.add(extra)

    steamapps |= extra_libraries
    return sorted(steamapps)


def _parse_manifest(path: Path) -> SteamGame | None:
    try:
        txt = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None

    m_appid = _RE_MANIFEST_APPID.search(txt)
    m_name = _RE_MANIFEST_NAME.search(txt)
    if not (m_appid and m_name):
        return None

    try:
        appid = int(m_appid.group("appid"))
    except ValueError:
        return None
    name = m_name.group("name").strip()
    if not name:
        return None
    return SteamGame(appid=appid, name=name)


def list_installed_steam_games() -> list[SteamGame]:
    games: dict[int, SteamGame] = {}
    for sa in _steamapps_dirs():
        for manifest in sa.glob("appmanifest_*.acf"):
            g = _parse_manifest(manifest)
            if not g:
                continue
            games[g.appid] = g
    return [games[k] for k in sorted(games)]


def stable_accent_from_int(n: int) -> str:
    # Deterministic, pleasant-ish accent colors from appid.
    h = hashlib.sha1(str(n).encode("utf-8")).hexdigest()
    r = int(h[0:2], 16)
    g = int(h[2:4], 16)
    b = int(h[4:6], 16)
    # Lift out of the mud a bit
    r = 64 + (r % 160)
    g = 64 + (g % 160)
    b = 64 + (b % 160)
    return f"#{r:02X}{g:02X}{b:02X}"


def to_toml_game_entries(
    games: list[SteamGame],
    *,
    style: str = "phone_icon",
    subtitle: str = "Steam",
    category: str | None = None,
    description: str | None = None,
    add_accent: bool = True,
) -> str:
    lines: list[str] = []
    for g in games:
        game_id = f"steam_{g.appid}"
        lines.append("[[game]]")
        lines.append(f'id = "{game_id}"')
        lines.append(f'name = "{g.name}"')
        lines.append('launch_kind = "steam"')
        lines.append(f"steam_appid = {g.appid}")
        if category:
            lines.append(f'category = "{category}"')
        if description:
            lines.append(f"description = {json.dumps(description)}")
        lines.append("")
        lines.append("[game.visual]")
        lines.append(f'style = "{style}"')
        if add_accent:
            lines.append(f'accent = "{stable_accent_from_int(g.appid)}"')
        lines.append(f'subtitle = "{subtitle}"')
        lines.append(f'asset_dir = "assets/games/{game_id}"')
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
