"""The two AMD FSR 4 files OptiScaler uses: amdxcffx64.dll (DX12) and amdvkffx64.dll (Vulkan; the only one with the
INT8 Lite model, per OptiScaler.ini). They are AMD's, so Clarity never ships them: it copies them from the AMD
driver's folders in the Windows driver store, or from a folder the user picks.

A pair is used only when both files are there, have the same version and pass Windows' signature check. Driver
files are catalog-signed, so the check goes through Get-AuthenticodeSignature (which reads catalogs), not just an
embedded signature.
"""
import ctypes
import glob
import os
import subprocess
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable, Optional

DX_NAME = "amdxcffx64.dll"
VK_NAME = "amdvkffx64.dll"
DRIVER_STORE = r"C:\Windows\System32\DriverStore\FileRepository"
SIGNATURE_TIMEOUT = 30


@dataclass(frozen=True)
class AmdPair:
    folder: str                      # folder of amdxcffx64.dll
    version: str
    vk_folder: str = ""              # folder of amdvkffx64.dll when the driver keeps it apart; "" = same folder

    @property
    def dx_path(self) -> str:
        return os.path.join(self.folder, DX_NAME)

    @property
    def vk_path(self) -> str:
        return os.path.join(self.vk_folder or self.folder, VK_NAME)


class _FixedFileInfo(ctypes.Structure):
    _fields_ = [(n, wintypes.DWORD) for n in (
        "dwSignature", "dwStrucVersion", "dwFileVersionMS", "dwFileVersionLS", "dwProductVersionMS",
        "dwProductVersionLS", "dwFileFlagsMask", "dwFileFlags", "dwFileOS", "dwFileType", "dwFileSubtype",
        "dwFileDateMS", "dwFileDateLS")]


def file_version(path: str) -> Optional[tuple[int, int, int, int]]:
    ver = ctypes.WinDLL("version")
    size = ver.GetFileVersionInfoSizeW(path, None)
    if not size:
        return None
    buf = ctypes.create_string_buffer(size)
    if not ver.GetFileVersionInfoW(path, 0, size, buf):
        return None
    ptr, n = ctypes.c_void_p(), wintypes.UINT()
    if not ver.VerQueryValueW(buf, "\\", ctypes.byref(ptr), ctypes.byref(n)) or not ptr.value:
        return None
    info = ctypes.cast(ptr, ctypes.POINTER(_FixedFileInfo)).contents
    ms, ls = info.dwFileVersionMS, info.dwFileVersionLS
    return ms >> 16, ms & 0xFFFF, ls >> 16, ls & 0xFFFF


def is_signed(path: str) -> bool:
    ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0",
                      "powershell.exe")
    env = dict(os.environ, CLARITY_SIG_PATH=path)            # passed by environment: no quoting of the path
    try:
        out = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Command",
                              "(Get-AuthenticodeSignature -LiteralPath $env:CLARITY_SIG_PATH).Status"],
                             capture_output=True, text=True, timeout=SIGNATURE_TIMEOUT, env=env,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return False
    return out.returncode == 0 and out.stdout.strip() == "Valid"


def _dotted(v) -> str:
    return ".".join(str(x) for x in v)


NO_VK_HINT = (f"{VK_NAME} holds the INT8 FSR 4 Lite model and comes only with AMD's driver; some driver builds "
              "(often PC-maker or Windows Update ones) leave it out. Install AMD Software: Adrenalin Edition from "
              "amd.com.")


def _check_paths(dx_folder: str, vk_folder: str, version_of, signed) -> tuple[Optional[AmdPair], str]:
    dx, vk = os.path.join(dx_folder, DX_NAME), os.path.join(vk_folder, VK_NAME)
    has_dx, has_vk = os.path.isfile(dx), os.path.isfile(vk)
    if not has_dx and not has_vk:
        return None, f"Neither {DX_NAME} nor {VK_NAME} is in that folder."
    if not has_vk:
        return None, f"Only {DX_NAME} is in that folder; {VK_NAME} is missing. {NO_VK_HINT}"
    if not has_dx:
        return None, f"Only {VK_NAME} is in that folder; {DX_NAME} is missing."
    v1, v2 = version_of(dx), version_of(vk)
    if v1 is None or v1 != v2:
        return None, "The two AMD files in that folder are not the same version."
    if not (signed(dx) and signed(vk)):
        return None, "The AMD files in that folder are not signed by AMD's driver publisher."
    return AmdPair(dx_folder, _dotted(v1), "" if vk_folder == dx_folder else vk_folder), ""


def _check(folder: str, version_of, signed) -> tuple[Optional[AmdPair], str]:
    return _check_paths(folder, folder, version_of, signed)


# AMD's display driver packages are u0*.inf_amd64_*; its Vulkan driver can sit in a separate amdvlk*.inf_amd64_*.
DRIVER_PACKAGES = ("u0*.inf_amd64_*", "amdvlk*.inf_amd64_*")


def _driver_files(name: str) -> list[str]:
    """Folders in AMD's driver packages (up to two levels down) that hold the file `name`."""
    found = []
    for pattern in DRIVER_PACKAGES:
        for top in glob.glob(os.path.join(glob.escape(DRIVER_STORE), pattern)):
            for cand in [top] + glob.glob(os.path.join(glob.escape(top), "*")) + \
                    glob.glob(os.path.join(glob.escape(top), "*", "*")):
                if os.path.isfile(os.path.join(cand, name)):
                    found.append(cand)
    return found


def _driver_folders() -> list[str]:
    """Folders that hold both files (kept for callers that want a same-folder pair)."""
    vk = set(_driver_files(VK_NAME))
    return [f for f in _driver_files(DX_NAME) if f in vk]


def find_pair(source: str, folder: str, version_of: Callable = file_version,
              signed: Callable = is_signed) -> tuple[Optional[AmdPair], str]:
    if source == "folder":
        return _check(folder, version_of, signed)
    dx_folders, vk_folders = _driver_files(DX_NAME), _driver_files(VK_NAME)
    vk_by_version: dict = {}
    for f in vk_folders:
        v = version_of(os.path.join(f, VK_NAME))
        if v is not None:
            vk_by_version.setdefault(v, []).append(f)
    cands = []
    for f in dx_folders:
        v = version_of(os.path.join(f, DX_NAME))
        for vf in vk_by_version.get(v, []) if v is not None else []:
            cands.append((v, vf != f, f, vf))      # same-folder pairs first within a version
    for _v, _apart, f, vf in sorted(cands, key=lambda c: (c[0], not c[1]), reverse=True):
        pair, _why = _check_paths(f, vf, version_of, signed)
        if pair:
            return pair, ""
    if dx_folders and not vk_folders:
        return None, f"The AMD driver has {DX_NAME} but not {VK_NAME}. {NO_VK_HINT}"
    if dx_folders and vk_folders:
        return None, ("The AMD driver's two FSR 4 files are not the same version or are not signed. Update the AMD "
                      "graphics driver.")
    return None, ("The AMD driver's FSR 4 files were not found. Update the AMD graphics driver, or pick a folder "
                  "that has amdxcffx64.dll and amdvkffx64.dll.")
