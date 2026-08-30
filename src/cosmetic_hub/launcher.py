from __future__ import annotations

import os
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

from cosmetic_hub.model import GameEntry, LaunchTarget


@dataclass(frozen=True)
class LaunchResult:
    ok: bool
    message: str


def _launch_steam(appid: int) -> LaunchResult:
    uri = f"steam://rungameid/{appid}"
    try:
        from gi.repository import Gio  # type: ignore

        Gio.AppInfo.launch_default_for_uri(uri, None)
        return LaunchResult(ok=True, message=f"Launched via Steam URI: {uri}")
    except Exception:  # noqa: BLE001
        try:
            subprocess.Popen(["xdg-open", uri])
            return LaunchResult(ok=True, message=f"Launched via xdg-open: {uri}")
        except Exception as exc:  # noqa: BLE001
            return LaunchResult(ok=False, message=f"Failed to launch Steam URI: {uri} ({exc!r})")


def _launch_exec(exe: str, args: list[str], working_dir: Path | None) -> LaunchResult:
    cmd = [exe, *args]
    try:
        subprocess.Popen(cmd, cwd=str(working_dir) if working_dir else None)
        pretty = " ".join(shlex.quote(x) for x in cmd)
        return LaunchResult(ok=True, message=f"Launched: {pretty}")
    except FileNotFoundError:
        return LaunchResult(ok=False, message=f"Executable not found: {exe}")
    except Exception as exc:  # noqa: BLE001
        return LaunchResult(ok=False, message=f"Failed to launch '{exe}': {exc!r}")


def _launch_exec_env(
    exe: str, args: list[str], working_dir: Path | None, env: dict[str, str] | None
) -> LaunchResult:
    merged_env = None
    if env:
        merged_env = os.environ.copy()
        merged_env.update(env)
    cmd = [exe, *args]
    try:
        subprocess.Popen(cmd, cwd=str(working_dir) if working_dir else None, env=merged_env)
        pretty = " ".join(shlex.quote(x) for x in cmd)
        return LaunchResult(ok=True, message=f"Launched: {pretty}")
    except FileNotFoundError:
        return LaunchResult(ok=False, message=f"Executable not found: {exe}")
    except Exception as exc:  # noqa: BLE001
        return LaunchResult(ok=False, message=f"Failed to launch '{exe}': {exc!r}")


def _launch_desktop(desktop_id: str | None, desktop_file: Path | None) -> LaunchResult:
    try:
        from gi.repository import Gio  # type: ignore
    except Exception as exc:  # noqa: BLE001
        return LaunchResult(ok=False, message=f"Gio not available for desktop launch: {exc!r}")

    if desktop_file and not desktop_file.exists():
        return LaunchResult(ok=False, message=f".desktop file not found: {desktop_file}")

    appinfo = None
    if desktop_file:
        try:
            appinfo = Gio.DesktopAppInfo.new_from_filename(str(desktop_file))
        except Exception:
            appinfo = None
    if not appinfo and desktop_id:
        did = desktop_id if desktop_id.endswith(".desktop") else f"{desktop_id}.desktop"
        try:
            appinfo = Gio.DesktopAppInfo.new(did)
        except Exception:
            appinfo = None

    if not appinfo:
        # Fallbacks
        try:
            if desktop_file:
                subprocess.Popen(["xdg-open", str(desktop_file)])
                return LaunchResult(ok=True, message=f"Launched .desktop via xdg-open: {desktop_file}")
            if desktop_id:
                subprocess.Popen(["gtk-launch", desktop_id])
                return LaunchResult(ok=True, message=f"Launched via gtk-launch: {desktop_id}")
        except Exception as exc:  # noqa: BLE001
            return LaunchResult(ok=False, message=f"Failed to launch desktop entry: {exc!r}")
        return LaunchResult(ok=False, message="Desktop entry not found")

    try:
        appinfo.launch([], None)
        return LaunchResult(ok=True, message="Launched desktop entry")
    except Exception as exc:  # noqa: BLE001
        return LaunchResult(ok=False, message=f"Failed to launch desktop entry: {exc!r}")


def launch_game(game: GameEntry) -> LaunchResult:
    target: LaunchTarget = game.launch
    if target.kind == "steam":
        if target.steam_appid is None:
            return LaunchResult(ok=False, message="Missing steam_appid")
        return _launch_steam(target.steam_appid)

    if target.kind == "exec":
        if not target.exec:
            return LaunchResult(ok=False, message="Missing exec")
        return _launch_exec_env(target.exec, target.args or [], target.working_dir, target.env)

    if target.kind == "desktop":
        return _launch_desktop(target.desktop_id, target.desktop_file)

    return LaunchResult(ok=False, message=f"Unsupported launch kind: {target.kind}")
