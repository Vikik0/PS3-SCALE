# Phase 129 — runtime evidence bundle re-verification

## Purpose

Phase 128 builds a session-bound evidence manifest and records SHA-256 for every input file. Phase 129 adds a verifier that re-runs the Phase 128 checks against the original source files and compares the newly calculated hashes and diagnostic results with the stored manifest.

This detects changed, replaced, or mismatched files after the original bundle was created.

## Run

Use the same file paths supplied to Phase 128, and add the bundle path:

~~~powershell
python tools/ps3mapi/verify_runtime_evidence_bundle.py --bundle "C:\Ghosts\analysis\phase128_runtime_evidence_bundle.json" --campaign-self "C:\Ghosts\TU116\default.self" --campaign-dumps "C:\Ghosts\captures\campaign_dumps" --multiplayer-self "C:\Ghosts\TU116\default_mp.self" --multiplayer-dumps "C:\Ghosts\captures\multiplayer_dumps" --campaign-metadata "C:\Ghosts\captures\campaign_capture_metadata.txt" --multiplayer-metadata "C:\Ghosts\captures\multiplayer_capture_metadata.txt" --campaign-pad-log "C:\Ghosts\logs\ghosts_campaign_pad_probe.log" --multiplayer-pad-log "C:\Ghosts\logs\ghosts_multiplayer_pad_probe.log" --campaign-input-log "C:\Ghosts\logs\ghosts_campaign_pad_input_probe.log" --multiplayer-input-log "C:\Ghosts\logs\ghosts_multiplayer_pad_input_probe.log"
~~~

If the original bundle included a Campaign player-pair capture, supply that same file again with --campaign-player-capture. A report can be saved separately with --report.

## What is re-verified

- The bundle JSON is readable and has the expected successful Phase 128 status.
- The stored evidence boundary still says Player 2 is NOT_PROVEN and shared interactions are 0/4.
- All source files pass the Phase 128 metadata, session UUID, timestamp, and probe-log checks.
- The current SHA-256 and byte size for every artifact match the stored artifact index.
- The session identity, target profile, pad/input comparison results, and optional player-pair validation match the stored report.

The verifier reports the fields that differ. It does not edit the original bundle or any input file.

## Result boundary

PASS_BUNDLE_REVERIFICATION means the current files match the previously stored manifest and Phase 128 checks. It does not authenticate who made the capture, prove the selected mode, or prove that files came from a physical PS3. Native Campaign Player 2 remains NOT_PROVEN.
