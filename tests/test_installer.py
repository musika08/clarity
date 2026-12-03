import hashlib
import os
import stat

import pytest

from clarity import installer
from clarity.amdfiles import DX_NAME, VK_NAME, AmdPair

INI = "[FSR]\nFsr4Model=auto\nFsr4GpuSupport=auto\n[Upscalers]\nDx12Upscaler=auto\n[FrameGen]\nEnabled=auto\n"


def _w(path, data: bytes):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


@pytest.fixture
def payload(tmp_path):
    p = str(tmp_path / "payload")
    _w(os.path.join(p, "OptiScaler.dll"), b"opti")
    _w(os.path.join(p, "OptiScaler.ini"), INI.encode())
    _w(os.path.join(p, "OptiScaler", "libxess.dll"), b"xess-new")
    _w(os.path.join(p, "OptiScaler", "D3D12_OptiScaler", "D3D12Core.dll"), b"core")
    _w(os.path.join(p, "Licenses", "XeSS_LICENSE.txt"), b"lic")
    _w(os.path.join(p, "BUILD.txt"), b"a\nb\nbuild\n")
    return p


@pytest.fixture
def amd(tmp_path):
    f = str(tmp_path / "amd")
    _w(os.path.join(f, DX_NAME), b"dx-new")
    _w(os.path.join(f, VK_NAME), b"vk-new")
    return AmdPair(f, "2.4.0.4370")


def _listing(folder):
    out = {}
    for root, dirs, files in os.walk(folder):
        for d in dirs:
            out[os.path.relpath(os.path.join(root, d), folder) + "\\"] = None
        for f in files:
            p = os.path.join(root, f)
            with open(p, "rb") as fh:
                ro = not os.stat(p).st_mode & stat.S_IWRITE
                out[os.path.relpath(p, folder)] = (hashlib.sha256(fh.read()).hexdigest(), ro)
    return out


def _game(tmp_path, name="Game"):
    g = str(tmp_path / name)
    _w(os.path.join(g, "Game.exe"), b"exe")
    return g


def test_install_then_remove_restores_exactly(tmp_path, payload, amd):
    g = _game(tmp_path)
    _w(os.path.join(g, "OptiScaler", "libxess.dll"), b"game-own-xess")
    _w(os.path.join(g, DX_NAME), b"game-own-dx")
    before = _listing(g)
    r = installer.install(g, payload, amd, "lite", True, "build")
    assert r.ok, r.message
    assert open(os.path.join(g, "dxgi.dll"), "rb").read() == b"opti"
    assert open(os.path.join(g, "OptiScaler", "libxess.dll"), "rb").read() == b"xess-new"
    assert open(os.path.join(g, VK_NAME), "rb").read() == b"vk-new"
    assert b"Fsr4Model=3" in open(os.path.join(g, "OptiScaler.ini"), "rb").read()
    assert installer.status(g) == "installed"
    r = installer.remove(g)
    assert r.ok and r.kept == []
    assert _listing(g) == before
    assert installer.status(g) == "not_installed"


def test_proxy_falls_back_when_dxgi_exists(tmp_path, payload, amd):
    g = _game(tmp_path)
    _w(os.path.join(g, "dxgi.dll"), b"game-dxgi")
    r = installer.install(g, payload, amd, "auto", False, "build")
    assert r.ok
    assert open(os.path.join(g, "winmm.dll"), "rb").read() == b"opti"
    assert open(os.path.join(g, "dxgi.dll"), "rb").read() == b"game-dxgi"


def test_all_proxy_names_taken(tmp_path, payload, amd):
    g = _game(tmp_path)
    for n in installer.PROXY_NAMES:
        _w(os.path.join(g, n), b"taken")
    before = _listing(g)
    r = installer.install(g, payload, amd, "auto", False, "build")
    assert not r.ok and "dxgi.dll" in r.message
    assert _listing(g) == before


def test_refuses_hand_installed_optiscaler(tmp_path, payload, amd):
    g = _game(tmp_path)
    _w(os.path.join(g, "OptiScaler.ini"), b"[FSR]\n")
    before = _listing(g)
    r = installer.install(g, payload, amd, "lite", False, "build")
    assert not r.ok
    assert r.message == "OptiScaler is already installed in this game by something else. Remove it first, then try again."
    assert _listing(g) == before


def test_refuses_second_install(tmp_path, payload, amd):
    g = _game(tmp_path)
    assert installer.install(g, payload, amd, "lite", False, "build").ok
    r = installer.install(g, payload, amd, "lite", False, "build")
    assert (r.ok, r.message) == (False, "Already installed.")


def test_game_update_then_status_and_remove(tmp_path, payload, amd):
    g = _game(tmp_path)
    assert installer.install(g, payload, amd, "lite", False, "build").ok
    _w(os.path.join(g, "dxgi.dll"), b"updated-by-game")
    os.remove(os.path.join(g, "OptiScaler.ini"))
    assert installer.status(g) == "needs_reinstall"
    r = installer.remove(g)
    assert r.ok
    assert r.kept == ["dxgi.dll"]
    assert open(os.path.join(g, "dxgi.dll"), "rb").read() == b"updated-by-game"
    assert not os.path.exists(os.path.join(g, "OptiScaler"))
    assert not os.path.exists(os.path.join(g, ".clarity"))


def test_rollback_on_copy_failure(tmp_path, payload, amd, monkeypatch):
    g = _game(tmp_path)
    _w(os.path.join(g, DX_NAME), b"game-own-dx")
    before = _listing(g)
    real = installer._copy
    calls = []

    def flaky(src, dst):
        calls.append(dst)
        if len(calls) == 4:
            raise OSError("disk full")
        real(src, dst)

    monkeypatch.setattr(installer, "_copy", flaky)
    r = installer.install(g, payload, amd, "lite", False, "build")
    assert not r.ok and "disk full" in r.message
    assert _listing(g) == before


def test_rollback_when_ini_edit_fails(tmp_path, payload, amd, monkeypatch):
    g = _game(tmp_path)
    before = _listing(g)

    def boom(*a):
        raise ValueError("bad ini")

    monkeypatch.setattr(installer, "apply_choices", boom)
    r = installer.install(g, payload, amd, "lite", False, "build")
    assert not r.ok
    assert _listing(g) == before


def test_unicode_and_readonly_paths(tmp_path, payload, amd):
    g = _game(tmp_path, "Tom Clancy's™ ゲーム")
    ro = os.path.join(g, DX_NAME)
    _w(ro, b"game-own-dx")
    os.chmod(ro, stat.S_IREAD)
    before = _listing(g)
    assert installer.install(g, payload, amd, "standard", True, "build").ok
    assert open(ro, "rb").read() == b"dx-new"
    assert installer.remove(g).ok
    assert _listing(g) == before
    os.chmod(ro, stat.S_IWRITE | stat.S_IREAD)


def test_set_choices_requires_install(tmp_path, payload, amd):
    g = _game(tmp_path)
    r = installer.set_choices(g, "lite", True)
    assert (r.ok, r.message) == (False, "OptiScaler is not installed in this game.")
    assert installer.install(g, payload, amd, "auto", False, "build").ok
    assert installer.set_choices(g, "lite", True).ok
    data = open(os.path.join(g, "OptiScaler.ini"), "rb").read()
    assert b"Fsr4Model=3" in data and b"Enabled=true" in data
    assert installer.status(g) == "installed"


def test_unreadable_receipt_is_needs_reinstall(tmp_path, payload, amd):
    g = _game(tmp_path)
    assert installer.install(g, payload, amd, "auto", False, "build").ok
    _w(os.path.join(g, ".clarity", "receipt.json"), b"{broken")
    assert installer.status(g) == "needs_reinstall"


def _plant_receipt(g, receipt):
    import json as _json
    _w(os.path.join(g, ".clarity", "receipt.json"), _json.dumps(receipt).encode())


def test_receipt_absolute_path_rejected(tmp_path):
    # A receipt planted by something else must not let the elevated backend write or delete outside the game.
    g = _game(tmp_path)
    outside = str(tmp_path / "outside.dll")
    _w(outside, b"system file")
    _w(os.path.join(g, "evil.dll"), b"evil")
    _plant_receipt(g, {"clarity": 1, "proxy": "dxgi.dll", "dirs": [],
                       "added": [{"path": outside, "sha256": hashlib.sha256(b"system file").hexdigest()}],
                       "replaced": [{"path": outside, "backup": "evil.dll", "sha256": None}]})
    assert installer.status(g) == "needs_reinstall"
    r = installer.remove(g)
    assert not r.ok
    assert open(outside, "rb").read() == b"system file"


def test_receipt_dotdot_paths_rejected(tmp_path):
    g = _game(tmp_path)
    sibling = str(tmp_path / "Sibling")
    os.makedirs(sibling)
    _plant_receipt(g, {"clarity": 1, "proxy": "dxgi.dll", "added": [], "replaced": [],
                       "dirs": [os.path.join("..", "Sibling")]})
    assert not installer.remove(g).ok
    assert os.path.isdir(sibling)
    _plant_receipt(g, {"clarity": 1, "proxy": "dxgi.dll", "dirs": [], "added": [],
                       "replaced": [{"path": "a.dll", "backup": os.path.join("..", "..", "x.dll"), "sha256": None}]})
    assert installer.status(g) == "needs_reinstall"


def test_receipt_wrong_shape_does_not_raise(tmp_path):
    g = _game(tmp_path)
    for bad in ({"added": ["dxgi.dll"], "replaced": []}, {"added": [{"sha256": None}], "replaced": []},
                {"added": [], "replaced": "x"}, ["not", "a", "dict"]):
        _plant_receipt(g, bad)
        assert installer.status(g) == "needs_reinstall"
        assert installer.remove(g).ok is False


class Killed(BaseException):
    """Stands in for Decky being killed or the power going: no except Exception block runs."""


def _kill_on(monkeypatch, n):
    real = installer._copy
    calls = []

    def copy(src, dst):
        calls.append(dst)
        if len(calls) == n:
            raise Killed()
        real(src, dst)

    monkeypatch.setattr(installer, "_copy", copy)


@pytest.mark.parametrize("kill_at", [1, 2, 4])
def test_killed_mid_install_then_remove_restores(tmp_path, payload, amd, monkeypatch, kill_at):
    g = _game(tmp_path)
    _w(os.path.join(g, "OptiScaler", "libxess.dll"), b"game-own-xess")
    before = _listing(g)
    _kill_on(monkeypatch, kill_at)
    with pytest.raises(Killed):
        installer.install(g, payload, amd, "lite", False, "build")
    monkeypatch.undo()
    assert installer.status(g) == "needs_reinstall"
    r = installer.install(g, payload, amd, "lite", False, "build")
    assert (r.ok, r.message) == (False, installer.INTERRUPTED)
    r = installer.remove(g)
    assert r.ok and r.kept == []
    assert _listing(g) == before
    assert installer.install(g, payload, amd, "lite", False, "build").ok


def test_receipt_written_atomically(tmp_path, payload, amd, monkeypatch):
    g = _game(tmp_path)
    assert installer.install(g, payload, amd, "lite", False, "build").ok
    leftovers = [f for f in os.listdir(os.path.join(g, ".clarity")) if f != "receipt.json" and f != "backup"]
    assert leftovers == []


def test_remove_with_missing_backup_reports(tmp_path, payload, amd):
    g = _game(tmp_path)
    _w(os.path.join(g, DX_NAME), b"game-own-dx")
    assert installer.install(g, payload, amd, "lite", False, "build").ok
    os.remove(os.path.join(g, ".clarity", "backup", DX_NAME))
    r = installer.remove(g)
    assert r.ok is False and DX_NAME in r.message


def test_set_choices_on_unwritable_ini_reports(tmp_path, payload, amd, monkeypatch):
    g = _game(tmp_path)
    assert installer.install(g, payload, amd, "lite", False, "build").ok

    def denied(*a):
        raise PermissionError("OptiScaler.ini is read-only")

    monkeypatch.setattr(installer, "apply_choices", denied)
    r = installer.set_choices(g, "auto", True)
    assert r.ok is False and "read-only" in r.message


def test_status_does_not_rehash_unchanged_files(tmp_path, payload, amd, monkeypatch):
    g = _game(tmp_path)
    assert installer.install(g, payload, amd, "lite", False, "build").ok
    assert installer.status(g) == "installed"
    real = installer._hash_file
    calls = []
    monkeypatch.setattr(installer, "_hash_file", lambda p: (calls.append(p), real(p))[1])
    assert installer.status(g) == "installed"
    assert calls == []
    _w(os.path.join(g, "dxgi.dll"), b"changed by a game update")
    assert installer.status(g) == "needs_reinstall"
    assert len(calls) == 1


def test_install_without_vulkan_file_copies_only_dx(tmp_path, payload, amd):
    g = _game(tmp_path)
    before = _listing(g)
    dx_only = AmdPair(amd.folder, amd.version, lite=False)
    r = installer.install(g, payload, dx_only, "standard", False, "build")
    assert r.ok, r.message
    assert open(os.path.join(g, DX_NAME), "rb").read() == b"dx-new"
    assert not os.path.exists(os.path.join(g, VK_NAME))
    assert b"Fsr4Model=1" in open(os.path.join(g, "OptiScaler.ini"), "rb").read()
    assert installer.status(g) == "installed"
    assert installer.remove(g).ok and _listing(g) == before
