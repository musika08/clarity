"""Install and remove OptiScaler in one game's exe folder, with backups and a receipt.

Install copies the packed OptiScaler (OptiScaler.dll under a proxy name, OptiScaler.ini, the OptiScaler\\ and
Licenses\\ folders) and the AMD files (amdvkffx64.dll only when the driver has it) into the exe folder. Every file
it would overwrite is first copied to .clarity\\backup\\; the receipt (.clarity\\receipt.json) lists every file added or replaced with the sha256 Clarity
wrote, and the folders it created. Any failure part-way undoes the steps already done.

Remove deletes only files that still hold what Clarity wrote, puts the backups back, and lists any file a game update
changed since (those are left alone). OptiScaler.ini is Clarity's to edit, so it is tracked by name, not by hash.
"""
import hashlib
import json
import os
import shutil
import stat
from dataclasses import dataclass, field
from typing import Optional

from .amdfiles import DX_NAME, VK_NAME, AmdPair
from .ini import apply_choices

PROXY_NAMES = ("dxgi.dll", "winmm.dll", "version.dll")
CLARITY_DIR = ".clarity"
RECEIPT = os.path.join(CLARITY_DIR, "receipt.json")
BACKUP = os.path.join(CLARITY_DIR, "backup")
INI_NAME = "OptiScaler.ini"
FOREIGN = "OptiScaler is already installed in this game by something else. Remove it first, then try again."
INTERRUPTED = "A previous install in this game was interrupted. Tap Remove to clean it up, then install again."


@dataclass
class Result:
    ok: bool
    message: str
    kept: list[str] = field(default_factory=list)


def _hash_file(path: str) -> Optional[str]:
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
    except OSError:
        return None
    return h.hexdigest()


# Hashes by (path, size, modified time): the game list checks every installed game's files (about 200 MB each) on
# each refresh, so an unchanged file is hashed once per Decky run. Any write changes size or time and re-hashes.
_SHA_CACHE: dict[tuple, str] = {}


def _sha(path: str) -> Optional[str]:
    try:
        st = os.stat(path)
    except OSError:
        return None
    key = (os.path.normcase(os.path.abspath(path)), st.st_size, st.st_mtime_ns)
    if key not in _SHA_CACHE:
        digest = _hash_file(path)
        if digest is None:
            return None
        _SHA_CACHE[key] = digest
    return _SHA_CACHE[key]


def _writable(path: str) -> None:
    if os.path.exists(path) and not os.stat(path).st_mode & stat.S_IWRITE:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)


def _copy(src: str, dst: str) -> None:
    shutil.copyfile(src, dst)


def _delete(path: str) -> None:
    _writable(path)
    os.remove(path)


def _rmtree(path: str) -> None:
    if os.path.isdir(path):
        shutil.rmtree(path, onexc=lambda fn, p, e: (_writable(p), fn(p)))


def _write_receipt(exe_folder: str, receipt: dict) -> None:
    path = os.path.join(exe_folder, RECEIPT)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(receipt, f, indent=1, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _inside(base: str, rel) -> bool:
    """True when rel is a relative path that stays inside base (no drive, no root, no .. escape)."""
    if not isinstance(rel, str) or not rel or os.path.isabs(rel) or os.path.splitdrive(rel)[0]:
        return False
    base = os.path.normcase(os.path.normpath(base))
    full = os.path.normcase(os.path.normpath(os.path.join(base, rel)))
    return full.startswith(base.rstrip("\\") + "\\")


def _valid_receipt(exe_folder: str, data) -> bool:
    """The receipt is trusted by the elevated backend, so every path in it must stay inside the game folder."""
    if not isinstance(data, dict):
        return False
    added, replaced, dirs = data.get("added"), data.get("replaced"), data.get("dirs", [])
    if not (isinstance(added, list) and isinstance(replaced, list) and isinstance(dirs, list)):
        return False
    backups = os.path.join(exe_folder, BACKUP)
    for entry in added + replaced:
        if not isinstance(entry, dict) or not _inside(exe_folder, entry.get("path")):
            return False
        if entry.get("sha256") is not None and not isinstance(entry["sha256"], str):
            return False
    for entry in replaced:
        backup = entry.get("backup")
        if not _inside(exe_folder, backup) or not _inside(backups, os.path.relpath(
                os.path.join(exe_folder, backup), backups)):
            return False
    return all(_inside(exe_folder, d) for d in dirs)


def _read_receipt(exe_folder: str) -> Optional[dict]:
    try:
        with open(os.path.join(exe_folder, RECEIPT), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data if _valid_receipt(exe_folder, data) else None


def _targets(payload_dir: str, amd: AmdPair, proxy: str) -> list[tuple[str, str]]:
    """(source, path relative to the exe folder) for every file Clarity puts in."""
    out = [(os.path.join(payload_dir, "OptiScaler.dll"), proxy), (os.path.join(payload_dir, INI_NAME), INI_NAME)]
    for sub in ("OptiScaler", "Licenses"):
        base = os.path.join(payload_dir, sub)
        for root, _dirs, files in os.walk(base):
            for f in sorted(files):
                src = os.path.join(root, f)
                out.append((src, os.path.relpath(src, payload_dir)))
    out.append((amd.dx_path, DX_NAME))
    if amd.lite:                                         # no amdvkffx64.dll: Standard model only
        out.append((amd.vk_path, VK_NAME))
    return out


def _makedirs(exe_folder: str, rel_dir: str, created: list[str]) -> None:
    parts = [p for p in rel_dir.split(os.sep) if p]
    for i in range(1, len(parts) + 1):
        rel = os.path.join(*parts[:i])
        full = os.path.join(exe_folder, rel)
        if not os.path.isdir(full):
            os.mkdir(full)
            created.append(rel)


def _undo(exe_folder: str, added: list, replaced: list, created: list) -> None:
    for entry in reversed(replaced):
        dst = os.path.join(exe_folder, entry["path"])
        _writable(dst)
        shutil.copy2(os.path.join(exe_folder, entry["backup"]), dst)
    for entry in reversed(added):
        p = os.path.join(exe_folder, entry["path"])
        if os.path.exists(p):
            _delete(p)
    _rmtree(os.path.join(exe_folder, CLARITY_DIR))
    for rel in reversed(created):
        try:
            os.rmdir(os.path.join(exe_folder, rel))
        except OSError:
            pass


def install(exe_folder: str, payload_dir: str, amd: AmdPair, model: str, frame_gen: bool, build: str) -> Result:
    if os.path.exists(os.path.join(exe_folder, RECEIPT)):
        receipt = _read_receipt(exe_folder)
        return Result(False, INTERRUPTED if receipt is not None and not _complete(receipt) else "Already installed.")
    if os.path.exists(os.path.join(exe_folder, INI_NAME)):
        return Result(False, FOREIGN)
    proxy = next((n for n in PROXY_NAMES if not os.path.exists(os.path.join(exe_folder, n))), None)
    if proxy is None:
        return Result(False, "This game already uses all of OptiScaler's file names (" + ", ".join(PROXY_NAMES)
                      + "), so Clarity can't add it.")
    added, replaced, created = [], [], []
    # The receipt is saved (atomically) before every copy and marked complete at the end, so a power cut or a
    # killed Decky at any point leaves a record that Remove can undo.
    receipt = {"clarity": 1, "build": build, "proxy": proxy, "complete": False, "added": added,
               "replaced": replaced, "dirs": []}

    def save():
        receipt["dirs"] = [d for d in created if d != CLARITY_DIR]
        _write_receipt(exe_folder, receipt)

    try:
        _makedirs(exe_folder, CLARITY_DIR, created)
        save()
        for src, rel in _targets(payload_dir, amd, proxy):
            dst = os.path.join(exe_folder, rel)
            _makedirs(exe_folder, os.path.dirname(rel), created)
            sha = None if rel == INI_NAME else _sha(src)
            if os.path.exists(dst):
                backup = os.path.join(BACKUP, rel)
                os.makedirs(os.path.dirname(os.path.join(exe_folder, backup)), exist_ok=True)
                shutil.copy2(dst, os.path.join(exe_folder, backup))
                replaced.append({"path": rel, "backup": backup, "sha256": sha})
                _writable(dst)
            else:
                added.append({"path": rel, "sha256": sha})
            save()
            _copy(src, dst)
        apply_choices(os.path.join(exe_folder, INI_NAME), model, frame_gen)
        receipt["complete"] = True
        save()
    except Exception as e:  # noqa: BLE001  (any failure is undone and reported)
        try:
            _undo(exe_folder, added, replaced, created)
        except Exception as undo_error:  # noqa: BLE001
            return Result(False, f"Install failed ({e}), and undoing it also failed ({undo_error}). "
                                 f"Check the game folder: {exe_folder}")
        return Result(False, f"Install failed and was undone: {e}")
    return Result(True, "Installed. Start the game to use it.")


def _complete(receipt: dict) -> bool:
    return receipt.get("complete", True) is True        # receipts without the flag were always written last


def _ours(exe_folder: str, entry: dict) -> bool:
    p = os.path.join(exe_folder, entry["path"])
    if entry.get("sha256") is None:
        return os.path.exists(p)
    return _sha(p) == entry["sha256"]


def status(exe_folder: str) -> str:
    if not os.path.exists(os.path.join(exe_folder, RECEIPT)):
        return "not_installed"
    receipt = _read_receipt(exe_folder)
    if receipt is None or not _complete(receipt):
        return "needs_reinstall"
    entries = receipt.get("added", []) + receipt.get("replaced", [])
    return "installed" if all(_ours(exe_folder, e) for e in entries) else "needs_reinstall"


def remove(exe_folder: str) -> Result:
    try:
        return _remove(exe_folder)
    except Exception as e:  # noqa: BLE001  (reported; a second Remove picks up where this one stopped)
        return Result(False, f"Remove stopped part-way: {e}. Close anything using the game's files and try again.")


def _remove(exe_folder: str) -> Result:
    if not os.path.exists(os.path.join(exe_folder, RECEIPT)):
        return Result(False, "OptiScaler is not installed in this game.")
    receipt = _read_receipt(exe_folder)
    if receipt is None:
        return Result(False, "Clarity's record of this install can't be read, so nothing was removed. "
                             f"Check {os.path.join(exe_folder, RECEIPT)}.")
    # An interrupted install's last file may be half-copied, so its hash can't be trusted: everything it lists is
    # Clarity's (added files did not exist before; replaced ones have a full backup taken before the copy).
    interrupted = not _complete(receipt)
    missing = [e["path"] for e in receipt.get("replaced", [])
               if not os.path.isfile(os.path.join(exe_folder, e["backup"]))]
    if missing:
        return Result(False, "Clarity's backup of " + ", ".join(missing) + " is missing, so the game's own file can't "
                             "be put back. Nothing was removed. Use Steam's \"Verify integrity of game files\" to "
                             "repair the game.")
    kept = []
    for entry in receipt.get("replaced", []):
        dst = os.path.join(exe_folder, entry["path"])
        backup = os.path.join(exe_folder, entry["backup"])
        if os.path.exists(dst) and _sha(dst) == _sha(backup):
            continue                                     # already the original (copy never started, or restored)
        if interrupted or _ours(exe_folder, entry) or not os.path.exists(dst):
            _writable(dst)
            shutil.copy2(backup, dst)
        else:
            kept.append(entry["path"])
    for entry in receipt.get("added", []):
        p = os.path.join(exe_folder, entry["path"])
        if not os.path.exists(p):
            continue
        if interrupted or _ours(exe_folder, entry):
            _delete(p)
        else:
            kept.append(entry["path"])
    _rmtree(os.path.join(exe_folder, CLARITY_DIR))
    for rel in sorted(receipt.get("dirs", []), key=len, reverse=True):
        try:
            os.rmdir(os.path.join(exe_folder, rel))
        except OSError:
            pass
    if kept:
        return Result(True, "Removed. These files changed since install and were left in place: " + ", ".join(kept),
                      kept)
    return Result(True, "Removed.")


def set_choices(exe_folder: str, model: str, frame_gen: bool) -> Result:
    if not os.path.exists(os.path.join(exe_folder, RECEIPT)):
        return Result(False, "OptiScaler is not installed in this game.")
    ini_path = os.path.join(exe_folder, INI_NAME)
    if not os.path.exists(ini_path):
        return Result(False, "OptiScaler's settings file is missing from this game. Remove and install again.")
    try:
        apply_choices(ini_path, model, frame_gen)
    except Exception as e:  # noqa: BLE001
        return Result(False, f"Couldn't change OptiScaler's settings file: {e}")
    return Result(True, "Saved. It applies the next time the game starts.")
