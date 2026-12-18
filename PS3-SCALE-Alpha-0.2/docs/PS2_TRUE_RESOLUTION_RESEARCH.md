# PS2 True Internal-Resolution Upscaling Research

Status: feasibility research; no universal internal-resolution switch is implemented.

## Executive conclusion

A true internal-resolution increase means changing the resolution at which the emulated PS2 Graphics Synthesizer renders the scene before output scaling. It is not the same as:
- disabling the emulator smoothing filter;
- changing the PS3 XMB output mode to 720p/1080p;
- switching a title to 480p output;
- forcing a 16:9 aspect ratio.

PCSX2 implements internal-resolution scaling in its GS hardware renderer. Its documentation describes 2x-6x scaling and warns that higher render targets increase GPU load and can expose title-specific rendering defects. That architecture is not a drop-in feature for PS3 netemu.

## PS3 emulator constraints

Later PS3 models (including CECH-25xx Slim) run PS2 games through Sony's software emulator, ps2_netemu.self. The PS3 emulator CONFIG format exposes per-title environment and patch commands. The documented command list does not expose a general GS render-target multiplier analogous to PCSX2's internal-resolution setting.

The known CONFIG controls already used by PS3 SCALE have distinct purposes:
- 0x44: disable smoothing / sharper pixels; not internal resolution.
- 0x46: L2H performance behavior for supported firmware/titles; not resolution.
- 0x0A: exact guarded EE instruction replacement; can support title-specific game-code patches, not a universal renderer scale.
- 480p catalogue entries: title-specific game-code mode changes where supported; this changes a game's video mode, not a universal 2x/3x GS render target.
- XMB PS/PS2 upscaler and video output settings: output scaling after the game/emulator render path.

No generic CONFIG command has been verified to set 2x/3x/4x internal GS resolution in ps2_netemu. Do not invent a command ID or write an undocumented value.

## What can be built safely in PS3 SCALE

1. Keep the existing per-game exact serial + ELF-hash patch probe.
2. Present separate, accurately named options:
   - Sharp Pixels (smoothing behavior)
   - 480p game-mode patch (only exact title matches)
   - 16:9 game-code patch (only exact title matches)
   - no-interlacing EE patch (only exact title matches)
   - experimental FPS patch (only exact title matches)
3. For a 480p match, explicitly state that the patch selects a title-supported video mode; it does not prove higher internal 3D rendering resolution or 720p/1080p.
4. Never silently apply a patch. Require the existing review/confirmation path, preserve immutable backups, verify exact serial/ELF hash and original opcodes, and retain rollback.
5. Add a future capability only after a PS3 netemu binary/reverse-engineering result proves an actual render-target control, or after a per-title patch has been physically tested and its actual GS output/render behavior measured.

## What true internal upscaling would require

A credible implementation would need one of these:
- A verified netemu renderer control (none identified in the documented CONFIG interface); or
- A per-title game patch that changes the game's own GS display/framebuffer setup and is proven to render the 3D scene at a higher internal resolution on the target emulator; or
- A different emulator/runtime renderer that exposes an internal-resolution control and can run on the target PS3 hardware with acceptable performance.

The second path is game-specific and may break UI, FMVs, effects, memory layouts, or performance. The third path is a substantial emulator port/replacement project, not a small CONFIG update.

## Validation matrix for any future title-specific resolution patch

Record before/after:
- exact game serial, region, revision and boot ELF hash;
- actual GS display/framebuffer mode and measured render dimensions, not just HDMI output mode;
- gameplay screenshots from identical scenes;
- HUD, menus, FMVs, shadows, transparency and post-processing;
- frame pacing, audio and load behavior;
- backup/restore integrity.

A patch is not labelled "true internal-resolution upscaling" until the internal render dimensions are demonstrated to increase.

## Research references

- PS3 PS2 emulator architecture and netemu overview: https://playstationdev.wiki/ps3/PS2_Emulation
- PS3 netemu CONFIG command reference: https://www.psdevwiki.com/ps3/PS2_Emulation/PS2_Config_Commands
- PCSX2 internal-resolution scaling documentation: https://wiki.pcsx2.net/GSdx
- PCSX2 2.0 texture replacement discussion: https://pcsx2.net/blog/2024/pcsx2-2-release/

## Current project decision

Do not advertise Alpha 0.44 as true HD/internal-resolution upscaling. Its 0x44 sharp-pixel option and optional L2H setting are emulator CONFIG tweaks. The existing exact-match 480p candidates remain title-specific game-mode patches, not a universal resolution multiplier.
