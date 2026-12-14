"""Build offline/plan.json: every recording of the 2026-11-03 (Gd2O3) and 2026-11-04 (STO) sessions
with the parameter sets to reconstruct it with.

    python -P build_plan.py SESSIONS_ROOT AUDIT_REPORT_JSONL

Sources, per recording:
  base        the live YAML it was run with (config_and_tools/), acquisition values unchanged
  pre         the viewer's initial values (= the YAML's), i.e. before any tuning in the viewer
  post        the viewer's final values (<stem>.viewer.json); only for recordings with their own
              live run and only listed when they differ from pre
  readout     C10 = 10 x AutoScript's objective defocus at the recording scan, relative to the HAADF
              focus (SESSION_METADATA.md recordings table); other values as pre. None in focus.
  calibrated  filled in later (Gd2O3: calibrate_parallax; STO: C10 sweeps), see run_plan.md
  centre_audit  disk centroid at 50 % of the mean pattern's disk level, every frame (audit)
"""
import itertools
import json
import math
import re
import sys
from pathlib import Path

import yaml

root, audit_path = Path(sys.argv[1]), Path(sys.argv[2])
audit = {json.loads(l)["stem"]: json.loads(l) for l in audit_path.read_text().splitlines()}

SESSIONS = {"2026-11-03_Gd2O3": "Gd2O3", "2026-11-04_STO": "STO"}
# live YAML per (folder, scan, binned), as named in each SESSION_METADATA.md
YAMLS = {("Gd2O3", 256, True): "pipeline.yaml", ("Gd2O3", 256, False): "pipeline_unbinned.yaml",
         ("Gd2O3", 512, True): "pipeline_512.yaml", ("Gd2O3", 512, False): "pipeline_512_unbinned.yaml",
         ("STO", 256, True): "pipeline_sto256.yaml", ("STO", 256, False): "pipeline_sto256_unbinned.yaml",
         ("STO", 512, True): "pipeline_sto512.yaml", ("STO", 512, False): "pipeline_sto512_unbinned.yaml"}
# STO take 1 ran before the beam was re-centred, with 2026-11-03's centre (SESSION_METADATA ¹)
CENTRE_OVERRIDE = {"STO_12.6nmFOV_512x512_0.25A_30mrad_-5nm_binned_10us_take1-centre-off": [47.55, 47.5]}


def table(md: str):
    sec = md.split("### Recordings", 1)[1].splitlines()
    sec = list(itertools.dropwhile(lambda l: not l.startswith("|"), sec))
    lines = list(itertools.takewhile(lambda l: l.startswith("|"), sec))
    head = [c.strip() for c in lines[0].strip("|").split("|")]
    di = next(i for i, h in enumerate(head) if h.startswith("Defocus"))
    for l in lines[2:]:
        cells = [c.strip() for c in l.strip("|").split("|")]
        m = re.search(r"([−-]?\d+(?:\.\d+)?)", cells[di].replace("**", ""))
        yield cells[0].split()[0], cells[2].strip("`"), float(m.group(1).replace("−", "-")), cells[di]


def c12_polar(a: float, b: float):          # live4d's viewer convention (algorithm._retune_geometry)
    return math.hypot(a, b), (math.degrees(math.atan2(b, a)) / 2 if (a or b) else 0.0)


plan = {"note": __doc__, "sessions": {}}
for sid, folder in SESSIONS.items():
    recs = {}
    md = (root / folder / "SESSION_METADATA.md").read_text()
    for row, stem, defocus_nm, cell in table(md):
        n = int(re.search(r"_(\d+)x\1_", stem).group(1))
        binned = "_binned_" in stem
        dwell = int(re.search(r"_(\d+)us", stem).group(1))
        extra = stem.split(f"{dwell}us", 1)[1].lstrip("_")
        rid = f"r{int(re.match(r'\d+', row).group()):02d}{row[len(re.match(r'\d+', row).group()):]}" \
              f"_{n}_{'bin' if binned else 'unbin'}_{dwell}us" + (f"_{extra}" if extra else "")
        ycfg = yaml.safe_load((root / folder / "config_and_tools" / YAMLS[(folder, n, binned)]).read_text())
        p = ycfg["parallax"]
        base = {k: p[k] for k in ("energy", "semiangle", "angular_sampling", "scan_sampling", "flip_cols")}
        centre = CENTRE_OVERRIDE.get(stem, p["center"])
        pre = {"c10": float(p["defocus"]), "rotation": float(p["rotation"]), "c12": 0.0, "phi12": 0.0,
               "center": centre}
        sets = {"pre": pre}
        vj = root / folder / f"{stem}.viewer.json"
        if vj.exists():
            v = json.loads(vj.read_text())["params"]
            ini, fin = v["initial"], {q["name"]: q["value"] for q in v["params"]}
            assert (ini["c10"], ini["rotation"]) == (pre["c10"], pre["rotation"]), (stem, ini)
            c12, phi = c12_polar(fin["c12a"], fin["c12b"])
            post = {"c10": fin["c10"], "rotation": fin["rotation"], "c12": c12, "phi12": phi,
                    "center": centre}
            if any(abs(post[k] - pre[k]) > 1e-9 for k in ("c10", "rotation", "c12", "phi12")):
                sets["post"] = post
        if abs(defocus_nm) > 0:
            sets["readout"] = dict(pre, c10=10.0 * defocus_nm)
        a = audit[stem]
        recs[rid] = {
            "row": row, "stem": stem, "file": f"{folder}/{stem}.dstream", "scan": n,
            "binned": binned, "dwell_us": dwell, "live_yaml": f"{folder}/config_and_tools/{YAMLS[(folder, n, binned)]}",
            "upsampling_live": int(p["upsampling"]), "base": base, "sets": sets,
            "has_viewer": vj.exists(), "microscope_defocus_cell": cell,
            "centre_audit": a["centre"], "radius_audit_px": a["radius"],
            "hot_pixels": a["hot_px"], "frames": a["n"],
        }
    plan["sessions"][sid] = {"folder": folder, "recordings": recs}

out = root / "offline" / "plan.json"
out.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n")
for sid, s in plan["sessions"].items():
    for rid, r in s["recordings"].items():
        print(f"{sid} {rid:34s} U{r['upsampling_live']} sets={','.join(r['sets'])} "
              + " | ".join(f"{k}: C10 {v['c10']:.0f} rot {v['rotation']:.2f} C12 {v['c12']:.1f}@{v['phi12']:.1f} c {v['center']}"
                           for k, v in r["sets"].items()))
