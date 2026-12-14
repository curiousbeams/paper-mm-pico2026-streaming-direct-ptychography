"""How AutoScript's objective focus maps onto the C10 the data give -> offline/autoscript_model.json.

    python -P autoscript_model.py SESSIONS_ROOT [--with-calibrated]

Per session, a least-squares fit of C10 = a + s * focus + d * (t - t0): s the scale (Å of C10 per
nm of AutoScript focus; 10 would be the readout taken at face value), d a linear drift at fixed
lens setting (Å/min), t the time of the snapshot taken just before the recording scan (row 4 of
Gd2O3: the snapshot after it, since its "before" one predates row 3). The fit uses the
recordings with a valid shift fit (geometries.json); with --with-calibrated, also the C10 chosen
from the sweeps (calibrated.json) for the others. The model's prediction for every recording is
written beside the fit.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

root = Path(sys.argv[1])
off = root / "offline"
foc = json.loads((off / "autoscript_focus.json").read_text())
geo = json.loads((off / "geometries.json").read_text())["sessions"]
cal = json.loads((off / "calibrated.json").read_text())["sessions"] if "--with-calibrated" in sys.argv else {}
out = {"note": __doc__, "sessions": {}}
for sid, recs in geo.items():
    rows = []
    for rid, g in recs.items():
        f = foc[sid][rid]
        snap = f["scope_after"] if rid.startswith("r04") and sid.endswith("Gd2O3") else f["scope"]
        t = datetime.fromisoformat(snap["time"])
        tmin = t.hour * 60 + t.minute + t.second / 60
        c10, src = None, None
        if g["shift_fit_valid"]:
            c10, src = g["shift_fit"]["c10"], "shift fit"
        elif rid in cal.get(sid, {}) and cal[sid][rid].get("c10_for_model") is not None:
            c10, src = cal[sid][rid]["c10_for_model"], "sweep"
        rows.append({"rid": rid, "focus_nm": snap["focus_nm"], "t_min": tmin, "c10": c10, "source": src})
    fit = [r for r in rows if r["c10"] is not None]
    res = {"rows": rows}
    if len(fit) >= 4:
        F = np.array([r["focus_nm"] for r in fit])
        T = np.array([r["t_min"] for r in fit])
        C = np.array([r["c10"] for r in fit])
        t0 = float(T.mean())
        A = np.c_[np.ones_like(F), F, T - t0]
        coef, *_ = np.linalg.lstsq(A, C, rcond=None)
        resid = C - A @ coef
        dof = max(len(C) - 3, 1)
        cov = np.linalg.inv(A.T @ A) * float(resid @ resid) / dof
        res.update(a=float(coef[0]), s=float(coef[1]), d=float(coef[2]), t0=t0,
                   sigma={"a": float(np.sqrt(cov[0, 0])), "s": float(np.sqrt(cov[1, 1])),
                          "d": float(np.sqrt(cov[2, 2]))},
                   rms=float(np.sqrt(np.mean(resid ** 2))), n=len(C))
        for r in rows:
            r["model_c10"] = float(coef[0] + coef[1] * r["focus_nm"] + coef[2] * (r["t_min"] - t0))
        print(f"{sid}: s = {coef[1]:.2f} ± {res['sigma']['s']:.2f} Å/nm, drift {coef[2]:.2f} ± "
              f"{res['sigma']['d']:.2f} Å/min, rms {res['rms']:.1f} Å over {len(C)} recordings")
    out["sessions"][sid] = res
    for r in rows:
        print(f"  {r['rid']:34s} focus {r['focus_nm']:9.3f}  C10 {r['c10'] if r['c10'] is not None else float('nan'):8.1f} "
              f"({r['source']})  model {r.get('model_c10', float('nan')):8.1f}")
(off / "autoscript_model.json").write_text(json.dumps(out, indent=1) + "\n")
