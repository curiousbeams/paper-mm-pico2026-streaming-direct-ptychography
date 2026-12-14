"""Through-focus videos from the C10 sweeps: parallax (phase-flipped) | OBF, one frame per C10.

    python3 -P make_videos.py OFFLINE_DIR FRAMES_DIR [SESSION/RID ...]      (numpy + PIL only)

then encode each FRAMES_DIR/<session>_<rid>/%04d.png with ffmpeg (encode_videos.sh). Panels: the
central region (Gd2O3 512^2: the central half of the field of view; otherwise all of it), resized
to 900 px, contrast from each frame's 0.5-99.5 percentiles, no display filter. The frame title
gives the C10 and flags the live and calibrated values.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

off, frames_dir = Path(sys.argv[1]), Path(sys.argv[2])
only = set(sys.argv[3:])
plan = json.loads((off / "plan.json").read_text())
cal = json.loads((off / "calibrated.json").read_text())["sessions"]
PANEL, GAP, HEAD = 900, 16, 70


def font(size):
    try:                                  # DejaVu has Å and ◀ (PIL's default font has neither)
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


F_BIG, F_SMALL = font(30), font(22)


def to_u8(a):
    lo, hi = np.percentile(a, [0.5, 99.5])
    return (np.clip((a - lo) / max(hi - lo, 1e-12), 0, 1) * 255).astype(np.uint8)


for sid, s in plan["sessions"].items():
    for rid, rec in s["recordings"].items():
        if only and f"{sid}/{rid}" not in only:
            continue
        d = off / sid / "sweeps" / rid
        if not (d / "metrics.json").exists():
            continue
        grid = np.load(d / "c10.npy")
        P = np.load(d / "phase_flipped.npy", mmap_mode="r")
        O = np.load(d / "obf.npy", mmap_mode="r")
        u = rec["upsampling_live"]
        step = rec["base"]["scan_sampling"] / u
        n = P.shape[1]
        crop = n // 2 if ("Gd2O3" in sid and rec["scan"] == 512) else n
        sl = slice((n - crop) // 2, (n + crop) // 2)
        px_A = crop * step / PANEL                       # Å per displayed pixel
        marks = {"live": rec["sets"]["pre"]["c10"]}
        for name, g in (cal.get(sid, {}).get(rid, {}).get("sets") or {}).items():
            marks[name.replace("calibrated", "cal")] = g["c10"]
        bar_nm = next(b for b in (0.5, 1, 2, 5, 10, 20) if b * 10 / px_A >= PANEL / 8)
        out = frames_dir / f"{sid}_{rid}"
        out.mkdir(parents=True, exist_ok=True)
        for k, c in enumerate(grid):
            canvas = Image.new("L", (2 * PANEL + GAP, PANEL + HEAD), 16)
            for j, (S, label) in enumerate(((P, "parallax"), (O, "OBF"))):
                img = Image.fromarray(to_u8(np.asarray(S[k], dtype=np.float32)[sl, sl])).resize(
                    (PANEL, PANEL), Image.LANCZOS)
                x0 = j * (PANEL + GAP)
                canvas.paste(img, (x0, HEAD))
                dr = ImageDraw.Draw(canvas)
                box = dr.textbbox((x0 + 12, HEAD + 10), label, font=F_SMALL)
                dr.rectangle([box[0] - 6, box[1] - 4, box[2] + 6, box[3] + 4], fill=16)
                dr.text((x0 + 12, HEAD + 10), label, fill=255, font=F_SMALL)
                L = bar_nm * 10 / px_A
                y = HEAD + PANEL - 34
                dr.rectangle([x0 + 24, y, x0 + 24 + L, y + 8], fill=255)
                dr.text((x0 + 24, y - 30), f"{bar_nm:g} nm", fill=255, font=F_SMALL)
            tags = [m for m, v in marks.items() if abs(v - c) <= (grid[1] - grid[0]) / 2]
            dr = ImageDraw.Draw(canvas)
            dr.text((12, 14), f"{sid} {rid}   C10 = {c:+.0f} Å" + (f"   ◀ {', '.join(tags)}" if tags else ""),
                    fill=255, font=F_BIG)
            canvas.save(out / f"{k:04d}.png")
        print(f"{sid}/{rid}: {len(grid)} frames -> {out}", flush=True)
