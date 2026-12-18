#!/usr/bin/env python3
"""Host-side GS geometry and local-memory feasibility lab. Never patches a game."""
import argparse
import json
import sys

VRAM_BYTES = 4 * 1024 * 1024
PAGE_BYTES = 8192
# GS frame/Z buffer page geometry; 24-bit occupies 32-bit storage.
COLOR = {"32": (0, 32), "24": (1, 32), "16": (2, 64)}
DEPTH = {"32": (0, 32), "24": (1, 32), "16": (2, 64)}

def ceildiv(n, d):
    return (n + d - 1) // d

def positive(value, name, maximum):
    if type(value) is not int or not 1 <= value <= maximum:
        raise ValueError(f"{name} must be an integer from 1 to {maximum}")
    return value

def plan(width, height, scale, color="32", depth="32",
         buffers=2, texture_kib=512, target=None):
    """Propose a new layout for a controlled GS renderer, not existing game memory."""
    positive(width, "width", 2048)
    positive(height, "height", 2048)
    positive(scale, "scale", 8)
    positive(buffers, "color buffers", 4)
    if type(texture_kib) is not int or not 0 <= texture_kib <= 4096:
        raise ValueError("texture_kib must be 0..4096")
    if color not in COLOR or depth not in DEPTH:
        raise ValueError("unsupported pixel format")
    if target is not None:
        w, h = target
        positive(w, "target width", 2048)
        positive(h, "target height", 2048)
    else:
        w, h = width * scale, height * scale
    fbw = ceildiv(w, 64)
    if w > 2048 or h > 2048 or fbw > 63:
        return {"width": w, "height": h, "scale": scale if target is None else None,
                "status": "register_limit", "validated_on_hardware": False}
    color_psm, color_page_h = COLOR[color]
    depth_psm, depth_page_h = DEPTH[depth]
    color_pages = fbw * ceildiv(h, color_page_h)
    depth_pages = fbw * ceildiv(h, depth_page_h)
    reserved_pages = ceildiv(texture_kib * 1024, PAGE_BYTES)
    used = (buffers * color_pages + depth_pages + reserved_pages) * PAGE_BYTES
    result = {"width": w, "height": h, "scale": scale if target is None else None,
              "pixel_multiplier": round(w * h / (width * height), 4), "stride_pixels": fbw * 64,
              "color_buffer_bytes": color_pages * PAGE_BYTES,
              "depth_buffer_bytes": depth_pages * PAGE_BYTES,
              "texture_reserve_bytes": reserved_pages * PAGE_BYTES,
              "total_bytes": used, "free_bytes": VRAM_BYTES - used,
              "status": "fits_budget" if used <= VRAM_BYTES else "exceeds_budget",
              "validated_on_hardware": False}
    if used <= VRAM_BYTES:
        # FBP/ZBP are 8 KiB page offsets. New layout assumes no existing allocations.
        result["proposed_registers"] = {
            "FRAME": [f"0x{(i * color_pages | (fbw << 16) | (color_psm << 24)):016X}"
                      for i in range(buffers)],
            "ZBUF": f"0x{(buffers * color_pages | (depth_psm << 24)):016X}",
            "SCISSOR": f"0x{((w - 1) << 16 | (h - 1) << 48):016X}",
        }
    return result

def reg(value):
    if not isinstance(value, str) or not value.startswith("0x") or len(value) > 18:
        raise ValueError("registers must be hexadecimal strings (up to 64 bits)")
    try:
        n = int(value, 16)
    except ValueError:
        raise ValueError("invalid register") from None
    if not 0 <= n < 1 << 64:
        raise ValueError("invalid register range")
    return n

def geometry(sample):
    frame, scissor = reg(sample["frame"]), reg(sample["scissor"])
    fbw = ((frame >> 16) & 63) * 64
    x0, x1, y0, y1 = ((scissor >> shift) & 2047 for shift in (0, 16, 32, 48))
    if not fbw or x1 < x0 or y1 < y0 or x1 >= fbw:
        raise ValueError("invalid GS framebuffer stride or clipping rectangle")
    return {"stride": fbw, "clip_width": x1 - x0 + 1,
            "clip_height": y1 - y0 + 1, "clip_origin": [x0, y0],
            "framebuffer_page": frame & 511, "pixel_format": (frame >> 24) & 63}

def compare(before, after):
    """Compare paired GS snapshots; larger clip is evidence, not proof of 3D raster."""
    for key in ("serial", "elf_sha256", "scene", "capture_source"):
        if not isinstance(before.get(key), str) or not before[key].strip() or before[key] != after.get(key):
            raise ValueError(f"capture {key} mismatch or missing")
    digest = before["elf_sha256"]
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("elf_sha256 must be lowercase SHA-256")
    if before.get("context") not in (1, 2) or before["context"] != after.get("context"):
        raise ValueError("GS context mismatch or missing")
    a, b = geometry(before), geometry(after)
    larger = (b["clip_width"] >= a["clip_width"] and
              b["clip_height"] >= a["clip_height"] and
              (b["clip_width"], b["clip_height"]) != (a["clip_width"], a["clip_height"]))
    return {"baseline": a, "candidate": b, "clip_area_ratio": round(
            b["clip_width"] * b["clip_height"] / (a["clip_width"] * a["clip_height"]), 4),
            "status": "larger_clip_unverified" if larger else "no_larger_clip",
            "true_internal_resolution_verified": False,
            "note": "FRAME is stride, SCISSOR is clipping; neither proves 3D raster coverage."}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    p = subs.add_parser("plan")
    p.add_argument("--width", type=int, required=True)
    p.add_argument("--height", type=int, required=True)
    p.add_argument("--max-scale", type=int, choices=range(1, 9), default=4)
    p.add_argument("--color", choices=COLOR, default="32")
    p.add_argument("--depth", choices=DEPTH, default="32")
    p.add_argument("--buffers", type=int, default=2)
    p.add_argument("--texture-kib", type=int, default=512)
    p.add_argument("--target", type=int, nargs=2, metavar=("WIDTH", "HEIGHT"),
                   help="evaluate a custom target instead of integer scales")
    c = subs.add_parser("compare")
    c.add_argument("baseline")
    c.add_argument("candidate")
    args = parser.parse_args()
    try:
        if args.action == "plan":
            rows = [plan(args.width, args.height, 1, args.color, args.depth,
                         args.buffers, args.texture_kib, target=args.target)] if args.target else [
                    plan(args.width, args.height, s, args.color, args.depth,
                         args.buffers, args.texture_kib)
                    for s in range(1, args.max_scale + 1)]
            result = {"plans": rows,
                      "note": "Theoretical GS layout only; no game or netemu changes. "
                              "Texture reserve is illustrative; actual allocation and performance unknown."}
        else:
            with open(args.baseline, encoding="utf-8") as f:
                before = json.load(f)
            with open(args.candidate, encoding="utf-8") as f:
                after = json.load(f)
            result = compare(before, after)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0

if __name__ == "__main__":
    sys.exit(main())
