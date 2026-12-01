# Phase 132 — Campaign event-lock lease lifecycle and resource-conflict matrix

## Purpose

Phase 132 validates how the reusable Campaign Event Lock API should lease the shared resources identified in Phase 125. It joins the API contract from Phase 85, the four event-owner assignments from Phase 88, the resource map from Phase 125 and the player-state ownership plan from Phase 131.

## Four leases

| Event | Mission | Handler | Resources | Shared owner |
|---:|---|---|---|---|
| 0 | Black Ice | event_player_turns_key | 4 | First valid player to acquire |
| 1 | Carrier | cut_the_rope | 5 | First valid player to acquire |
| 2 | Cornered | gun_down_trigger_internal | 0, 1, 2 | First valid player to acquire |
| 3 | Cornered | upload_virus_enter | 0, 1, 3 | First valid player to acquire |

Resources 0 and 1 are shared by Cornered events 2 and 3. These two interactions must not mutate their common resources concurrently. Events with disjoint resource sets can use separate leases.

## Lease rules

1. Acquire resources without blocking, in ascending resource-ID order.
2. Do not yield, wait or start a thread while holding any lease.
3. Release every lease before marking the event complete.
4. Completed events require an explicit reset.
5. Abort clears the active leases for the player's slot but does not mark the event complete.
6. Session invalidation clears all active leases for the invalidated slot.
7. Fail closed before the lock API is initialized and validate the native player pair on acquire/release.

## Keep mission coordinators single-shot

The Phase 88 events without an Event Lock ID remain mission-coordinator events. Do not wrap mission failure, world collapse, autosave, victory landing or shared cinematic timelines in per-player event locks.

## Run the validator

From experiments/ghosts-campaign-coop:

~~~powershell
python tools/verify_phase132_event_lock_lifecycle.py --overwrite
~~~

The validator reads Phase 85, 88, 125 and 131 reports and writes:

- reports/PHASE132_EVENT_LOCK_LIFECYCLE_PLAN.json
- reports/PHASE132_VALIDATION.json

## Integration boundary

The reusable lock API is compiled and decompile-round-trip checked, but it is not wired to the four original mission handlers. This phase does not make that integration change. Player 2 remains NOT_PROVEN, shared interactions remain 0/4, and original GSC/retail files remain unchanged.
