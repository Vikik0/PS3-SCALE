# Phase 144 — runtime Campaign trigger adapter hardening

## Finding

The Campaign bridge already contained entity-trigger and per-player command wait primitives. The audit found two API weaknesses: the entity-trigger adapter checked the activator after wait but not whether the trigger entity still existed, and the player-command adapter relied on each caller to register `notifyonplayercommand` correctly before entering the wait. The release wrapper also relied entirely on the lower-level lock function to reject invalid completion flags.

## Changes

- Entity-trigger wait now checks both trigger entity and activator lifetime after `waittill`, then revalidates the native pair, maps the activator to a native player slot and acquires the shared event lock.
- Player-command wait now takes an explicit player, notify name, command string and event ID. It registers `notifyonplayercommand` on that exact player before waiting, then revalidates the pair and player slot before acquiring the lock.
- Release validates event ID and numeric completion flag (0/1) before forwarding to the event-lock release function.
- Added Phase 144 source-contract and mutation tests against the actual GSC bridge and the pinned Phase 118 mission inventory.

## Migration boundary

The 15 original generic trigger call sites remain unmigrated. The four critical shared interactions remain blocked pending real activator lineage. The player-command adapter waits on one explicit player; a mission coordinator must manage watcher lifetime and cancel losing watchers when multiple local players are monitored. No original mission handler or retail FastFile was modified.

## Runtime boundary

GSC compile/round-trip and source tests can validate adapter structure, not whether the target PS3 emits the expected runtime notifications. Native Campaign Player 2 remains `NOT_PROVEN`; no physical PS3 input/activator evidence has been received.
