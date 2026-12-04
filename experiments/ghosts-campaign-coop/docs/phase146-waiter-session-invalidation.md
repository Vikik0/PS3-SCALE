# Phase 146 — cancellation on Campaign session/player invalidation

## Finding

The Phase 145 command watcher could be cancelled explicitly, but a trigger or command thread suspended in `waittill` could remain alive if the native Campaign pair was invalidated, or if a command-watching player died/disconnected before producing the command.

## Changes

- `ghc_campaign_invalidate_local_session` now emits `ghc_campaign_session_invalidated` before clearing locks, aliases and readiness.
- Entity-trigger waits arm `level endon("ghc_campaign_session_invalidated")` before suspending.
- Player-command waits arm the same level endon plus player-scoped `disconnect`, `death` and explicit watcher-cancel endons before registration/wait.
- The existing post-wait native-pair and player-slot checks remain in place.

## Scope boundary

These endons cancel suspended waiters only. If a winner has already acquired the mission lock and subsequently dies, the mission coordinator must still call the abort/release path. No retail mission coordinator or call site is wired yet; all four critical shared interactions remain blocked. No physical PS3 disconnect/death notify capture has been received.
