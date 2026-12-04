# Phase 145 — per-player command watcher lifecycle

## Finding

Phase 144 made each command watcher self-register on an explicit player, but two simultaneous local-player candidates still needed a defined way to stop the losing wait thread. Without cancellation, a watcher could remain suspended after another player had already acquired the shared event lock.

## Changes

- Each per-player command watcher arms `endon("ghc_campaign_owned_command_watch_cancel")` before registering/waiting.
- After successfully acquiring the shared event lock, it notifies the level coordinator with the winning player entity and event ID.
- Added `ghc_campaign_cancel_owned_player_command_watch(player)`, which sends the matching cancellation event to one explicit player entity.
- The shared event lock serializes simultaneous candidates: only one watcher can own the event at a time.

## Coordinator sequence

1. Arm a level listener for `ghc_campaign_owned_player_command_ready`.
2. Start one watcher thread for each native player, using the same event ID and command.
3. When the coordinator receives the winner and event ID, validate the event ID and winner slot.
4. Send the cancellation event to both candidate player entities. The winning thread has already returned; the losing thread exits through its `endon`.
5. Continue the mission interaction only with the notified winner and held event lock.

The listener must be armed before the watchers start, or the one-shot notification may be missed. The coordinator itself is not yet connected to any retail mission handler.

## Scope boundary

No original mission call site is migrated. The 15 generic trigger sites remain unchanged, all four critical shared interactions remain blocked, and no physical PS3 command notification has been captured. Native Campaign Player 2 remains `NOT_PROVEN`.
