"""Reconstruction-progress figures from progress.py's outputs -> offline/figures/progress_<name>.png.

    python -P plot_progress.py SESSIONS_ROOT [NAME ...]        (NAME = <session>_<rid>; default all)

Rows: parallax (phase-flipped) and OBF; columns: the stops (1/8, 1/4, 1/2, 1 of the scan). Each
panel's contrast is set from the 0.5-99.5 percentiles of its scanned part, leaving out the last
12 x U rows before the scan front (which the shifted deposits reach only partly), as in the
2026-10-20 session's midscan figure.
"""
import json
import sys
from fractions import Fraction
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

root = Path(sys.argv[1])
pdir = root / "offline" / "progress"
names = sys.argv[2:] or sorted(p.stem for p in pdir.glob("*.npz"))
plt.rcParams.update({"font.size": 8, "figure.facecolor": "#fcfcfb"})
for name in names:
    z = np.load(pdir / f"{name}.npz")
    u, step = int(z["upsampling"]), float(z["scan_sampling"]) / int(z["upsampling"])
    geom = json.loads(str(z["geometry"]))
    stops, at = z["stops"], z["frames_at_stop"]
    n = z["phase_flipped"].shape[1]
    scan = n // u
    fig, axs = plt.subplots(2, len(stops), figsize=(3.3 * len(stops), 7.0), squeeze=False)
    for j, (s, f) in enumerate(zip(stops, at)):
        rows = int(round(f / scan)) * u
        for i, (ch, label) in enumerate((("phase_flipped", "parallax (phase-flipped)"), ("obf", "OBF"))):
            img = z[ch][j].astype(np.float64)
            part = img[:max(rows - 12 * u, 8)]
            lo, hi = np.percentile(part, [0.5, 99.5])
            ax = axs[i, j]
            ax.imshow(img, cmap="gray", vmin=lo, vmax=hi, interpolation="antialiased")
            ax.set_xticks([]), ax.set_yticks([])
            if i == 0:
                frac = Fraction(float(s)).limit_denominator(16)
                ax.set_title(f"{'all' if frac == 1 else frac} of the scan ({f:,} frames)", fontsize=9)
            if j == 0:
                ax.set_ylabel(label, fontsize=9)
            if j == len(stops) - 1:
                fov_nm = n * step / 10
                bar = next((b for b in (1, 2, 5, 10, 20, 50) if b >= fov_nm / 8), 100)
                L = bar * 10 / step
                ax.plot([0.05 * n, 0.05 * n + L], [0.94 * n] * 2, color="w", lw=2.5, solid_capstyle="butt")
                ax.text(0.05 * n + L / 2, 0.91 * n, f"{bar:g} nm", color="w", ha="center", va="bottom", fontsize=8)
    sid, rid = name.split("_", 2)[0] + "_" + name.split("_", 2)[1], name.split("_", 2)[2]
    fig.suptitle(f"{sid} {rid}: reconstruction through the scan, ×{u}, C10 {geom['c10']:.0f} Å "
                 f"(each panel scaled to its scanned part)", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    out = root / "offline" / "figures" / f"progress_{name}.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print(out)
