"""Running programs, to refuse changes to a game folder while the game is open."""
import ctypes
import os
from ctypes import wintypes
from typing import Iterable

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.K32EnumProcesses.argtypes = [ctypes.POINTER(wintypes.DWORD), wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
_k32.K32EnumProcesses.restype = wintypes.BOOL
_k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_k32.OpenProcess.restype = wintypes.HANDLE
_k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                            ctypes.POINTER(wintypes.DWORD)]
_k32.QueryFullProcessImageNameW.restype = wintypes.BOOL
_k32.CloseHandle.argtypes = [wintypes.HANDLE]


def _pids() -> list[int]:
    size = 4096
    while True:
        arr = (wintypes.DWORD * size)()
        needed = wintypes.DWORD()
        if not _k32.K32EnumProcesses(arr, ctypes.sizeof(arr), ctypes.byref(needed)):
            return []
        count = needed.value // ctypes.sizeof(wintypes.DWORD)
        if count < size:
            return list(arr[:count])
        size *= 2


def process_paths() -> list[str]:
    out = []
    buf = ctypes.create_unicode_buffer(32768)
    for pid in _pids():
        h = _k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            continue
        try:
            n = wintypes.DWORD(len(buf))
            if _k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
                out.append(buf.value)
        finally:
            _k32.CloseHandle(h)
    return out


def running_in(folder: str, paths: Iterable[str]) -> bool:
    prefix = os.path.normcase(os.path.normpath(folder)).rstrip("\\") + "\\"
    return any(os.path.normcase(os.path.normpath(p)).startswith(prefix) for p in paths)
