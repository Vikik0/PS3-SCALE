#!/usr/bin/env python3
"""Keep the native lobby's strict health contract aligned with the deployed API."""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
contract = (root / "include/online_contract.h").read_text(encoding="utf-8")
health = (root.parent / "api/health.js").read_text(encoding="utf-8")
online = (root / "source/online.c").read_text(encoding="utf-8")
frontend = (root.parent / "index.html").read_text(encoding="utf-8")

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
assert 'roomNamespace: process.env.VERCEL_ENV === "preview" ? "preview-isolated" : "default"' in health
assert 'CB_ONLINE_ROOM_NAMESPACE "preview-isolated"' in contract
for field, value in (
    ("version", version.group(1)),
    ("startedMatchDiscRetry", re.search(r'#define CB_ONLINE_STARTED_DISC_RETRY_CONTRACT "([^"]+)"', contract).group(1)),
    ("gameplayTransport", re.search(r'#define CB_ONLINE_GAMEPLAY_TRANSPORT "([^"]+)"', contract).group(1)),
    ("roomNamespace", re.search(r'#define CB_ONLINE_ROOM_NAMESPACE "([^"]+)"', contract).group(1)),
):
    assert f'{field}:"{value}"' in frontend, f"Browser {field} contract must match the native package"
assert "psnRequired:false" in frontend
assert "maxPlayersPerRoom:4" in frontend
print("Native, browser and web API health contracts match.")
