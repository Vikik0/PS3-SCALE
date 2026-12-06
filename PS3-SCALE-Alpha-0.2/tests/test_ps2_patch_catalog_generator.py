#!/usr/bin/env python3
import importlib.util
import re
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "generate_ps2_patch_catalog.py"
FIXTURES = ROOT / "tests" / "fixtures" / "pcsx2_patches"

spec = importlib.util.spec_from_file_location("ps2_patch_generator", SCRIPT)
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)

with tempfile.TemporaryDirectory(prefix="ps3scale-pnach-test-") as temp:
    output = Path(temp) / "generated.inc"
    summary = module.generate(FIXTURES, output, module.PINNED_COMMIT)
    generated = output.read_text(encoding="utf-8")

assert summary["files_seen"] == 5
assert summary["generated_entries"] == 4
assert summary["counts"] == {"FPS": 1, "WIDESCREEN": 1, "480P": 1, "NO_INTERLACING": 1}

# Generated records must use the same strict key order as the runtime binary search.
entry_pattern = re.compile(
    r'^\s*\{"([^"]+)", 0x([0-9A-F]{8})u, '
    r'"(?:\\.|[^"\\])*", "(?:\\.|[^"\\])*", '
    r'(PS3SCALE_PS2_PATCH_[A-Z0-9_]+),',
    re.MULTILINE,
)
kind_order = {
    "PS3SCALE_PS2_PATCH_FPS": 1,
    "PS3SCALE_PS2_PATCH_WIDESCREEN": 2,
    "PS3SCALE_PS2_PATCH_480P": 3,
    "PS3SCALE_PS2_PATCH_NO_INTERLACING": 4,
}
keys = [
    (serial, int(elf_hash, 16), kind_order[kind])
    for serial, elf_hash, kind in entry_pattern.findall(generated)
]
assert len(keys) == summary["generated_entries"]
assert keys == sorted(keys)
assert len(set(keys)) == len(keys)

# Canonical serials, exact CRCs, source pinning, and direct-word data survive.
assert '"SLUS_213.76"' in generated
assert '"SLUS_203.60"' in generated
assert "0x5C891FF1u" in generated
assert module.PINNED_COMMIT in generated
assert "00123450" in generated
assert "0018B6B8" in generated
assert "0018B2D8" not in generated
assert "001C5B10" not in generated
assert "001FD47C" not in generated
assert "003BE7A4" in generated
assert "00123460" in generated
assert "00123470" not in generated  # Unknown patch=2 invalidates the full section.

# Extended/conditional patches and unrelated overlay patches are not exported.
assert "SLUS_218.13" not in generated
assert "SLUS_205.52" not in generated
assert "203CA748" not in generated
assert "003CD06E" not in generated
assert "203BE83C" not in generated

print("PS2 PCSX2 patch catalogue generator tests: PASS")
