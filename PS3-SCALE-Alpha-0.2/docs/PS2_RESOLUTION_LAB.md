# PS2 resolution lab (host-side development tool)

This is an offline engineering step toward real game-specific resolution changes.
It does **not** modify a game, install a CONFIG, or alter the PS3 netemu renderer.

## Plan a native GS framebuffer layout

From the project directory:

```sh
python3 scripts/ps2_resolution_lab.py plan --width 512 --height 448 --max-scale 4
python3 scripts/ps2_resolution_lab.py plan --width 512 --height 448 --target 640 448
```

The planner uses the PS2 GS 4 MiB local memory, 8 KiB pages, a 64-pixel
pitch unit, color/Z storage page geometry and an adjustable texture reserve.
Default assumptions: two color buffers, 32-bit color and depth, 512 KiB reserved
for texture/other allocations. 24-bit consumes 32-bit storage. A theoretical
example under these assumptions: 512x448 needs 3,276,800 bytes; 1024x896 needs
11,534,336 bytes and exceeds native GS local memory. A 640x448 target needs
3,964,928 bytes (25% more pixels); it fits this *illustrative* budget only.
Use actual game allocations before selecting a target. This is not a model of
netemu's host RSX memory or a proof of runtime performance.

For a fitting layout, the tool emits proposed FRAME, ZBUF, and SCISSOR
registers for a new, controlled renderer. These are **not game patches**;
existing games need title-specific changes to allocation, projection,
viewport, display, depth, effects, texture management and render behavior.
Never inject these values into an unknown title or firmware.

## Compare paired GS snapshots

```sh
python3 scripts/ps2_resolution_lab.py compare baseline.json candidate.json
```

Input JSON object example (synthetic, not a physical PS3 capture):

```json
{
  "serial": "TEST_000.00",
  "elf_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "scene": "same-scene-and-pass",
  "capture_source": "synthetic",
  "context": 1,
  "frame": "0x0000000000080000",
  "scissor": "0x01BF000001FF0000"
}
```

Provide matching game identity, boot ELF SHA-256, scene, source and GS context.
The candidate and baseline must be captured from the same rendering pass.
A larger SCISSOR rectangle is not evidence that every polygon is rendered
at that density. FRAME width is pitch, not visible resolution. The comparator
never marks a candidate as verified true internal upscaling. Confirm actual
3D raster coverage, original and patched game behavior, and frame pacing on the
target hardware before integrating an exact guarded game-specific patch.
No physical PS3 measurement or netemu trace acquisition is implemented here.

## References

- PS2 GS register layout: https://israpps.github.io/ps2tek/
- PS2SDK frame and Z buffer fields: https://israpps.github.io/ps2sdk/libgs_8h.html
- GS local memory: https://www.psdevwiki.com/ps2/index.php?title=Graphics_Synthesizer
- Sony PS2 programming optimisations, framebuffer discussion:
  https://lukasz.dk/files/PS2Optimisations.pdf

Run tests: `python3 tests/test_ps2_resolution_lab.py`.
