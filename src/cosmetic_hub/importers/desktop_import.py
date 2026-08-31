from __future__ import annotations

import json
import hashlib
import os
import re
import shlex
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DesktopEntry:
    path: Path
    desktop_id: str
    name: str
    exec: str
    args: list[str]
    categories: list[str] | None = None
    nodisplay: bool = False
    hidden: bool = False


_RE_KEY = re.compile(r"^(?P<k>[A-Za-z0-9_-]+)=(?P<v>.*)$")
_RE_SAFE_ID = re.compile(r"^[A-Za-z0-9_.-]+$")


def _application_desktop_dirs() -> list[Path]:
    data_home = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share")))
    data_dirs = os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share")
    candidates = [data_home / "applications"]
    candidates.extend(Path(value) / "applications" for value in data_dirs.split(":") if value)
    # Preserve XDG precedence while avoiding duplicate scans.
    return list(dict.fromkeys(candidates))


def _user_desktop_dir() -> Path | None:
    xdg = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
    cfg = xdg / "user-dirs.dirs"
    if cfg.is_file():
        try:
            for raw in cfg.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if not line.startswith("XDG_DESKTOP_DIR="):
                    continue
                _, v = line.split("=", 1)
                v = v.strip()
                if v.startswith('"') and v.endswith('"') and len(v) >= 2:
                    v = v[1:-1]
                v = os.path.expandvars(v)
                return Path(v).expanduser()
        except OSError:
            pass

    fallback = Path.home() / "Desktop"
    return fallback if fallback.is_dir() else None


def _strip_exec_placeholders(args: list[str]) -> list[str]:
    # Remove common desktop placeholders (%u, %f, etc.)
    return [a for a in args if not (a.startswith("%") and len(a) <= 2)]


def _parse_desktop_file(path: Path) -> DesktopEntry | None:
    if path.suffix != ".desktop":
        return None
    desktop_id = path.name.removesuffix(".desktop")

    name: str | None = None
    exec_line: str | None = None
    categories: list[str] | None = None
    nodisplay = False
    hidden = False
    in_entry = False

    try:
        for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line == "[Desktop Entry]":
                in_entry = True
                continue
            if in_entry and line.startswith("[") and line.endswith("]") and line != "[Desktop Entry]":
                break

            if not in_entry:
                continue

            m = _RE_KEY.match(line)
            if not m:
                continue
            k = m.group("k")
            v = m.group("v").strip()
            if k == "Name" and not name:
                name = v
            elif k == "Exec" and not exec_line:
                exec_line = v
            elif k == "Categories" and categories is None:
                categories = [p for p in v.split(";") if p]
            elif k == "NoDisplay":
                nodisplay = v.lower() == "true"
            elif k == "Hidden":
                hidden = v.lower() == "true"
    except OSError:
        return None

    if not (name and exec_line):
        return None

    try:
        parts = shlex.split(exec_line)
    except ValueError:
        return None
    if not parts:
        return None

    parts = _strip_exec_placeholders(parts)
    if not parts:
        return None

    exe = parts[0]
    args = parts[1:]

    return DesktopEntry(
        path=path,
        desktop_id=desktop_id,
        name=name,
        exec=exe,
        args=args,
        categories=categories,
        nodisplay=nodisplay,
        hidden=hidden,
    )


def list_desktop_launchers(
    *,
    games_only: bool = False,
    include_user_desktop: bool = False,
    extra_dirs: list[Path] | None = None,
    extra_files: list[Path] | None = None,
) -> list[DesktopEntry]:
    entries: dict[str, DesktopEntry] = {}

    dirs: list[Path] = []
    dirs.extend(_application_desktop_dirs())
    if include_user_desktop:
        ud = _user_desktop_dir()
        if ud:
            dirs.append(ud)
    if extra_dirs:
        dirs.extend(extra_dirs)

    for d in dirs:
        if not d.is_dir():
            continue
        for f in d.glob("*.desktop"):
            e = _parse_desktop_file(f)
            if not e:
                continue
            if e.hidden or e.nodisplay:
                continue
            if games_only:
                cats = [c.lower() for c in (e.categories or [])]
                if "game" not in cats:
                    continue
            # Earlier XDG data directories have higher precedence.
            entries.setdefault(e.desktop_id, e)

    if extra_files:
        for f in extra_files:
            e = _parse_desktop_file(f)
            if not e:
                continue
            if e.hidden or e.nodisplay:
                continue
            if games_only:
                cats = [c.lower() for c in (e.categories or [])]
                if "game" not in cats:
                    continue
            entries[e.desktop_id] = e

    return [entries[k] for k in sorted(entries)]


def _sanitize_suffix(raw: str, *, salt: str) -> str:
    s = raw.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    if s:
        return s
    return hashlib.sha1(salt.encode("utf-8")).hexdigest()[:8]


def to_toml_game_entries(
    entries: list[DesktopEntry],
    *,
    style: str = "phone_icon",
    subtitle: str = "Desktop",
    category: str | None = None,
    description: str | None = None,
    desktop_file_mode: str = "auto",  # "auto" | "always" | "never"
) -> str:
    app_dirs = set(_application_desktop_dirs())
    lines: list[str] = []
    seen_ids: dict[str, int] = {}
    for e in entries:
        suffix = (
            e.desktop_id
            if _RE_SAFE_ID.fullmatch(e.desktop_id)
            else _sanitize_suffix(e.desktop_id, salt=str(e.path))
        )
        game_id = f"desktop_{suffix}"
        if game_id in seen_ids:
            seen_ids[game_id] += 1
            game_id = f"{game_id}_{seen_ids[game_id]}"
        else:
            seen_ids[game_id] = 1

        mode = desktop_file_mode.strip().lower()
        if mode == "always":
            use_file = True
        elif mode == "never":
            use_file = False
        else:  # auto
            use_file = e.path.parent not in app_dirs

        lines.append("[[game]]")
        lines.append(f'id = "{game_id}"')
        lines.append(f'name = "{e.name}"')
        lines.append('launch_kind = "desktop"')
        if use_file:
            lines.append(f'desktop_file = "{e.path}"')
        else:
            lines.append(f'desktop_id = "{e.desktop_id}"')
        if category:
            lines.append(f'category = "{category}"')
        if description:
            lines.append(f"description = {json.dumps(description)}")
        lines.append("")
        lines.append("[game.visual]")
        lines.append(f'style = "{style}"')
        lines.append(f'subtitle = "{subtitle}"')
        lines.append(f'asset_dir = "assets/games/{game_id}"')
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
