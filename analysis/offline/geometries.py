"""Decide each recording's sweep geometry and (where it exists already) its calibrated geometry
-> offline/geometries.json.

    python -P geometries.py SESSIONS_ROOT

A calibrate_parallax shift fit is valid when its rms residual is below 0.5 scan px, its geometry
lowers the variance loss below no shifts at all, and its rotation lies within 1 deg of the
consensus (the 1/sigma^2-weighted mean rotation of the Gd2O3 fits that pass the other two tests;
the same microscope, camera length and detector the next day for STO).

  valid fit   calibrated = the tool's flags (--defocus: its lattice refinement if used, else the
              shift fit; centre, rotation, flip, C12 as fitted); the sweep uses that geometry.
  otherwise   (a periodic field of view near focus: all STO, the in-focus Gd2O3 row) the sweep
              holds the consensus rotation, the column flip, C12 = 0 and the audited disk centre;
              calibrated C10 comes from the sweeps (pending here).
"""
import json
import sys
from pathlib import Path

import numpy as np

root = Path(sys.argv[1])
off = root / "offline"
plan = json.loads((off / "plan.json").read_text())


def cal_of(sid, rid):
    f = off / sid / "calibration" / f"{rid}.json"
    return json.loads(f.read_text()) if f.exists() else None


def basic_ok(cal):
    return cal is not None and cal["shift_rms_px"] < 0.5 and cal["loss"]["geometry"] < cal["loss"]["no_shift"]


gd = plan["sessions"]["2026-11-03_Gd2O3"]["recordings"]
rots = [(cal_of("2026-11-03_Gd2O3", r)["geometry"]["rotation_deg"],
         cal_of("2026-11-03_Gd2O3", r)["sigma"]["rotation_deg"]) for r in gd if basic_ok(cal_of("2026-11-03_Gd2O3", r))]
w = np.array([1 / s ** 2 for _, s in rots])
consensus = float(np.sum(w * np.array([r for r, _ in rots])) / w.sum())
spread = float(np.std([r for r, _ in rots]))
print(f"consensus rotation {consensus:.3f} deg from {len(rots)} Gd2O3 fits (spread {spread:.3f} deg)")


def flag(flags, name):
    for i, f in enumerate(flags):
        if f.startswith(f"--{name}="):
            return float(f.split("=", 1)[1])
        if f == f"--{name}":
            return [float(flags[i + 1]), float(flags[i + 2])] if name == "center" else True
    return None


out = {"note": __doc__, "consensus_rotation_deg": consensus, "consensus_spread_deg": spread,
       "consensus_from": len(rots), "sessions": {}}
for sid, s in plan["sessions"].items():
    for rid, r in s["recordings"].items():
        cal = cal_of(sid, rid)
        valid = basic_ok(cal) and abs(cal["geometry"]["rotation_deg"] - consensus) < 1.0
        entry = {"shift_fit_valid": bool(valid)}
        if cal is not None:
            entry["shift_fit"] = {"c10": cal["geometry"]["c10"], "rotation": cal["geometry"]["rotation_deg"],
                                  "c12": cal["geometry"]["c12"], "phi12": cal["geometry"]["phi12_deg"],
                                  "rms_px": cal["shift_rms_px"], "loss": cal["loss"]["geometry"],
                                  "loss_no_shift": cal["loss"]["no_shift"],
                                  "refine_used": (cal.get("refine") or {}).get("used")}
        if valid:
            fl = cal["flags"]
            geom = {"c10": flag(fl, "defocus"), "rotation": flag(fl, "rotation"),
                    "center": flag(fl, "center"), "flip_cols": bool(flag(fl, "flip-cols")),
                    "c12": flag(fl, "c12") or 0.0, "phi12": flag(fl, "phi12") or 0.0,
                    "source": "calibrate_parallax flags"}
            entry["calibrated"] = geom
            entry["sweep_geometry"] = dict(geom)
        else:
            entry["sweep_geometry"] = {"c10": r["sets"]["pre"]["c10"], "rotation": round(consensus, 3),
                                       "center": r["centre_audit"],
                                       "flip_cols": True, "c12": 0.0, "phi12": 0.0,
                                       "source": "consensus rotation, flip, C12 0, audited centre"}
            entry["calibrated"] = None   # from the sweeps
        out["sessions"].setdefault(sid, {})[rid] = entry
        g = entry["sweep_geometry"]
        print(f"{sid} {rid:34s} valid={valid!s:5s} sweep: C10 {g['c10']:7.1f} rot {g['rotation']:.2f} "
              f"C12 {g['c12']:.1f}@{g['phi12']:.1f} centre {g['center']}")
(off / "geometries.json").write_text(json.dumps(out, indent=1) + "\n")
