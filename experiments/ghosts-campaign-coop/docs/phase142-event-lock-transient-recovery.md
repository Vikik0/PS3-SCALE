# Phase 142 — Campaign event-lock transient-state recovery

## Finding

The shared Campaign event lock deliberately fails closed when its internal arrays are corrupt. That protects mission state from accidental resets, but transient-only corruption (owner/active/resource leases) could permanently prevent a later native-pair rebind even when the durable completion table was still valid. `clear_active` also returned immediately on any invalid lock state.

## Recovery contract

1. Validate the durable completion table first: exactly 16 defined entries, each exactly numeric 0 or 1.
2. If the completion table is valid, rebuild only event owner (16), active slot (2), resource owner (6) and resource event (6) arrays.
3. Never assign, replace or clear the completion table during transient recovery.
4. If the completion table is missing or malformed, fail closed; do not silently invent progress.
5. Initialization creates a fresh completion table only when no table exists. Existing valid history is preserved.
6. `clear_active` invokes guarded recovery when transient state is invalid; otherwise it uses the existing abort path.

## Verification

Added `tools/verify_phase142_event_lock_recovery.py` and mutation tests. Phase 135/136 source-bound plans and the GSC manifest have their source hash refreshed. Pinned GSC Tool compilation, bytecode hash pinning, PRX build and capture-kit integrity remain CI gates.

## Scope boundary

This is source-level state recovery only. It does not prove live Campaign mission progress persistence, native Player 2, independent camera/HUD, or working mission call sites. Original retail mission handlers remain unchanged and unwired. Player 2 remains `NOT_PROVEN`.
