"""Run live4d's calibrate_parallax on every recording of plan.json (4 at a time, CPU).

    cd <live4d repo> && PYTHONPATH=holoscan_pipeline/python python -P calibrate_all.py SESSIONS_ROOT

Writes offline/<session>/calibration/<id>.{flags,json,png,log}. The acquisition values are the
live YAML's (plan.json "base"), --rotation-prior the live rotation. On STO the shift fit is
expected to fail (a periodic field of view near focus); it is run to document that.
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

root = Path(sys.argv[1])
plan = json.loads((root / "offline" / "plan.json").read_text())
jobs = []
for sid, s in plan["sessions"].items():
    for rid, r in s["recordings"].items():
        b = r["base"]
        out = root / "offline" / sid / "calibration" / rid
        out.parent.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, "-P", "-m", "live4d.parallax.tools.calibrate_parallax", str(root / r["file"]),
               "--scan", str(r["scan"]), str(r["scan"]), "--energy", str(b["energy"]),
               "--semiangle", str(b["semiangle"]), "--angular-sampling", str(b["angular_sampling"]),
               "--scan-sampling", str(b["scan_sampling"]), "--rotation-prior", str(r["sets"]["pre"]["rotation"]),
               "--out", str(out)]
        jobs.append((sid, rid, cmd, out.with_suffix(".log")))


def run(job):
    sid, rid, cmd, log = job
    (log.parent / f"{log.stem}.cmd").write_text(" ".join(cmd) + "\n")
    with open(log, "w") as fh:
        rc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT).returncode
    geo = [l for l in log.read_text().splitlines() if "parallax geometry" in l or "Error" in l]
    return f"{sid} {rid}: rc={rc} {geo[-1].split('] ', 1)[-1] if geo else ''}"


with ThreadPoolExecutor(4) as ex:
    for line in ex.map(run, jobs):
        print(line, flush=True)
