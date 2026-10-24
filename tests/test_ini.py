import os
import shutil

import pytest

from clarity import ini

REAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bin", "optiscaler", "OptiScaler.ini")
needs_real = pytest.mark.skipif(not os.path.isfile(REAL), reason="bin/optiscaler not packed")


def _real(tmp_path):
    p = str(tmp_path / "OptiScaler.ini")
    shutil.copyfile(REAL, p)
    return p


def _value(path, section, key):
    cur = None
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            s = line.strip()
            if s.startswith("[") and s.endswith("]"):
                cur = s[1:-1]
            elif cur == section and "=" in s and not s.startswith(";") and s.split("=", 1)[0].strip() == key:
                return s.split("=", 1)[1].strip()
    return None


def test_wanted_values():
    assert ini.wanted("lite", True) == {
        ("FSR", "Fsr4Model"): "3", ("FSR", "Fsr4GpuSupport"): "4", ("Upscalers", "Dx12Upscaler"): "ffx",
        ("FrameGen", "Enabled"): "true", ("FrameGen", "FGInput"): "upscaler", ("FrameGen", "FGOutput"): "fsrfg"}
    assert ini.wanted("standard", False) == {
        ("FSR", "Fsr4Model"): "1", ("FSR", "Fsr4GpuSupport"): "2", ("Upscalers", "Dx12Upscaler"): "ffx",
        ("FrameGen", "Enabled"): "false", ("FrameGen", "FGInput"): "auto", ("FrameGen", "FGOutput"): "auto"}
    assert ini.wanted("auto", False)[("FSR", "Fsr4Model")] == "auto"
    with pytest.raises(ValueError):
        ini.wanted("ultra", False)


@needs_real
def test_lite_frame_gen_on_values(tmp_path):
    p = _real(tmp_path)
    ini.apply_choices(p, "lite", True)
    for (section, key), value in ini.wanted("lite", True).items():
        assert _value(p, section, key) == value, (section, key)


@needs_real
def test_only_owned_lines_change(tmp_path):
    p = _real(tmp_path)
    before = open(p, "rb").read().split(b"\n")
    ini.apply_choices(p, "standard", False)
    after = open(p, "rb").read().split(b"\n")
    assert len(before) == len(after)
    changed = [a.split(b"=")[0].strip() for b, a in zip(before, after) if a != b]
    assert sorted(changed) == [b"Dx12Upscaler", b"Enabled", b"Fsr4GpuSupport", b"Fsr4Model"]


@needs_real
def test_auto_restores_auto(tmp_path):
    p = _real(tmp_path)
    original = open(p, "rb").read().split(b"\n")
    ini.apply_choices(p, "lite", True)
    ini.apply_choices(p, "auto", False)
    after = open(p, "rb").read().split(b"\n")
    changed = [a for b, a in zip(original, after) if a != b]
    assert [c.strip() for c in changed] == [b"Enabled=false"]


def test_bom_and_crlf_kept(tmp_path):
    p = tmp_path / "OptiScaler.ini"
    p.write_bytes("﻿[FSR]\r\nFsr4Model=auto\r\n; note\r\n".encode("utf-8"))
    ini.apply_choices(str(p), "lite", False)
    data = p.read_bytes()
    assert data.startswith(b"\xef\xbb\xbf[FSR]\r\n")
    assert b"\r\nFsr4Model=3\r\n" in data
    assert b"\n" not in data.replace(b"\r\n", b"")
    assert b"; note\r\n" in data


def test_missing_key_and_section(tmp_path):
    p = tmp_path / "OptiScaler.ini"
    p.write_bytes(b"[FSR]\nFsr4Model=auto\n[Upscalers]\nDx12Upscaler=auto\n")
    ini.apply_choices(str(p), "lite", True)
    assert _value(str(p), "FSR", "Fsr4GpuSupport") == "4"
    assert _value(str(p), "FrameGen", "Enabled") == "true"
    assert _value(str(p), "FrameGen", "FGOutput") == "fsrfg"
    text = p.read_text()
    assert text.index("Fsr4GpuSupport=4") < text.index("[Upscalers]")


def test_same_key_in_other_section_untouched(tmp_path):
    p = tmp_path / "OptiScaler.ini"
    p.write_bytes(b"[Log]\nEnabled=auto\n[FrameGen]\nEnabled = auto\n")
    ini.apply_choices(str(p), "auto", True)
    assert _value(str(p), "Log", "Enabled") == "auto"
    assert b"Enabled = true" in p.read_bytes()


def test_commented_key_not_edited(tmp_path):
    p = tmp_path / "OptiScaler.ini"
    p.write_bytes(b"[FSR]\n; Fsr4Model=auto is the default\nFsr4Model=auto\n")
    ini.apply_choices(str(p), "lite", False)
    assert b"; Fsr4Model=auto is the default\nFsr4Model=3\n" in p.read_bytes()
