"""Choose each recording's calibrated C10 from its shift fit and its sweeps -> offline/calibrated.json.

    python -P choose_c10.py SESSIONS_ROOT

Peaks: each sweep metric's maximum over the grid, refined by a parabola through the highest
point and its two neighbours (the grid step is a third of the depth of field). Only the band
powers decide: the lattice prominence of an upsampled image is dominated near C10 = 0 by the
sub-pixel comb of the parallax deposit (common.spectral_metrics does not normalize per phase
class, as calibrate_parallax's own refinement does), so it is reported, not used.

  valid shift fit (Gd2O3)     calibrated_support: the shift fit's geometry (its C10 is what the
                              low-band power peaks at, which validates the sweeps)
                              calibrated_lattice: the same geometry at the parallax lattice-band
                              power peak (the particles' lattice rather than the support)
  in-focus Gd2O3 row          calibrated_support: parallax low-band power peak (what the shift fit
  (no valid fit)              measures elsewhere); calibrated_lattice: parallax lattice-band peak
  STO 256^2 (no valid fit)    calibrated: the parallax low-band power peak. On this FIB lamella the
                              lattice metrics are dominated by dynamical contrast (thin-crystal
                              synthetic data: unimodal and right; the real trotters show Kikuchi
                              bands, no lunes), while the low band (amorphous surface layers)
                              follows AutoScript's focus at 7.77 Å/nm, Gd2O3's 7.88 ± 0.19 the day
                              before (autoscript check in run notes)
  STO 512^2 (no valid fit)    pending: chosen by eye from the through-focus series (BY_EYE below);
                              its 12.6 nm field holds too little aperiodic low-frequency content
"""
# STO 512^2: the user's choice (2026-11-10), after the through-focus montages: the post-tuning
# value, i.e. the C10 live4d assumed while the operator tuned the microscope for the best OBF image
BY_EYE: dict = {rid: -50.0 for rid in ("r01_512_bin_10us_take1-centre-off", "r02_512_bin_10us",
                                       "r03_512_bin_20us", "r04_512_bin_50us", "r05_512_unbin_50us")}
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import depth_of_field  # noqa: E402

root = Path(sys.argv[1])
off = root / "offline"
plan = json.loads((off / "plan.json").read_text())
geo = json.loads((off / "geometries.json").read_text())["sessions"]


def peak(c10: np.ndarray, y: np.ndarray) -> float:
    k = int(np.nanargmax(y))
    if 0 < k < len(y) - 1:
        y0, y1, y2 = y[k - 1], y[k], y[k + 1]
        den = y0 - 2 * y1 + y2
        if den < 0:
            return float(c10[k] + 0.5 * (y0 - y2) / den * (c10[k + 1] - c10[k]))
    return float(c10[k])


out = {"note": __doc__, "sessions": {}}
for sid, s in plan["sessions"].items():
    for rid, rec in s["recordings"].items():
        mf = off / sid / "sweeps" / rid / "metrics.json"
        if not mf.exists():
            continue
        m = json.loads(mf.read_text())
        c10 = np.array(m["c10"])
        dof = depth_of_field(rec["base"]["semiangle"])
        peaks = {ch: {f"{band}_{kind}": peak(c10, np.array([v[band][kind] for v in m[ch]]))
                      for band in ("low", "lattice") for kind in ("power", "prominence")}
                 for ch in ("phase_flipped", "obf")}
        at_edge = {ch: {k: bool(abs(v - c10.min()) < 1 or abs(v - c10.max()) < 1) for k, v in p.items()}
                   for ch, p in peaks.items()}
        g = geo[sid][rid]
        sweep_geom = {k: v for k, v in g["sweep_geometry"].items() if k != "source"}
        entry = {"peaks": peaks, "at_edge": at_edge, "dof_A": dof, "sets": {}}
        if g["shift_fit_valid"]:
            base = {k: v for k, v in g["calibrated"].items() if k != "source"}
            base["c10"] = g["shift_fit"]["c10"]
            entry["sets"]["calibrated_support"] = dict(base, source="shift fit (calibrate_parallax)")
            entry["sets"]["calibrated_lattice"] = dict(base, c10=peaks["phase_flipped"]["lattice_power"],
                                                       source="shift-fit geometry, parallax lattice-band power peak")
            entry["c10_for_model"] = None
        elif "Gd2O3" in sid:
            entry["sets"]["calibrated_support"] = dict(sweep_geom, c10=peaks["phase_flipped"]["low_power"],
                                                       source="sweep geometry, parallax low-band power peak")
            entry["sets"]["calibrated_lattice"] = dict(sweep_geom, c10=peaks["phase_flipped"]["lattice_power"],
                                                       source="sweep geometry, parallax lattice-band power peak")
            entry["c10_for_model"] = peaks["phase_flipped"]["low_power"]
        elif rec["scan"] == 256:
            entry["sets"]["calibrated"] = dict(sweep_geom, c10=peaks["phase_flipped"]["low_power"],
                                               source="sweep geometry, parallax low-band power peak")
            entry["c10_for_model"] = peaks["phase_flipped"]["low_power"]
        elif rid in BY_EYE:
            entry["sets"]["calibrated"] = dict(sweep_geom, c10=float(BY_EYE[rid]),
                                               source="sweep geometry, the post-tuning C10 (chosen by the user "
                                                      "from the through-focus series)")
            entry["c10_for_model"] = None
        else:
            entry["pending"] = "STO 512^2: C10 by eye"
            entry["c10_for_model"] = None
        out["sessions"].setdefault(sid, {})[rid] = entry
        pp, po = peaks["phase_flipped"], peaks["obf"]
        print(f"{sid} {rid:34s} low: prlx {pp['low_power']:7.1f} obf {po['low_power']:7.1f} | lattice: prlx "
              f"{pp['lattice_power']:7.1f} obf {po['lattice_power']:7.1f} | shift fit "
              f"{g['shift_fit']['c10'] if g['shift_fit_valid'] else float('nan'):7.1f} | sets "
              + ", ".join(f"{k} {v['c10']:.1f}" for k, v in entry["sets"].items()))
(off / "calibrated.json").write_text(json.dumps(out, indent=1) + "\n")
