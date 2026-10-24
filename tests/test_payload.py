"""The packed OptiScaler files (bin/optiscaler, made by tools/pack-optiscaler.ps1). Skipped until packed."""
import os

import pytest

PAYLOAD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bin", "optiscaler")
pytestmark = pytest.mark.skipif(not os.path.isdir(PAYLOAD), reason="bin/optiscaler not packed")


def test_payload_entries():
    for name in ("OptiScaler.dll", "OptiScaler.ini", "OptiScaler", "Licenses", "BUILD.txt"):
        assert os.path.exists(os.path.join(PAYLOAD, name)), name
    assert os.path.isfile(os.path.join(PAYLOAD, "OptiScaler", "amd_fidelityfx_upscaler_dx12.dll"))
    assert os.path.isfile(os.path.join(PAYLOAD, "OptiScaler", "libxess.dll"))


def test_no_scripts_in_payload():
    for root, _dirs, files in os.walk(PAYLOAD):
        for f in files:
            assert not f.lower().endswith((".bat", ".sh")), os.path.join(root, f)


def test_build_txt():
    with open(os.path.join(PAYLOAD, "BUILD.txt"), encoding="utf-8") as f:
        lines = f.read().splitlines()
    assert lines[0] == "OptiScaler_v10.0.0-pre_20261022.7z"
    assert len(lines[1]) == 64
    assert lines[2] == "OptiScaler_v10.0.0-dev1_20261022"
