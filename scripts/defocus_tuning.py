"""Defocus-tuning figure: tuning the microscope to the target defocus with the live reconstruction.

(a) Each recording with a live tuning run and a microscope snapshot from before it: the defocus
    when the live run started and at the recording, as offsets from the target C10. The start is
    the microscope's objective focus at that moment converted with the session's readout model
    (offline/autoscript_model.json); the end is the offline calibration of the recording (the
    shift fit of the support for Gd2O3, the sweep's low-band peak for the STO 256² set). The band
    is ± one depth of field, λ/α².
(b) The microscope's defocus readout, relative to the zero the operator set at the sharpest HAADF
    image, against the calibrated C10 of every recording that can be calibrated. The calibrated
    values are corrected for each session's drift at a fixed lens setting (to the session's
    reference time t0), so that they can be compared with the session's readout model (dashed)
    and with the readout taken at face value (10 Å per nm, dotted).

The readout model, C10 = a + s·focus + d·(t − t0), is fitted here by least squares to the
calibrated recordings of each session (t0 their mean time), as offline/analysis/autoscript_model.py
does, without the recordings in common.EXCLUDED.
"""

import json
from datetime import datetime

import matplotlib.pyplot as plt
import numpy as np

import common as c

# recordings in (a): (sample, rid, label)
TUNED = [
    ("Gd2O3", "r04_256_bin_20us", "256², 20 µs"),
    ("Gd2O3", "r05_256_unbin_50us", "256², 50 µs, unbinned"),
    ("Gd2O3", "r07_512_bin_10us", "512², 10 µs"),
    ("Gd2O3", "r08_512_bin_20us", "512², 20 µs"),
    ("Gd2O3", "r09_512_bin_50us", "512², 50 µs"),
    ("Gd2O3", "r10_512_unbin_50us", "512², 50 µs, unbinned"),
    ("STO", "r06_256_bin_10us", "256², 10 µs"),
    ("STO", "r07_256_bin_20us", "256², 20 µs"),
    ("STO", "r08_256_bin_50us", "256², 50 µs"),
    ("STO", "r09_256_unbin_50us", "256², 50 µs, unbinned"),
]
# recordings where the operator chose another defocus on purpose
DELIBERATE = {("Gd2O3", "r05_256_unbin_50us")}
COLORS = {"Gd2O3": "#1f6fb4", "STO": "#d1592a"}
NAMES = {"Gd2O3": r"$\mathregular{Gd_2O_3}$", "STO": r"$\mathregular{SrTiO_3}$"}
# the operator's readout zero (objective focus, nm) in each session; for STO the reference set
# before take 2, which all the calibrated recordings use
READOUT_ZERO = {"Gd2O3": -132.58, "STO": 668.72}


_MODELS = {}


def readout_model():
    """Per session: a, s, d, t0 and their standard errors (`sigma`), fitted to the recordings."""
    if not _MODELS:
        for sample, sess in c.SESSIONS.items():
            rows = []
            for rid in c.plan()[sess]["recordings"]:
                cal = calibrated_c10(sample, rid)
                if cal is None or (sample, rid) in c.EXCLUDED:
                    continue
                focus_nm, t = snapshot(sample, rid)
                rows.append((focus_nm, t, cal))
            focus, t, y = (np.asarray(v) for v in zip(*rows))
            t0 = t.mean()
            design = np.stack([np.ones_like(focus), focus, t - t0], 1)
            coef, *_ = np.linalg.lstsq(design, y, rcond=None)
            resid = y - design @ coef
            dof = max(len(y) - 3, 1)
            cov = np.linalg.inv(design.T @ design) * (resid @ resid) / dof
            err = np.sqrt(np.diag(cov))
            _MODELS[sess] = dict(a=coef[0], s=coef[1], d=coef[2], t0=t0, n=len(y),
                                 rms=float(np.sqrt(np.mean(resid ** 2))),
                                 sigma=dict(a=err[0], s=err[1], d=err[2]))
    return _MODELS


def minutes_of_day(stamp: str) -> float:
    t = datetime.fromisoformat(stamp)
    return t.hour * 60 + t.minute + t.second / 60


def snapshot(sample: str, rid: str, which: str = "scope") -> tuple[float, float]:
    """(objective focus in nm, minutes of the day) of a recording's microscope snapshot."""
    rec = c.recording(sample, rid)
    with open(c.DATA / sample / (rec["stem"] + f".{which}.json")) as fh:
        snap = json.load(fh)
    return snap["autoscript"]["optics"]["focus"] * 1e9, minutes_of_day(snap["time"])


def start_c10(sample: str, rid: str) -> float:
    """C10 when the live run started, from the snapshot before it and the readout model."""
    fit = readout_model()[c.SESSIONS[sample]]
    focus_nm, t = snapshot(sample, rid, "scope_before")
    return fit["a"] + fit["s"] * focus_nm + fit["d"] * (t - fit["t0"])


def calibrated_c10(sample: str, rid: str) -> float | None:
    sets = c.calibrated()[c.SESSIONS[sample]][rid]["sets"]
    if "calibrated_support" in sets:
        return sets["calibrated_support"]["c10"]
    if sample == "STO" and rid.split("_")[1] == "256":
        return sets["calibrated"]["c10"]
    return None  # STO 512²: the lattice cannot calibrate C10 near the zone axis


def main() -> None:
    c.set_style()
    rec0 = c.recording("Gd2O3", "r04_256_bin_20us")["base"]
    dof = c.wavelength(rec0["energy"]) / (rec0["semiangle"] * 1e-3) ** 2

    fig, (ax_a, ax_b) = plt.subplots(1, 2, figsize=(c.DOUBLE_COL, 2.5),
                                     gridspec_kw=dict(width_ratios=[1.15, 1], wspace=0.45))

    # (a) start -> end, as offsets from the target
    ax_a.axvspan(-dof, dof, color="0.9", lw=0)
    ax_a.axvline(0, color="0.5", lw=0.6)
    labels = []
    y = 0
    for sample, rid, label in TUNED:
        target = c.recording(sample, rid)["sets"]["pre"]["c10"]
        start = start_c10(sample, rid) - target
        end = calibrated_c10(sample, rid) - target
        color = COLORS[sample]
        deliberate = (sample, rid) in DELIBERATE
        ax_a.annotate("", xy=(end, y), xytext=(start, y),
                      arrowprops=dict(arrowstyle="-|>", color=color, lw=0.8,
                                      ls=":" if deliberate else "-", shrinkA=2, shrinkB=2))
        ax_a.plot(start, y, "o", mfc="white", mec=color, ms=4, mew=0.8)
        ax_a.plot(end, y, "o", color=color, ms=4)
        labels.append(f"{NAMES[sample]} {label}" + (" *" if deliberate else ""))
        y += 1
    ax_a.set_yticks(range(len(labels)))
    ax_a.set_yticklabels(labels)
    ax_a.invert_yaxis()
    ax_a.set_xlabel("$C_{1,0}$ − target (Å)")
    ax_a.plot([], [], "o", mfc="white", mec="0.3", ms=4, label="live run start")
    ax_a.plot([], [], "o", color="0.3", ms=4, label="recording (calibrated)")
    ax_a.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, frameon=False)
    ax_a.text(-0.02, 1.02, "a", transform=ax_a.transAxes, fontweight="bold", ha="right",
              va="bottom", fontsize=8)

    # (b) readout against calibrated C10
    lim = [-70, 5]
    xs = np.linspace(*lim, 2)
    ax_b.plot(xs, 10 * xs, color="0.5", lw=0.8, ls=":", label="readout at face value")
    for sample, sess in c.SESSIONS.items():
        fit = readout_model()[sess]
        pts = []
        for rid in c.plan()[sess]["recordings"]:
            cal = calibrated_c10(sample, rid)
            if cal is None or (sample, rid) in c.EXCLUDED:
                continue
            focus_nm, t = snapshot(sample, rid)
            pts.append((focus_nm - READOUT_ZERO[sample], cal - fit["d"] * (t - fit["t0"])))
        pts = np.asarray(pts)
        ax_b.plot(pts[:, 0], pts[:, 1], "o", color=COLORS[sample], ms=3.5,
                  label=f"{NAMES[sample]}, {len(pts)} recordings")
        line = fit["a"] + fit["s"] * (xs + READOUT_ZERO[sample])
        ax_b.plot(xs, line, color=COLORS[sample], lw=0.8, ls="--",
                  label=f"model, {fit['s']:.2f} ± {fit['sigma']['s']:.2f} Å/nm")
    ax_b.set_xlim(lim)
    ax_b.set_ylim(-700, 50)
    ax_b.set_xlabel("microscope defocus readout (nm)")
    ax_b.set_ylabel("calibrated $C_{1,0}$, drift-corrected (Å)")
    ax_b.legend(loc="upper left", frameon=False)
    ax_b.text(-0.02, 1.02, "b", transform=ax_b.transAxes, fontweight="bold", ha="right",
              va="bottom", fontsize=8)

    for sess, fit in readout_model().items():
        print(f"{sess}: s = {fit['s']:.2f} ± {fit['sigma']['s']:.2f} Å/nm, "
              f"d = {fit['d']:.2f} ± {fit['sigma']['d']:.2f} Å/min, rms {fit['rms']:.1f} Å, "
              f"n = {fit['n']}")
    print(c.savefig(fig, "defocus_tuning", panel=False))


if __name__ == "__main__":
    main()
