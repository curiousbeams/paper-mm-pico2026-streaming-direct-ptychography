"""Through-focus montages from a sweep's stacks, for choosing C10 by eye.

    python -P montage.py SESSIONS_ROOT SESSION RID [--c10 -200 -20 20] [--crop-nm 5]

Rows: parallax image, its spectrum, OBF image, its spectrum; columns: C10 values (nearest grid
points). Titles mark the candidate C10s (sweep peaks, the live value, AutoScript's readout).
Writes offline/figures/montage_<session>_<rid>.png.
"""
import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("root", type=Path)
ap.add_argument("session")
ap.add_argument("rid")
ap.add_argument("--c10", type=float, nargs=3, default=(-200, -20, 20))
ap.add_argument("--crop-nm", type=float, default=5.0)
a = ap.parse_args()
off = a.root / "offline"
rec = json.loads((off / "plan.json").read_text())["sessions"][a.session]["recordings"][a.rid]
cal = json.loads((off / "calibrated.json").read_text())["sessions"][a.session].get(a.rid, {})
d = off / a.session / "sweeps" / a.rid
grid = np.load(d / "c10.npy")
stacks = {c: np.load(d / f"{c}.npy", mmap_mode="r") for c in ("phase_flipped", "obf")}
u = rec["upsampling_live"]
step = rec["base"]["scan_sampling"] / u
want = np.arange(a.c10[0], a.c10[1] + a.c10[2] / 2, a.c10[2])
cols = [int(np.argmin(np.abs(grid - c))) for c in want]
marks = {"live": rec["sets"]["pre"]["c10"], "readout": rec["sets"].get("readout", {}).get("c10")}
pk = cal.get("peaks", {})
if pk:
    marks["low-band"] = pk["phase_flipped"]["low_power"]
    marks["lattice"] = pk["phase_flipped"]["lattice_power"]
n = stacks["obf"].shape[1]
half = int(round(a.crop_nm * 10 / step / 2))
sl = slice(n // 2 - half, n // 2 + half)
fig, axs = plt.subplots(4, len(cols), figsize=(1.85 * len(cols), 8.2), squeeze=False)
for j, k in enumerate(cols):
    c = grid[k]
    tags = [name for name, v in marks.items() if v is not None and abs(v - c) <= a.c10[2] / 2]
    for i, ch in enumerate(("phase_flipped", "obf")):
        img = np.asarray(stacks[ch][k], dtype=np.float64)
        crop = img[sl, sl]
        lo, hi = np.percentile(crop, [0.5, 99.5])
        ax = axs[2 * i, j]
        ax.imshow(crop, cmap="gray", vmin=lo, vmax=hi, interpolation="antialiased")
        ax.set_title(f"{'parallax' if i == 0 else 'OBF'} {c:.0f} Å" + (f"\n({', '.join(tags)})" if tags else "\n"),
                     fontsize=7)
        ax.axis("off")
        w = np.outer(np.hanning(n), np.hanning(n))
        p = np.fft.fftshift(np.abs(np.fft.fft2((img - img.mean()) * w)) ** 2)
        lp = np.log10(p + p.mean() * 1e-6)
        f = np.fft.fftshift(np.fft.fftfreq(n, step))
        v0, v1 = np.percentile(lp, [40, 99.95])
        ax = axs[2 * i + 1, j]
        ax.imshow(lp, cmap="gray", vmin=v0, vmax=v1, extent=[f[0], f[-1], f[-1], f[0]])
        q = min(1.15, 0.5 / step)
        ax.set_xlim(-q, q), ax.set_ylim(q, -q), ax.axis("off")
fig.suptitle(f"{a.session} {a.rid} (row {rec['row']}): through focus, central {a.crop_nm:g} nm, "
             f"spectra ±{min(1.15, 0.5 / step):.2f} 1/Å; candidates "
             + ", ".join(f"{k} {v:.0f} Å" for k, v in marks.items() if v is not None), fontsize=8.5)
fig.tight_layout(rect=(0, 0, 1, 0.965))
out = off / "figures" / f"montage_{a.session}_{a.rid}.png"
fig.savefig(out, dpi=115)
print(out)
