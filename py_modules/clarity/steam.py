"""Installed Steam games: the Steam folder from the registry, its libraries, and each library's app manifests.

Anything unreadable (a library on a drive that is not plugged in, a broken manifest) is skipped and logged; the rest
still lists.
"""
import os
from dataclasses import dataclass
from typing import Optional

import decky  # type: ignore

from .vdf import parse_vdf

SKIP_APPIDS = {"228980"}                                         # Steamworks Common Redistributables
SKIP_PREFIXES = ("Proton", "Steam Linux Runtime", "Steamworks")


@dataclass(frozen=True)
class SteamGame:
    appid: str
    name: str
    install_dir: str


def _read_steam_path() -> Optional[str]:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            value, _ = winreg.QueryValueEx(k, "SteamPath")
        return value or None
    except OSError:
        return None


def find_steam_root() -> Optional[str]:
    path = _read_steam_path()
    return os.path.normpath(path.replace("/", "\\")) if path else None


def _read(path: str) -> Optional[dict]:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return parse_vdf(f.read())
    except (OSError, ValueError) as e:
        decky.logger.warning(f"Clarity: skipped {path}: {e}")
        return None


def library_paths(steam_root: str) -> list[str]:
    paths = [steam_root]
    data = _read(os.path.join(steam_root, "steamapps", "libraryfolders.vdf"))
    folders = data.get("libraryfolders") if data else None
    if isinstance(folders, dict):
        for entry in folders.values():
            if isinstance(entry, dict) and isinstance(entry.get("path"), str):
                paths.append(os.path.normpath(entry["path"]))
    out, seen = [], set()
    for p in paths:
        if os.path.normcase(p) not in seen and os.path.isdir(p):
            seen.add(os.path.normcase(p))
            out.append(p)
    return out


def installed_games(steam_root: str) -> list[SteamGame]:
    games = []
    for lib in library_paths(steam_root):
        apps = os.path.join(lib, "steamapps")
        try:
            names = os.listdir(apps)
        except OSError:
            continue
        for fn in names:
            if not (fn.lower().startswith("appmanifest_") and fn.lower().endswith(".acf")):
                continue
            state = (_read(os.path.join(apps, fn)) or {}).get("appstate")
            if not isinstance(state, dict):
                continue
            appid, name, installdir = state.get("appid"), state.get("name"), state.get("installdir")
            if not all(isinstance(v, str) and v for v in (appid, name, installdir)):
                continue
            if appid in SKIP_APPIDS or name.startswith(SKIP_PREFIXES):
                continue
            common = os.path.join(apps, "common")
            folder = os.path.normpath(os.path.join(common, installdir))
            # installdir is a plain folder name; anything that leads outside steamapps\common is ignored.
            if os.path.isabs(installdir) or os.path.dirname(folder).lower() != os.path.normpath(common).lower():
                continue
            if os.path.isdir(folder):
                games.append(SteamGame(appid, name, folder))
    return sorted(games, key=lambda g: g.name.casefold())
