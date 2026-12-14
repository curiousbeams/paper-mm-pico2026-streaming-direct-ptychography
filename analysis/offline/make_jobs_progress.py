"""Job list for progress.py on every recording with a calibrated set -> offline/jobs_progress.json.

    python -P make_jobs_progress.py SESSIONS_ROOT REMOTE_ROOT

Gd2O3: calibrated_lattice (the particles' lattice focus); STO: calibrated.
"""
import json
import sys
from pathlib import Path

root, remote = Path(sys.argv[1]), Path(sys.argv[2])
off = root / "offline"
plan = json.loads((off / "plan.json").read_text())
cal = json.loads((off / "calibrated.json").read_text())["sessions"]
jobs = []
for sid, s in plan["sessions"].items():
    for rid, rec in s["recordings"].items():
        sets = (cal.get(sid, {}).get(rid) or {}).get("sets") or {}
        name = "calibrated_lattice" if "calibrated_lattice" in sets else "calibrated"
        if name not in sets:
            print(f"skipped {sid} {rid}: no calibrated set")
            continue
        out = remote / "offline" / "progress" / f"{sid}_{rid}.npz"
        jobs.append({"name": f"{sid}/{rid}/progress",
                     "cmd": ["python3", "-P", str(remote / "offline/analysis/progress.py"),
                             "--plan", str(remote / "offline/plan.json"),
                             "--calibrated", str(remote / "offline/calibrated.json"),
                             "--session", sid, "--rec", rid, "--set", name,
                             "--data-root", str(remote / "data"), "--out", str(out), "--device", "cuda"],
                     "log": str(out.with_suffix(".log")), "done": str(out.with_suffix(".done")),
                     "heavy": not rec["binned"]})
(off / "jobs_progress.json").write_text(json.dumps(jobs, indent=1) + "\n")
print(f"{len(jobs)} progress jobs")
