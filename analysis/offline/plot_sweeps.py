"""Through-focus metric curves of every swept recording -> offline/figures/sweeps_<session>.png.

    python -P plot_sweeps.py SESSIONS_ROOT

One row per recording, one panel per metric (low-band power, lattice-band power, lattice
prominence; common.spectral_metrics), parallax (phase-flipped) and OBF each normalized to its own
maximum, the maximum marked. Grey lines: the C10 of the parameter sets (pre, post, readout), the
shift fit where it is valid, and the AutoScript model's prediction (autoscript_model.json).
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

root = Path(sys.argv[1])
off = root / "offline"
plan = json.loads((off / "plan.json").read_text())
geo = json.loads((off / "geometries.json").read_text())["sessions"]
model = json.loads((off / "autoscript_model.json").read_text())["sessions"]
SERIES = {"phase_flipped": ("parallax", "#2a78d6"), "obf": ("OBF", "#eb6834")}
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"
PANELS = (("low", "power", "low-band power"), ("lattice", "power", "lattice-band power"),
          ("lattice", "prominence", "lattice prominence"))
REFS = (("pre", ":"), ("post", "-."), ("readout", "--"), ("shift fit", "-"), ("model", (0, (6, 2))))

plt.rcParams.update({"font.size": 8, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.titlesize": 8.5,
                     "axes.titlecolor": INK, "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb"})
(off / "figures").mkdir(exist_ok=True)
for sid, s in plan["sessions"].items():
    recs = [r for r in s["recordings"] if (off / sid / "sweeps" / r / "metrics.json").exists()]
    if not recs:
        continue
    fig, axs = plt.subplots(len(recs), 3, figsize=(11, 1.9 * len(recs) + 0.6), squeeze=False,
                            sharex=True)
    mrows = {r["rid"]: r for r in model.get(sid, {}).get("rows", [])}
    for i, rid in enumerate(recs):
        m = json.loads((off / sid / "sweeps" / rid / "metrics.json").read_text())
        c10 = np.array(m["c10"])
        rec, g = s["recordings"][rid], geo[sid][rid]
        refs = {k: v["c10"] for k, v in rec["sets"].items()}
        if g["shift_fit_valid"]:
            refs["shift fit"] = g["shift_fit"]["c10"]
        if mrows.get(rid, {}).get("model_c10") is not None:
            refs["model"] = mrows[rid]["model_c10"]
        for j, (band, kind, title) in enumerate(PANELS):
            ax = axs[i, j]
            ax.grid(axis="y", color=GRID, lw=0.6)
            for name, ls in REFS:
                if name in refs:
                    ax.axvline(refs[name], color=MUTED, ls=ls, lw=0.9, zorder=1)
                    if j == 0:
                        ax.text(refs[name], 1.04, name, rotation=90, ha="center", va="bottom",
                                fontsize=6.5, color=MUTED, transform=ax.get_xaxis_transform())
            for ch, (label, color) in SERIES.items():
                y = np.array([v[band][kind] for v in m[ch]])
                y = y / np.nanmax(y)
                k = int(np.nanargmax(y))
                ax.plot(c10, y, color=color, lw=1.6, label=f"{label} (max {c10[k]:.0f} Å)", zorder=3)
                ax.plot(c10[k], y[k], "o", ms=5.5, color=color, mec="#fcfcfb", mew=1.2, zorder=4)
            ax.legend(fontsize=6.5, frameon=False, loc="lower left")
            ax.set_ylim(None, 1.08)
            for sp in ("top", "right"):
                ax.spines[sp].set_visible(False)
            if i == 0:
                ax.set_title(f"{title} (relative to max)\n{m['bands_per_A'][band][0]:.2f}–"
                             f"{m['bands_per_A'][band][1]:.2f} 1/Å", pad=26)
            if j == 0:
                ax.set_ylabel(f"{rid}\n×{m['upsampling']}", fontsize=7)
            if i == len(recs) - 1:
                ax.set_xlabel("C10 (Å)")
    fig.suptitle(f"{sid}: through-focus sweeps, parallax (phase-flipped) and OBF", color=INK, fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.985))
    out = off / "figures" / f"sweeps_{sid}.png"
    fig.savefig(out, dpi=130)
    plt.close(fig)
    print(f"{len(recs)} recordings -> {out}")
