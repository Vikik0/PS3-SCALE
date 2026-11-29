# Phase 125 — shared mission resource lease arbitration

## Problem found

The Phase 90 dependency graph identifies two Cornered interactions that touch overlapping global state:

- Event 2, weapon hide: `ammoCounterHide`, `level.allow_fire`, and `aim_aimAssistRangeScale`.
- Event 3, virus upload: `ammoCounterHide`, `level.allow_fire`, and the upload device/animation/DOF/phone state.

The existing Event Lock is exclusive per event ID and per player slot. That permits Player 0 to own Event 2 while Player 1 owns Event 3. Their event IDs differ, but two global resources are shared. A lock per event alone therefore does not protect those short shared-state write sections.

## Change

Added six explicit resource IDs:

| ID | Resource | Event IDs |
|---:|---|---|
| 0 | Cornered `ammoCounterHide` | 2, 3 |
| 1 | Cornered `level.allow_fire` | 2, 3 |
| 2 | Cornered weapon-hide bundle: hidden-weapon flag, global `gun_down_trigger` flag, and `aim_aimAssistRangeScale` | 2 |
| 3 | Cornered upload bundle: device, animation arrays, dynamic DOF, shadow-phone state, and global upload flags | 3 |
| 4 | Black Ice flare-stack timeline | 0 |
| 5 | Carrier rope animation/hint state | 1 |

The bridge now exposes:

- `ghc_campaign_event_lock_resource_acquire(player, event_id, resource_id)`
- `ghc_campaign_event_lock_resource_release(player, event_id, resource_id)`

Resource leases are non-blocking and require the player to own the corresponding event lock. Acquire resource IDs in ascending order to prevent lock inversion. The critical section must not yield, wait, or start a thread while a lease is held. Event completion is rejected until all leases for that event have been released.

Abort and stale-session invalidation clear every resource lease owned by the affected player slot. Resource owner/event arrays are part of the event-lock invariant checker.

## Host model and tests

The C host model mirrors the GSC resource map, lease ownership, ascending acquisition order, release-before-completion rule, abort cleanup, stale-session cleanup, and orphan-lease rejection.

Regression coverage includes the key cross-player case: Player 0 owns Event 2 while Player 1 owns Event 3. Both may hold their distinct event locks, but only one can lease `ammoCounterHide` or `level.allow_fire` at a time. Their non-overlapping resources remain independently leaseable.

## Boundaries

This is a bridge-level coordination primitive and host-model verification. No original mission GSC handler is migrated; the resource APIs are not yet called by the four original interactions. No new PS3 capture or dump is required for this static phase.

Native Campaign Player 2 remains **NOT_PROVEN**. Shared interactions remain **0/4 ready**. No retail EBOOT, SELF, FastFile, or original mission handler was modified.
