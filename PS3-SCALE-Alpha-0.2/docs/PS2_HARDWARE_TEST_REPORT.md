# PS2 Enhancer — Physical Hardware Test Report

**Current status:** Not yet tested on a physical PS3. Every FPS, widescreen, 480p and interlace-related EE entry remains experimental.

This report is the acceptance record for the PS2 Enhancer. A successful host test, ELF/SELF/PKG build, CONFIG write or exact game match is not proof of a working enhancement.

## Exporting the report from PS3 SCALE

Alpha 0.37 adds `EXPORT HARDWARE TEST REPORT` to the PS2 Enhancer menu. It writes a text report to `/dev_hdd0/game/PS3SCALE1/USRDIR/PS2_HARDWARE_TEST_REPORT.txt`. The file includes the detected console family/platform/firmware, selected ISO serial and ELF hash, FPS/16:9 game-code/480p/interlace-related EE candidate-match states, CONFIG/backup/rollback state, and blank fields for manual baseline-versus-patched measurements and regression checks. Alpha 0.43 also records the read-only combined patch address audit: candidate count, total and unique EE writes, identical/conflicting overlaps, and the first conflict address. This is an address-level compatibility check only; it does not merge or write CONFIG data and cannot establish gameplay compatibility. Copy the file from the PS3 HDD and fill in the measured results after testing. The application does not measure in-game FPS automatically; all candidates remain NOT TESTED until the physical acceptance procedure below is completed.

## Planned target device (reported project setup; not yet physically tested)

- Device family: PS3 Slim.
- System software: CFW 4.93.
- Cobra: 8.5.
- Reported model: CECH-2504A; exact retail label and CEX/DEX mode still require on-device confirmation.
- This is the intended test target only. No physical test has been performed; the actual test record below remains unfilled.

## Actual test environment (pending physical run)

| Field | Recorded value |
|---|---|
| PS3 model / CECH code | NOT RECORDED |
| CFW / HEN and version | NOT RECORDED |
| PS3 system software | NOT RECORDED |
| PS2 Classics / netemu version | NOT RECORDED |
| Video output mode | NOT RECORDED |
| Display refresh rate | NOT RECORDED |
| Controller model | NOT RECORDED |
| Test date / tester | NOT RECORDED |
| PS3 SCALE build commit | TO BE RECORDED FROM THE EXPORTED ON-CONSOLE REPORT |

## Required procedure for each title

1. Confirm the disc region, game serial and exact boot ELF hash shown by PS3 SCALE.
2. Record the unmodified CONFIG state and verify the original ISO size and SHA-256.
3. Run the game without the candidate patch. Record the same repeatable gameplay scene, frame rate, audio, FMV, controller behavior and visible edge sharpness.
4. Apply only the exact matching candidate or the default sharp-pixel profile. Confirm the original CONFIG backup is byte-identical and the ISO is unchanged.
5. Repeat the same scene and record measured results, including aliasing / edge shimmer and any perceived blur change. Do not estimate FPS from visual smoothness alone.
6. Test at least one long gameplay session, one FMV / cutscene and all relevant controller inputs.
7. Check for speed-up / slow-down, collision, animation, physics, audio desynchronization, hangs, crashes and save issues.
8. Restore the original CONFIG and confirm the game returns to baseline behavior.
9. Mark a candidate VERIFIED only after repeatable physical-console results are recorded.

## 60 FPS candidate register

All source files are pinned to PCSX2 patch commit `1fd98102b8e2fffe3e0c29aab55339d48af0ffe5`. Only the single direct word replacement from each `[60 FPS]` section is imported.

| Title | Serial | ELF hash | EE address → replacement | Status |
|---|---|---|---|---|
| Ed, Edd n Eddy: The Mis-Edventures | `SLUS_212.60` | `B0AE2D8A` | `00161860 → 2C620000` | NOT TESTED |
| Scooby-Doo! Night of 100 Frights | `SLUS_203.49` | `10B1F370` | `00131DB0 → 2C420001` | NOT TESTED |
| Teen Titans | `SLUS_211.83` | `E1F17139` | `0015FF94 → 2C620000` | NOT TESTED |
| Disney's Kim Possible - What's the Switch | `SLUS_214.37` | `86B490D1` | `0015C844 → 2C620000` | NOT TESTED |
| Happy Feet | `SLUS_214.55` | `BAFEFC57` | `0015CDD4 → 2C620000` | NOT TESTED |
| The Ant Bully | `SLUS_214.15` | `E10A865B` | `0015CCD4 → 2C620000` | NOT TESTED |
| Indiana Jones and the Staff of Kings | `SLUS_218.85` | `B15F0BD6` | `001505B4 → 2C620000` | NOT TESTED |
| Jimmy Neutron: Jet Fusion | `SLUS_206.96` | `FCC09959` | `0022CA0C → 28420001` | NOT TESTED |
| Shin Megami Tensei - Devil Summoner 1 | `SLPM_662.46` | `67D76160` | `0011B560 → 10000006` | NOT TESTED |
| Manhunt | `SLUS_208.27` | `38DEA143` | `00548960 → 08000001` | NOT TESTED |
| Pirates of the Caribbean: The Legend of Jack Sparrow | `SLUS_211.10` | `632E3976` | `00384CD0 → 10000004` | NOT TESTED |

## 16:9 widescreen candidates

| Title | Serial | ELF hash | Status |
|---|---|---|---|
| Scooby-Doo! Night of 100 Frights | `SLUS_203.49` | `10B1F370` | NOT TESTED |
| Teen Titans | `SLUS_211.83` | `E1F17139` | NOT TESTED |
| Disney's Kim Possible - What's the Switch | `SLUS_214.37` | `86B490D1` | NOT TESTED |
| Jimmy Neutron: Jet Fusion | `SLUS_206.96` | `FCC09959` | NOT TESTED |
| 7 Sins (PAL-M) | `SLES_532.80` | `52DEB87B` | NOT TESTED |
| Shadow Hearts (NTSC-U) | `SLUS_203.47` | `8BE3D7B2` | NOT TESTED |
| Teenage Mutant Ninja Turtles 2: Battle Nexus (PAL-M5) | `SLES_530.17` | `C7375C85` | NOT TESTED |
| Obscure (NTSC-U) | `SLUS_207.77` | `A06047D6` | NOT TESTED |
| Armored Core 3 (PAL-E) | `SLES_513.99` | `DE5AF9A8` | NOT TESTED |
| Bionicle (NTSC-U) | `SLUS_208.18` | `8371B27B` | NOT TESTED |
| Tom Clancy's Splinter Cell: Double Agent (PAL-M3) | `SLES_538.27` | `6BD0E9C2` | NOT TESTED |
| La Pucelle: Tactics (PAL) | `SLES_529.78` | `474EC389` | NOT TESTED |

## 480p progressive-output candidates

| Title | Serial | ELF hash | Status |
|---|---|---|---|
| Crash of the Titans (PAL-R) | `SLES_548.43` | `AEFD7D25` | NOT TESTED |
| George of the Jungle (PAL-M) | `SLES_549.75` | `278B7BEA` | NOT TESTED |
| Syberia (PAL) | `SLES_513.93` | `D1ACD489` | NOT TESTED |
| Crash of the Titans (PAL-M) | `SLES_548.41` | `ECA6BFC5` | NOT TESTED |
| Medal of Honor: European Assault (PAL-M) | `SLES_533.32` | `BB70FFB9` | NOT TESTED |
| SpongeBob SquarePants: Battle for Bikini Bottom (PAL-F) | `SLES_536.23` | `9ADA98B4` | NOT TESTED |
| Star Wars: Episode III - Revenge of the Sith (PAL-M3) | `SLES_531.55` | `99AD19EE` | NOT TESTED |
| Commandos: Strike Force (PAL-M) | `SLES_527.68` | `5E1161DF` | NOT TESTED |
| The Punisher (PAL-S-I) | `SLES_530.49` | `5AC5D875` | NOT TESTED |
| Driver: Parallel Lines (PAL-M) | `SLES_540.27` | `D720770D` | NOT TESTED |
| kill.switch (PAL-M) | `SCES_521.24` | `91A65EAE` | NOT TESTED |
| Space Chimps (PAL-M) | `SLES_553.40` | `C423A2DC` | NOT TESTED |
| Cold Fear (PAL-M) | `SLES_531.58` | `E38A0AB6` | NOT TESTED |

## Interlace-related EE patch candidates (partial translation)

The pinned generated catalogue contains **85 exact serial + ELF-hash EE patch candidates extracted from PCSX2 [No-Interlacing] groups**. These are not a complete no-interlacing implementation: PCSX2's `gsinterlacemode=1` is a PCSX2 GS-renderer setting and is not translated into a PS3 netemu CONFIG. The netemu command `0x35` is documented as a force-flip-field / soft-lock workaround, not as a deinterlacing toggle. PS3 SCALE therefore labels these as interlace-related EE experiments, not as guaranteed deinterlacing. A candidate is shown only after matching the selected ISO serial and PCSX2 ELF hash and re-reading every original EE opcode.

All candidates remain **NOT TESTED** until a physical PS3 test is recorded. For each candidate, compare the same scene before and after and inspect:
- Aspect ratio, HUD alignment, FMV framing and cropping (16:9 game-code patches)
- Edge shimmer, combing, flicker and motion clarity during camera pans
- FMV / cutscene playback and any change in blur or field cadence
- Gameplay speed, frame pacing, audio synchronization and controller response
- Long-session stability, save/load and restoration of the original CONFIG

PCSX2 `patch=1` and netemu CONFIG `0x0A` do not share the same apply semantics; compare behavior after launch and during long sessions.

The source category name does not guarantee that the EE-only translation removes interlacing on netemu. Do not assume a sharper image; compare combing, field cadence, FMVs and motion on the actual console. If the image becomes noisier, FMVs regress, or timing changes, restore the backup and mark the candidate BLOCKED.

## Per-title result sheet

Copy this section for each candidate tested.

| Measurement | Baseline | Patched | Pass / fail / notes |
|---|---|---|---|
| Measured FPS (same scene) | NOT RECORDED | NOT RECORDED | NOT TESTED |
| TV-reported output mode / resolution | NOT RECORDED | NOT RECORDED | NOT TESTED |
| XMB PS / PS2 Upscaler setting | NOT RECORDED | NOT RECORDED | NOT TESTED |
| XMB PS / PS2 Smoothing setting | NOT RECORDED | NOT RECORDED | NOT TESTED |
| Sharp-pixel CONFIG option `0x44` | NOT RECORDED | NOT RECORDED | NOT TESTED |
| L2H CONFIG option `0x46` | NOT RECORDED | NOT RECORDED | NOT TESTED |
| Edge sharpness / aliasing / shimmer | NOT RECORDED | NOT RECORDED | NOT TESTED |
| Gameplay speed / timing | NOT RECORDED | NOT RECORDED | NOT TESTED |
| Audio sync | NOT RECORDED | NOT RECORDED | NOT TESTED |
| Interlacing artifacts / combing / flicker | NOT RECORDED | NOT RECORDED | NOT TESTED |
| Edge shimmer / aliasing | NOT RECORDED | NOT RECORDED | NOT TESTED |
| Motion clarity during camera pans | NOT RECORDED | NOT RECORDED | NOT TESTED |
| FMV field cadence / blur | NOT RECORDED | NOT RECORDED | NOT TESTED |
| FMV / cutscene playback | NOT RECORDED | NOT RECORDED | NOT TESTED |
| Controller / pressure inputs | NOT RECORDED | NOT RECORDED | NOT TESTED |
| Collision / physics / animation | NOT RECORDED | NOT RECORDED | NOT TESTED |
| Long-session stability | NOT RECORDED | NOT RECORDED | NOT TESTED |
| Save / load behavior | NOT RECORDED | NOT RECORDED | NOT TESTED |
| Backup restore verified | NOT RECORDED | NOT RECORDED | NOT TESTED |
| Original ISO unchanged | NOT RECORDED | NOT RECORDED | NOT TESTED |

**Acceptance rule:** keep the status as NOT TESTED unless the same title and exact serial/hash pair pass repeatable physical-console checks. If any regression appears, restore the backup and mark the candidate BLOCKED; do not compensate by guessing offsets or adding unverified patches.

## Integration risks addressed in Alpha 0.36

- USB PS2 ISOs are cached by webMAN under `/dev_hdd0/PS2ISO`; the CONFIG must be written beside that cached image. Alpha 0.36 redirects the sidecar to the actual cache path.
- If a same-name HDD cache already exists, the app checks its size, boot serial and PCSX2 ELF hash against the selected USB source. A stale or different cache blocks changes rather than risking a patch on the wrong image.
- The game-launch worker repeats the cache identity check immediately before the webMAN mount request, including when starting without an enhancement profile. A mismatch blocks launch.
- Active PS3HEN is detected through the documented syscall8 `0x1337` marker; plain PS2 ISO launch and ISO enhancement are blocked, while encrypted `.BIN.ENC` Classics remain eligible.
- Launch now explicitly mounts through webMAN's `emu=ps2_netemu.self` selector before launching the mounted disc. This matters because CONFIG command `0x0A` is netemu-only.
- Host tests cover HDD/USB path resolution, traversal rejection, and the explicit netemu route. These tests do not replace physical-console validation.

Upstream references: [webMAN cache/mount implementation](https://github.com/aldostools/webMAN-MOD/blob/master/include/mount/mount_cobra.h#L245-L315), [cache target helper](https://github.com/aldostools/webMAN-MOD/blob/master/include/mount/mount.h#L1168-L1205), [emulator selector](https://github.com/aldostools/webMAN-MOD/blob/master/include/mount/mount.h#L255-L270).
