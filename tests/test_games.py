import os
import sys

from clarity import games, procs


def _exe(path, size):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"\0" * size)
    return path


def test_unreal_shipping_wins(tmp_path):
    root = str(tmp_path / "Game")
    _exe(os.path.join(root, "Engine", "Binaries", "Win64", "CrashReportClient.exe"), 5000)
    shipping = _exe(os.path.join(root, "Game", "Binaries", "Win64", "Game-Win64-Shipping.exe"), 3000)
    _exe(os.path.join(root, "Game.exe"), 4000)
    assert games.find_exe(root) == games.ExeChoice(os.path.dirname(shipping), shipping)


def test_wingdk_shipping_found(tmp_path):
    root = str(tmp_path / "Game")
    shipping = _exe(os.path.join(root, "P", "Binaries", "WinGDK", "P-WinGDK-Shipping.exe"), 10)
    assert games.find_exe(root).exe == shipping


def test_shipping_inside_engine_ignored(tmp_path):
    root = str(tmp_path / "Game")
    _exe(os.path.join(root, "Engine", "Binaries", "Win64", "X-Win64-Shipping.exe"), 10)
    plain = _exe(os.path.join(root, "bin", "x64", "Game.exe"), 5)
    assert games.find_exe(root).exe == plain


def test_largest_exe_skips_helpers(tmp_path):
    root = str(tmp_path / "Game")
    _exe(os.path.join(root, "UnityCrashHandler64.exe"), 9000)
    _exe(os.path.join(root, "GameLauncher.exe"), 8000)
    _exe(os.path.join(root, "_CommonRedist", "big.exe"), 9999)
    _exe(os.path.join(root, "unins000.exe"), 7000)
    game = _exe(os.path.join(root, "Game.exe"), 1000)
    assert games.find_exe(root) == games.ExeChoice(root, game)


def test_space_marine_2_layout(tmp_path):
    # Real layout seen on the Ally (2026-10-24): Epic's installer is the largest exe.
    root = str(tmp_path / "Space Marine 2")
    pc = os.path.join(root, "client_pc", "root", "bin", "pc")
    _exe(os.path.join(pc, "EpicOnlineServices", "EpicOnlineServicesInstaller.exe"), 13000)
    _exe(os.path.join(pc, "EpicOnlineServices", "start_epic_crossplay_game.exe"), 9000)
    _exe(os.path.join(root, "EasyAntiCheat", "EasyAntiCheat_EOS_Setup.exe"), 9500)
    _exe(os.path.join(root, "start_protected_game.exe"), 9200)
    _exe(os.path.join(pc, "crash_reporter.exe"), 9100)
    retail = _exe(os.path.join(pc, "Warhammer 40000 Space Marine 2 - Retail.exe"), 8500)
    _exe(os.path.join(root, "Warhammer 40000 Space Marine 2.exe"), 300)
    assert games.find_exe(root) == games.ExeChoice(pc, retail)


def test_equal_size_prefers_deeper_exe(tmp_path):
    # Space Marine 2's test server: a top-level copy and the real one deeper down, same size.
    root = str(tmp_path / "PTS")
    _exe(os.path.join(root, "Game.exe"), 100)
    deep = _exe(os.path.join(root, "client_pc", "root", "bin", "pc", "Game - Retail.exe"), 100)
    assert games.find_exe(root).exe == deep


def test_no_exe_returns_none(tmp_path):
    root = str(tmp_path / "Game")
    os.makedirs(root)
    assert games.find_exe(root) is None


def test_exe_in_folder_only_direct(tmp_path):
    root = str(tmp_path / "Game")
    _exe(os.path.join(root, "sub", "huge.exe"), 9000)
    small = _exe(os.path.join(root, "game.exe"), 10)
    assert games.exe_in_folder(root) == small
    assert games.exe_in_folder(os.path.join(root, "sub", "none")) is None


def test_mentions_d3d12_across_chunk_boundary(tmp_path):
    p = tmp_path / "a.exe"
    marker = b"D3D12.DLL"
    data = b"\0" * (games.CHUNK - 4) + marker + b"\0" * 100
    p.write_bytes(data)
    assert games.mentions_d3d12(str(p)) is True
    q = tmp_path / "b.exe"
    q.write_bytes(b"\0" * 1000 + b"d3d11.dll")
    assert games.mentions_d3d12(str(q)) is False


def test_running_in_case_insensitive():
    paths = ["c:\\games\\x\\bin\\game.exe", "C:\\Games\\X2\\a.exe"]
    assert procs.running_in("C:\\Games\\X", paths) is True
    assert procs.running_in("C:\\Games\\X", ["C:\\Games\\X2\\a.exe"]) is False


def test_process_paths_includes_python():
    me = os.path.normcase(os.path.realpath(sys.executable))
    seen = {os.path.normcase(os.path.realpath(p)) for p in procs.process_paths()}
    assert me in seen


def test_anticheat_easy_anti_cheat_folder(tmp_path):
    # Space Marine 2 (seen on the Ally): EasyAntiCheat\ folder and start_protected_game.exe at the top.
    root = str(tmp_path / "Space Marine 2")
    _exe(os.path.join(root, "EasyAntiCheat", "EasyAntiCheat_EOS_Setup.exe"), 10)
    assert games.anticheat_in([root]) == "Easy Anti-Cheat"


def test_anticheat_start_protected_game_only(tmp_path):
    root = str(tmp_path / "G")
    _exe(os.path.join(root, "start_protected_game.exe"), 10)
    assert games.anticheat_in([root]) == "Easy Anti-Cheat"


def test_anticheat_battleye(tmp_path):
    root = str(tmp_path / "G")
    _exe(os.path.join(root, "Binaries", "Win64", "BattlEye", "BEClient_x64.dll"), 10)
    assert games.anticheat_in([root]) == "BattlEye"
    other = str(tmp_path / "H")
    _exe(os.path.join(other, "BEService_x64.exe"), 10)
    assert games.anticheat_in([other]) == "BattlEye"


def test_no_anticheat(tmp_path):
    root = str(tmp_path / "FF7")
    _exe(os.path.join(root, "End", "Binaries", "Win64", "ff7rebirth_.exe"), 10)
    assert games.anticheat_in([root, str(tmp_path / "missing")]) == ""
