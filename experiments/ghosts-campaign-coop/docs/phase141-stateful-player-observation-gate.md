# Phase 141 — stateful native-player observation freshness gate

## Purpose

The existing `ghc_local_player_gate_validate` checks one pair of observations. It verifies both players share the same engine observation frame, each input frame matches it, and the native IDs and state/context addresses are distinct. A single snapshot can still be stale or replayed if a future adapter submits the same otherwise-valid observation repeatedly.

## Implementation

Added `GhcLocalPlayerGateTracker` and two functions to `local_player_gate.h/.c`:

- `ghc_local_player_gate_tracker_reset` clears the accepted identity/frame baseline.
- `ghc_local_player_gate_tracker_update` first runs the existing pure readiness gate, then enforces freshness and identity continuity.

The tracker:
- accepts the first valid two-player observation;
- accepts only a strictly newer shared engine frame;
- rejects duplicate frames and backward/ambiguous frame movement;
- handles unsigned 32-bit frame counter wraparound;
- pins controller port, primary/secondary identity, role, client ID, entity ID, local-client number, gclient/gentity/player-state addresses, input-command address, view context and HUD context for both players;
- marks the tracker poisoned if a new otherwise-valid pair replaces either native identity, requiring an explicit reset;
- allows recovery after a temporary invalid input frame or stale observation without silently advancing the baseline.

The tracker does not read process memory. Its inputs must come from a future verified runtime observation adapter; no hook address or fabricated observation source is added.

## Tests

Added C tests for:
1. initial acceptance and increasing frames;
2. duplicate-frame rejection without baseline advancement;
3. backward-frame rejection and recovery on a later frame;
4. UINT32 wraparound;
5. native identity replacement and explicit reset;
6. temporary invalid observations without permanent poisoning;
7. null-argument fail-closed behavior.

The existing `protocol-header` CI job compiles and runs `tests/local_player_gate_test.c`; the PS3 PRX Makefile already compiles `local_player_gate.c`.

## Result boundary

This is a source-level/state-machine safeguard. It does not prove that Campaign exposes two native local players, that controller 1 is routed to a second local client, or that Player 2 has independent camera/HUD. Native Campaign Player 2 remains `NOT_PROVEN`; mission handlers remain unchanged and unwired.
