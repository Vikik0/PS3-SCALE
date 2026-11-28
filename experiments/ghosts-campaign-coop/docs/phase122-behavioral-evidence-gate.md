# Phase 122 — behavioral evidence gate for Campaign Player 2

## Why this phase exists

The earlier player-pair validator checked stable player identities, distinct client/player-state pointers, controller-port mapping, and camera/HUD owner fields. Those checks are structural. They do not demonstrate that moving controller 0 moves only one player, that controller 1 independently moves the other player, or that two distinct viewports are actually assigned.

Phase 122 separates those claims so a structural PASS cannot be mistaken for working two-player behavior.

## New evidence required

Keep the existing observations array for stable native-player structure. Add behavior_samples only after collecting measurements from the target runtime.

Each behavior sample records:

- timestamp_ms and the controller port receiving deliberate movement input
- input_buttons, input_forwardmove, and input_rightmove from that controller's user command
- the expected controlled entity and the other entity
- both entities' measured origins before and after the input window
- both players' camera/HUD owner entity IDs and local-client indices
- each player's measured viewport rectangle (x, y, width, height)

The validator requires at least one valid isolation sample for each controller port. In each sample, the mapped player must move by more than the 0.01-unit tolerance while the other player remains within that tolerance. Both players must have matching camera/HUD owners and local-client indices, and their viewports must be valid and non-overlapping.

Do not fill the template with guessed addresses, IDs, positions, or viewport dimensions. Record actual measured values from the installed BLUS31270 TU 1.16 runtime.

## Run

From experiments/ghosts-campaign-coop:

~~~bash
python -m unittest tests.test_campaign_player_pair_capture -v
python tools/ps3mapi/validate_campaign_player_pair_capture.py --capture campaign_player_pair_capture.json
~~~

The JSON report separates:

- stable_pair_observation_validated: stable native player-pair structure only
- independent_controller_behavior_validated: both controller isolation tests passed
- camera_hud_ownership_and_viewports_validated: per-player owner/local-client fields and non-overlapping viewports passed
- native_campaign_player_two_proven: deliberately remains false; this validator cannot authenticate the evidence source

A structural PASS without behavior_samples is expected to report Player 2 as NOT_PROVEN.

## Runtime boundary

Behavior samples are operator-supplied and are not cryptographically authenticated. Even if all behavioral checks pass, the tool cannot prove that the samples came from a physical PS3, cannot establish independent camera motion or HUD prompt interaction, and cannot prove that original Campaign mission handlers are safe to migrate.

This phase changes host-side evidence validation only. It does not spawn a Local Client, modify original mission handlers, or patch retail EBOOT, SELF, or FastFile files. Player 2 remains NOT_PROVEN until actual console evidence and the remaining runtime checks are independently reviewed.
