"""AutoScript objective focus vs the C10 the data give -> offline/figures/autoscript_model.png.

    python -P plot_autoscript.py SESSIONS_ROOT

Reads autoscript_model.json (fit C10 = a + s focus + d (t - t0) per session). Left: drift-corrected
C10 (C10 - d (t - t0)) against AutoScript's absolute focus with the fitted line, so the scale s is
the slope; right: residuals against time. Points: shift fits (Gd2O3) and sweep low-band peaks.
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

root = Path(sys.argv[1])
m = json.loads((root / "offline" / "autoscript_model.json").read_text())["sessions"]
COL = {"2026-11-03_Gd2O3": "#2a78d6", "2026-11-04_STO": "#eb6834"}
MK = {"shift fit": "o", "sweep": "s"}
plt.rcParams.update({"font.size": 8, "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb"})
fig, axs = plt.subplots(1, 3, figsize=(11, 3.4), gridspec_kw={"width_ratios": [1, 1, 1.1]})
for i, (sid, res) in enumerate(m.items()):
    if "s" not in res:
        continue
    rows = [r for r in res["rows"] if r["c10"] is not None]
    F = np.array([r["focus_nm"] for r in rows])
    T = np.array([r["t_min"] for r in rows])
    C = np.array([r["c10"] for r in rows])
    corr = C - res["d"] * (T - res["t0"])
    ax = axs[i]
    for src in MK:
        k = np.array([r["source"] == src for r in rows])
        if k.any():
            ax.plot(F[k], corr[k], MK[src], ms=6, color=COL[sid], mec="#fcfcfb", mew=1.0, label=src)
    x = np.linspace(F.min() - 2, F.max() + 2, 10)
    ax.plot(x, res["a"] + res["s"] * x, color="#52514e", lw=1.0)
    ax.set_title(f"{sid.split('_', 1)[1]} ({sid.split('_', 1)[0]})\n"
                 f"s = {res['s']:.2f} ± {res['sigma']['s']:.2f} Å/nm, drift {res['d']:.2f} ± "
                 f"{res['sigma']['d']:.2f} Å/min\nrms {res['rms']:.1f} Å over {res['n']} recordings", fontsize=8)
    ax.set_xlabel("AutoScript objective focus (nm)")
    ax.set_ylabel("C10 − drift·(t − t₀) (Å)")
    ax.legend(fontsize=7, frameon=False)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax3 = axs[2]
    ax3.plot(T, C - (res["a"] + res["s"] * F + res["d"] * (T - res["t0"])), "o", ms=5.5, color=COL[sid],
             mec="#fcfcfb", mew=1.0, label=sid)
axs[2].axhline(0, color="#52514e", lw=0.8)
axs[2].set_xlabel("time of day (min)"), axs[2].set_ylabel("residual (Å)")
axs[2].set_title("residuals of each session's own fit", fontsize=8)
axs[2].legend(fontsize=7, frameon=False)
for sp in ("top", "right"):
    axs[2].spines[sp].set_visible(False)
fig.tight_layout()
out = root / "offline" / "figures" / "autoscript_model.png"
fig.savefig(out, dpi=130)
print(out)
