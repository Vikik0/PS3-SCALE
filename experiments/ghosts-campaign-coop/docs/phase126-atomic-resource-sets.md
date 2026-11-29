# Phase 126 — atomic shared-resource sets

## Why this phase exists

Phase 125 introduced one-resource-at-a-time leases. That protects shared globals, but a mission handler that needs several resources can temporarily acquire part of its set before discovering that another resource is busy. The caller then has to roll back every partial lease correctly.

## Change

Added two batch APIs to the GSC session bridge:

- `ghc_campaign_event_lock_resource_set_acquire(player, event_id, resource_ids)`
- `ghc_campaign_event_lock_resource_set_release(player, event_id, resource_ids)`

Both require a non-empty array of 1–6 valid resource IDs in strictly ascending order, with no duplicates.

Acquire performs a complete validation pass first: current native pair, event ownership, event/resource permissions, ordering, and availability of every requested resource. It assigns owners only in a second pass. If one resource is busy, the whole request fails and no new lease is created.

Release similarly verifies every requested resource belongs to the same player/event before clearing any entry. A mismatched owner leaves the entire set untouched.

The APIs are non-blocking and do not yield. Resource sets remain short critical sections; callers must release them before waits, threads, or event completion. Existing single-resource APIs remain available.

## Host-model coverage

The C model mirrors the GSC batch contract. Tests cover:
- Cross-player conflict with no partial acquisition
- Successful acquisition after the conflicting owner releases
- Unsorted and duplicate IDs
- Atomic release when one requested lease is not owned
- Empty, oversized, and null input arrays

## Boundaries

No original mission handler is migrated in this phase. The new APIs are ready for those call sites once the exact extracted handler source is available. This phase does not require another PS3 dump and does not prove native Campaign Player 2.
