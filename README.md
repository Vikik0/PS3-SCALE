# PS3 SCALE

PS3 SCALE is a PS3 homebrew application for managing PS3/PS2 game libraries and title-specific enhancement workflows. It is designed around read-only game discovery, exact title/version matching, reversible PS2 CONFIG operations, and guarded webMAN/PS3MAPI integration.

## Current development snapshot

- Application: **Alpha 0.44**
- Package metadata: `APP_VER=00.44`, `VERSION=00.44`
- Package ID: `PS3SCALE1`
- Development branch: `feature/ps2-enhancement-engine`
- Review: [Draft PR #20](https://github.com/Vikik0/PS3-SCALE/pull/20), targeting `design/splash-transitions-ui-v6`

Alpha 0.44 keeps the guarded PS3 one-launch optimizer and adds a default offline PS2 sharp-pixel profile. PS3 profiles require exact Title ID + APP_VER and an `A_HARDWARE_TESTED` single-write trust tier; PS3MAPI is started automatically when possible, then the one-launch webMAN script waits 120 seconds in two-second chunks and aborts if the console returns to XMB or the active Title ID changes. The expected original bytes are checked by webMAN's guarded `/patch.ps3` request, and a local log records that the request was sent (not that the write was verified). 34 profiles are eligible for this guarded path; 33 reported/conflicting/reference-only/multi-write profiles remain manual-only. Six additional Title ID-level native-60 advisories are shown as “no patch required” and never trigger a memory write. For PS2 ISOs, ordinary launch and Auto Enhance preserve an existing recognized CONFIG or create a local sharp-pixel (`0x44`) profile with L2H (`0x46`) where firmware supports it; neither path downloads files. Exact game-specific NET/CUSTOM/ENC downloads remain a separate explicit action. The PS2 Enhancer now includes an R1 read-only combined-patch audit for exact-match FPS, widescreen, 480p and interlace-related EE candidates: it reports duplicate/conflicting EE addresses and the 32-write limit without merging or writing CONFIG. A clean address audit does not prove gameplay compatibility. Original ISO/EBOOT files remain read-only. See [PS2 enhancement engine](PS3-SCALE-Alpha-0.2/docs/PS2_ENGINE.md) and [optimizer research and safety model](PS3-SCALE-Alpha-0.2/docs/PS3_OPTIMIZER_RESEARCH.md). Physical-console validation is still required.

## Current features

### Game library
- Scans installed PS3 titles, PS3 folders/ISOs, PS2 Classics and supported PS2 ISO formats.
- Reads PARAM.SFO and ISO metadata for Title ID, APP_VER and disc serial information.
- Provides separate PS3/PS2 views, search, sorting, favorites, recents and game details.
- Scanning is read-only; original game folders, EBOOT files and ISO images are not modified.

### Online catalogue and community NCL files
- HTTPS catalogue refresh with certificate verification, response-size limits and validated cache replacement.
- Exact Title ID, inferred region and APP_VER matching for profile eligibility.
- Community NCL installation is limited to reviewed `GRAPHICS_FPS` entries and Artemis USERLIST paths.
- Download verification checks indexed byte size and GitHub Git-blob SHA-1 before installation.
- Temporary/permanent NCL storage modes are available.
- NCL files are not executed or automatically applied by PS3 SCALE; users review and select them in Artemis.

### FPS profiles and game launch
- One-launch webMAN profile scripts are restricted to `A_HARDWARE_TESTED` single-write community profiles with exact Title ID + APP_VER matches.
- PS3MAPI is started automatically when possible; the script waits the profile delay (120 seconds for current automatic entries) in two-second chunks and aborts on XMB or Title ID change.
- The expected original bytes are checked by webMAN's guarded patch search. The app logs that the request was sent but does not claim a post-write memory readback.
- Multi-write, version-conflicting and otherwise manual-only profiles are never automatically applied.
- Six PSUF Title ID-level native-60 advisories are displayed without a patch; because the source does not pin APP_VER, they are advisory-only. Exact-version profiles take precedence.
- Alpha 0.39 downloads this curated profile catalogue from the `feature/ps2-enhancement-engine` branch; keep the branch available while this build is deployed.
- If safe profile arming is unavailable, the app can fall back to an unmodified webMAN launch when the selected game identity is still valid.
- Foreign webMAN scripts are not overwritten or removed.

### PS2 CONFIG Manager and Enhancer
- Builds restricted netemu CONFIG profiles for supported PS2 ISO sidecars; PS2 Classics use exact encrypted ENC files only through the separate manual-download action.
- Supports verified backup, restore, guarded replacement and rollback; existing backups and rollback files are not silently overwritten.
- Auto Enhance and CROSS on a supported PS2 ISO are offline: when no existing external CONFIG or exact bundled title CONFIG is present, create a local sharp-pixel (`0x44`) profile and add L2H (`0x46`) on firmware 4.40+; it can upgrade only an exact older PS3 SCALE-generated generic profile after backup verification, while preserving user/community CONFIG files. No CONFIG download is started automatically. PS2 Classics still require an exact encrypted ENC CONFIG.
- Shows the exact detected boot serial and PCSX2 ELF hash before exposing per-title FPS, 16:9 and 480p code-patch candidates.
- R1 opens a read-only combined-patch audit for the exact boot serial + ELF hash; it distinguishes identical overlaps, conflicting replacement words and the 32-unique-write CONFIG limit. It never applies or merges patches.
- Requires a second CROSS confirmation before writing an experimental EE patch; CIRCLE or D-pad navigation cancels the pending action.
- Detects an exact already-installed patch and refuses partial/conflicting overlaps without changing CONFIG.
- All code-patch candidates remain experimental until tested on the target PS3; no universal 60 FPS or native-HD result is claimed.
- Exports a hardware-test report with exact game identity, console detection, CONFIG safety state and a repeatable before/after test checklist; measurements remain manual.
- The original ISO, EBOOT and installed game files remain read-only.

### Interface and settings
- Controller-operated UI with English, Arabic and Spanish layouts.
- Background workers for scanning and network operations.
- Two-track music controls, volume, animation, language and enhancement-storage preferences.
- Companion launch shortcuts for Apollo Save Tool and Artemis PS3.
- Real Before/After screenshots are shown only when a genuine exact Title ID + APP_VER pair is available.

### Persistence and support reliability — Alpha 0.33
- Support reports are saved as atomic JSON outbox files with stable UUIDs.
- Pending reports survive app restarts and can be retried from Help & Support.
- The public support endpoint reads request bodies with a strict 12 KiB streaming cap and rejects invalid UTF-8 before JSON parsing.
- Help & Support warns users not to include PSN IDs, passwords or account tokens; its form and delivery/error messages are localized in Arabic and Spanish.
- Server responses are mapped to retry guidance; successful sends remove only the matching pending file.
- The dedicated Supabase migration and Edge Function are prepared, but live reporting stays disabled until a separate Supabase Free Plan organization is created, the isolated project is deployed, and its publishable key/URL are configured. Do not create it under the existing VIKIK Pro organization.

### Persistence and download safety — Alpha 0.33
- Settings and favorites are saved through unique exclusive temporary files, fsync and atomic rename.
- One-launch webMAN scripts refuse existing temporary files and symlink paths.
- HTTPS downloads use unique O_EXCL temporary names; stale files do not block future attempts.
- Failed downloads do not delete pre-existing destination files.
- Host regression tests cover atomic writes, symlink safety and download-failure cleanup.

## Safety and known limitations

- `A_HARDWARE_TESTED` means community real-PS3 testing for the exact title/version; it is not a PS3 SCALE lab result or proof for every console model. The user's own CECH model still needs physical acceptance testing.
- Git-blob SHA-1 is an integrity check, not a cryptographic signature. Signed catalogue/update manifests remain future work.
- There is no universal AI upscaler, frame generation, or guaranteed 60 FPS.
- Genuine Before/After screenshot pairs are not bundled for every title; the app does not substitute concept art for missing captures.
- The online support-report endpoint is intentionally disabled until a dedicated PS3 SCALE project is deployed inside a separate Supabase Free Plan organization. The connected account currently exposes only VIKIK (Pro), so no project has been created. Reports can still be saved to the console's local outbox. Existing unrelated projects must not be reused.
- Physical PS3 validation is still required for installation, UI navigation, music, webMAN/PS3MAPI behavior, Artemis NCL loading, PS2 CONFIG behavior and real game stability.

## Research references

- [PS3 optimizer research and safety model](PS3-SCALE-Alpha-0.2/docs/PS3_OPTIMIZER_RESEARCH.md)
- [DoSpamu community-tested patches](https://github.com/DoSpamu/RPCS3toArtemisPatches)
- [PSUF hardware findings and patch database](https://github.com/RafJaeger/psuf-ps3)
- [webMAN MOD script and PS3MAPI implementation](https://github.com/aldostools/webMAN-MOD)
- [ArtemisPS3](https://github.com/bucanero/ArtemisPS3)

## Build and test

Build environment: PS3DEV / PSL1GHT / Tiny3D and the dependencies listed in the Makefile.

```sh
export PS3DEV=/usr/local/ps3dev
export PSL1GHT=$PS3DEV
export PATH=$PATH:$PS3DEV/bin:$PS3DEV/ppu/bin:$PS3DEV/spu/bin
make clean
make pkg
```

Run host-side regression tests:

```sh
make host-test
# or
./scripts/test_host.sh
```

For installation, download the latest successful **GNPDRM PKG** artifact from [GitHub Actions](https://github.com/Vikik0/PS3-SCALE/actions). Test on a compatible CFW/HEN console before treating any hardware-dependent feature as complete.

## Documentation

- [Arabic setup and feature guide](PS3-SCALE-Alpha-0.2/README_AR.md)
- [UI flow](PS3-SCALE-Alpha-0.2/docs/UI_FLOW.md)
- [Game enhancement lifecycle](PS3-SCALE-Alpha-0.2/docs/GAME_ENHANCEMENT_WORKFLOW.md)
- [Online database and NCL safety](PS3-SCALE-Alpha-0.2/docs/ONLINE_DATABASE.md)
- [PS2 CONFIG engine](PS3-SCALE-Alpha-0.2/docs/PS2_ENGINE.md)
- [Device test matrix](PS3-SCALE-Alpha-0.2/docs/TEST_MATRIX.md)
- [Roadmap](PS3-SCALE-Alpha-0.2/docs/ROADMAP.md)
- [Build status](PS3-SCALE-Alpha-0.2/docs/BUILD_STATUS.md)
- [Dedicated support backend setup](supabase/README.md)
