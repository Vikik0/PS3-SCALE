# Phase 136 — session rebind transient-state cleanup and mission-progress persistence

## Purpose

A controller disconnect/reconnect must clear transient ownership without resetting mission progress. Phase 136 checks that behavior in the existing GSC Event Lock and Drill State helpers.

## Persistence rules

- Re-running Event Lock initialization while the state is already valid must preserve the 16 event completion flags.
- Aborting an event clears its resource leases, event owner and active player slot, but does not change completion.
- Clearing active events aborts both player slots without resetting mission completion.
- Only the explicit event reset helper may clear a completed event, and it refuses while an owner or active slot remains.
- Re-running Drill State initialization preserves the drill completion flags.
- Aborting a drill clears transient spot ownership and the player's active spot, but does not reset drill completion.
- Session invalidation clears transient event/resource and drill ownership for both slots, while preserving mission and drill completion.
- Rebinding initializes both APIs before setting session-ready.

## Run

From experiments/ghosts-campaign-coop:

~~~powershell
python tools/verify_phase136_rebind_progress_persistence.py --overwrite
~~~

The validator reads the GSC source plus Phase 85 and Phase 135 reports, then writes:

- reports/PHASE136_REBIND_PROGRESS_PERSISTENCE_PLAN.json
- reports/PHASE136_VALIDATION.json

## Result boundary

A passing result verifies the source-level persistence contract only. It does not prove progress survives a real Campaign controller disconnect/reconnect. That test still requires a physical PS3 session. Player 2 remains NOT_PROVEN and original mission handlers remain unwired.
