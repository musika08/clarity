import asyncio
import hashlib
import os
import sys
import threading

import decky  # type: ignore

# The loader appends py_modules to sys.path; older Windows builds did not, so make sure.
PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
_PY_MODULES = os.path.join(PLUGIN_DIR, "py_modules")
if _PY_MODULES not in sys.path:
    sys.path.append(_PY_MODULES)

from clarity import amdfiles, games, installer, procs, steam  # noqa: E402
from clarity.ini import MODELS  # noqa: E402
from clarity.settings import AMD_SOURCES, Settings, game_defaults  # noqa: E402

RUNNING = "Close the game first"
NOT_DX12 = "This game may not be DirectX 12"
ANTICHEAT = ("This game uses {name}. OptiScaler can get your account banned in online play. "
             "Only install it if you play this game offline.")
NO_EXE = "Couldn't find this game's program. Use Change to pick the folder with its .exe."
GONE = "That game is no longer in the list."
INSTALLED_FIRST = "Remove OptiScaler from this game first."
BUSY = "Clarity is still finishing another change. Try again in a moment."
# AMD Software: Adrenalin Edition has its own driver updater; without it, AMD's download page has the auto-detect
# installer. Clarity only opens them: a graphics driver install needs admin rights and the user watching it.
AMD_DRIVERS_URL = "https://www.amd.com/en/support/download/drivers.html"
ADRENALIN_EXE = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "AMD", "CNext", "CNext",
                             "RadeonSoftware.exe")
LITE_UNAVAILABLE = ("Only the Standard model works with these AMD files: Lite needs amdvkffx64.dll, which this AMD "
                    "driver doesn't include.")
AFTER_UPDATE = " When the new driver is installed, restart if asked, then tap Check AMD files again."
# One change to games or settings at a time, across panel reopenings (the panel's own busy flag is lost when it
# closes): two overlapping installs in one folder could back up a file the other had already replaced.
CHANGE_LOCK = threading.Lock()


def settings_path() -> str:
    return os.path.join(decky.DECKY_PLUGIN_SETTINGS_DIR, "clarity.json")


def payload_dir() -> str:
    return os.path.join(PLUGIN_DIR, "bin", "optiscaler")


def _fail(message: str) -> dict:
    return {"ok": False, "message": message}


def _ok(message: str = "", **extra) -> dict:
    return {"ok": True, "message": message, **extra}


def _steam_games() -> list:
    root = steam.find_steam_root()
    return steam.installed_games(root) if root else []


def _manual_id(folder: str) -> str:
    return "manual:" + hashlib.sha1(os.path.normcase(os.path.normpath(folder)).encode("utf-8")).hexdigest()[:12]


class Plugin:
    def __init__(self) -> None:
        self.settings = None
        self._payload = ""
        self._steam_games = _steam_games
        self._process_paths = procs.process_paths
        self._find_pair = amdfiles.find_pair
        self._amd = None                 # (AmdPair | None, reason), refreshed on demand
        self._exe_cache: dict[str, object] = {}   # install dir -> ExeChoice | None
        self._dx12_cache: dict[tuple, bool] = {}  # (exe, size, mtime) -> mentions d3d12
        self._ac_cache: dict[str, str] = {}       # first folder searched -> anti-cheat name or ''

    def _attach(self, settings, payload, steam_games=None, process_paths=None, find_pair=None) -> None:
        self.settings, self._payload = settings, payload
        if steam_games:
            self._steam_games = steam_games
        if process_paths:
            self._process_paths = process_paths
        if find_pair:
            self._find_pair = find_pair

    async def _main(self) -> None:
        s = Settings(settings_path())
        await asyncio.to_thread(s.load)
        self._attach(s, payload_dir())
        decky.logger.info("Clarity started")

    async def _unload(self) -> None:
        pass

    # ---- helpers (run in a thread) ----

    def _build(self) -> str:
        try:
            with open(os.path.join(self._payload, "BUILD.txt"), encoding="utf-8") as f:
                lines = f.read().splitlines()
            return lines[2] if len(lines) > 2 else ""
        except OSError:
            return ""

    def _amd_pair(self, refresh: bool = False):
        if self._amd is None or refresh:
            self._amd = self._find_pair(self.settings.amd_source, self.settings.amd_folder)
        return self._amd

    def _models(self) -> tuple:
        """The FSR 4 models the AMD files allow: all of them, or only Standard without amdvkffx64.dll."""
        pair, _why = self._amd_pair()
        return ("standard",) if pair is not None and not pair.lite else MODELS

    def _effective(self, model: str) -> str:
        """The model a game really gets: a saved Lite or Auto choice becomes Standard when Lite can't be used."""
        return model if model in self._models() else "standard"

    def _entries(self) -> list[tuple[str, str, dict, str]]:
        """(id, source, settings entry, install dir or '') for Steam games then hand-added ones."""
        out = []
        for g in self._steam_games():
            gid = f"steam:{g.appid}"
            entry = {**game_defaults(), **self.settings.games.get(gid, {}), "name": g.name}
            out.append((gid, "steam", entry, g.install_dir))
        manual = [(k, v) for k, v in self.settings.games.items() if k.startswith("manual:")]
        for gid, entry in sorted(manual, key=lambda kv: kv[1]["name"].casefold()):
            out.append((gid, "manual", {**game_defaults(), **entry}, ""))
        return out

    def _exe(self, entry: dict, install_dir: str):
        if entry.get("exe_folder"):
            return games.ExeChoice(entry["exe_folder"], entry.get("exe") or games.exe_in_folder(entry["exe_folder"]) or "")
        if install_dir not in self._exe_cache:
            self._exe_cache[install_dir] = games.find_exe(install_dir)
        return self._exe_cache[install_dir]

    def _dx12(self, exe: str) -> bool:
        try:
            st = os.stat(exe)
        except OSError:
            return True
        key = (exe, st.st_size, st.st_mtime)
        if key not in self._dx12_cache:
            self._dx12_cache[key] = games.mentions_d3d12(exe)
        return self._dx12_cache[key]

    def _anticheat(self, install_dir: str, folder) -> str:
        """Steam games: the whole install folder. Hand-added ones: the exe folder and the two above it (Unreal games
        keep the exe in Binaries/Win64 and the anti-cheat at the top)."""
        if install_dir:
            folders = [install_dir]
        elif folder:
            parent = os.path.dirname(folder)
            folders = [folder] + [p for p in (parent, os.path.dirname(parent)) if p and os.path.dirname(p) != p]
        else:
            return ""
        if folders[0] not in self._ac_cache:
            self._ac_cache[folders[0]] = games.anticheat_in(folders)
        return self._ac_cache[folders[0]]

    def _row(self, gid, source, entry, install_dir, running_paths, check_dx12: bool) -> dict:
        choice = self._exe(entry, install_dir)
        folder = choice.folder if choice else None
        status = installer.status(folder) if folder else "not_installed"
        warning = ""
        if not folder:
            warning = NO_EXE
        elif procs.running_in(folder, running_paths):
            warning = RUNNING
        elif check_dx12 and choice.exe and not self._dx12(choice.exe):
            warning = NOT_DX12
        return {"id": gid, "name": entry["name"], "source": source, "status": status,
                "model": self._effective(entry["model"]), "models": list(self._models()),
                "frame_gen": entry["frame_gen"], "exe_folder": folder, "warning": warning,
                "anticheat": self._anticheat(install_dir, folder)}

    def _find(self, gid: str):
        for e in self._entries():
            if e[0] == gid:
                return e
        return None

    def _store(self, gid: str, entry: dict) -> None:
        self.settings.games[gid] = {k: entry[k] for k in game_defaults()}
        self.settings.save()

    def _folder_for_change(self, gid: str):
        """(id, source, entry, install dir, exe folder) or a failure dict when the game is missing or running."""
        e = self._find(gid)
        if e is None:
            return _fail(GONE)
        choice = self._exe(e[2], e[3])
        if not choice:
            return _fail(NO_EXE)
        if procs.running_in(choice.folder, self._process_paths()):
            return _fail(RUNNING)
        return (*e, choice.folder)

    async def _run(self, work, change: bool = False) -> dict:
        """Run work() in a thread; a change runs only when no other change is running. Errors become messages."""
        def guarded():
            if change and not CHANGE_LOCK.acquire(blocking=False):
                return _fail(BUSY)
            try:
                return work()
            except Exception as e:  # noqa: BLE001  (shown to the user instead of failing silently)
                decky.logger.exception("Clarity: call failed")
                return _fail(f"Something went wrong: {e}")
            finally:
                if change:
                    CHANGE_LOCK.release()
        return await asyncio.to_thread(guarded)

    # ---- callable methods ----

    async def get_overview(self) -> dict:
        def work():
            pair, why = self._amd_pair()
            running = self._process_paths()
            rows = [self._row(*e, running, check_dx12=False) for e in self._entries()]
            amd = {"found": pair is not None, "version": pair.version if pair else "",
                   "source": self.settings.amd_source, "message": why,
                   "lite": pair is not None and pair.lite,
                   "note": amdfiles.LITE_NOTE if pair is not None and not pair.lite else ""}
            return _ok(amd=amd, build=self._build(), amd_folder=self.settings.amd_folder, games=rows)
        return await self._run(work)

    async def get_game(self, gid) -> dict:
        def work():
            e = self._find(gid)
            if e is None:
                return _fail(GONE)
            return _ok(game=self._row(*e, self._process_paths(), check_dx12=True))
        return await self._run(work)

    async def install_game(self, gid, confirmed=False) -> dict:
        def work():
            got = self._folder_for_change(gid)
            if isinstance(got, dict):
                return got
            _gid, _src, entry, install_dir, folder = got
            ac = self._anticheat(install_dir, folder)
            if ac and confirmed is not True:
                return {"ok": False, "needs_confirm": True, "message": ANTICHEAT.format(name=ac)}
            pair, why = self._amd_pair(refresh=True)
            if pair is None:
                return _fail(why)
            r = installer.install(folder, self._payload, pair, self._effective(entry["model"]), entry["frame_gen"],
                                  self._build())
            return {"ok": r.ok, "message": r.message}
        return await self._run(work, change=True)

    async def remove_game(self, gid) -> dict:
        def work():
            got = self._folder_for_change(gid)
            if isinstance(got, dict):
                return got
            r = installer.remove(got[4])
            return {"ok": r.ok, "message": r.message}
        return await self._run(work, change=True)

    async def _set_choice(self, gid, key, value) -> dict:
        def work():
            got = self._folder_for_change(gid)
            if isinstance(got, dict):
                return got
            gid_, _src, entry, _dir, folder = got
            entry[key] = value
            self._store(gid_, entry)
            if installer.status(folder) == "not_installed":
                return _ok("Saved. It applies when you install OptiScaler in this game.")
            r = installer.set_choices(folder, self._effective(entry["model"]), entry["frame_gen"])
            return {"ok": r.ok, "message": r.message}
        return await self._run(work, change=True)

    async def set_model(self, gid, model) -> dict:
        if model not in MODELS:
            return _fail(f"Unknown FSR 4 model: {model}")
        if model not in self._models():
            return _fail(LITE_UNAVAILABLE)
        return await self._set_choice(gid, "model", model)

    async def set_frame_gen(self, gid, on) -> dict:
        if not isinstance(on, bool):
            return _fail("Frame generation must be on or off.")
        return await self._set_choice(gid, "frame_gen", on)

    async def set_exe_folder(self, gid, folder) -> dict:
        def work():
            e = self._find(gid)
            if e is None:
                return _fail(GONE)
            current = self._exe(e[2], e[3])
            if current and installer.status(current.folder) != "not_installed":
                return _fail(INSTALLED_FIRST)
            exe = games.exe_in_folder(folder) if isinstance(folder, str) else None
            if not exe:
                return _fail("No game program (.exe) in that folder.")
            entry = e[2]
            entry["exe_folder"], entry["exe"] = folder, exe
            self._store(gid, entry)
            return _ok("Game folder changed.")
        return await self._run(work, change=True)

    async def add_game(self, folder) -> dict:
        def work():
            exe = games.exe_in_folder(folder) if isinstance(folder, str) else None
            if not exe:
                return _fail("No game program (.exe) in that folder.")
            gid = _manual_id(folder)
            if gid in self.settings.games:
                return _fail("That game is already in the list.")
            name = os.path.splitext(os.path.basename(exe))[0]
            self._store(gid, {**game_defaults(), "name": name, "exe_folder": folder, "exe": exe})
            return _ok(f"Added {name}.", id=gid)
        return await self._run(work, change=True)

    async def forget_game(self, gid) -> dict:
        def work():
            if isinstance(gid, str) and gid.startswith("steam:"):
                return _fail("Steam games can't be removed from the list.")
            entry = self.settings.games.get(gid)
            if entry is None or not str(gid).startswith("manual:"):
                return _fail(GONE)
            if entry.get("exe_folder") and installer.status(entry["exe_folder"]) != "not_installed":
                return _fail(INSTALLED_FIRST)
            del self.settings.games[gid]
            self.settings.save()
            return _ok("Removed from the list.")
        return await self._run(work, change=True)

    async def update_amd_driver(self) -> dict:
        def work():
            try:
                if os.path.isfile(ADRENALIN_EXE):
                    os.startfile(ADRENALIN_EXE)
                    return _ok("Opened AMD Software. Go to System, then Check for updates, and install the newest "
                               "driver." + AFTER_UPDATE)
                os.startfile(AMD_DRIVERS_URL)
                return _ok("Opened AMD's driver page in your browser (it may be behind Steam). Download and run the "
                           "AMD Software: Adrenalin Edition auto-detect installer." + AFTER_UPDATE)
            except OSError as e:
                return _fail(f"Couldn't open the AMD driver updater ({e}). Visit {AMD_DRIVERS_URL}")
        return await self._run(work)

    async def set_amd_source(self, source, folder=None) -> dict:
        if source not in AMD_SOURCES:
            return _fail(f"Unknown AMD files source: {source}")
        if source == "folder" and folder is not None and not isinstance(folder, str):
            return _fail("Pick a folder.")

        def work():
            self.settings.amd_source = source
            if folder:
                self.settings.amd_folder = folder
            self.settings.save()
            pair, why = self._amd_pair(refresh=True)
            if pair is None:
                return _ok(why)
            return _ok(f"AMD FSR 4 files: found ({pair.version})" + ("" if pair.lite else ". " + amdfiles.LITE_NOTE))
        return await self._run(work, change=True)
