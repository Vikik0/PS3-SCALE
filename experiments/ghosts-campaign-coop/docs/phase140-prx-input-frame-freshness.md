# Phase 140 — PRX input-frame freshness and stale-data quarantine

## Audit finding

The PS3 adapter clears its snapshot before polling. When the global `cellPadGetInfo2` call failed, it returned an error with an empty read-error mask. The PRX refresh function updated the per-frame tracker only on a successful poll, leaving the previous frame visible through getters without a validity indication. A consumer could therefore mistake stale button state for current input.

## Changes

- A global pad-info failure now marks both controller ports invalid in the snapshot.
- The PRX refresh path advances the tracker even when the adapter reports an error. The tracker retains last-known state internally, marks the frame invalid and emits no synthetic button-release edge.
- Added `ghc_local_input_player_frame_valid(player_slot)` to the PRX exports. Its NID was verified by the pinned `nidgen` tool.
- All per-player getters now return neutral values unless that player's current frame is valid. `connected_mask` is masked by `valid_mask`, so a stale connection is not reported as a current connection.
- Added a C regression test that compiles the real `client/ps3/prx/module.c` with a controllable poll stub and tests fresh two-player data, global errors, per-port errors and recovery.
- Added that regression to the GitHub Actions C test job and the PowerShell host test runner.

## Verification

- GitHub Actions run 1856: **7/7 jobs passed**.
- Python unit tests: **795 passed**.
- C host suites: PS3 cellPad adapter mock, PRX module bridge stale-frame quarantine, local input decoder, local-player gate, Campaign interaction, event-lock model, GSC wrapper parser/loader, session-monitor model and runtime simulator all passed.
- PS3 CEX PRX bootstrap, Pad Probe v4 and DualShock Input Probe v1 builds passed.
- The development kit artifact was downloaded and independently checked: **160/160 files verified**, two GSC manifests verified, BLUS31270 / TU 01.16 / PS3 CEX.

## Scope boundary

This verifies the adapter and PRX bridge's host-observable error semantics. It does not prove that the PRX refresh function is called from a verified Campaign frame hook, that two native local clients exist in Campaign, or that Player 2 has an independent camera/HUD. Native Campaign Player 2 remains `NOT_PROVEN`; mission handlers remain unchanged and unwired.

## Next work

Continue auditing stateful native-pair observation freshness and recovery of transient Campaign ownership state. Do not install or run an unverified frame hook.
