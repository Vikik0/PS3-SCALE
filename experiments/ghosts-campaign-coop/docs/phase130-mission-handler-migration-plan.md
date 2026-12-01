# Phase 130 — mission-handler migration plan and lineage consistency

## Purpose

Phase 130 joins the existing Phase 89 activator-lineage audit, Phase 90 refactor graph and Phase 125 shared-resource map into one machine-readable migration plan. It checks that every planned interaction still points to the same source file, handler, definition line, resource set and refactor chain.

This phase creates a plan only. It does not modify GSC source or authorize a mission patch.

## Four interaction targets

| Event | Mission | Handler | Resource IDs | Current gate |
|---:|---|---|---|---|
| 0 | Black Ice | event_player_turns_key | 4 | Activator lineage missing |
| 1 | Carrier | cut_the_rope | 5 | Player watcher must be separated from rope entity |
| 2 | Cornered | gun_down_trigger_internal | 0, 1, 2 | Global weapon state needs player context and coordination |
| 3 | Cornered | upload_virus_enter | 0, 1, 3 | Trigger activator and upload state need player-aware ownership |

The only mapped resource overlap is between Cornered events 2 and 3 on resource IDs 0 and 1.

## Run the consistency gate

From experiments/ghosts-campaign-coop:

~~~powershell
python tools/verify_phase130_mission_migration_plan.py --overwrite
~~~

The tool reads the pinned Phase 89, Phase 90 and Phase 125 reports and writes:

- reports/PHASE130_MISSION_HANDLER_MIGRATION_PLAN.json
- reports/PHASE130_VALIDATION.json

It checks the source archive fingerprint shared by the three reports, all five source-file hashes, four interaction IDs, handler source/lineage, refactor chains and resource profiles.

## Migration order

1. Prove native Campaign Local Client 1 and independent player state, camera and HUD.
2. Capture the actual trigger activator and propagate the validated player through each handler chain.
3. Keep per-player weapon, input and animation state separate while shared mission state remains under one coordinator.
4. Acquire each event's complete resource set before shared-state changes and release it on every exit and abort path.
5. Migrate one handler at a time, compile/decompile round-trip, then test both players in the real mission.
6. Test death, checkpoints, mission transitions and disconnect/reconnect.

## Safety boundary

The source archive is not reopened by this report-only gate; its fingerprint and five source hashes are cross-checked against the previously pinned audit reports. The archive itself must still be available for a later source-level patch review.

All four handlers remain blocked by the missing per-player activator path. Native Campaign Player 2 remains NOT_PROVEN, shared interactions remain 0/4, and patch_authorized remains false. No original handler, retail EBOOT, SELF or FastFile is modified.
