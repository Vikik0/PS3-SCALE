# Phase 123 — DualShock input to Campaign behavior evidence binding

## Purpose

Phase 122 introduced a fail-closed behavior validator. Phase 123 adds an intake tool that binds measured Campaign user-command/player observations to the actual read-only DualShock Input Probe v1 log. It reduces manual copying and rejects a behavior record when the selected controller sample is absent, invalid, or when the other controller is not neutral.

This is a host-side evidence preparation tool. It does not read PS3 memory, discover player addresses, or create a second player.

## Required inputs

1. A structurally validated Campaign player-pair capture completed with real Campaign observations and the SHA-256 of the exact BLUS31270 TU 1.16 Campaign default.self.
2. A completed Campaign log from ghosts_pad_input_probe.fake.sprx (not Pad Probe v4). The input log must contain all 30 samples, both ports connected/readable in every frame, the read-only v1 header, operator-selected Campaign mode, and the completion marker.
3. A measurement JSON based on CAMPAIGN_BEHAVIOR_MEASUREMENTS_TEMPLATE.json. Add at least one isolated movement sample for controller port 0 and one for port 1. Sample indices must be unique and increasing.

For each measurement, record the actual input_forwardmove and input_rightmove values from the Campaign user-command structure and identify the source as PS3MAPI, GSC_PROBE, or OTHER_DOCUMENTED_RUNTIME_CAPTURE. Do not copy normalized stick values into user-command fields.

Also record:
- The exact native entity ID controlled by the selected controller port and the other player's entity ID
- Both players' XYZ origins before and after the isolation interval
- Both players' measured camera/HUD owner entity IDs and local-client indices
- Both measured viewport rectangles (x, y, width, height)

Do not invent entity IDs, addresses, movement values, or viewport dimensions. The measurement source field must describe how the values were actually collected.

## Isolation procedure

- Run DualShock Input Probe v1 alone in Campaign Offline. Do not run it concurrently with Pad Probe v4.
- During a selected sample for port 0, move only controller 0's left stick. Controller 1 must remain neutral, including buttons, both sticks, and L2/R2.
- During a later selected sample for port 1, move only controller 1's left stick. Controller 0 must remain neutral.
- Use the exact sample indices printed in the input probe log. The binder uses sample_index multiplied by 1000 ms as a relative timestamp because v1 samples once per second; this is not a wall-clock timestamp.
- The user-command values and entity positions must be measured from the same corresponding isolation window. Do not infer user-command values from the stick axes.

## Run the binder

From the experiments/ghosts-campaign-coop directory:

~~~bash
python tools/ps3mapi/build_behavior_samples.py \
  --capture campaign_player_pair_capture.json \
  --input-log ghosts_campaign_pad_input_probe.log \
  --measurements campaign_behavior_measurements.json \
  --output campaign_player_pair_behavior_capture.json
~~~

Then run the normal validator:

~~~bash
python tools/ps3mapi/validate_campaign_player_pair_capture.py \
  --capture campaign_player_pair_behavior_capture.json
~~~

The binder records SHA-256 hashes for the input log and measurement JSON, the selected probe sample indices, the measured input source, and the normalized left-stick values observed at each selected sample. It refuses duplicate sample indices, missing ports, non-neutral secondary controllers, invalid probe frames, zero user-command movement, or entity-to-port mapping mismatches.

## Evidence boundary

A successful binder run means the supplied measurements are internally consistent with the selected read-only input-probe samples and the Phase 122 structural/behavior validator. The evidence remains unauthenticated: this tool does not authenticate the operator, the measurement source, the physical PS3, or the accuracy of manually entered memory observations.

The output deliberately retains native_campaign_player_two_proven = false and Player 2 = NOT_PROVEN. It does not prove independent camera motion, HUD prompt behavior, mission-handler safety, or playable Campaign co-op. No retail EBOOT, SELF, FastFile, or original mission handler is modified.
