# Phase 143 — Campaign interaction state invariants

## Finding

The C interaction model enforced ownership and active-slot checks in normal API paths, but it did not validate the complete state before each mutation or query. A corrupted completion mask or inconsistent owner/active mapping could therefore produce misleading query results or leave a state that could not be safely advanced.

## Changes

- Added `ghc_campaign_interaction_state_is_valid`.
- The validator checks that completion bits are limited to the two defined interaction spots, reserved data is zero, each owner has a matching active spot, each active spot points back to its owner, completed spots have no active owner, and no more than one interaction is active.
- Begin, finish, cancel and abort return `GHC_CAMPAIGN_INTERACTION_STATE_CORRUPT` before mutation when state validation fails.
- Owner, active-spot and completion queries fail closed on corrupt state.
- Added regression tests for invalid completion masks, owner/active mismatches, completed-but-owned spots, reserved data, no-mutation guarantees and valid transitions.

## Verification

- GitHub Actions run 1863: 7/7 jobs passed; 802 Python tests passed.
- C host regression suite: Campaign interaction invariant tests passed.
- GSC Tool compile and PS3 CEX PRX build passed.
- Development capture kit artifact 15897498514 was downloaded and independently verified: 160/160 files and both GSC manifests passed.

## Scope boundary

This hardens the C state model; it does not connect the model to retail mission handlers or prove a native second Campaign player on hardware. Player 2 remains `NOT_PROVEN`; shared mission interactions remain `0/4`; no playable PKG is claimed.
