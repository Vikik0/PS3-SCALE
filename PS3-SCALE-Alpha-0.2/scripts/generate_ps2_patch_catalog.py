#!/usr/bin/env python3
"""Generate a conservative PS2 netemu patch catalogue from PCSX2 .pnach files.

Only unconditional patch=1,EE,<address>,word,<value> entries in explicitly
recognized 60 FPS, 16:9 widescreen, 480p/video-mode, or No-Interlacing sections
are exported. No-Interlacing entries are EE-only experiments: PCSX2's
gsinterlacemode setting is not translated to netemu. Extended, byte/short,
conditional, unaligned, data-segment, duplicate-address, and over-32-write
sections are rejected as a whole.

The PS3 runtime still verifies the exact boot-ELF CRC, executable PT_LOAD
mapping, current original opcode, and netemu hardware before offering a patch.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Optional

PINNED_COMMIT = "835dc05900b9d2360eaccda5f7d75e94ed1241a3"
MAX_PATCH_WORDS = 32
MAX_EE_ADDRESS = 0x10000000

# Keep generated C records in the same key order used by runtime binary search.
PATCH_KIND_ORDER = {
    "PS3SCALE_PS2_PATCH_FPS": 1,
    "PS3SCALE_PS2_PATCH_WIDESCREEN": 2,
    "PS3SCALE_PS2_PATCH_480P": 3,
    "PS3SCALE_PS2_PATCH_NO_INTERLACING": 4,
}

PATCH_FILE_RE = re.compile(
    r"^([A-Z0-9]{4})-(\d{5})_([0-9A-Fa-f]{8})\.pnach$", re.IGNORECASE
)
PATCH_LINE_RE = re.compile(
    r"^\s*patch\s*=\s*([01])\s*,\s*EE\s*,\s*(?:0x)?([0-9A-Fa-f]{1,8})"
    r"\s*,\s*([A-Za-z0-9_]+)\s*,\s*(?:0x)?([0-9A-Fa-f]{1,8})\s*$",
    re.IGNORECASE,
)


def canonical_serial(prefix: str, digits: str) -> str:
    return f"{prefix.upper()}_{digits[:3]}.{digits[3:]}"


def c_string(value: str) -> str:
    """Return a safe UTF-8 C string literal."""
    value = "".join(
        " " if ord(character) < 32 or ord(character) == 127 else character
        for character in value
    )
    value = value.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + value + '"'


def section_kind(section: str, description: str) -> Optional[str]:
    section_l = section.strip().lower()
    desc_l = description.lower()

    if "no-interlacing" in section_l or "no interlacing" in section_l:
        return "PS3SCALE_PS2_PATCH_NO_INTERLACING"
    if "60 fps" in section_l or section_l in {"60fps", "fps 60"}:
        return "PS3SCALE_PS2_PATCH_FPS"
    if "widescreen" in section_l and ("16:9" in section_l or "16: 9" in section_l):
        return "PS3SCALE_PS2_PATCH_WIDESCREEN"
    if "480p" in section_l or (
        "video mode" in section_l and
        ("480p" in desc_l or "480 p" in desc_l or "progressive 480" in desc_l)
    ):
        return "PS3SCALE_PS2_PATCH_480P"
    return None


def parse_pnach(path: Path) -> list[dict]:
    match = PATCH_FILE_RE.match(path.name)
    if not match:
        return []

    serial = canonical_serial(match.group(1), match.group(2))
    elf_hash = int(match.group(3), 16)
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []

    game_title = path.stem
    for line in lines:
        if line.strip().lower().startswith("gametitle="):
            game_title = line.split("=", 1)[1].strip() or game_title
            break

    sections: list[dict] = []
    section_name: Optional[str] = None
    description = ""
    words: list[tuple[int, int]] = []
    section_text: list[str] = []
    unsupported = False

    def finish_section() -> None:
        nonlocal section_name, description, words, section_text, unsupported
        if section_name is None:
            return
        kind = section_kind(section_name, description)
        risk_note = re.search(
            r"\b(overclock|ee\s*cycle|cycle\s*rate|soft[\s-]?lock)\b",
            "\n".join(section_text), re.IGNORECASE,
        )
        if kind == "PS3SCALE_PS2_PATCH_FPS" and risk_note:
            unsupported = True
        if kind and words and not unsupported and len(words) <= MAX_PATCH_WORDS:
            addresses = [address for address, _ in words]
            if len(set(addresses)) == len(addresses):
                sections.append({
                    "serial": serial,
                    "elf_hash": elf_hash,
                    "title": game_title[:160],
                    "source_file": path.name,
                    "kind": kind,
                    "words": list(words),
                })
        section_name = None
        description = ""
        words = []
        section_text = []
        unsupported = False

    for raw_line in lines:
        stripped = raw_line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            finish_section()
            section_name = stripped[1:-1].strip()
            section_text = [stripped]
            continue
        if section_name is None:
            continue
        section_text.append(raw_line)

        line = raw_line.split("//", 1)[0].split("#", 1)[0].strip()
        if not line:
            continue
        if line.lower().startswith("description="):
            description = line.split("=", 1)[1].strip()
            continue
        if not line.lower().startswith("patch"):
            continue

        if not line.lower().startswith("patch="):
            unsupported = True
            continue
        parsed = PATCH_LINE_RE.match(line)
        if not parsed:
            # Any patch command we cannot parse and prove safe invalidates
            # the whole section, including unknown enabled/mode values.
            # Silently dropping one line could change the patch's meaning.
            if re.match(r"^\s*patch\s*=", line, re.IGNORECASE):
                unsupported = True
            continue

        enabled = parsed.group(1)
        if enabled == "0":
            continue
        address = int(parsed.group(2), 16)
        patch_type = parsed.group(3).lower()
        replacement = int(parsed.group(4), 16)

        if (
            patch_type != "word"
            or address == 0
            or address >= MAX_EE_ADDRESS
            or (address & 3) != 0
        ):
            unsupported = True
            continue
        words.append((address, replacement))
        if len(words) > MAX_PATCH_WORDS:
            unsupported = True

    finish_section()
    return sections


def generate(patches_dir: Path, output: Path, commit: str) -> dict:
    candidates: list[dict] = []
    files_seen = 0
    for path in sorted(patches_dir.rglob("*.pnach")):
        files_seen += 1
        candidates.extend(parse_pnach(path))

    # One record per exact serial + ELF CRC + patch kind. Ambiguous duplicate
    # source sections are excluded rather than selected by filesystem order.
    grouped: dict[tuple[str, int, str], dict] = {}
    ambiguous: set[tuple[str, int, str]] = set()
    for candidate in candidates:
        key = (
            candidate["serial"],
            candidate["elf_hash"],
            candidate["kind"],
        )
        if key in grouped:
            ambiguous.add(key)
        else:
            grouped[key] = candidate
    for key in ambiguous:
        grouped.pop(key, None)

    ordered = sorted(
        grouped.values(),
        key=lambda item: (
            item["serial"],
            item["elf_hash"],
            PATCH_KIND_ORDER[item["kind"]],
        ),
    )

    lines = [
        "/* Generated file. Do not edit by hand.",
        f" * Source: PCSX2/pcsx2_patches @ {commit}",
        " * Only unconditional EE word patches from supported sections are included.",
        " * Records are sorted by serial, ELF hash, then patch kind for binary lookup.",
        " * The runtime must still validate exact ELF identity and original opcodes.",
        " */",
        f"#define PS3SCALE_PS2_GENERATED_PATCH_COUNT {len(ordered)}u",
        "",
    ]

    for index, candidate in enumerate(ordered):
        lines.append(
            f"static const ps3scale_ps2_patch_word_t "
            f"g_ps2scale_generated_words_{index:05d}[] = {{"
        )
        for address, replacement in candidate["words"]:
            lines.append(
                f"    {{0x{address:08X}u, 0x{replacement:08X}u}},"
            )
        lines.extend(["};", ""])

    if ordered:
        lines.append(
            "static const ps3scale_ps2_game_patch_t g_generated_patches[] = {"
        )
        for index, candidate in enumerate(ordered):
            url = (
                "https://github.com/PCSX2/pcsx2_patches/blob/"
                f"{commit}/patches/{candidate['source_file']}"
            )
            lines.append(
                "    {"
                f"{c_string(candidate['serial'])}, "
                f"0x{candidate['elf_hash']:08X}u, "
                f"{c_string(candidate['title'])}, "
                f"{c_string(url)}, "
                f"{candidate['kind']}, "
                f"g_ps2scale_generated_words_{index:05d}, "
                f"{len(candidate['words'])}u"
                "},"
            )
        lines.append("};")
    else:
        lines.append(
            "static const ps3scale_ps2_game_patch_t g_generated_patches[1] = {{0}};"
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    temporary.replace(output)

    counts = {
        "FPS": sum(x["kind"] == "PS3SCALE_PS2_PATCH_FPS" for x in ordered),
        "WIDESCREEN": sum(x["kind"] == "PS3SCALE_PS2_PATCH_WIDESCREEN" for x in ordered),
        "480P": sum(x["kind"] == "PS3SCALE_PS2_PATCH_480P" for x in ordered),
        "NO_INTERLACING": sum(
            x["kind"] == "PS3SCALE_PS2_PATCH_NO_INTERLACING" for x in ordered
        ),
    }
    return {
        "source_commit": commit,
        "files_seen": files_seen,
        "generated_entries": len(ordered),
        "total_patch_words": sum(len(item["words"]) for item in ordered),
        "output_bytes": output.stat().st_size,
        "counts": counts,
        "ambiguous_entries_skipped": len(ambiguous),
        "output": str(output),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--patches-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--commit", default=PINNED_COMMIT)
    args = parser.parse_args()

    if not args.patches_dir.is_dir():
        parser.error(f"patches directory does not exist: {args.patches_dir}")
    if not re.fullmatch(r"[0-9a-fA-F]{40}", args.commit):
        parser.error("commit must be a full 40-character Git SHA")

    summary = generate(args.patches_dir, args.output, args.commit.lower())
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
