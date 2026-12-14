"""AutoScript's objective focus and defocus at each recording scan (offline/autoscript_focus.json).

    python -P autoscript_focus.py SESSIONS_ROOT

`.scope.json` is the snapshot just before the recording scan, `.scope_after.json` the one after
it (SESSION_METADATA "Files per recording"); both are kept, and their difference shows whether
the focus moved during the scan. `focus` is the absolute objective focus (m), `defocus` the value
relative to the operator's last reset (at the sharpest Velox HAADF/DF image).
"""
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = json.loads((root / "offline" / "plan.json").read_text())
out = {}
for sid, s in plan["sessions"].items():
    for rid, r in s["recordings"].items():
        stem = root / r["file"][: -len(".dstream")]
        row = {}
        for tag in ("scope", "scope_after"):
            f = Path(f"{stem}.{tag}.json")
            if f.exists():
                d = json.loads(f.read_text())
                o = d["autoscript"]["optics"]
                row[tag] = {"time": d["time"], "focus_nm": o["focus"] * 1e9, "defocus_nm": o["defocus"] * 1e9}
        out.setdefault(sid, {})[rid] = row
        a, b = row.get("scope"), row.get("scope_after")
        moved = f"{b['focus_nm'] - a['focus_nm']:+.3f}" if a and b else "n/a"
        print(f"{sid} {rid:34s} focus {a['focus_nm']:9.3f} nm  defocus {a['defocus_nm']:8.3f} nm  "
              f"({a['time'][11:19]})  moved during scan {moved} nm")
(root / "offline" / "autoscript_focus.json").write_text(json.dumps(out, indent=1) + "\n")
