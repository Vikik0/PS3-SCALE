# Phase 127 — mission event resource-profile parity gate

## Purpose

Phase 126 added atomic resource-set acquisition and release. Before those APIs are used by mission handlers, the canonical resource map, the live GSC bridge and the portable C host model must agree exactly.

This phase adds a repeatable static parity gate. It does not migrate mission handlers or claim that Player 2 exists.

## What the validator checks

- All six resource IDs are present exactly once.
- The four shared interactions map to event IDs 0–3 with sorted, unique resource sets.
- The GSC event-allows-resource mapping matches PHASE125_SHARED_RESOURCE_MAP.json.
- The C host model event-allows-resource mapping matches the same canonical map.
- The GSC and C resource counts match the six-resource map.
- Atomic acquire validates every resource before assigning ownership.
- Atomic release validates every owner before clearing any resource.
- Resource-set critical sections do not wait, yield or start threads.
- The only cross-event resource conflict remains Cornered Event 2 versus Event 3 on resources 0 and 1.
- Phase 126's runtime boundary remains explicit: no physical PS3 proof, Player 2 NOT_PROVEN and shared interactions 0/4.

## Run

From experiments/ghosts-campaign-coop:

~~~bash
python tools/verify_phase127_resource_profile_parity.py \
  --output reports/PHASE127_VALIDATION.json
python -m unittest discover -s tests -p 'test_phase127_resource_profile_parity.py' -v
~~~

The validator is also covered by the repository's normal unittest discover CI job.

## Result and limits

A passing result means the canonical map, GSC source and C host model have matching static resource permissions and preserve the atomic/non-yielding contract. It is not evidence that the GSC bridge was injected, that a native Campaign Local Client 1 exists, or that any of the four original interactions works in the game.

No original mission handler, retail EBOOT, SELF or FastFile is modified in this phase. No physical PS3 test is claimed.

## Next gate

Mission migration still requires the exact source for each original handler and a verified two-player Campaign runtime. Once those are available, migrate one interaction at a time, compile and round-trip the changed GSC, and retain a separate runtime test for the real player activator and shared-state behavior.
