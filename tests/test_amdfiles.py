import os

from clarity import amdfiles
from clarity.amdfiles import DX_NAME, VK_NAME, AmdPair


def _pair(folder, names=(DX_NAME, VK_NAME)):
    os.makedirs(folder, exist_ok=True)
    for n in names:
        with open(os.path.join(folder, n), "wb") as f:
            f.write(b"x")
    return folder


def _store(tmp_path, monkeypatch):
    store = str(tmp_path / "FileRepository")
    monkeypatch.setattr(amdfiles, "DRIVER_STORE", store)
    return store


VERSIONS = {}


def _version_of(path):
    return VERSIONS.get(os.path.dirname(path))


def test_find_pair_newest_valid(tmp_path, monkeypatch):
    store = _store(tmp_path, monkeypatch)
    old = _pair(os.path.join(store, "u0205130.inf_amd64_aaa", "B026612"))
    new = _pair(os.path.join(store, "u0205321.inf_amd64_bbb", "B026676"))
    _pair(os.path.join(store, "nvlddmkm.inf_amd64_ccc"))         # not an AMD u0* folder
    VERSIONS.clear()
    VERSIONS.update({old: (2, 3, 0, 3193), new: (2, 4, 0, 4370)})
    pair, why = amdfiles.find_pair("auto", "", version_of=_version_of, signed=lambda p: True)
    assert (pair, why) == (AmdPair(new, "2.4.0.4370"), "")


def test_find_pair_auto_skips_mismatched_versions(tmp_path, monkeypatch):
    store = _store(tmp_path, monkeypatch)
    f = _pair(os.path.join(store, "u0205321.inf_amd64_bbb", "B1"))
    ver = {os.path.join(f, DX_NAME): (2, 4, 0, 1), os.path.join(f, VK_NAME): (2, 3, 0, 1)}
    pair, why = amdfiles.find_pair("auto", "", version_of=ver.get, signed=lambda p: True)
    assert pair is None and "AMD driver" in why


def test_find_pair_folder(tmp_path):
    f = _pair(str(tmp_path / "Optiscaler"))
    pair, why = amdfiles.find_pair("folder", f, version_of=lambda p: (2, 4, 0, 4370), signed=lambda p: True)
    assert (pair, why) == (AmdPair(f, "2.4.0.4370"), "")


def test_find_pair_half_pair(tmp_path):
    f = _pair(str(tmp_path / "Half"), names=(DX_NAME,))
    pair, why = amdfiles.find_pair("folder", f, version_of=lambda p: (2, 4, 0, 4370), signed=lambda p: True)
    assert pair is None
    assert why == "Only amdxcffx64.dll is in that folder; amdvkffx64.dll is missing."


def test_find_pair_unsigned(tmp_path):
    f = _pair(str(tmp_path / "Bad"))
    pair, why = amdfiles.find_pair("folder", f, version_of=lambda p: (2, 4, 0, 4370), signed=lambda p: False)
    assert pair is None
    assert why == "The AMD files in that folder are not signed by AMD's driver publisher."


def test_find_pair_missing_folder(tmp_path):
    pair, why = amdfiles.find_pair("folder", str(tmp_path / "nope"), version_of=lambda p: None, signed=lambda p: True)
    assert pair is None and "neither" in why.lower()


def test_file_version_real():
    v = amdfiles.file_version(os.path.join(os.environ["SystemRoot"], "System32", "kernel32.dll"))
    assert v is not None and len(v) == 4 and v[0] >= 6


def test_is_signed_real():
    assert amdfiles.is_signed(os.path.join(os.environ["SystemRoot"], "System32", "kernel32.dll")) is True


def test_is_signed_unsigned_file(tmp_path):
    p = tmp_path / "plain.dll"
    p.write_bytes(b"MZ not really")
    assert amdfiles.is_signed(str(p)) is False
