#!/usr/bin/env python3
"""Keep the native lobby's strict health contract aligned with the deployed API."""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
contract = (root / "include/online_contract.h").read_text(encoding="utf-8")
health = (root.parent / "api/health.js").read_text(encoding="utf-8")
online = (root / "source/online.c").read_text(encoding="utf-8")

version = re.search(r'#define CB_ONLINE_API_VERSION "([^"]+)"', contract)
assert version, "Native API version constant is missing"
assert re.search(r'version:\s*"([^"]+)"', health).group(1) == version.group(1), (
    "Native package API version must match api/health.js"
)
for macro, field in (
    ("CB_ONLINE_STARTED_DISC_RETRY_CONTRACT", "startedMatchDiscRetry"),
    ("CB_ONLINE_GAMEPLAY_TRANSPORT", "gameplayTransport"),
):
    value = re.search(rf'#define {macro} "([^"]+)"', contract)
    assert value, f"{macro} is missing"
    assert re.search(rf'{field}:\s*"([^"]+)"', health).group(1) == value.group(1), (
        f"Native {field} contract must match api/health.js"
    )
assert "cb_online_health_contract_valid(response, error, error_size)" in online
assert "CB_ONLINE_EXPECTED_MAX_PLAYERS 4" in contract
assert "psnRequired: false" in health
print("Native and web lobby health contracts match.")
