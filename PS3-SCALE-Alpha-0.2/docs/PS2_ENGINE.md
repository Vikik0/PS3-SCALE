# PS2 game enhancement on PS3

## Hardware and emulator path

A CECH-25xx PS3 Slim does not contain the PS2 Emotion Engine / Graphics Synthesizer hardware found in early backward-compatible FAT models. PS2 titles on Slim/Super Slim systems run through Sony's software-emulation path, `ps2_netemu`. CFW enables homebrew access; it does not turn a Slim into a hardware-backward-compatible PS3.

PS3 SCALE now selects the PS2 ISO mount route from positively detected hardware: Slim/Super Slim uses `ps2_netemu.self`; known FAT systems use webMAN's `ps2_emu.self` default selector, allowing Cobra/webMAN to choose the model's GX or SOFT emulator; unknown hardware receives no forced selector. The CONFIG backend is derived by the same tested hardware helper: NET for Slim/Super Slim, GX for CECH-C/E, and SOFT for other known FAT models. Exact NET/GX/SOFT entries win, and CUSTOM is the only cross-backend fallback. A NET CONFIG is never substituted for GX or SOFT, or vice versa. Before a CUSTOM fallback is installed or recognized, its payload is checked against the detected backend. The validator walks known CONFIG command boundaries (including parameter lengths and the terminator), so `0x0A` parameter values are not mistaken for opcodes; it rejects actual NET-only `0x0A` commands and unclassifiable CUSTOM streams on GX/SOFT hardware.

Netemu-only local profiles and EE code patches are enabled only when syscall hardware detection positively identifies a PS3 Slim or Super Slim. In particular, command `0x0A` is not treated as portable across emulators. Exact downloads require a pinned file size and Git blob SHA-1 for every backend; unpinned discovery rows remain visible but cannot be installed. The original ISO, EBOOT and installed game package remain untouched.

## HEN and CFW PS2 ISO routing

PS3 SCALE checks the documented PS3HEN syscall 8 detection opcode (`0x1337`) at startup. When HEN is positively detected, plain PS2 ISO launch, netemu ISO enhancement, ISO CONFIG downloads and game-code patch actions are disabled. This matches webMAN MOD's documented HEN restriction: HEN lists encrypted `.BIN.ENC` PS2 Classics only, and those must be launched through the PS2 Classics Launcher. The encrypted Classics path remains available; the app does not block or rewrite those files. On CFW, the existing plain-ISO path remains available subject to hardware/backend checks. A non-matching syscall response is not claimed to prove CFW; it simply does not activate the HEN-only block.

## CONFIG installation and rollback

Every downloaded CONFIG is validated in a temporary file against its pinned size, Git blob SHA-1 and format before installation. Installation uses bounded staging and atomic rename, then re-checks the installed target's size/hash. Restore also reads the target back after its atomic rename and compares it byte-for-byte with the immutable backup; a mismatch is reported as a failed restore while the rollback snapshot is retained. If the active target is missing but an older rollback file remains, restore refuses to create a new target until that ambiguous recovery state is inspected. Offline bundle profiles and experimental game-patch CONFIGs are read back and compared with the exact expected bytes. If post-install verification fails, PS3 SCALE restores the previous CONFIG from its immutable backup, or removes the new sidecar if no file existed before. If rollback itself fails, the UI displays a hard warning not to start the game until the CONFIG is inspected or restored. A pre-existing rollback file blocks a new replacement unless it is byte-identical to the immutable backup and current CONFIG. This also applies when the target CONFIG is missing: stale backup and rollback files are preserved and prevent a new sidecar from being created beside ambiguous transaction history. This avoids attaching an old game's backup to a different game that reuses the same filename. The staged file and old recovery files are preserved until the conflict is resolved.

## What the PS2 enhancement controls actually do

The local profile builder emits only a small, allow-listed CONFIG:

| Option | CONFIG command | Actual effect | Limit |
|---|---|---|---|
| Sharper pixels | `0x44` | Disables the emulator smoothing filter | Can make edges look more jagged; it is not an HD upscale |
| L2H performance | `0x46` | Enables the documented L2H improvement | Title-dependent; not a universal FPS increase |
| EE cache optimization | `0x21` + value `0` | Reduces costly EE instruction-cache emulation work | Advanced opt-in only; can break timing or compatibility; requires netemu firmware 3.70+ |
| Conservative frame pacing | `0x48` + mode `1` + delay `20000` | Uses the documented No-IPU / conservative VSYNC-delay preset | Timing experiment; not an FPS unlock and not enabled by default |
| Pressure-sensitive controls | `0x50` | Enables analog pressure-sensitive buttons | Optional; off by default; requires CONFIG revision 4.78+ |

The `0x48` values are serialized little-endian as two 32-bit parameters. The command is documented for newer netemu builds (4.45-era and later); PS3 SCALE checks the detected firmware and locks this option below 4.45 or when the version is unknown. Pressure-sensitive command `0x50` requires firmware 4.78 or later and is likewise locked below that version or when firmware detection fails. The builder exposes only the conservative frame-pacing preset documented in official CONFIG examples. The `0x21` instruction-cache option is now available as a separate advanced toggle on confirmed netemu hardware with firmware 3.70 or newer; it is never enabled by default. Auto Enhance includes it only if the user explicitly turns it on, and it must be tested per title. The command can change emulation behavior, so a boot or FPS improvement is not assumed. Generated profiles end with the empty `0x00` terminator. A Title ID / multidisc footer must remain the final data in the CONFIG; append-only patching inserts its new command immediately before that footer and preserves the footer byte-for-byte.

### Display scaling is a separate layer

Sony's XMB exposes `Settings > Game Settings > PS / PS2 Upscaler` and `PS / PS2 Smoothing`. PS3 SCALE now provides a `TRIANGLE: DISPLAY GUIDE` overlay for these global settings.

The official [PS3 Game Settings manual](https://manuals.playstation.net/document/en/ps3/current/settings/gamesettings.html) describes:
- `Normal`: upscale while preserving the original aspect ratio; this is the recommended starting point.
- `Full Screen`: stretch to fill the screen and change the aspect ratio.
- `PS / PS2 Smoothing`: reduce jagged edges, with possible softening/blur. For a sharper pixel look, test it Off; the in-game `0x44` option also disables netemu smoothing for supported PS2 ISO profiles.

The separate `Display Settings > Video Output Settings` menu chooses supported output modes such as 720p/1080p. This upscales the output signal; it does not render PS2 games natively at HD. These settings are global, and PS3 SCALE does not change them automatically.

## What can and cannot produce 60 FPS

There is no safe universal switch that turns every PS2 game into native 60 FPS. A PS2 game may be designed for 30 FPS, 50 Hz PAL timing, 59.94 Hz NTSC timing, or a variable frame rate. Raising the display output to 60 Hz is not the same as raising the game's simulation and rendering rate.

The PS3 netemu CONFIG format does include command `0x0A` (`EE_INSN_REPLACE32`), which can replace exact 32-bit EE instructions and is documented as netemu-only with a maximum list count of 32. The app therefore fails closed unless a Slim / Super Slim platform ID is positively detected; FAT / hardware-backward-compatible and unknown models cannot apply these records through this path. Each entry contains an EE offset, expected original 32-bit word and replacement word. The builder supports only nonzero, aligned mode-0 EE addresses below `0x10000000` and rejects duplicates or unverified address modes. This is a plausible foundation for carefully curated per-game code patches. It is not a generic FPS unlock: a valid patch needs the exact game serial, region, revision, EE address/mode, original opcode and replacement opcode. A wrong address or expected opcode can break the title.

PCSX2 `.pnach` files are not drop-in PS3 CONFIG files. Some entries are runtime data writes, some target code, and some depend on emulator-specific behavior. PS3 SCALE now generates an additional build-time catalogue from 4,719 pinned PCSX2 patch files. The generator accepts only unconditional EE `word` writes from recognized 60 FPS, 16:9 widescreen, no-interlacing and explicitly identified 480p/video-mode sections. It rejects extended/conditional writes, unsupported data types, invalid addresses, duplicate writes, oversized lists and ambiguous records. The existing runtime still verifies the exact serial + ELF CRC, executable segment mapping and original opcode before allowing a write. It resolves root-level or nested ISO9660 boot paths, assembles bounded multi-extent files, extracts the boot ELF, matches the PCSX2 serial + XOR ELF hash, maps each EE address through an executable `PT_LOAD` segment, reads the original 32-bit word, and creates a guarded netemu `0x0A` entry. It does not import arbitrary `.pnach` files, accept unsupported patch types, or guess offsets.

Artemis PS3 is not treated as a generic runtime cheat injector for a PS2 game inside `ps2_netemu`. The hand-curated baseline contains eleven experimental 60 FPS candidates; the build-generated catalogue adds further exact-CRC candidates when their source sections meet the strict netemu conversion rules. The latest successful host run generated 3,316 records from 4,719 source files: 61 FPS, 3,076 widescreen, 94 480p and 85 no-interlacing candidates (14,966 replacement words; 1,655,900-byte generated include). The generator excludes explicit EE-overclock/cycle-rate and soft-lock workarounds; CI reprints the counts on every pinned-source build. The user must select the Enhancer action to apply a patch; games are not silently modified during launch. The catalogue does not promise a working 60 FPS result until tested on the actual PS3 Slim, and it does not convert arbitrary PCSX2 cheats. The generated records are sorted by exact serial, ELF hash and patch kind; runtime lookup uses binary search rather than scanning all 3,316 entries. The small hand-curated baseline retains priority.

## PS3 SCALE implementation

The PS2 Enhancer screen now provides:
- Probe the selected ISO boot ELF on entry and show the exact boot serial + PCSX2 ELF hash, alongside FPS, 16:9, 480p and no-interlacing match availability; these actions are gated behind confirmed Slim / Super Slim netemu hardware.
- Validate every candidate patch address against a file-backed executable ELF segment before showing it as available; the apply path repeats this check.
- Host CI exercises the 36 hand-curated baseline candidates against a synthetic executable `PT_LOAD` ELF segment, and separately validates the generated catalogue's serial/hash keys, source pin, write limits and address constraints. The real runtime rechecks every candidate against the selected game's actual boot ELF.
- Require a two-step CROSS confirmation before writing any experimental EE code patch. The review overlay lists every EE address, original word read from the selected boot ELF, replacement word, exact title, serial, hash and write count. CIRCLE or changing the selected row cancels the pending action without changing CONFIG.
- Re-read every original opcode immediately before writing and refuse the install if any opcode differs from the review preview, even if the serial/hash still appears to match.

- `0x44` sharper-pixel mode is enabled by default for new local profiles; it disables netemu smoothing and can make edges look more defined, but aliasing may increase.
- `0x46` L2H is added by default when the detected netemu firmware is 4.40 or newer; on older supported netemu firmware the visual profile uses `0x44` alone.
- Auto Enhance applies this generic profile only to a supported PS2 ISO with a verified boot identity and no existing external CONFIG or exact bundled title CONFIG. It may upgrade only an exact PS3 SCALE-generated generic profile from an earlier version, after backup/rollback checks; user and community CONFIG files are preserved.
- Optional conservative `0x48` frame-pacing toggle (off by default and explicitly experimental).
- Optional `0x21` EE instruction-cache optimization toggle (off by default; advanced and potentially compatibility-affecting).
- Exact-match 480p progressive-output patches for thirteen PAL titles; unsupported patch types are rejected.
- Exact-match no-interlacing game-code patches when the PCSX2 source section contains only safe direct EE word writes; mixed/extended sections are excluded.
- Local netemu CONFIG generation for PS2 ISO sidecars only on confirmed Slim / Super Slim hardware; PS2 Classics require an exact matching encrypted ENC file.
- Refuse to replace any existing CONFIG with a minimal local profile, preserving community and previously installed settings. The separate game-patch path can append to compatible CONFIGs without discarding their commands.
- Append exact-match experimental `0x0A` code-patch entries immediately before an existing Title ID / multidisc footer, preserving every original byte and command. Official CONFIGs with older revision words are supported for append-only installs.
- Existing `0x0A` patch lists are merged only when the complete CONFIG uses the validated PS3 SCALE allow-listed command subset. An existing patch stream in an arbitrary official/community CONFIG is refused rather than guessed or rewritten.
- Detect an exact already-installed patch and report it without rewriting CONFIG. Partial overlaps or the same address with different original/replacement words are rejected as conflicts.
- Automatic byte-for-byte backup before replacing an existing CONFIG. If the saved backup no longer matches the current file, restore it before applying a different profile; the backup is never silently replaced.
- Exclusive temporary-file staging, validated generated bytes, atomic install, retained rollback, and restore.
- Download of an exact title/serial CONFIG from the existing catalogue.
- Clear notice that L2H, smoothing, frame pacing and the opt-in EE cache experiment do not themselves unlock 60 FPS; the separate game-specific patch is experimental. XMB scaling remains separate.

For ISO files the target remains `<game.iso>.CONFIG` beside the ISO. No bytes are written into the ISO itself. PS2 Classics ENC files continue to use the existing webMAN PS2CONFIG directory and exact catalogue matching; the local plaintext builder is intentionally disabled for Classics.

## Initial game-specific patch catalogue

The first FPS candidate is **Ed, Edd n Eddy: The Mis-Edventures (NTSC-U)** from the pinned PCSX2 patch repository:
- Serial: `SLUS_212.60`
- PCSX2 ELF hash: `B0AE2D8A`
- Patch: `patch=1,EE,00161860,word,2C620000`
- The source patch is pinned to [PCSX2 patch repository commit 1fd9810](https://github.com/PCSX2/pcsx2_patches/blob/1fd98102b8e2fffe3e0c29aab55339d48af0ffe5/patches/SLUS-21260_B0AE2D8A.pnach).

The pinned PCSX2 source files also contain exact 16:9 widescreen sections for twelve titles. SCALE converts only their `patch=1,EE,...,word,...` entries into guarded netemu `0x0A` lists, reading every original word from the exact matched boot ELF:

| PS2 title | Serial | ELF hash | 16:9 writes |
|---|---|---:|---:|
| Scooby-Doo! Night of 100 Frights | SLUS_203.49 | 10B1F370 | 8 |
| Teen Titans | SLUS_211.83 | E1F17139 | 13 |
| Disney's Kim Possible - What's the Switch | SLUS_214.37 | 86B490D1 | 7 |
| Jimmy Neutron: Jet Fusion | SLUS_206.96 | FCC09959 | 3 |
| 7 Sins (PAL-M) | SLES_532.80 | 52DEB87B | 9 |
| Shadow Hearts (NTSC-U) | SLUS_203.47 | 8BE3D7B2 | 5 |
| Teenage Mutant Ninja Turtles 2: Battle Nexus (PAL-M5) | SLES_530.17 | C7375C85 | 2 |
| Obscure (NTSC-U) | SLUS_207.77 | A06047D6 | 6 |
| Armored Core 3 (PAL-E) | SLES_513.99 | DE5AF9A8 | 4 |
| Bionicle (NTSC-U) | SLUS_208.18 | 8371B27B | 2 |
| Tom Clancy's Splinter Cell: Double Agent (PAL-M3) | SLES_538.27 | 6BD0E9C2 | 1 |
| La Pucelle: Tactics (PAL) | SLES_529.78 | 474EC389 | 7 |

These are aspect-ratio/game-camera patches, not HD texture replacements or native-resolution upscaling. PCSX2-only `gsaspectratio=16:9` metadata is not copied into netemu CONFIG; the EE instruction words adjust the game's projection, while the actual PS3 display ratio and scaling remain controlled by the XMB settings. They remain experimental until tested on the target PS3; the ISO is never rewritten.

### 480p progressive-output patches

The pinned PCSX2 commit also contains simple word-only 480p sections for thirteen PAL titles. SCALE adds these as a separate exact-match patch type:

| PS2 title | Serial | ELF hash | EE word writes |
|---|---|---:|---:|
| Crash of the Titans (PAL-R) | SLES_548.43 | AEFD7D25 | 3 |
| George of the Jungle (PAL-M) | SLES_549.75 | 278B7BEA | 3 |
| Syberia (PAL) | SLES_513.93 | D1ACD489 | 1 |
| Crash of the Titans (PAL-M) | SLES_548.41 | ECA6BFC5 | 3 |
| Medal of Honor: European Assault (PAL-M) | SLES_533.32 | BB70FFB9 | 3 |
| SpongeBob SquarePants: Battle for Bikini Bottom (PAL-F) | SLES_536.23 | 9ADA98B4 | 5 |
| Star Wars: Episode III - Revenge of the Sith (PAL-M3) | SLES_531.55 | 99AD19EE | 3 |
| Commandos: Strike Force (PAL-M) | SLES_527.68 | 5E1161DF | 4 |
| The Punisher (PAL-S-I) | SLES_530.49 | 5AC5D875 | 3 |
| Driver: Parallel Lines (PAL-M) | SLES_540.27 | D720770D | 3 |
| kill.switch (PAL-M) | SCES_521.24 | 91A65EAE | 3 |
| Space Chimps (PAL-M) | SLES_553.40 | C423A2DC | 3 |
| Cold Fear (PAL-M) | SLES_531.58 | E38A0AB6 | 2 |

Only `word` writes are converted; files using `extended`, byte writes or conditional runtime codes are excluded. PCSX2-only `gsinterlacemode=1` metadata is not copied into netemu CONFIG; only the game's EE instruction writes are imported. The actual 480p signal must therefore be confirmed on a physical PS3 and display, rather than inferred from a successful CONFIG write. The kill.switch source notes that FMVs remain PAL even when the 480p startup mode is selected. This selects a 480p game mode where the title supports it; the PS3 XMB upscaler can then scale the output to the selected display mode. It is not a native 720p/1080p renderer, and some titles may show offset or FMV issues, so test per title and restore the backup if needed.

PCSX2's patch filename hash is not standard CRC32: its game ELF hash is the XOR of little-endian 32-bit words across the boot ELF, matching PCSX2's `ElfObject::ReadAndGetCRC` implementation in [Elfheader.cpp](https://github.com/PCSX2/pcsx2/blob/51e3036bdb7cad7ae7e25ad8caa438b06f538c4e/pcsx2/Elfheader.cpp#L259-L289). PS3 SCALE resolves the BOOT/BOOT2 path from SYSTEM.CNF through nested ISO9660 directories, computes this same hash, and reads the original word only from a file-backed executable MIPS ELF segment. The converter can then create a netemu `0x0A` replacement entry with the exact original word as a guard.

The hand-curated experimental baseline contains eleven exact serial + ELF-hash FPS candidates from its original pinned PCSX2 patch commit. The current build additionally compiles the generated word-only catalogue from the newer pinned PCSX2 snapshot; generated counts and supported categories are reported by CI. The original hand-curated list is retained below for historical auditability:

| PS2 title | Serial | PCSX2 ELF hash |
|---|---|---|
| Ed, Edd n Eddy: The Mis-Edventures | SLUS_212.60 | B0AE2D8A |
| Scooby-Doo! Night of 100 Frights | SLUS_203.49 | 10B1F370 |
| Teen Titans | SLUS_211.83 | E1F17139 |
| Disney's Kim Possible - What's the Switch | SLUS_214.37 | 86B490D1 |
| Happy Feet | SLUS_214.55 | BAFEFC57 |
| The Ant Bully | SLUS_214.15 | E10A865B |
| Indiana Jones and the Staff of Kings | SLUS_218.85 | B15F0BD6 |
| Jimmy Neutron: Jet Fusion | SLUS_206.96 | FCC09959 |
| Shin Megami Tensei - Devil Summoner 1 | SLPM_662.46 | 67D76160 |
| Manhunt | SLUS_208.27 | 38DEA143 |
| Pirates of the Caribbean: The Legend of Jack Sparrow | SLUS_211.10 | 632E3976 |

The Manhunt and Pirates of the Caribbean candidates each use one direct aligned `word` replacement from their pinned PCSX2 `[60 FPS]` sections; neither section notes an EE-overclock requirement. For Manhunt, only the FPS section is imported; its separate PCSX2 crane-bug fix is not included.

The Devil Summoner candidate uses the pinned PCSX2 `[60 FPS]` section's single aligned word replacement at `0x0011B560`; its same file's widescreen and no-interlacing sections are not imported. No EE-overclock requirement is noted in that FPS section.

Each source file's `[60 FPS]` section contains a single `patch=1,EE,...,word,...` replacement. The catalogue deliberately excludes PCSX2 extended writes, mode-2 addresses and patches whose notes require EE overclocking. These remain candidates, not hardware-verified PS3 patches. Every candidate must be tested on the target PS3 Slim for actual frame rate, timing, audio, cutscenes and stability before being marked verified.

Root-level and nested ISO9660 multi-extent SYSTEM.CNF / BOOT files are assembled from bounded, ordered extent chains. The reader rejects mismatched identifiers, unsupported special-file flags, extended attributes, interleaved files, non-sector-aligned continuation extents, oversized chains and chains longer than 32 records. Host fixtures exercise successful split reads and malformed-chain rejection.

Physical-console acceptance criteria and the per-title result register are maintained in [PS2_HARDWARE_TEST_REPORT.md](PS2_HARDWARE_TEST_REPORT.md).

## Source catalogue audit — 2026-12-02

The experimental catalogue was manually compared with the exact pinned PCSX2 patch repository commit `1fd98102b8e2fffe3e0c29aab55339d48af0ffe5`:

- 36 catalogue records across 32 unique `.pnach` source files.
- 11 direct-word FPS candidates, 12 direct-word 16:9 candidates and 13 direct-word 480p game-code candidates.
- Every imported address/value pair matches the relevant upstream `[60 FPS]`, `[Widescreen 16:9]` or `[480p Mode]` section.
- For Splinter Cell: Double Agent, only the 16:9 section is imported. Its separate 16:10 and 15:10 values are intentionally excluded.
- Extended, byte, conditional, mode-0 and EE-overclock-dependent FPS entries are not imported into the netemu catalogue.

This confirms source-data parity, not compatibility or performance on a PS3. All entries remain **NOT TESTED** until physical-console measurements are recorded.

Candidate validation now also rejects duplicate EE addresses, unsupported patch kinds, lists over the netemu 32-write limit, and any candidate whose replacement word is already present in the boot ELF. This avoids presenting a no-op or malformed candidate as applicable. The same validation runs again immediately before the CONFIG is written.

## Offline Universal PS2 Auto Enhancer — Alpha 0.44

The one-action Auto Enhance path is now deliberately offline. It does not query the online CONFIG index and never downloads NET, CUSTOM or ENC files. This keeps the automatic path deterministic and avoids replacing a user's setup with an external file.

### Automatic path

1. For a PS2 ISO, the app re-reads the disc serial from the ISO's actual SYSTEM.CNF and, on supported netemu hardware, confirms the boot ELF identity. It never selects a CONFIG using a filename-derived serial.
2. Before generating anything, the app checks the sidecar path and recognizes an existing CONFIG from its bounded file size and format signature. A recognized file is preserved even if that title is absent from the online index; the app does not parse or rewrite unknown community command streams. An invalid, oversized or mismatched target blocks automatic writes.
3. If no CONFIG exists and the detected console is a supported Slim / Super Slim using `ps2_netemu`, the app builds exactly the allow-listed options the user selected (and the detected firmware supports) in memory, then installs them locally as an ISO sidecar. L2H (`0x46`) requires firmware 4.40+; the advanced EE cache option (`0x21`) requires 3.70+ and is included only after the user explicitly enables it. No network request is made.
4. If the hardware, firmware, boot identity or target cannot be verified, Auto Enhance makes no change. Game launch may continue with the emulator's default settings when no unsafe CONFIG is present.
5. PS2 Classics remain different: their CONFIG is encrypted `.ENC`, so the app does not invent or generate a plaintext replacement. Auto Enhance preserves an existing ENC with the expected signature and size bounds; otherwise it reports that no offline profile is available.

Exact game-specific NET/CUSTOM/ENC downloads remain available only through the separate, explicit `DOWNLOAD EXACT GAME CONFIG` action. Those downloads retain the pinned source, exact file-size and Git blob SHA-1 checks, temporary-file validation, backup and atomic install. They are not part of Auto Enhance or ordinary game launch.

### What the offline profile does — and does not do

- L2H (`0x46`) is a documented performance hint for titles that use the relevant GS download path. It is not a guaranteed FPS boost and is not expected to improve every title.
- Alpha 0.44 defaults to a sharper-pixel profile (`0x44`) and adds L2H (`0x46`) when firmware supports it. This changes emulator smoothing behavior; it does not raise the game internal resolution, replace textures, or guarantee a performance gain.
- Frame pacing (`0x48`) and the advanced instruction-cache experiment (`0x21`) remain opt-in and title-sensitive. Game-code patches remain separate exact-match actions.
- There is no universal PS2 HD upscaler, frame generation switch or safe 60 FPS unlock. XMB PS / PS2 upscaling and smoothing remain separate global display settings; the in-app guide recommends Normal upscaling and Smoothing Off, but those global XMB settings still require a one-time manual change.
- The experimental FPS, widescreen, 480p and no-interlacing code patches still require exact serial + ELF-hash matches and explicit review. They are not silently applied.
- Existing CONFIG files are preserved; automatic mode does not overwrite a user's custom or community settings.

### Verified source coverage

The pinned webMAN-MOD PS2CONFIG index contains **131 NET records and 1,272 CUSTOM records** for **1,385 unique PS2 ISO serials**. The 1,403 records retain exact file sizes and Git blob SHA-1 values in `data/ps2_config_index.tsv`; host tests load the full index through the C parser and validate every NET/CUSTOM integrity record. Hardware-specific manual selection prefers NET over CUSTOM when both exist.

The online index remains useful for the explicit manual-download action, but the offline Auto Enhance path does not depend on its availability.

### Research references

- [webMAN-MOD PS2CONFIG database, pinned source](https://github.com/aldostools/webMAN-MOD/tree/9e2952e131d6fc7ccc717d9d224a74644328a591/_Projects_/updater/PS2CONFIG/USRDIR/CONFIG) (NET and CUSTOM folders)
- [PS2 netemu CONFIG command reference](https://github.com/aldostools/webMAN-MOD/blob/9e2952e131d6fc7ccc717d9d224a74644328a591/_Projects_/tools/ps2_netemu_config_commands.html)
- [PCSX2 patch catalogue snapshot used by experimental code patches](https://github.com/PCSX2/pcsx2_patches/tree/1fd98102b8e2fffe3e0c29aab55339d48af0ffe5)

## Next stage: broaden PS2 game enhancement coverage

1. Build a per-title validation matrix for 60 FPS, 16:9, 480p/Y-fix, FMV playback and controller behavior.
2. Add only source-pinned, exact serial + ELF-hash FPS, widescreen, 480p and no-interlacing patches that map safely to netemu `0x0A`; reject runtime writes, extended codes and emulator-specific behavior.
3. Test each candidate on the actual PS3 Slim; record frame rate, output mode, gameplay timing, audio, cutscenes and stability.
4. Expand the catalogue only after physical-console testing, and keep unsupported revisions disabled.
5. Never advertise 60 FPS unless the game itself sustains the target rate without broken physics, audio, cutscenes or timing.

## References

- [PS3 Developer Wiki — PS2 Emulation](https://www.psdevwiki.com/ps3/PS2_Emulation)
- [PS3 Developer Wiki — PS2 CONFIG command reference](https://www.psdevwiki.com/ps3/PS2_Emulation/PS2_Config_Commands)
- [webMAN MOD — ps2_netemu CONFIG command details](https://github.com/aldostools/webMAN-MOD/blob/6bd4425229544e60c5c8cfdcadb664dfb163d9f3/_Projects_/tools/ps2_netemu_config_commands.html)
- [PS3 Developer Wiki — official PS2 CONFIG examples](https://www.psdevwiki.com/ps3/PS2_Official_Configs)
- [PS3 Classics — CONFIG guide](https://github.com/ps3classics/ps2/blob/main/config-guide.html)
- [PS3 Classics — compatibility resources](https://ps3classics.github.io/ps2/)
- [Sony PS3 manual — Game Settings](https://manuals.playstation.net/document/en/ps3/3_10/settings/gamesettings.html)
- [PCSX2 — writing patches](https://pcsx2.net/docs/advanced/writing-patches)
- [PCSX2 patch repository](https://github.com/PCSX2/pcsx2_patches)
- [PSX-Place — PS2 netemu CONFIG discussion](https://psx-place.com/threads/w-i-p-configs-for-ps2_netemu-explained.15034/)

Host-side tests validate CONFIG serialization and safe file staging. They do not prove game compatibility or a real FPS gain. Physical-console validation remains required.

## PS2 ISO routing and CONFIG sidecar location

A practical integration failure was found in the first implementation: webMAN MOD does not always run an external USB PS2 ISO from its original USB path. On CFW it caches non-primary-drive PS2 images to `/dev_hdd0/PS2ISO/<filename>` and mounts that cached copy. A CONFIG written beside the USB source is therefore ignored by netemu.

PS3 SCALE now resolves the CONFIG path using webMAN's actual cache behavior:

- Internal HDD image: `/dev_hdd0/PS2ISO/<filename>.CONFIG`.
- USB image: `/dev_hdd0/PS2ISO/<filename>.CONFIG` beside webMAN's cached ISO, not beside the USB source.
- If a same-name HDD cache already exists, PS3 SCALE compares file size, boot serial and PCSX2 ELF hash against the selected USB source. A mismatch blocks CONFIG writes and asks the user to remove the stale cache; this prevents applying a patch to a different cached game revision.
- The launch worker repeats this identity check immediately before calling webMAN, including an unmodified fallback launch. If a stale same-name HDD cache appears after the UI preflight, the game is not launched.
- On positively detected PS3HEN, plain PS2 ISO launch and all ISO-only enhancement/CONFIG actions are blocked; encrypted `.BIN.ENC` PS2 Classics remain available through the Classics Launcher.
- Game launch uses the documented `/mount_ps3/<path>?emu=ps2_netemu.self` route first, then `/play.ps3`. This explicitly selects netemu because CONFIG command `0x0A` is netemu-only.

Upstream behavior references: [webMAN PS2 ISO cache path and mount flow](https://github.com/aldostools/webMAN-MOD/blob/master/include/mount/mount_cobra.h#L245-L315), [webMAN cache copy target](https://github.com/aldostools/webMAN-MOD/blob/master/include/mount/mount.h#L1168-L1205), and [emulator selector parsing](https://github.com/aldostools/webMAN-MOD/blob/master/include/mount/mount.h#L255-L270).

This fix makes the CONFIG land where webMAN looks for it; it does not make a title-specific patch universally compatible. Physical testing remains mandatory.


## 480p metadata limitation


The source-pinned PCSX2 `[480p Mode]` sections include `gsinterlacemode=1`, which is a PCSX2 graphics-setting directive, not a PS2 netemu CONFIG command. PS3 SCALE imports only the exact EE word writes from those sections. The netemu CONFIG reference describes command `0x45` as unknown, so PS3 SCALE deliberately does not emit it or pretend that it is a verified progressive-output switch. The UI therefore labels this as a **480p game-code patch**, and the review panel warns that actual netemu output mode is unverified. A candidate remains experimental until a physical PS3 and TV-reported mode confirm 480p.

## Read-only combined patch compatibility audit

On the PS2 Enhancer screen, press **R1** to inspect all available exact-match FPS, 16:9, 480p and interlace-related EE candidates for the selected ISO's validated boot serial and PCSX2 ELF hash.

The audit reports:
- Number of exact-match candidate categories and total candidate writes.
- Unique EE addresses compared with the netemu CONFIG 0x0A limit of 32 writes.
- Identical overlapping writes, which would need deduplication before any future combined application.
- Conflicting replacement words, including the first conflicting EE address and the two patch categories involved.

The audit is read-only: it does not install, merge, or modify a CONFIG. It only checks address-level overlap and capacity. A clean result does not prove that timing, physics, audio, FMVs, or long-session behavior remain compatible. All candidates remain experimental until validated on the target PS3.

