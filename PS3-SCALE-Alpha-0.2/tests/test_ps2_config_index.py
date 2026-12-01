#!/usr/bin/env python3
import re
import sys
from collections import Counter
from pathlib import Path

index = Path(sys.argv[1] if len(sys.argv) > 1 else
             Path(__file__).resolve().parents[1] / "data" / "ps2_config_index.tsv")
text = index.read_text(encoding="utf-8")
assert "9e2952e131d6fc7ccc717d9d224a74644328a591" in text.splitlines()[1]

counts = Counter()
config_ids = set()
for line in text.splitlines():
    if not line or line.startswith("#"):
        continue
    fields = line.split("\t")
    kind = fields[0]
    counts[kind] += 1
    if kind in ("NET", "CUSTOM"):
        assert len(fields) == 5, line
        title_id, size, sha1 = fields[1], int(fields[3]), fields[4]
        assert (kind, title_id) not in config_ids, title_id
        config_ids.add((kind, title_id))
        assert 0 < size <= 1024 * 1024, line
        assert re.fullmatch(r"[0-9a-f]{40}", sha1), line
    else:
        assert len(fields) == 3, line

assert counts["NET"] == 131, counts
assert counts["CUSTOM"] == 1275, counts
assert counts["CUSTOM"] == 1275, counts
assert counts["ENC"] == 2123, counts
print("PS3 SCALE PS2 config index integrity tests: PASS")
