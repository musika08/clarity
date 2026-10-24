import json
import os

from clarity.settings import DEFAULT_AMD_FOLDER, Settings, game_defaults


def test_defaults_when_missing(tmp_path):
    s = Settings(str(tmp_path / "clarity.json"))
    s.load()
    assert (s.amd_source, s.amd_folder, s.games) == ("auto", DEFAULT_AMD_FOLDER, {})
    assert DEFAULT_AMD_FOLDER == r"X:\Programs\Optiscaler"
    assert game_defaults() == {"name": "", "exe_folder": None, "exe": None, "model": "lite", "frame_gen": False}


def test_round_trip(tmp_path):
    p = str(tmp_path / "clarity.json")
    s = Settings(p)
    s.load()
    s.amd_source, s.amd_folder = "folder", r"D:\amd"
    s.games["steam:1"] = {**game_defaults(), "name": "G", "model": "standard", "frame_gen": True}
    s.save()
    t = Settings(p)
    t.load()
    assert (t.amd_source, t.amd_folder) == ("folder", r"D:\amd")
    assert t.games["steam:1"]["model"] == "standard" and t.games["steam:1"]["frame_gen"] is True


def test_field_by_field_fallback(tmp_path):
    p = tmp_path / "clarity.json"
    p.write_text(json.dumps({"amd_source": "weird", "amd_folder": 5, "games": {
        "steam:1": {"name": "G", "model": "ultra", "frame_gen": "yes", "exe_folder": r"C:\g"},
        "bad": "not a dict"}}))
    s = Settings(str(p))
    s.load()
    assert (s.amd_source, s.amd_folder) == ("auto", DEFAULT_AMD_FOLDER)
    assert s.games == {"steam:1": {**game_defaults(), "name": "G", "exe_folder": r"C:\g"}}


def test_unreadable_copy_kept(tmp_path):
    p = tmp_path / "clarity.json"
    p.write_text("{not json")
    s = Settings(str(p))
    s.load()
    assert s.amd_source == "auto"
    copies = [f for f in os.listdir(tmp_path) if f.startswith("clarity.json.unreadable-")]
    assert len(copies) == 1
    assert (tmp_path / copies[0]).read_text() == "{not json"


def test_save_keeps_bak_and_bom_tolerant(tmp_path):
    p = tmp_path / "clarity.json"
    p.write_bytes(b"\xef\xbb\xbf" + json.dumps({"amd_source": "folder"}).encode())
    s = Settings(str(p))
    s.load()
    assert s.amd_source == "folder"
    s.save()
    assert (tmp_path / "clarity.json.bak").exists()
    assert json.loads(p.read_text())["amd_source"] == "folder"
