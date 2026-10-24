"""Where a game's main program lives, and whether it looks like a DirectX 12 game.

OptiScaler's files go next to the game's main exe (OptiScaler wiki, Manual Installation): for Unreal games that is
the `*-Win64-Shipping.exe` (or `-WinGDK-`) outside the `Engine` folder; otherwise the largest exe that is not a
launcher, crash reporter, uninstaller or redistributable.
"""
import fnmatch
import os
from dataclasses import dataclass
from typing import Optional

SKIP_EXE = ("unitycrashhandler*.exe", "*crash*.exe", "*setup*.exe", "vcredist*.exe", "dxsetup*.exe",
            "unins*.exe", "*launcher*.exe", "ue4prereq*.exe", "*redist*.exe", "*installer*.exe",
            "*bootstrapper*.exe", "start_protected_game.exe", "*crossplay*.exe", "*reporter*.exe")
SKIP_DIRS = ("engine", "_commonredist", "redist", "__installer", "directx", "support", "easyanticheat",
             "epiconlineservices", "battleye")
SHIPPING = ("*-win64-shipping.exe", "*-wingdk-shipping.exe")
CHUNK = 4 * 1024 * 1024
_MARKER = b"d3d12.dll"


@dataclass(frozen=True)
class ExeChoice:
    folder: str
    exe: str


def _size(path: str) -> int:
    try:
        return os.path.getsize(path)
    except OSError:
        return -1


def find_exe(install_dir: str) -> Optional[ExeChoice]:
    shipping, plain = [], []
    for root, dirs, files in os.walk(install_dir):
        under_engine = "engine" in (p.lower() for p in os.path.relpath(root, install_dir).split(os.sep))
        for f in files:
            name = f.lower()
            if not name.endswith(".exe"):
                continue
            path = os.path.join(root, f)
            if any(fnmatch.fnmatch(name, p) for p in SHIPPING):
                if not under_engine:
                    shipping.append(path)
            elif not any(fnmatch.fnmatch(name, p) for p in SKIP_EXE):
                plain.append(path)
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS or d.lower() == "engine"]
    plain = [p for p in plain
             if not any(part.lower() in SKIP_DIRS for part in os.path.relpath(p, install_dir).split(os.sep)[:-1])]
    pick = shipping or plain
    if not pick:
        return None
    # Largest wins; on equal size the deeper one (a top-level copy is often a small stub or launcher).
    exe = max(pick, key=lambda p: (_size(p), p.count(os.sep)))
    return ExeChoice(os.path.dirname(exe), exe)


def exe_in_folder(folder: str) -> Optional[str]:
    try:
        exes = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".exe")]
    except OSError:
        return None
    exes = [e for e in exes if os.path.isfile(e)]
    return max(exes, key=_size) if exes else None


# Anti-cheat that ships its files with the game (OptiScaler's README: "may trigger anti-cheat software and cause
# bans"). Anti-cheat built into a game or installed system-wide leaves no such files, so this can only warn, never
# clear a game.
_AC_DIRS = {"easyanticheat": "Easy Anti-Cheat", "easyanticheat_eos": "Easy Anti-Cheat", "battleye": "BattlEye"}
_AC_FILES = (("start_protected_game.exe", "Easy Anti-Cheat"), ("easyanticheat*.exe", "Easy Anti-Cheat"),
             ("easyanticheat*.dll", "Easy Anti-Cheat"), ("beservice*.exe", "BattlEye"), ("beclient*.dll", "BattlEye"))
AC_DEPTH = 4


def anticheat_in(folders: list[str]) -> str:
    """The anti-cheat found in any of the folders (searched AC_DEPTH levels down), or ''."""
    for top in folders:
        base_depth = top.rstrip("\\").count(os.sep)
        for root, dirs, files in os.walk(top):
            for d in dirs:
                if d.lower() in _AC_DIRS:
                    return _AC_DIRS[d.lower()]
            for f in files:
                name = f.lower()
                for pattern, ac in _AC_FILES:
                    if fnmatch.fnmatch(name, pattern):
                        return ac
            if root.rstrip("\\").count(os.sep) - base_depth >= AC_DEPTH - 1:
                dirs[:] = []
    return ""


def mentions_d3d12(exe: str) -> bool:
    """True when the program's file names d3d12.dll anywhere (any letter case)."""
    tail = b""
    try:
        with open(exe, "rb") as f:
            while True:
                block = f.read(CHUNK)
                if not block:
                    return False
                data = (tail + block).lower()
                if _MARKER in data:
                    return True
                tail = data[-16:]
    except OSError:
        return False
