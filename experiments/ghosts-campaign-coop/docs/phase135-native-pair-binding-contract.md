# Phase 135 — native Campaign local-player pair binding and invalidation audit

## Purpose

Phase 135 audits the existing GSC session binder that reuses two engine-owned split-screen player entities. It checks the binding conditions, primary/secondary identity assignment, live-pair revalidation, watcher retry/invalidation lifecycle, and cleanup behavior.

## Binding requirements

1. Native split-screen must be active.
2. Exactly two native split-screen player entities must be present.
3. Exactly one entity must be primary and one secondary.
4. The validated primary is aliased as level.player; the validated secondary is aliased as level.playengineeffects.
5. Event Lock and per-player drill state must initialize before the session-ready flag is set.
6. The live player array is re-enumerated to confirm the same two native identities remain current.
7. Eight consecutive stale-pair checks invalidate the session; the watcher retries every 250 ms.
8. Invalidation clears active event/resource locks, both drill slots and aliases. Cleanup rebuilds playerpiggyback from live engine entities.

## Run

From experiments/ghosts-campaign-coop:

~~~powershell
python tools/verify_phase135_native_pair_binding_contract.py --overwrite
~~~

The tool reads the GSC source and Phase 85, Phase 88 and Phase 134 reports, then writes:

- reports/PHASE135_NATIVE_PAIR_BINDING_PLAN.json
- reports/PHASE135_VALIDATION.json

## Result boundary

A passing result means the source-level binder follows the checked contract. It does not prove that Campaign exposes two native local players on a physical PS3. Native Campaign Player 2 remains NOT_PROVEN; the original mission handlers remain unchanged and unwired.
