# Phase 131 — per-player state ownership and trigger-activator migration matrix

## Purpose

Phase 131 expands the Phase 130 handler migration plan into a per-interaction ownership matrix. It identifies which state must become player-scoped, which state must remain under one mission coordinator, the ordered refactor functions, original call sites, remaining level.player references, and the Event Lock resource set.

The matrix is derived from the pinned Phase 89, Phase 90, Phase 125 and Phase 130 reports. It does not reopen the original source archive or authorize a patch.

## Four interaction boundaries

| Event | Mission | Handler | Player-scoped target | Shared owner |
|---:|---|---|---|---|
| 0 | Black Ice | event_player_turns_key | Validated trigger activator and console input/wait state | Flare-stack progression, flags and animation timeline |
| 1 | Carrier | cut_the_rope | Melee input watcher, callbutton state, eligibility and proximity | Rope entity, AI/rope setup, map struct and hint state |
| 2 | Cornered | gun_down_trigger_internal | Weapon snapshots, weapon methods, input and hold count | Mission flags and shared dvars |
| 3 | Cornered | upload_virus_enter | Camera, weapon, movement, input, upload progress and area watcher | Device, animation arrays, upload flags, DOF and allow-fire |

## Critical contracts

### Trigger helpers

The generic black_ice_util::waittill_trigger and player_scripted_anim_util::waittill_trigger helpers are shared by other mission call sites. Do not globally rewrite them. Add a separate mission-scoped activator-aware path and migrate only the audited target call sites after native Campaign Local Client validation.

### Carrier entity separation

The Carrier chain has three distinct values:

- self: the rope animation entity.
- var_0: the map struct/animation target.
- validated player argument: the local player performing the interaction.

Never substitute the rope entity or map struct for the player argument.

### Cornered resource ownership

Events 2 and 3 share Event Lock resources 0 and 1. Their resource sets remain:

- Event 2: 0, 1, 2.
- Event 3: 0, 1, 3.

Acquire the complete set before shared-state mutation and release it on normal completion, abort, player departure and failure.

## Reproduce the matrix

From experiments/ghosts-campaign-coop:

~~~powershell
python tools/verify_phase131_player_state_ownership.py --overwrite
~~~

The command reads the pinned Phase 89/90/125/130 reports and writes:

- reports/PHASE131_PLAYER_STATE_OWNERSHIP_PLAN.json
- reports/PHASE131_VALIDATION.json

The validator cross-checks the five source-file hashes, handler definition lines, player-reference counts, call sites, resource sets, resource conflicts and ordered refactor steps.

## Runtime acceptance

The plan lists per-interaction acceptance tests. None can be marked complete until a native Campaign second player is proven and both controllers are tested in the real mission. The current level.player reference counts are audit baselines, not runtime proof.

## Result boundary

A passing Phase 131 validation means the static ownership matrix is internally consistent with the pinned reports. It does not prove native Campaign Player 2, independent camera/HUD, or working co-op interactions. Player 2 remains NOT_PROVEN, shared interactions remain 0/4, and all mission-handler patch authorization remains false.
