"""Write the GPU job lists (and every reconstruction's YAML) for run_queue.py.

    python -P make_jobs.py SESSIONS_ROOT REMOTE_ROOT PHASE

REMOTE_ROOT is where offline/ and the data are seen on the GPU host (e.g. /work, holding
data/<Gd2O3|STO>/..., offline/...). PHASE:
  1  the C10 sweeps of every recording, and the reconstructions that need nothing from them:
     pre / post / readout at the live upsampling
  2  the calibrated set(s) of every recording (offline/calibrated.json, written by choose_c10.py
     from the shift fits and the sweeps), at the live upsampling and x1/2/4/8

Each reconstruction is `python3 -P -m live4d.parallax.offline --config <yaml> --source <dstream>
--device cuda`, its YAML in offline/<session>/recon/<id>/<set>_U<u>.yaml and its images in
offline/<session>/recon/<id>/<set>_U<u>/.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import write_yaml  # noqa: E402

root, remote, phase = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
off = root / "offline"
plan = json.loads((off / "plan.json").read_text())
geos = json.loads((off / "geometries.json").read_text())
SWEEP = {"2026-11-03_Gd2O3": (-800, 100, 10), "2026-11-04_STO": (-600, 100, 10)}
UPS = (1, 2, 4, 8)


def big(rec) -> bool:
    return rec["scan"] == 512 and not rec["binned"]


def rpath(p: Path) -> str:
    return str(remote / p.relative_to(root))


def recon_job(sid, rid, rec, name, geom, u):
    yml = off / sid / "recon" / rid / f"{name}_U{u}.yaml"
    out = yml.with_suffix("")
    write_yaml(yml, rec, geom, u, rpath(out))
    # unbinned 512^2: OBF's finish needs more than an A40 holds; obf_once.py gives the same image
    # in chunks (verified to 4e-7 rms against the tracker on a binned recording)
    runner = (["python3", "-P", rpath(off / "analysis" / "obf_once.py")] if big(rec)
              else ["python3", "-P", "-m", "live4d.parallax.offline"])
    return {"name": f"{sid}/{rid}/{name}_U{u}",
            "cmd": runner + ["--config", rpath(yml),
                             "--source", str(remote / "data" / rec["file"]), "--device", "cuda"],
            "log": rpath(yml.with_suffix(".log")), "done": rpath(yml.with_suffix(".done")),
            "heavy": not rec["binned"]}


jobs = []
for sid, s in plan["sessions"].items():
    for rid, rec in s["recordings"].items():
        g = geos["sessions"][sid][rid]
        u_live = rec["upsampling_live"]
        if phase == 1:
            gfile = off / sid / "sweeps" / rid / "geometry.json"
            gfile.parent.mkdir(parents=True, exist_ok=True)
            gfile.write_text(json.dumps(g["sweep_geometry"], indent=1) + "\n")
            a, b, st = SWEEP[sid]
            jobs.append({"name": f"{sid}/{rid}/sweep",
                         "cmd": ["python3", "-P", rpath(off / "analysis" / "sweep_c10.py"),
                                 "--plan", rpath(off / "plan.json"), "--session", sid, "--rec", rid,
                                 "--data-root", str(remote / "data"), "--geometry", rpath(gfile),
                                 "--out", rpath(gfile.parent), "--device", "cuda",
                                 "--c10", str(a), str(b), str(st), "--skip-zero"]
                                + (["--obf-once"] if big(rec) else []),
                         "log": rpath(gfile.parent / "sweep.log"), "done": rpath(gfile.parent / "sweep.done"),
                         "heavy": True})
            for name, geom in rec["sets"].items():
                jobs.append(recon_job(sid, rid, rec, name, geom, u_live))
        if phase == 2:
            chosen = json.loads((off / "calibrated.json").read_text())["sessions"].get(sid, {}).get(rid)
            if chosen is None or chosen.get("pending"):
                print(f"phase 2: {sid} {rid} skipped ({'pending' if chosen else 'no sweep yet'})")
                continue
            for name, geom in chosen["sets"].items():        # e.g. calibrated, or _support / _lattice
                for u in sorted(set(UPS) | {u_live}):
                    jobs.append(recon_job(sid, rid, rec, name, geom, u))

# sweeps first (phase 2 of the analysis waits on them), the unbinned ones spread over the workers
jobs.sort(key=lambda j: (not j["name"].endswith("/sweep"), not j["heavy"]))
out = off / f"jobs_phase{phase}.json"
out.write_text(json.dumps(jobs, indent=1) + "\n")
print(f"{len(jobs)} jobs -> {out}")
