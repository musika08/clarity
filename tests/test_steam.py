import os

import pytest

from clarity import steam
from clarity.vdf import parse_vdf


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _manifest(lib, appid, name, installdir, make_folder=True):
    _write(os.path.join(lib, "steamapps", f"appmanifest_{appid}.acf"),
           f'"AppState"\n{{\n\t"appid"\t\t"{appid}"\n\t"name"\t\t"{name}"\n\t"installdir"\t\t"{installdir}"\n}}\n')
    if make_folder:
        os.makedirs(os.path.join(lib, "steamapps", "common", installdir), exist_ok=True)


def _libraryfolders(root, libs):
    body = "".join(f'\t"{i}"\n\t{{\n\t\t"path"\t\t"{p.replace(chr(92), chr(92) * 2)}"\n\t}}\n' for i, p in enumerate(libs))
    _write(os.path.join(root, "steamapps", "libraryfolders.vdf"), f'"libraryfolders"\n{{\n{body}}}\n')


def test_parse_vdf_nested_and_escapes():
    assert parse_vdf('"a" { "B" "x\\\\y" "c" { "d" "1" } }') == {"a": {"b": "x\\y", "c": {"d": "1"}}}


def test_parse_vdf_comments_and_quotes():
    assert parse_vdf('// top\n"a" { "q" "say \\"hi\\"" // tail\n }') == {"a": {"q": 'say "hi"'}}


def test_parse_vdf_unbalanced_raises():
    with pytest.raises(ValueError):
        parse_vdf('"a" { "b" "c" ')


def test_libraries_and_games(tmp_path):
    root = str(tmp_path / "Steam")
    lib2 = str(tmp_path / "Lib2")
    _libraryfolders(root, [root, lib2])
    _manifest(root, "1245620", "Elden Ring", "ELDEN RING")
    _manifest(root, "228980", "Steamworks Common Redistributables", "Steamworks Shared")
    _manifest(lib2, "2805730", "Proton 9.0", "Proton 9.0")
    games = steam.installed_games(root)
    assert games == [steam.SteamGame("1245620", "Elden Ring", os.path.join(root, "steamapps", "common", "ELDEN RING"))]


def test_games_sorted_across_libraries(tmp_path):
    root = str(tmp_path / "Steam")
    lib2 = str(tmp_path / "Lib2")
    _libraryfolders(root, [root, lib2])
    _manifest(root, "2", "zeta", "Z")
    _manifest(lib2, "1", "Alpha", "A")
    assert [g.name for g in steam.installed_games(root)] == ["Alpha", "zeta"]


def test_missing_library_drive_skipped(tmp_path):
    root = str(tmp_path / "Steam")
    _libraryfolders(root, [root, "Q:\\NoSuchDrive\\SteamLibrary"])
    _manifest(root, "1", "Game", "Game")
    assert steam.library_paths(root) == [root]
    assert [g.name for g in steam.installed_games(root)] == ["Game"]


def test_library_paths_deduplicated(tmp_path):
    root = str(tmp_path / "Steam")
    _libraryfolders(root, [root.upper(), root])
    assert steam.library_paths(root) == [root]


def test_malformed_libraryfolders(tmp_path):
    root = str(tmp_path / "Steam")
    _write(os.path.join(root, "steamapps", "libraryfolders.vdf"), '"libraryfolders" { "0" { "path" "x" ')
    _manifest(root, "1", "Game", "Game")
    assert steam.library_paths(root) == [root]
    assert [g.name for g in steam.installed_games(root)] == ["Game"]


def test_manifest_without_folder_skipped(tmp_path):
    root = str(tmp_path / "Steam")
    _libraryfolders(root, [root])
    _manifest(root, "1", "Gone", "Gone", make_folder=False)
    _manifest(root, "2", "Here", "Here")
    _write(os.path.join(root, "steamapps", "appmanifest_3.acf"), '"AppState" { "appid" ')
    assert [g.name for g in steam.installed_games(root)] == ["Here"]


def test_find_steam_root_reads_registry(monkeypatch):
    monkeypatch.setattr(steam, "_read_steam_path", lambda: "c:/program files (x86)/steam")
    assert steam.find_steam_root() == "c:\\program files (x86)\\steam"
    monkeypatch.setattr(steam, "_read_steam_path", lambda: None)
    assert steam.find_steam_root() is None


def test_absolute_installdir_skipped(tmp_path):
    root = str(tmp_path / "Steam")
    _libraryfolders(root, [root])
    elsewhere = str(tmp_path / "Elsewhere")
    os.makedirs(elsewhere)
    _manifest(root, "1", "Sneaky", elsewhere.replace("\\", "\\\\"), make_folder=False)
    _manifest(root, "2", "Dots", os.path.join("..", "..", "x").replace(os.sep, os.sep * 2), make_folder=False)
    os.makedirs(os.path.join(root, "steamapps", "common", "..", "..", "x"), exist_ok=True)
    _manifest(root, "3", "Fine", "Fine")
    assert [g.name for g in steam.installed_games(root)] == ["Fine"]
