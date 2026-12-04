#!/usr/bin/env python3
"""Build a verified, offline PS2 NET/CUSTOM CONFIG data pack.

The source files are checked out at the exact webMAN-MOD commit recorded in
ps2_config_db.h. Every source file is checked against the Git blob SHA-1 and
byte count in ps2_config_index.tsv before it is copied into the pack.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import struct
import subprocess
import tempfile
from pathlib import Path

SOURCE_COMMIT = "9e2952e131d6fc7ccc717d9d224a74644328a591"
SOURCE_CONFIG_ROOT = Path("_Projects_/updater/PS2CONFIG/USRDIR/CONFIG")
HEADER = struct.Struct("<4sIIII40s")
ENTRY = struct.Struct("<8s16sII40s")
MAGIC = b"P2CB"
VERSION = 1
MAX_CONFIG_SIZE = 1024 * 1024
EXPECTED_RECORDS = 1403
EXPECTED_UNIQUE_IDS = 1385


def git_blob_sha1(data: bytes) -> str:
    header = b"blob " + str(len(data)).encode("ascii") + b"\0"
    return hashlib.sha1(header + data).hexdigest()


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp",
                                     dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def read_index(path: Path):
    records = []
    seen = set()
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw or raw.startswith("#"):
            continue
        fields = raw.split("\t")
        if len(fields) != 5:
            raise ValueError(f"{path}:{number}: expected five TSV fields")
        kind, title_id, title, size_text, expected_sha = fields
        if kind not in ("NET", "CUSTOM"):
            continue
        if not re.fullmatch(r"[A-Z0-9_.-]{1,15}", title_id):
            raise ValueError(f"{path}:{number}: invalid title ID {title_id!r}")
        if not re.fullmatch(r"[0-9a-f]{40}", expected_sha):
            raise ValueError(f"{path}:{number}: invalid Git blob SHA-1")
        size = int(size_text)
        if size <= 0 or size > MAX_CONFIG_SIZE:
            raise ValueError(f"{path}:{number}: unsafe CONFIG size {size}")
        key = (kind, title_id)
        if key in seen:
            raise ValueError(f"{path}:{number}: duplicate {kind}/{title_id}")
        seen.add(key)
        records.append((kind, title_id, title, size, expected_sha))
    records.sort(key=lambda item: (item[0], item[1]))
    if len(records) != EXPECTED_RECORDS:
        raise ValueError(f"expected {EXPECTED_RECORDS} NET/CUSTOM records, got {len(records)}")
    unique_ids = {record[1] for record in records}
    if len(unique_ids) != EXPECTED_UNIQUE_IDS:
        raise ValueError(f"expected {EXPECTED_UNIQUE_IDS} unique serials, got {len(unique_ids)}")
    return records


def verify_source_checkout(root: Path) -> None:
    if not root.is_dir():
        raise ValueError(f"PS2 CONFIG source directory does not exist: {root}")
    # Some container runners mount the checked-out sparse worktree without
    # its .git metadata. When Git metadata is present, enforce the pinned
    # commit. In either case every payload is independently checked below
    # against the pinned Git blob SHA-1 and byte count in our index.
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        return
    actual = result.stdout.strip()
    if actual != SOURCE_COMMIT:
        raise ValueError(f"wrong webMAN-MOD source commit: {actual}; expected {SOURCE_COMMIT}")


def build(args) -> None:
    root = args.source_root.resolve()
    verify_source_checkout(root)
    records = read_index(args.index.resolve())
    data_parts = []
    entries = []
    offset = 0

    for kind, title_id, title, expected_size, expected_sha in records:
        source = root / SOURCE_CONFIG_ROOT / kind / (title_id + ".CONFIG")
        if not source.is_file():
            raise ValueError(f"missing pinned CONFIG: {source}")
        payload = source.read_bytes()
        if len(payload) != expected_size:
            raise ValueError(f"{kind}/{title_id}: size {len(payload)} != {expected_size}")
        actual_sha = git_blob_sha1(payload)
        if actual_sha != expected_sha:
            raise ValueError(f"{kind}/{title_id}: Git blob SHA-1 mismatch")
        if len(payload) < 8 or payload[:4] != b"\x3d\x00\x00\x00":
            raise ValueError(f"{kind}/{title_id}: unsupported CONFIG header")
        type_bytes = kind.encode("ascii").ljust(8, b"\0")
        id_bytes = title_id.encode("ascii").ljust(16, b"\0")
        entries.append(ENTRY.pack(type_bytes, id_bytes, offset, len(payload),
                                  expected_sha.encode("ascii")))
        data_parts.append(payload)
        offset += len(payload)

    index_bytes = b"".join(entries)
    data_bytes = b"".join(data_parts)
    header = HEADER.pack(MAGIC, VERSION, len(records), len(index_bytes),
                         len(data_bytes), SOURCE_COMMIT.encode("ascii"))
    pack = header + index_bytes + data_bytes
    atomic_write(args.output, pack)

    license_source = root / "LICENSE.TXT"
    if not license_source.is_file():
        raise ValueError("upstream LICENSE.TXT is missing")
    atomic_write(args.license_output, license_source.read_bytes())

    note = (
        "PS3-SCALE offline PS2 CONFIG data pack\n"
        "Source project: https://github.com/aldostools/webMAN-MOD\n"
        f"Source commit: {SOURCE_COMMIT}\n"
        "Included source folders: CONFIG/NET and CONFIG/CUSTOM\n"
        f"Included records: {len(records)} ({len({r[1] for r in records})} unique PS2 serials)\n"
        "Each CONFIG was checked against its pinned Git blob SHA-1 and byte count.\n"
        "This data component is distributed under the GNU GPL version 3; see\n"
        "PS2CONFIGS-LICENSE.TXT. The game image is never modified.\n"
    )
    atomic_write(args.source_note_output, note.encode("utf-8"))

    print(f"PS2 CONFIG bundle: PASS ({len(records)} records, "
          f"{len({r[1] for r in records})} serials, "
          f"{len(data_bytes)} data bytes, {len(pack)} pack bytes)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--license-output", required=True, type=Path)
    parser.add_argument("--source-note-output", required=True, type=Path)
    args = parser.parse_args()
    build(args)


if __name__ == "__main__":
    main()
