"""The few OptiScaler.ini lines Clarity owns, set from a game's model and frame-generation choice.

Values come from the notes in OptiScaler.ini itself (v10.0.0 pre-release):
- [FSR] Fsr4Model "0 = FP8 | 1 = INT8 | 2 = INT8 RDNA2 | 3 = INT8 Lite"; Fsr4GpuSupport "0 = No override | 1 = FP8 |
  2 = INT8 | 3 = INT8-2 | 4 = INT8 Lite" (the Ally's iGPU is not on OptiScaler's FSR 4 list, so it is set too).
- [Upscalers] Dx12Upscaler "ffx (FSR 2.3; 3.1; 4.x)".
- [FrameGen] Enabled, FGInput=upscaler (works without the game's own frame gen), FGOutput=fsrfg.
Only those lines change: a key is rewritten in place (its spacing kept), a missing key goes right after its section
header, a missing section is appended. The BOM, line endings and every other byte stay as they were.
"""
import os
import re

MODELS = ("lite", "standard", "auto")
_MODEL_KEYS = {
    "lite": {("FSR", "Fsr4Model"): "3", ("FSR", "Fsr4GpuSupport"): "4", ("Upscalers", "Dx12Upscaler"): "ffx"},
    "standard": {("FSR", "Fsr4Model"): "1", ("FSR", "Fsr4GpuSupport"): "2", ("Upscalers", "Dx12Upscaler"): "ffx"},
    "auto": {("FSR", "Fsr4Model"): "auto", ("FSR", "Fsr4GpuSupport"): "auto", ("Upscalers", "Dx12Upscaler"): "auto"},
}
_FG_ON = {("FrameGen", "Enabled"): "true", ("FrameGen", "FGInput"): "upscaler", ("FrameGen", "FGOutput"): "fsrfg"}
_FG_OFF = {("FrameGen", "Enabled"): "false", ("FrameGen", "FGInput"): "auto", ("FrameGen", "FGOutput"): "auto"}

_SECTION = re.compile(r"^\s*\[([^\]]+)\]\s*$")
_KEY = re.compile(r"^(\s*)([^;#=\s][^=]*?)(\s*=\s*)(.*?)(\s*)$")


def wanted(model: str, frame_gen: bool) -> dict[tuple[str, str], str]:
    if model not in _MODEL_KEYS:
        raise ValueError(f"unknown model {model!r}")
    return {**_MODEL_KEYS[model], **(_FG_ON if frame_gen else _FG_OFF)}


def _split(body: str) -> list[tuple[str, str]]:
    """(text, line ending) pairs; the last line may have no ending."""
    out = []
    for raw in body.splitlines(keepends=True):
        text = raw.rstrip("\r\n")
        out.append((text, raw[len(text):]))
    return out


def apply_choices(ini_path: str, model: str, frame_gen: bool) -> None:
    want = wanted(model, frame_gen)
    with open(ini_path, "rb") as f:
        raw = f.read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    lines = _split(raw[3 if bom else 0:].decode("utf-8"))
    eol = next((e for _t, e in lines if e), "\r\n")

    todo = {(s.lower(), k.lower()): (s, k, v) for (s, k), v in want.items()}
    section, headers = None, {}
    for i, (text, end) in enumerate(lines):
        m = _SECTION.match(text)
        if m:
            section = m.group(1).strip().lower()
            headers.setdefault(section, i)
            continue
        m = _KEY.match(text)
        if m and section is not None and (section, m.group(2).lower()) in todo:
            _s, _k, value = todo.pop((section, m.group(2).lower()))
            lines[i] = (m.group(1) + m.group(2) + m.group(3) + value + m.group(5), end)

    inserts: dict[int, list[str]] = {}
    appended: dict[str, list[str]] = {}
    for (sec, _key), (s, k, v) in todo.items():
        if sec in headers:
            inserts.setdefault(headers[sec], []).append(f"{k}={v}")
        else:
            appended.setdefault(s, []).append(f"{k}={v}")
    out = []
    for i, (text, end) in enumerate(lines):
        out.append(text + (end or (eol if i in inserts else "")))
        out.extend(line + eol for line in inserts.get(i, []))
    if appended and out and not out[-1].endswith(("\n", "\r")):
        out[-1] += eol
    for s, keys in appended.items():
        out.append(f"[{s}]{eol}")
        out.extend(k + eol for k in keys)

    data = ("﻿" if bom else "") + "".join(out)
    tmp = ini_path + ".clarity-tmp"
    with open(tmp, "wb") as f:
        f.write(data.encode("utf-8"))
    os.replace(tmp, ini_path)
