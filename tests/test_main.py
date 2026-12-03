import asyncio
import os

import pytest

import main
from clarity import installer
from clarity.amdfiles import DX_NAME, VK_NAME, AmdPair
from clarity.settings import Settings
from clarity.steam import SteamGame

INI = "[FSR]\nFsr4Model=auto\nFsr4GpuSupport=auto\n[Upscalers]\nDx12Upscaler=auto\n[FrameGen]\nEnabled=auto\n"


def _w(path, data: bytes):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def env(tmp_path):
    payload = str(tmp_path / "payload")
    _w(os.path.join(payload, "OptiScaler.dll"), b"opti")
    _w(os.path.join(payload, "OptiScaler.ini"), INI.encode())
    _w(os.path.join(payload, "OptiScaler", "libxess.dll"), b"x")
    _w(os.path.join(payload, "BUILD.txt"), b"arch.7z\nabc\nOptiScaler_v10.0.0-dev1_20261022\n")
    amd = str(tmp_path / "amd")
    _w(os.path.join(amd, DX_NAME), b"dx")
    _w(os.path.join(amd, VK_NAME), b"vk")
    steam_game = str(tmp_path / "steam" / "Elden Ring")
    _w(os.path.join(steam_game, "Game", "eldenring.exe"), b"...D3D12.dll...")
    state = {"running": [], "pair": (AmdPair(amd, "2.4.0.4370"), "")}
    p = main.Plugin()
    settings = Settings(str(tmp_path / "clarity.json"))
    settings.load()
    p._attach(settings, payload,
              steam_games=lambda: [SteamGame("1245620", "Elden Ring", steam_game)],
              process_paths=lambda: state["running"],
              find_pair=lambda source, folder: state["pair"])
    return p, state, steam_game, tmp_path


def test_overview_rows(env):
    p, _state, steam_game, _tmp = env
    o = run(p.get_overview())
    assert o["ok"] and o["build"] == "OptiScaler_v10.0.0-dev1_20261022"
    assert o["amd"] == {"found": True, "version": "2.4.0.4370", "source": "auto", "message": "", "lite": True,
                        "note": ""}
    assert o["games"] == [{"id": "steam:1245620", "name": "Elden Ring", "source": "steam", "status": "not_installed",
                           "model": "lite", "models": ["lite", "standard", "auto"], "frame_gen": False,
                           "exe_folder": os.path.join(steam_game, "Game"),
                           "warning": "", "anticheat": ""}]


def test_game_warning_running_and_dx12(env):
    p, state, steam_game, _tmp = env
    assert run(p.get_game("steam:1245620"))["game"]["warning"] == ""
    _w(os.path.join(steam_game, "Game", "eldenring.exe"), b"no marker here")
    assert run(p.get_game("steam:1245620"))["game"]["warning"] == "This game may not be DirectX 12"
    state["running"] = [os.path.join(steam_game, "Game", "eldenring.exe")]
    assert run(p.get_game("steam:1245620"))["game"]["warning"] == "Close the game first"


def test_install_refused_while_running(env):
    p, state, steam_game, _tmp = env
    state["running"] = [os.path.join(steam_game, "Game", "eldenring.exe")]
    assert run(p.install_game("steam:1245620")) == {"ok": False, "message": "Close the game first"}
    assert installer.status(os.path.join(steam_game, "Game")) == "not_installed"


def test_install_refused_without_amd_files(env):
    p, state, steam_game, _tmp = env
    state["pair"] = (None, "The AMD driver's FSR 4 files were not found.")
    before = sorted(os.listdir(os.path.join(steam_game, "Game")))
    r = run(p.install_game("steam:1245620"))
    assert r == {"ok": False, "message": "The AMD driver's FSR 4 files were not found."}
    assert sorted(os.listdir(os.path.join(steam_game, "Game"))) == before


def test_install_remove_and_status(env):
    p, _state, steam_game, _tmp = env
    assert run(p.install_game("steam:1245620"))["ok"]
    assert run(p.get_overview())["games"][0]["status"] == "installed"
    assert run(p.remove_game("steam:1245620"))["ok"]
    assert run(p.get_overview())["games"][0]["status"] == "not_installed"


def test_set_model_writes_ini_when_installed(env):
    p, _state, steam_game, _tmp = env
    assert run(p.set_model("steam:1245620", "standard"))["ok"]          # saved before install
    assert run(p.install_game("steam:1245620"))["ok"]
    ini_path = os.path.join(steam_game, "Game", "OptiScaler.ini")
    assert b"Fsr4Model=1" in open(ini_path, "rb").read()
    assert run(p.set_model("steam:1245620", "lite"))["ok"]
    assert run(p.set_frame_gen("steam:1245620", True))["ok"]
    data = open(ini_path, "rb").read()
    assert b"Fsr4Model=3" in data and b"Enabled=true" in data
    row = run(p.get_overview())["games"][0]
    assert (row["model"], row["frame_gen"]) == ("lite", True)
    assert run(p.set_model("steam:1245620", "ultra"))["ok"] is False


def test_add_and_forget_manual_game(env):
    p, _state, _steam_game, tmp = env
    folder = str(tmp / "Epic" / "Hades")
    _w(os.path.join(folder, "Hades.exe"), b"d3d12.dll")
    r = run(p.add_game(folder))
    assert r["ok"]
    rows = run(p.get_overview())["games"]
    manual = [g for g in rows if g["source"] == "manual"]
    assert [(g["name"], g["exe_folder"]) for g in manual] == [("Hades", folder)]
    assert run(p.add_game(folder)) == {"ok": False, "message": "That game is already in the list."}
    assert run(p.forget_game(manual[0]["id"]))["ok"]
    assert [g for g in run(p.get_overview())["games"] if g["source"] == "manual"] == []


def test_add_game_without_exe(env):
    p, _state, _steam_game, tmp = env
    empty = str(tmp / "Empty")
    os.makedirs(empty)
    assert run(p.add_game(empty)) == {"ok": False, "message": "No game program (.exe) in that folder."}


def test_forget_refused_while_installed_and_for_steam(env):
    p, _state, _steam_game, tmp = env
    folder = str(tmp / "GOG" / "Witcher")
    _w(os.path.join(folder, "witcher3.exe"), b"d3d12.dll")
    gid = run(p.add_game(folder))["id"]
    assert run(p.install_game(gid))["ok"]
    assert run(p.forget_game(gid)) == {"ok": False, "message": "Remove OptiScaler from this game first."}
    assert run(p.forget_game("steam:1245620")) == {"ok": False, "message": "Steam games can't be removed from the list."}


def test_set_exe_folder(env):
    p, _state, steam_game, _tmp = env
    other = os.path.join(steam_game, "Other")
    _w(os.path.join(other, "real.exe"), b"d3d12.dll")
    assert run(p.set_exe_folder("steam:1245620", other))["ok"]
    assert run(p.get_overview())["games"][0]["exe_folder"] == other
    assert run(p.set_exe_folder("steam:1245620", os.path.join(steam_game, "Nope")))["ok"] is False


def test_set_exe_folder_refused_while_installed(env):
    p, _state, steam_game, _tmp = env
    assert run(p.install_game("steam:1245620"))["ok"]
    r = run(p.set_exe_folder("steam:1245620", steam_game))
    assert r == {"ok": False, "message": "Remove OptiScaler from this game first."}


def test_set_amd_source(env):
    p, state, _steam_game, tmp = env
    seen = []
    p._find_pair = lambda source, folder: (seen.append((source, folder)), state["pair"])[1]
    assert run(p.set_amd_source("folder", str(tmp)))["ok"]
    assert seen[-1] == ("folder", str(tmp))
    assert run(p.get_overview())["amd"]["source"] == "folder"
    assert run(p.set_amd_source("somewhere"))["ok"] is False


def test_update_amd_driver_opens_adrenalin_when_installed(env, monkeypatch, tmp_path):
    p = env[0]
    exe = str(tmp_path / "RadeonSoftware.exe")
    _w(exe, b"x")
    opened = []
    monkeypatch.setattr(main, "ADRENALIN_EXE", exe)
    monkeypatch.setattr(main.os, "startfile", opened.append, raising=False)
    r = run(p.update_amd_driver())
    assert r["ok"] and opened == [exe] and "Check for updates" in r["message"]


def test_update_amd_driver_opens_download_page_otherwise(env, monkeypatch, tmp_path):
    p = env[0]
    opened = []
    monkeypatch.setattr(main, "ADRENALIN_EXE", str(tmp_path / "missing.exe"))
    monkeypatch.setattr(main.os, "startfile", opened.append, raising=False)
    r = run(p.update_amd_driver())
    assert r["ok"] and opened == [main.AMD_DRIVERS_URL] and "Check AMD files again" in r["message"]


def test_update_amd_driver_failure_becomes_message(env, monkeypatch, tmp_path):
    p = env[0]

    def fail(_target):
        raise OSError("no handler")
    monkeypatch.setattr(main, "ADRENALIN_EXE", str(tmp_path / "missing.exe"))
    monkeypatch.setattr(main.os, "startfile", fail, raising=False)
    r = run(p.update_amd_driver())
    assert r["ok"] is False and main.AMD_DRIVERS_URL in r["message"]


def test_unknown_game(env):
    p, *_ = env
    assert run(p.install_game("steam:999")) == {"ok": False, "message": "That game is no longer in the list."}


def test_second_change_refused_while_one_runs(env):
    p, *_ = env
    assert main.CHANGE_LOCK.acquire(blocking=False)
    try:
        for call in (p.install_game("steam:1245620"), p.remove_game("steam:1245620"),
                     p.set_model("steam:1245620", "auto"), p.set_frame_gen("steam:1245620", True),
                     p.set_exe_folder("steam:1245620", "x"), p.forget_game("manual:x")):
            assert run(call) == {"ok": False, "message": main.BUSY}
    finally:
        main.CHANGE_LOCK.release()
    assert run(p.install_game("steam:1245620"))["ok"]


def test_backend_error_becomes_message(env, monkeypatch):
    p, *_ = env
    assert run(p.install_game("steam:1245620"))["ok"]

    def locked(folder):
        raise PermissionError("dxgi.dll is in use")

    monkeypatch.setattr(main.installer, "remove", locked)
    r = run(p.remove_game("steam:1245620"))
    assert r["ok"] is False and "dxgi.dll is in use" in r["message"]

    def no_disk():
        raise OSError("disk full")

    monkeypatch.setattr(p.settings, "save", no_disk)
    r = run(p.set_model("steam:1245620", "auto"))
    assert r["ok"] is False and "disk full" in r["message"]
    r = run(p.get_overview())
    assert r["ok"] is True


def _with_eac(steam_game):
    _w(os.path.join(steam_game, "EasyAntiCheat", "EasyAntiCheat_EOS_Setup.exe"), b"x")


def test_anticheat_shown_and_install_needs_confirm(env):
    p, _state, steam_game, _tmp = env
    _with_eac(steam_game)
    row = run(p.get_overview())["games"][0]
    assert row["anticheat"] == "Easy Anti-Cheat"
    before = sorted(os.listdir(os.path.join(steam_game, "Game")))
    r = run(p.install_game("steam:1245620"))
    assert r == {"ok": False, "needs_confirm": True, "message": main.ANTICHEAT.format(name="Easy Anti-Cheat")}
    assert sorted(os.listdir(os.path.join(steam_game, "Game"))) == before
    assert run(p.install_game("steam:1245620", True))["ok"]


def test_no_anticheat_installs_without_confirm(env):
    p, *_ = env
    assert run(p.get_overview())["games"][0]["anticheat"] == ""
    assert run(p.install_game("steam:1245620"))["ok"]


def test_manual_game_anticheat_found_in_parent_folders(env):
    p, _state, _steam_game, tmp = env
    root = str(tmp / "Epic" / "Shooter")
    folder = os.path.join(root, "Binaries", "Win64")
    _w(os.path.join(folder, "Shooter.exe"), b"d3d12.dll")
    _w(os.path.join(root, "start_protected_game.exe"), b"x")
    gid = run(p.add_game(folder))["id"]
    assert run(p.get_game(gid))["game"]["anticheat"] == "Easy Anti-Cheat"


def test_standard_only_without_vulkan_file(env):
    p, state, steam_game, _tmp = env
    pair = state["pair"][0]
    state["pair"] = (AmdPair(pair.folder, pair.version, lite=False), "")
    p._amd_pair(refresh=True)
    ov = run(p.get_overview())
    assert ov["amd"]["found"] and ov["amd"]["lite"] is False and "Standard" in ov["amd"]["note"]
    row = ov["games"][0]
    assert (row["model"], row["models"]) == ("standard", ["standard"])     # saved Lite shows as Standard
    r = run(p.set_model("steam:1245620", "lite"))
    assert r["ok"] is False and "amdvkffx64.dll" in r["message"]
    assert run(p.set_model("steam:1245620", "auto"))["ok"] is False
    assert run(p.install_game("steam:1245620"))["ok"]
    folder = os.path.join(steam_game, "Game")
    assert b"Fsr4Model=1" in open(os.path.join(folder, "OptiScaler.ini"), "rb").read()
    assert not os.path.exists(os.path.join(folder, VK_NAME))
    assert run(p.set_frame_gen("steam:1245620", True))["ok"]                # rewrite keeps Standard
    assert b"Fsr4Model=1" in open(os.path.join(folder, "OptiScaler.ini"), "rb").read()


def test_all_models_with_vulkan_file(env):
    p = env[0]
    ov = run(p.get_overview())
    assert ov["amd"]["lite"] is True and ov["amd"]["note"] == ""
    assert ov["games"][0]["models"] == ["lite", "standard", "auto"]
