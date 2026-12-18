# PS3 SCALE optimizer research and safety model

## Executive result

The optimizer is being changed from “match a community patch and launch” into a staged, delayed, guarded workflow. A universal 60 FPS or resolution guarantee is not technically possible: PS3 games have title-specific timing, physics, audio, cutscene and GPU/CPU constraints, and some patches only unlock a frame-rate cap rather than making the game sustain 60 FPS.

The current implementation deliberately prefers a safe no-op over a blind memory write.

## External research

### 1. DoSpamu — real-PS3 community patch references

- [MAPI patch list](https://github.com/DoSpamu/RPCS3toArtemisPatches/blob/master/MAPI_PATCHES.md) provides title-specific memory addresses and original/replacement byte patterns.
- [Community-tested list](https://github.com/DoSpamu/RPCS3toArtemisPatches/blob/master/COMMUNITY_TESTED.md) separates entries reported as working on real PS3 hardware from entries that are only reports or conversions.
- The app imports only exact Title ID + APP_VER pairs with a usable expected-byte signature. Region aliases, mismatched versions and conflicting patch routes are not promoted to automatic apply.
- The community label is not a PS3 SCALE lab certification and does not mean the user's own console has passed the test.

### 2. PS3 User Fixes (PSUF) — hardware findings and delayed execution

- [PSUF repository](https://github.com/RafJaeger/psuf-ps3)
- [PSUF patch database](https://github.com/RafJaeger/psuf-ps3/blob/main/release/USRDIR/patches.csv)
- [PSUF README and test methodology](https://github.com/RafJaeger/psuf-ps3/blob/main/README.md)
- [PSUF native-60 Title ID list](https://github.com/RafJaeger/psuf-ps3/blob/main/release/USRDIR/native60.csv)

Useful findings adopted in the design:
- PSUF distinguishes entries marked known from untested entries rather than treating every imported patch as proven.
- Its data uses a per-game delay, with 120 seconds as the common default, to let a title finish loading before a memory patch is attempted.
- Its webMAN scripts wait in short chunks and abort if the user returns to XMB or the active Title ID changes.
- The real-PS3 Wheelman finding is specific to BLUS30262 APP_VER 01.01; the 01.00 version is not treated as equivalent.
- The real-PS3 Need for Speed Rivals finding is APP_VER 01.03 and uses two writes. It is therefore present as a manual-only profile, not an automatic patch.

PSUF also contains untested entries, native-60-FPS notes, game-speed fixes and graphics-patch research. These are useful research leads, not automatic authorization to write memory. In particular, direct PS3MAPI set-memory writes without an expected-original-byte check are not used by PS3 SCALE's automatic path.

### 3. webMAN MOD — script and memory-patch behavior

- [webMAN MOD source](https://github.com/aldostools/webMAN-MOD)
- [webMAN script implementation](https://github.com/aldostools/webMAN-MOD/blob/master/include/feat/script.h)
- [PS3MAPI server implementation](https://github.com/aldostools/webMAN-MOD/blob/master/include/ps3mapi/ps3mapi_server.h)

The current script uses webMAN's guarded `/patch.ps3` search/replace endpoint with an expected-original-byte signature. It does not use a blind `setmem` write. The delayed script uses webMAN's `wait`, `abort if xmb`, `abort if not titleid`, `logfile` and `log` commands. PS3MAPI is started through webMAN's `/netstatus.ps3?start-ps3mapi` endpoint when it is not already active.

### 4. ArtemisPS3

- [ArtemisPS3 source](https://github.com/bucanero/ArtemisPS3)

Artemis remains the manual route for NCL/cheat-code research and multi-write experiments. An Artemis code or an RPCS3 patch is not automatically considered portable to a real PS3. The address, game build, memory layout and expected bytes must match the actual console title.

## Implemented in Alpha 0.39

### PS3 game launch

1. Match the scanned game's exact Title ID and APP_VER.
2. Permit automatic apply only for `A_HARDWARE_TESTED` profiles with exactly one write.
3. Preserve the expected original bytes and search window in the generated webMAN request.
4. Start or verify PS3MAPI automatically before arming the script.
5. Write a one-launch webMAN script. It waits for the profile's configured delay (120 seconds for the current automatic entries), in two-second chunks.
6. Each wait chunk aborts if the console returns to XMB or the active Title ID changes.
7. Submit the guarded patch request and log that it was sent to `/dev_hdd0/game/PS3SCALE1/USRDIR/profile_apply.log`.
8. Remove the one-launch script after a completed launch attempt.

The log records a request, not proof of a successful memory write. webMAN's patch endpoint does not provide PS3 SCALE with a post-write memory readback. Users must verify actual gameplay and frame pacing.

### Profile database

- 34 single-write profiles are marked `A_HARDWARE_TESTED`: community-reported real-PS3 test, exact ID/version and usable expected bytes.
- 33 entries are marked `B_COMMUNITY_MANUAL`: version/source conflicts, reported side effects, missing expected-original bytes, or multi-write requirements (7 of the 33 catalogue rows contain multiple writes).
- Reference-only entries with no published original-byte signature are retained for visibility but cannot be automatically applied.
- Six PSUF `native60.csv` Title IDs are shown as `NATIVE_60_ADVISORY`: Call of Duty: Black Ops (BLUS30591/BLES01031), Call of Duty: Black Ops II (BLES01717), Shift 2 Unleashed (BLUS30580), and Need for Speed: ProStreet (BLES00176/BLUS30066). The source does not pin APP_VER, so these are title-level advisories only; exact-version profiles take precedence and no memory patch is applied.
- The runtime profile sync URL points to the same `feature/ps2-enhancement-engine` branch that contains this curated catalogue. Keep that branch available while Alpha 0.39 builds are in use, or update the URL when the catalogue is moved to a stable branch.
- Legacy eight-column catalog rows remain readable and default to a 120-second delay.
- New nine-column rows carry an explicit delay from 0 to 600 seconds.
- Multi-write profiles are never automatically applied in this build.

Notable manual-only decisions:
- Skate 2 is kept manual because independent testing reports a cutscene-only effect.
- Just Cause 2 is kept manual while the MAPI and PSUF write variants are reconciled.
- Resistance 2 is kept manual because the community list has a BLUS/BCUS Title ID inconsistency.
- Folklore is kept manual because the reported APP_VER values conflict.
- NFS Rivals 01.00 remains manual; the real-PS3-tested 01.03 two-write profile is separately catalogued and also remains manual.
- Brutal Legend, Midnight Club, Sleeping Dogs and other entries with reported reset/game-speed/timing risks remain manual.
- PSUF real-PS3 routes for Blur, RAGE, Far Cry 3, Far Cry 4, GTA IV Complete Edition and Fallout: New Vegas are retained as reference-only when the published source has replacement values but no expected-original bytes. These rows have zero guarded writes and cannot be auto-applied.
- Wheelman 01.00 and Just Cause 2 01.00/01.01 are represented as update advisories, not patch scripts.
- GTA V and other conflicting or unverified routes are not promoted to automatic apply.

### PS2 ISO launch

When the user chooses CROSS on a PS2 ISO:
1. Find a CONFIG entry for the exact disc serial and detected hardware type.
2. If a syntactically valid CONFIG of the selected hardware type is already installed, preserve and use it. This is a validity check, not a byte-for-byte proof that the file is identical to the current catalogue download.
3. Otherwise download the exact CONFIG, validate it, create/verify the original backup and install atomically.
4. Launch the ISO only after a successful install.
5. If ordinary network/download/validation fails, preserve the original and fall back to the original/default netemu CONFIG. If the CONFIG/rollback state changed unexpectedly, stop and ask for review.

The PS2 ISO/EBOOT bytes remain read-only. CONFIG installation is a reversible sidecar operation, not a 60 FPS patch.

## Known limitations

- A 120-second delay is a conservative starting point, not a universal timing guarantee. Some titles need a main-menu-specific or pre-load action and remain manual.
- A one-write patch can still have side effects. The expected-byte guard prevents writing to an unexpected memory pattern; it does not prove correct game behavior.
- Multi-write profiles need a transactional design: validate every original word first, apply in a controlled sequence, read back every write, and roll back already-written words if any step fails. This is not yet implemented.
- There is no automatic in-game FPS or frame-time measurement. The hardware-test report records manual before/after results.
- A 60 FPS unlock cannot remove CPU/GPU bottlenecks or guarantee correct physics, audio, FMV and save behavior.
- PS2 CONFIG profiles improve per-title netemu compatibility; they do not imply native HD output or universal 60 FPS.
- No general-purpose PS3 upscaler or universal resolution enhancer is claimed.

## Physical acceptance checklist

Before promoting any profile beyond community-tested:
- Record console model/CECH code, CFW/HEN, firmware, webMAN and PS3MAPI versions.
- Confirm the exact Title ID and APP_VER on the console.
- Record baseline FPS/frame pacing in the same repeatable scene.
- Apply the guarded patch and record patched FPS/frame pacing.
- Check gameplay timing, physics, audio, FMVs, menus, controls, save/load and at least a 20-minute session.
- Restore or remove the profile and verify the original behavior returns.
- Keep the profile manual if any test is ambiguous or regresses.

The target console still requires this physical acceptance pass. A successful host test or PKG build is not a hardware test.
