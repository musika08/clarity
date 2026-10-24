"""Clarity's settings file (clarity.json in Decky's per-plugin settings dir).

Every field is checked on load on its own: a missing, wrong-typed or unknown value falls back to its default, the
other fields are kept. A file that exists but can't be read is copied to clarity.json.unreadable-<UTC time> before
the defaults are used, so it is never lost. Saves are atomic (temp file + replace) and keep the previous file as
clarity.json.bak.
"""
import json
import os
import shutil
import time

from .ini import MODELS

DEFAULT_AMD_FOLDER = r"X:\Programs\Optiscaler"
AMD_SOURCES = ("auto", "folder")


def game_defaults() -> dict:
    return {"name": "", "exe_folder": None, "exe": None, "model": "lite", "frame_gen": False}


def _clean_game(raw) -> dict:
    g = game_defaults()
    if not isinstance(raw, dict):
        return g
    for key in ("name",):
        if isinstance(raw.get(key), str):
            g[key] = raw[key]
    for key in ("exe_folder", "exe"):
        if isinstance(raw.get(key), str) and raw[key]:
            g[key] = raw[key]
    if raw.get("model") in MODELS:
        g["model"] = raw["model"]
    if isinstance(raw.get("frame_gen"), bool):
        g["frame_gen"] = raw["frame_gen"]
    return g


class Settings:
    def __init__(self, path: str) -> None:
        self.path = path
        self.amd_source = "auto"
        self.amd_folder = DEFAULT_AMD_FOLDER
        self.games: dict[str, dict] = {}

    def load(self) -> None:
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, "rb") as f:
                data = json.loads(f.read().decode("utf-8-sig"))
            if not isinstance(data, dict):
                raise ValueError("not an object")
        except (OSError, ValueError) as e:
            stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
            try:
                shutil.copyfile(self.path, f"{self.path}.unreadable-{stamp}")
            except OSError:
                pass
            import decky  # type: ignore
            decky.logger.warning(f"Clarity: settings unreadable ({e}); a copy was kept, defaults used")
            return
        if data.get("amd_source") in AMD_SOURCES:
            self.amd_source = data["amd_source"]
        if isinstance(data.get("amd_folder"), str) and data["amd_folder"]:
            self.amd_folder = data["amd_folder"]
        games = data.get("games")
        if isinstance(games, dict):
            self.games = {k: _clean_game(v) for k, v in games.items()
                          if isinstance(k, str) and k.startswith(("steam:", "manual:")) and isinstance(v, dict)}

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        data = {"amd_source": self.amd_source, "amd_folder": self.amd_folder, "games": self.games}
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        if os.path.exists(self.path):
            shutil.copyfile(self.path, self.path + ".bak")
        os.replace(tmp, self.path)
