# Phase 128 — cross-mode runtime evidence bundle and session binding

## Purpose

Phase 128 adds a host-side intake tool that groups the Campaign and Multiplayer TU 1.16 captures into one verifiable evidence bundle. It reduces the risk of accidentally mixing files from different runs and creates a SHA-256 index for the exact inputs reviewed.

## Required operator input

Before collecting either mode, generate one UUID v4 on the computer:

~~~powershell
python -c "import uuid; print(uuid.uuid4())"
~~~

Copy that exact value into capture_session_id in both metadata files. Use the same ID for the Campaign player-pair capture if one is supplied later. Record the real local capture times. The UUID is an operator-entered grouping value, not a console-authenticated identity.

## Build the bundle

From experiments/ghosts-campaign-coop, run the following command as one line:

~~~powershell
python tools/ps3mapi/build_runtime_evidence_bundle.py --campaign-self "C:\Ghosts\TU116\default.self" --campaign-dumps "C:\Ghosts\captures\campaign_dumps" --multiplayer-self "C:\Ghosts\TU116\default_mp.self" --multiplayer-dumps "C:\Ghosts\captures\multiplayer_dumps" --campaign-metadata "C:\Ghosts\captures\campaign_capture_metadata.txt" --multiplayer-metadata "C:\Ghosts\captures\multiplayer_capture_metadata.txt" --campaign-pad-log "C:\Ghosts\logs\ghosts_campaign_pad_probe.log" --multiplayer-pad-log "C:\Ghosts\logs\ghosts_multiplayer_pad_probe.log" --campaign-input-log "C:\Ghosts\logs\ghosts_campaign_pad_input_probe.log" --multiplayer-input-log "C:\Ghosts\logs\ghosts_multiplayer_pad_input_probe.log" --output "C:\Ghosts\analysis\phase128_runtime_evidence_bundle.json"
~~~

If a real Campaign player-pair capture is available, also pass --campaign-player-capture with its JSON file path.

The default maximum time between Campaign and Multiplayer capture timestamps is 24 hours. Change it with --max-session-gap-minutes if the two offline captures were deliberately collected farther apart.

## What the tool checks

- BLUS31270 / TU 01.16 metadata for both modes.
- A shared canonical UUID v4 and capture times within the configured window.
- Correct Campaign and Multiplayer SELF filenames and distinct input files/directories.
- Required dump segment names and file presence.
- Matching metadata filenames for each Pad Probe and DualShock Input Probe log.
- Complete, read-only Pad Probe v4 and DualShock Input Probe v1 logs with explicitly operator-selected mode labels.
- Cross-mode controller-port visibility and independent input comparison results.
- SHA-256 and byte size for every indexed input file.
- Optional Campaign player-pair capture binding to the exact Campaign SELF hash and session UUID.

The report deliberately keeps native_campaign_player_two_proven=false, even when all structural fields pass. A bundle PASS means the supplied files are internally consistent and indexed; it does not authenticate the PS3, operator, or selected mode.

## Result boundary

This tool does not read PS3 memory, decrypt SELF files, modify retail files, inject a PRX, or patch original mission handlers. It cannot authenticate manually supplied measurements. Player 2 remains NOT_PROVEN and the four shared mission interactions remain 0/4 until real native Campaign evidence and subsequent in-game tests are independently reviewed.
