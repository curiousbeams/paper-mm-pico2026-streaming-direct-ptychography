"""Tables 1 and 2 as plain Typst tables (tables/table01_recordings.typ, tables/table02_live.typ).

Table 1, the recordings: scan, step, dwell, detector mode, dose, the microscope's defocus readout
(relative to the operator's zero), and the calibrated C10. The dose is the mean counts per frame
with the hot pixels masked (analysis/virtual_detectors.py) over the scan step squared; the
check files' doses include the hot pixels, which add 5–15% on the binned recordings.

Table 2, the live runs: the frame rate live4d kept, the frames it processed while the operator
tuned, the run's length, missing positions, the host time per 512-frame batch (median and 95th
percentile), and the GPU memory in use, from each run's viewer telemetry.
"""

import json

import numpy as np

import common as c

TABLES = c.ROOT / "tables"
EXCLUDE = c.EXCLUDED
NAMES = {"Gd2O3": "Gd#sub[2]O#sub[3]", "STO": "SrTiO#sub[3]"}


def calibrated_c10(sample: str, rid: str) -> str:
    sets = c.calibrated()[c.SESSIONS[sample]][rid]["sets"]
    for key in ("calibrated_support", "calibrated"):
        if key in sets:
            value = sets[key]["c10"]
            if sample == "STO" and rid.split("_")[1] == "512":
                return "—"            # fixed at the target: the lattice cannot calibrate it
            return signed(value, 0)
    return "—"


def readout_nm(sample: str, rid: str) -> str:
    rec = c.recording(sample, rid)
    with open(c.DATA / sample / (rec["stem"] + ".scope.json")) as fh:
        focus = json.load(fh)["autoscript"]["optics"]["focus"] * 1e9
    zero = {"Gd2O3": -132.58, "STO": 668.72}[sample]
    if sample == "STO" and rid.startswith("r01"):
        zero = 661.64                  # take 1 used the 11:49 reference
    return signed(focus - zero, 1)


def dose(sample: str, rid: str) -> float:
    virtual = np.load(c.DERIVED / c.SESSIONS[sample] / rid / "virtual.npz")
    return float(virtual["mean_pattern"].sum()) / c.scan_step(sample, rid) ** 2


def signed(value: float, digits: int) -> str:
    """A number with a typographic minus (and no −0)."""
    text = f"{value:.{digits}f}"
    if float(text) == 0:
        text = f"{0:.{digits}f}"
    return text.replace("-", "−")


def cell(text) -> str:
    return f"[{text}]"


def typst_table(columns: int, header: list[str], rows: list[list[str]], align: str) -> str:
    lines = [f"#table(", f"  columns: {columns},", f"  align: ({align}),",
             f"  table.header({', '.join(cell(h) for h in header)}),"]
    for row in rows:
        lines.append("  " + ", ".join(cell(x) for x in row) + ",")
    lines.append(")")
    return "\n".join(lines) + "\n"


def table01() -> str:
    rows = []
    for sample, sess in c.SESSIONS.items():
        for rid, rec in c.plan()[sess]["recordings"].items():
            if (sample, rid) in EXCLUDE:
                continue
            rows.append([
                NAMES[sample], rec["row"], f"{rec['scan']}#super[2]",
                f"{c.scan_step(sample, rid):.3f}", f"{rec['dwell_us']}",
                "2×2" if rec["binned"] else "1×1", f"{dose(sample, rid):,.0f}",
                readout_nm(sample, rid), calibrated_c10(sample, rid),
            ])
    header = ["Sample", "Row", "Scan", "Step (Å)", "Dwell (µs)", "Binning", "Dose (e/Å#super[2])",
              "Readout (nm)", "C10 (Å)"]
    return typst_table(9, header, rows, "left, right, right, right, right, center, right, right, right")


def table02() -> str:
    rows = []
    for sample, sess in c.SESSIONS.items():
        for rid, rec in c.plan()[sess]["recordings"].items():
            path = c.DATA / sample / (rec["stem"] + ".viewer.json")
            if (sample, rid) in EXCLUDE or not path.exists():
                continue
            t = json.load(open(path)).get("telemetry") or {}
            hb = t.get("host_batch_ms") or {}
            integrity = t.get("integrity") or {}
            gpu = ((t.get("resources") or {}).get("gpus") or [{}])[0]
            missing = integrity.get("missing")
            rows.append([
                NAMES[sample], rec["row"], f"{t['average_fps'] / 1e3:.1f}",
                f"{t['frames'] / 1e6:.1f}", f"{t['elapsed_s']:.0f}",
                "—" if missing is None else f"{missing}",
                f"{hb['p50']:.2f} / {hb['p95']:.2f}", f"{gpu.get('memory_mib', 0) / 1024:.1f}",
            ])
    header = ["Sample", "Row", "Rate (kHz)", "Frames (M)", "Run (s)", "Missing",
              "Batch p50 / p95 (ms)", "GPU memory (GB)"]
    return typst_table(8, header, rows, "left, right, right, right, right, right, right, right")


def main() -> None:
    TABLES.mkdir(exist_ok=True)
    for name, text in [("table01_recordings", table01()), ("table02_live", table02())]:
        (TABLES / f"{name}.typ").write_text(text)
        print(TABLES / f"{name}.typ")


if __name__ == "__main__":
    main()
