# Phase 134 — GSC event/resource allowlist and lock-state table audit

## Purpose

Phase 134 verifies that the resource allowlist implemented in ghc_campaign_local_session.gsc matches the Phase 125 resource map and Phase 132 lease plan. It also checks the actual lock-state array sizes, initialization loops, abort cleanup and fail-closed behavior of the active-resource query.

## Canonical event/resource table

| Event | Mission | Resource IDs |
|---:|---|---|
| 0 | Black Ice | 4 |
| 1 | Carrier | 5 |
| 2 | Cornered weapon-hide | 0, 1, 2 |
| 3 | Cornered upload | 0, 1, 3 |

Resource membership:

| Resource | Event IDs |
|---:|---|
| 0 | 2, 3 |
| 1 | 2, 3 |
| 2 | 2 |
| 3 | 3 |
| 4 | 0 |
| 5 | 1 |

## State table contract

- Event owner: 16 entries.
- Player active-event: 2 entries.
- Event completion: 16 entries.
- Resource owner: 6 entries.
- Resource event: 6 entries.

The initializer must fill all slots before setting the initialized flag. The state validator must reject unexpected array sizes and inconsistent resource ownership. Abort cleanup must clear both the resource owner and resource event fields for every resource owned by the player slot.

## Run

From experiments/ghosts-campaign-coop:

~~~powershell
python tools/verify_phase134_resource_table_implementation.py --overwrite
~~~

The validator reads the GSC helper source and Phase 85, 125 and 132 reports, then writes:

- reports/PHASE134_RESOURCE_TABLE_IMPLEMENTATION_PLAN.json
- reports/PHASE134_VALIDATION.json

## Result boundary

A passing result proves that the checked-in resource table and lock-state implementation match the static resource contract. It does not prove runtime behavior on a physical PS3. Original mission handlers remain unwired, and native Campaign Player 2 remains NOT_PROVEN.
