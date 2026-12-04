#!/usr/bin/env python3
import hashlib
import struct
import sys
from pathlib import Path

HEADER = struct.Struct("<4sIIII40s")
ENTRY = struct.Struct("<8s16sII40s")
MAGIC = b"P2CB"
VERSION = 1
SOURCE_COMMIT = "9e2952e131d6fc7ccc717d9d224a74644328a591"


def git_blob_sha1(data):
    return hashlib.sha1(
        b"blob " + str(len(data)).encode("ascii") + b"\0" + data
    ).hexdigest()


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: test_ps2_config_bundle.py PACK INDEX")
    pack_path = Path(sys.argv[1])
    index_path = Path(sys.argv[2])
    blob = pack_path.read_bytes()
    if len(blob) < HEADER.size:
        raise AssertionError("bundle header is truncated")

    magic, version, count, index_size, data_size, source_commit = HEADER.unpack_from(blob)
    assert magic == MAGIC
    assert version == VERSION
    assert source_commit.decode("ascii") == SOURCE_COMMIT
    assert count == 1403
    assert index_size == count * ENTRY.size
    assert HEADER.size + index_size + data_size == len(blob)

    rows = {}
    for line in index_path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        fields = line.split("\t")
        if fields[0] in ("NET", "CUSTOM"):
            kind, title_id, _title, size, sha1 = fields
            rows[(kind, title_id)] = (int(size), sha1)

    assert len(rows) == count
    data_base = HEADER.size + index_size
    expected_offset = 0
    seen = set()
    previous = None

    for i in range(count):
        entry = ENTRY.unpack_from(blob, HEADER.size + i * ENTRY.size)
        type_raw, id_raw, offset, size, sha_raw = entry
        kind = type_raw.split(b"\0", 1)[0].decode("ascii")
        title_id = id_raw.split(b"\0", 1)[0].decode("ascii")
        sha1 = sha_raw.decode("ascii")
        key = (kind, title_id)
        assert kind in ("NET", "CUSTOM")
        assert key not in seen
        seen.add(key)
        assert previous is None or previous < key
        previous = key
        assert key in rows
        assert (size, sha1) == rows[key]
        assert size > 0 and offset == expected_offset
        payload = blob[data_base + offset:data_base + offset + size]
        assert len(payload) == size
        assert payload[:4] == b"\x3d\x00\x00\x00"
        assert git_blob_sha1(payload) == sha1
        expected_offset += size

    assert expected_offset == data_size
    assert len({title_id for _kind, title_id in seen}) == 1385
    print(f"PS3 SCALE offline PS2 CONFIG bundle integrity: PASS ({count} records, {data_size} bytes)")


if __name__ == "__main__":
    main()
