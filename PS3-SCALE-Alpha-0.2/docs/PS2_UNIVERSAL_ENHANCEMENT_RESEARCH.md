# PS2 enhancement coverage: research, limits, and implementation

## Goal

Make PS3 SCALE inspect every scanned PS2 title and automatically select the safest known enhancement available for that exact title. "Every game can be analyzed" is achievable; "every game can be made faster or rendered natively in HD" is not. The PS3's PS2 emulator, the game's own frame-rate design, CPU/GPU limits, and title-specific code all constrain what can be changed.

## Emulator paths matter

- PS3 Slim and Super Slim systems without PS2 EE/GS hardware use Sony's software ps2_netemu path for PS2 Classics / mounted PS2 ISOs.
- Early backward-compatible FAT systems use PS2 hardware-assisted GX emulation; later compatible FAT models use a mixed SOFT path. A netemu-only command or patch must not be forced onto those paths.
- PS2 Classics are encrypted ENC packages and require an exact matching ENC CONFIG. The ISO boot-ELF patch workflow is not a safe substitute for an ENC config.

## What can improve performance or image presentation

| Netemu command / feature | What it really does | PS3 SCALE policy |
|---|---|---|
| 0x46 L2H | Improves Local-to-Host / GS-download handling in titles that use that path heavily | Safe to offer on supported netemu firmware; gains are title-dependent |
| 0x21 value 0 | Reduces EE instruction-cache emulation overhead; changes emulation behavior | New opt-in advanced experiment only; never enabled automatically; test each game and restore on regressions |
| 0x44 | Disables PS2 smoothing | Optional sharpness choice; not a resolution increase |
| 0x48 | Changes VSYNC delay / IPU timing | Conservative experimental preset only; not a frame-rate unlock |
| XMB PS/PS2 Upscaler | Scales the final output while preserving aspect ratio or stretching it | User-controlled global display setting; cannot be changed per game by this app |
| XMB PS/PS2 Smoothing | Softens the displayed image | User-controlled global display setting; can make pixels look blurrier |

A 720p/1080p HDMI output does not mean the PS2 game is internally rendered at 720p/1080p. Disabling smoothing can make pixels look sharper, but it does not add detail. A 60 Hz display mode also does not turn a 30 FPS game into 60 FPS.

## Game-specific patch coverage

The pinned PCSX2 patch source contains thousands of .pnach files. These are not PS3 CONFIG files and cannot be copied directly into netemu. PS2 SCALE now generates an additional build-time catalogue from the pinned PCSX2/pcsx2_patches snapshot:

- Source commit: 835dc05900b9d2360eaccda5f7d75e94ed1241a3.
- Recognized sections: [60 FPS], [Widescreen 16:9], [No-Interlacing], and explicitly described 480p / video-mode sections.
- Accepted records: unconditional patch=1,EE,<aligned-address>,word,<32-bit-value> only.
- Important translation limit: PCSX2 `patch=1` is applied every vertical sync, while netemu CONFIG command `0x0A` is a guarded EE instruction-replacement command. This is not a byte-for-byte or timing-equivalent port; a title may rewrite code later. These candidates remain opt-in experiments and require repeatable hardware testing.
- Widescreen groups may also set `gsaspectratio=16:9`; this PCSX2 GS-renderer override is not translated to netemu. The EE words can alter in-game projection/FOV, but do not force a 16:9 output mode. The UI therefore labels these as game-code patches and requires XMB/TV aspect-ratio, HUD, FMV and crop checks.
- The 85 entries extracted from `[No-Interlacing]` groups are only their accepted EE word writes. PCSX2 `gsinterlacemode=1` changes the PCSX2 GS renderer's deinterlace mode and is not translated to netemu. Netemu CONFIG `0x35` is documented as a force-flip-field / soft-lock workaround, not a deinterlace setting. The UI therefore calls these **interlace-related EE experiments**, not verified no-interlacing patches.
- Rejected: extended, byte/short/double writes, conditional writes, non-EE patches, unknown syntax, unaligned or out-of-range addresses, duplicate addresses, sections with more than 32 writes, ambiguous duplicate serial/CRC/type entries, and FPS sections whose notes mention EE overclock/cycle-rate requirements or soft-lock workarounds.
- The generated catalogue is compiled into the PS3 application. It is not downloaded and interpreted as executable data at runtime. The latest successful build produced 3,316 records from 4,719 files: 61 FPS, 3,076 widescreen, 94 480p and 85 interlace-related EE candidates (14,966 replacement words; 1,655,900-byte generated include). FPS entries that explicitly require EE overclocking are excluded because PS3 SCALE does not currently implement a verified netemu EE-overclock control.
- The runtime still requires exact disc serial + PCSX2 ELF CRC, a file-backed executable ELF PT_LOAD segment, a readable original opcode, and positively detected netemu hardware before it offers the patch.
- The CONFIG 0x0A patch stores the original opcode and replacement word as a guard. The selected ISO, EBOOT and installed game files are never modified.

This deliberately omits many PCSX2 patches. Some use emulator-specific extended writes or data addresses that cannot be represented safely by netemu's mode-0 0x0A instruction replacement. Omitting a candidate is preferable to guessing how to translate it.

## Per-title selection order

1. Identify the actual PS2 boot serial and, for ISO patches, the exact boot-ELF CRC.
2. Prefer an exact, validated CONFIG from the bundled backend-matched database.
3. If no CONFIG exists, offer the documented L2H profile on supported netemu hardware.
4. Let the user opt into the advanced 0x21 cache experiment. It is not part of the default Auto Enhance action because it can change instruction-cache behavior and may break a game.
5. Offer exact-CRC 60 FPS, 16:9, 480p and interlace-related EE experiments only when the generated catalogue has a safe candidate; never imply that the latter changes netemu's GS deinterlacing mode.
6. Preserve existing community/user CONFIG files. Back up before a write, validate the staged CONFIG, read it back byte-for-byte, and keep rollback data.
7. Compare before/after performance using the benchmark workflow. A patch is not labelled verified just because it built or passed a host test.

## Validation levels

- Parser / generator tests: prove the source filter accepts only the supported syntax and rejects unsupported or ambiguous patch sections.
- Host tests: prove serial/hash matching, ELF address checks, CONFIG encoding, duplicate prevention, backup/restore and parser safety.
- PS3 package CI: prove the PPU compiler can build the generated catalogue into ELF/SELF/PKG.
- Real-console validation: required to prove that a particular title actually boots, renders correctly, sustains the claimed frame rate, keeps audio/physics/cutscenes in sync, and preserves saves. CI cannot replace this step.

## References

- PS3 Developer Wiki, PS2 CONFIG command reference: https://playstationdev.wiki/ps3/PS2_Emulation/PS2_Config_Commands
- PS3 Developer Wiki, PS2 compatibility paths: https://www.psdevwiki.com/ps3/PS2_Compatibility
- PS2 Classics CONFIG guide: https://ps3classics.github.io/ps2/config-guide.html
- PCSX2 patch database: https://github.com/PCSX2/pcsx2_patches
- PCSX2 patch list browser: https://krystianlesniak.github.io/pcsx2_patches_list/markdown_patches.html
