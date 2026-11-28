# Phase 124 — independent camera and HUD prompt behavior gate

## Purpose

Phase 122 checked controller-to-player movement and per-player camera/HUD ownership fields. Phase 124 adds two stricter runtime behavior checks: the controlled player's camera must move while the other player's camera remains stationary, and an interaction prompt must belong to the controlled player's HUD only.

These checks are optional in the capture schema so earlier Phase 122/123 captures remain readable. Missing measurements are reported as NOT_PROVIDED/INCOMPLETE and never treated as a pass.

## Additional measured fields

For each player record inside every behavior sample, add:

- camera_origin_before and camera_origin_after: measured XYZ camera positions at the start and end of the selected isolation interval
- hud_prompt_owner_entity_id and hud_prompt_local_client_index: the owner of the visible interaction prompt
- hud_prompt_visible: true only for the player whose prompt is being tested
- hud_prompt_id: a non-empty identifier for the controlled player's prompt, and null/empty for the other player

For a port 0 sample, controller 0 must move player 0 and camera 0; player 1 and camera 1 must remain stationary. The prompt must be visible only on player 0's HUD. Repeat with port 1 in a later sample, reversing the expected owners.

The validator uses the same 0.01-unit movement tolerance as the player-origin check. Do not use guessed camera coordinates or synthetic prompt IDs.

## Run

To require the new camera/HUD measurements during intake, use the Phase 123 binder with the strict Phase 124 flag:

~~~bash
python tools/ps3mapi/build_behavior_samples.py \
  --capture campaign_player_pair_capture.json \
  --input-log ghosts_campaign_pad_input_probe.log \
  --measurements campaign_behavior_measurements.json \
  --output campaign_player_pair_behavior_capture.json \
  --require-camera-hud-runtime
~~~

Then run the normal validator:

~~~bash
python tools/ps3mapi/validate_campaign_player_pair_capture.py --capture campaign_player_pair_behavior_capture.json
~~~

The report adds:
- independent_camera_motion_validated
- independent_hud_prompt_behavior_validated
- camera_hud_runtime_behavior_validated
- camera_hud_runtime_behavior_validation, including sample-level errors

A capture without these optional fields can still pass the earlier controller/ownership gates, but the new camera/HUD runtime gate remains incomplete. The measurement template lists the Phase 124 per-player fields; keep measurements empty until real runtime observations are available.

## Evidence boundary

Even a camera/HUD runtime PASS is based on operator-supplied measurements. It does not authenticate the source, prove that the measurements came from a physical PS3, or prove the native Campaign Player 2 implementation is safe or playable.

native_campaign_player_two_proven remains false and Player 2 remains NOT_PROVEN. No EBOOT, SELF, FastFile, or original mission handler is modified by this phase.
