# PS3 SCALE roadmap

## PS2 combined patch compatibility audit — read-only implementation
- [x] Analyze all exact-match FPS, 16:9, 480p and interlace-related EE candidates for the same serial + ELF hash.
- [x] Count total and unique EE writes against the netemu CONFIG 0x0A 32-write limit.
- [x] Distinguish identical overlapping writes from conflicting replacement words and report the first conflicting address.
- [x] Add an R1 audit overlay that never writes or merges CONFIG files.
- [x] Add synthetic and generated-catalogue host coverage for overlaps, conflicts, identity mismatch and capacity limits.
- [ ] Validate representative individual and combined candidates on physical PS3 hardware; a clean address audit is not proof of gameplay compatibility.

## Alpha 0.43 — HEN-safe PS2 compatibility

- [x] Detect active PS3HEN using the documented syscall8 `0x1337` marker; test the exact-response predicate on the host.
- [x] Block plain PS2 ISO launch, ISO CONFIG download and netemu enhancement actions when HEN is positively detected.
- [x] Keep encrypted `.BIN.ENC` PS2 Classics available through the existing Classics workflow.
- [x] Show an explicit HEN compatibility message instead of sending an unsupported plain-ISO mount request to webMAN.
- [ ] Validate HEN detection and the encrypted Classics workflow on a physical HEN console.

## Performance benchmark — implementation complete; hardware validation pending

- [x] Add a VshFpsCounter CSV parser with Title ID validation, sample bounds and warm-up handling.
- [x] Retain post-warm-up zero-FPS stalls in average and minimum-FPS calculations.
- [x] Accept zero 1% / 0.1% low readings; classify zero optimized lows as regressions and zero baseline lows as inconclusive without division by zero.
- [x] Show N/A for low-percentile percentage changes when the baseline low is zero, in both the live comparison and exported report.
- [x] Persist separate Original and Optimized sessions per Title ID + APP_VER.
- [x] Reject unsafe path components, malformed persisted metrics and reuse of one CSV for both roles.
- [x] Compare average FPS, 1%/0.1% lows, frame-time, pacing and dropped-frame metrics with conservative thresholds.
- [x] Prevent false IMPROVEMENT labels when 0.1% lows or frame pacing materially regress.
- [x] Add an on-console import/compare/export screen and a text report with APP_VER metadata limitations.
- [x] Pass Host CI and full PS3 ELF/SELF/PKG build on this branch (run #1494).
- [ ] Validate optional sensor installation, log import and repeatability on a physical PS3.
- [ ] Collect repeat runs across several games and hardware revisions before making any optimizer efficacy claims.

## Signed online catalogs — implementation in progress

- [x] Add a versioned single-file envelope with a signed size + SHA-256 manifest.
- [x] Add RSA-2048/SHA-256 verification using Mbed TLS on PS3 and OpenSSL in host tests.
- [x] Require signature verification for both the online PS3 profile database and community NCL index, including packaged caches and downloaded refreshes.
- [x] Reject unsigned, malformed, altered and wrong-key catalogs before parsing.
- [x] Add an atomic catalog signer and a fail-closed GitHub refresh workflow.
- [x] Pass Host CI and full PS3 ELF/SELF/PKG build on this branch (run #1494).
- [ ] Add the matching private key to repository Actions secrets as `PS3SCALE_CATALOG_SIGNING_KEY_PEM` before enabling scheduled catalog refreshes.
- [ ] Validate signed-cache startup and online refresh on a physical PS3.

## Alpha 0.42 — offline PS2 automatic enhancement

- [x] Make PS2 Auto Enhance and ordinary PS2 ISO launch independent of the online CONFIG index.
- [x] Build the conservative L2H (`0x46`) sidecar locally on supported PS3 Slim / Super Slim netemu firmware (4.40+).
- [x] Never download NET, CUSTOM or ENC files as part of Auto Enhance or ordinary game launch.
- [x] Preserve existing CONFIG files with recognized signatures and bounded size even when a title is not present in the online index; block invalid, oversized or mismatched targets.
- [x] Re-read the ISO's SYSTEM.CNF serial and verify the boot ELF identity before the automatic local profile is eligible.
- [x] Keep exact title-specific CONFIG downloads available only as a separate explicit menu action with pinned size / SHA-1 validation.
- [x] Keep PS2 Classics on encrypted ENC files; do not synthesize plaintext CONFIG data for Classics.
- [x] Select the PS2 emulator from detected hardware: netemu on Slim/Super Slim, ps2_emu on known FAT systems, and webMAN default on unknown hardware.
- [x] Recheck same-name USB PS2 ISO cache identity on the launch worker immediately before webMAN mounting, including unmodified fallback launches; block stale-cache launches.
- [x] Prevent cross-emulator CONFIG fallback; CUSTOM is the only generic fallback for NET/GX/SOFT.
- [x] Require pinned file size and Git blob SHA-1 before downloading any CONFIG type, including future GX/SOFT entries.
- [x] Verify the installed CONFIG after atomic rename; restore the prior backup or remove a newly created target if readback fails, and warn if rollback fails.
- [x] Verify restored CONFIG bytes against the immutable backup after the restore rename; retain the rollback snapshot and report failure if readback differs.
- [x] Refuse to restore a missing CONFIG beside a stale rollback snapshot; add a regression test proving the backup and rollback remain untouched.
- [x] Reject a replacement when an existing rollback snapshot differs from the immutable backup, including when the target is missing, preserving the current CONFIG and staged replacement rather than creating an unrestorable state.
- [x] Reject a new install when the target is missing but a stale backup or rollback remains; prevent recovery snapshots from a previous game with the same filename being attached to a new CONFIG.
- [x] Complete Host tests, Support Edge Function checks, and full PS3 ELF/SELF/standard PKG/GNPDRM PKG build for Alpha 0.42 (run 47520719866).
- [x] Sort the generated 3,316-entry patch catalogue by its exact lookup key and use O(log n) runtime lookup; test strict ordering and fail-closed misses.
- [x] Reject zero EE addresses in patch validation and CONFIG serialization; test the ELF, builder and generated-CONFIG boundaries.
- [x] Validate CONFIG payloads against the detected emulator backend; reject netemu-only `0x0A` records in CUSTOM fallbacks on GX/SOFT.
- [x] Parse CONFIG command boundaries when checking CUSTOM portability; avoid false positives from `0x0A` parameter values and fail closed on unknown cross-backend streams.
- [x] Build a normalized PS2 CONFIG lookup index for O(log n) game-ID selection and reject duplicate normalized ID/backend rows.
- [x] Fail closed on missing or unknown emulator backend; never offer a CUSTOM fallback before positive backend detection.
- [ ] Physically validate the local L2H profile, rollback and game stability on the target PS3 Slim.

## Alpha 0.39 — one-button optimizer pipeline

- [x] Restrict automatic PS3 memory writes to exact-version, single-write `A_HARDWARE_TESTED` profiles.
- [x] Add per-profile delay metadata (0–600 seconds) with a 120-second default for legacy catalogue rows.
- [x] Generate one-launch webMAN scripts that wait in two-second chunks and abort on XMB or Title ID change.
- [x] Keep expected-original-byte search/replace; do not use blind PS3MAPI memory writes in the automatic path.
- [x] Start PS3MAPI through webMAN when it is not already active.
- [x] Add a local log that distinguishes “request sent” from a verified memory write.
- [x] Add ten exact-version community-tested profiles and a separate manual-only NFS Rivals 01.03 two-write profile.
- [x] Add six Title ID-level native-60 advisories; exact-version profiles take precedence and native entries never write memory.
- [x] Automatically download, validate, back up and atomically install an exact PS2 ISO CONFIG before CROSS launches the game.
- [ ] Run Host tests and full PS3 ELF/SELF/PKG build for Alpha 0.39.
- [ ] Validate delayed profile timing, title-abort behavior and log output on CECH-2504A.
- [ ] Validate PS2 CONFIG auto-download/backup/launch on internal HDD and USB ISO paths.
- [ ] Add transactional multi-write support only after all expected words can be validated and rollback tested.
- [ ] Add in-game frame-time/FPS measurement before promoting any profile to verified.



## Alpha 0.33 — support reporting reliability

- [x] Extend report title/details to the backend's 100 / 2,000 character limits.
- [x] Add bounded JSON serialization with escaping and UUIDv4 request IDs.
- [x] Persist each report atomically as a separate JSON outbox file.
- [x] Add pending-report recovery and a Help & Support retry action after app restart.
- [x] Make support retries idempotent and protect the endpoint with atomic HMAC-based daily rate limiting.
- [x] Pin the Edge Function SDK and commit the Deno dependency lock.
- [x] Add Deno type-check, host payload tests and support security contract tests.
- [ ] Create the isolated Supabase project in the user-confirmed organization, apply migration and deploy Edge Function.
- [ ] Configure the project URL and publishable key, then build and test the live reporting path.
- [ ] Validate offline/online retry behavior on physical PS3 hardware.

## Alpha 0.32 — persistence and download safety

- [x] Atomic settings and favorites writes using unique exclusive temp files, fsync and same-directory rename.
- [x] Protect one-launch webMAN script creation from existing temp files and symlink targets.
- [x] Exercise the real webMAN HTTP transport with a loopback server: 2xx launch, redirect rejection, split PS3MAPI response and bounded timeout.
- [x] Use unique O_EXCL HTTPS download temp paths so stale files do not block future refreshes.
- [x] Preserve pre-existing catalog, community NCL and PS2 CONFIG destinations when a download fails.
- [x] Add host regression tests for symlink handling, atomic persistence and download failure cleanup.
- [ ] Validate settings, favorites, network refresh and PS2 CONFIG behavior on physical PS3 hardware.
- [ ] Deploy the optional support-report endpoint only to a dedicated PS3 SCALE Supabase project with server-side secrets.


## Alpha 0.1 — safe library foundation

- [x] PS3 PARAM.SFO parser.
- [x] Folder game scanner (GAMES, GAMEZ).
- [x] Installed-title scanner (HG, 2P, 2G).
- [x] PS3 ISO / PS2 ISO filename discovery.
- [x] PS2 ISO9660 SYSTEM.CNF serial probe.
- [x] PS3 Title ID hint extraction from common ISO filenames.
- [x] Direct mounted Blu-ray scan path.
- [x] Internal HDD, Blu-ray mount and USB000–USB007 scan paths.
- [x] Read-only scan behavior.
- [ ] Physical validation on CECH-2504A / CFW 4.93.

## Alpha 0.2 — library and profile UX

- [x] PS3 and PS2 library screens, sorting and local cover display.
- [x] Search through a PS3 SCALE custom controller keyboard (English, Spanish and Arabic layouts); native OSK is not used.
- [x] Scan layout with independent list, metadata and cover columns.
- [x] SELECT and START search shortcuts; UTF-8 query editing and code-point-aware backspace.
- [x] Slow low-poly Tiny3D 3D home emblem with Settings toggle.
- [x] Main menu vector icons and library overview.
- [x] Persistent music, volume, animation and language settings.
- [x] First-run English / Arabic / Spanish language chooser.
- [x] Embedded compact Arabic bitmap glyph atlas with contextual letter forms and RTL run ordering.
- [x] Staged startup screen with local app check and worker-thread library scan.
- [x] Startup MP3 streaming, looping, mute and volume.
- [x] Theme MP3 embedded in the PKG; no manual USB copy action required.
- [x] Offline USB package discovery, library rescan and restore defaults.
- [x] Companion Tools status detection for Apollo, Artemis and webMAN.
- [x] Static UI contract tests included in host CI.
- [x] Game Title ID + APP_VER revalidation runs in background workers with static scan storage, not on the controller stack.
- [x] Safe unmodified game-launch fallback when profile arming fails for recoverable reasons; preserve selection checks and foreign webMAN scripts.
- [x] Bound cover/preview file sizes before PNG decoding.
- [ ] Physical smoke test of the localized UI, custom keyboard, 3D animation, startup scan, game launch and music handoff.

## Alpha 0.3 — PS2 configuration manager

- [x] Restricted in-memory PS2 netemu CONFIG builder for commands 0x44/0x46, with host tests.
- [x] Triangle-triggered PS2 ISO CONFIG preview (preview only; no writes).
- [x] Scan and launch webMAN-supported PS2 ISO `.ISO` / `.BIN` / `.IMG` / `.MDF` formats; keep `.BIN.ENC` classified as PS2 Classics.
- [x] PS2 Classics/PS2 ISO metadata enrichment: retain Title ID / disc serial and infer a conservative region label; unknown IDs remain UNKNOWN.
- [x] Match known ps2_netemu CONFIG files by exact normalized Title ID or disc serial; IDs are region-specific and no cross-region fallback is used.
- [x] Byte-for-byte verified backup, atomic restore and guarded replacement with retained rollback copy (host-tested).
- [x] Reject symlinked CONFIG/backup/temp/rollback paths in host tests; use exclusive temp creation and atomic replacement on PS3 without writing through symlink destinations or deleting the current file first.
- [x] No automatic CONFIG writes; all file changes require an explicit action in PS2 CONFIG Manager.
- [ ] Physical validation of backup, restore and one matched CONFIG on the target PS3 Slim.

## Alpha 0.37 — PS2 physical-test reporting

- [x] Export an on-console hardware-test report from the PS2 Enhancer screen.
- [x] Include detected hardware family/platform/firmware, exact game serial and ELF hash, patch-match states, CONFIG/backup/rollback state, and USB cache status.
- [x] Include a repeatable baseline-versus-patched checklist for FPS, output mode, gameplay timing, audio, FMVs, controls, long-session stability, save/load, restore and ISO integrity.
- [x] Save the report atomically under the PS3 SCALE USRDIR folder.
- [ ] Complete physical validation on the target CECH-2504A Slim; do not mark experimental candidates verified before measured results are recorded.

## Alpha 0.34 — PS2 Enhancer

- [x] Add a validated optional netemu `0x48` conservative VSYNC timing command (No-IPU, 20,000 delay).
- [x] Add PS2 ISO profile toggles for L2H performance, sharper pixels and experimental frame pacing.
- [x] Generate local `.iso.CONFIG` sidecars without modifying the game ISO.
- [x] Automatically create and verify the original CONFIG backup before replacing an existing sidecar.
- [x] Stage generated CONFIG data with exclusive file creation, fsync and size verification before atomic install.
- [x] Keep PS2 Classics on the exact encrypted ENC catalogue route; no plaintext CONFIG is written into a Classics package.
- [x] Document that XMB upscaling is separate and that no generic 60 FPS unlock exists.
- [x] Resolve root-level and nested ISO9660 BOOT/BOOT2 paths; assemble bounded multi-extent SYSTEM.CNF / BOOT files and reject malformed, interleaved, oversized or mismatched extent chains.
- [ ] Validate 0x44, 0x46 and 0x48 individually on the target PS3 Slim and representative games.
- [x] Build the per-game EE instruction patch pipeline around exact `0x0A` CONFIG entries; no guessed offsets.
- [x] Validate every FPS / widescreen / 480p patch address against a file-backed executable ELF segment before showing a profile as available; revalidate on apply.
- [x] Seed a source-pinned experimental PS2 FPS / widescreen / 480p catalogue with exact serial + ELF-hash matching.
- [x] Display the detected boot serial and ELF hash before applying a per-game patch.
- [x] Require a two-step controller confirmation before writing an experimental EE patch; navigation cancels without writing.
- [x] Add a full patch review overlay listing every address, original opcode and replacement opcode before the final CROSS.
- [x] Re-read and compare every original opcode at apply time; refuse if the boot ELF differs from the review preview.
- [ ] Validate each candidate on physical hardware before calling it a working or verified enhancement.

## Alpha 0.4 — PS3 title-specific patch manager

- [ ] Cryptographically sign the online catalog and downloads; Git blob SHA-1 verification is an integrity check, not a signature.
- [x] Exact Title ID + inferred region + APP_VER matching for FPS profiles and community NCL installs; mismatched region or update version is rejected.
- [ ] Patch preview, backup, apply and rollback.
- [ ] First supported title only after repeatable hardware test.
- [ ] CFW runtime component for game-start verification and notification.

## Later research

- [x] Document optional webMAN MOD / PS3MAPI read-only-first route.
- [ ] CFW PRX/per-title runtime hook feasibility.
- [ ] RSX resource/memory budget.
- [ ] Game-specific framebuffer or shader experiments.
- [ ] Frame interpolation feasibility and performance cost.

A release is not considered console-tested until its PKG is installed, launched and exercised on physical hardware. Host CI does not replace console testing.


## Localization and startup UX — source implementation
- [x] Add first-run English / Arabic / Spanish selection and persist the choice.
- [x] Add Spanish translations and an embedded Arabic bitmap glyph atlas derived from Noto Sans Arabic.
- [x] Add contextual Arabic letter-form selection and right-to-left display ordering for the translated UI strings.
- [x] Replace the native PS3 OSK with an in-app controller keyboard, including an Arabic key layout and UTF-8-aware backspace.
- [x] Add a staged loading screen and perform local app/tool checks plus library scanning on a worker thread.
- [x] Replace the flat ambient rings with a slow low-poly 3D wireframe emblem and orbit rings.
- [x] Add host tests for locale translations, glyph conversion and keyboard layouts.
- [ ] Verify Arabic glyph appearance, keyboard navigation, frame pacing, startup scan and settings persistence on the target PS3.
- [ ] Complete signed online update-manifest support before any network download is considered.
- [x] Verify community NCL downloads against the indexed GitHub Git-blob SHA-1 and exact byte size before installation.
