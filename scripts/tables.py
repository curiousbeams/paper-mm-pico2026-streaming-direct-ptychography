"""Table 1 and Supplementary Table S1 as plain Typst tables in the style of booktabs
(tables/recordings.typ, tables/streaming_statistics.typ).

Table 1, the recordings: scan, step, dwell, detector mode, dose, the frame rate live4d kept in the
live run before the recording, the microscope's defocus readout (relative to the operator's zero),
and the calibrated C_{1,0}. The dose is the mean counts per frame with the hot pixels masked
(analysis/virtual_detectors.py) over the scan step squared; the check files' doses include the hot
pixels, which add 5–15% on the binned recordings.

Table S1, the live runs, from each run's viewer telemetry: the frame rate, the frames processed
while the operator tuned, the run's length, missing positions, the host time per 512-frame batch
(median and 95th percentile), and the GPU memory in use.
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


def booktabs(header: list[str], groups: list[tuple[str, list[list[str]]]], align: str) -> str:
    """A plain Typst table in the style of LaTeX's booktabs: a heavy rule above the header and
    below the last row, a light one under the header, no vertical rules, and the rows grouped
    under a heading row per sample."""
    n = len(header)
    lines = ["#table(", f"  columns: {n},", "  stroke: none,", f"  align: ({align}),",
             "  inset: (x: 4pt, y: 2.5pt),",
             "  table.hline(y: 0, stroke: 0.8pt),",
             f"  table.header({', '.join(cell(h) for h in header)}),",
             "  table.hline(stroke: 0.5pt),"]
    for i, (title, rows) in enumerate(groups):
        if i:
            lines.append("  table.hline(stroke: 0.3pt),")
        lines.append(f"  table.cell(colspan: {n}, align: left)[_{title}_],")
        for row in rows:
            lines.append("  " + ", ".join(cell(x) for x in row) + ",")
    lines += ["  table.hline(stroke: 0.8pt),", ")"]
    return "\n".join(lines) + "\n"


GROUPS = {"Gd2O3": "Gd#sub[2]O#sub[3] nanoparticles", "STO": "SrTiO#sub[3] lamella"}


def telemetry(sample: str, rec: dict) -> dict | None:
    path = c.DATA / sample / (rec["stem"] + ".viewer.json")
    return (json.load(open(path)).get("telemetry") or None) if path.exists() else None


def dose_text(value: float) -> str:
    """Dose in 10³ e/Å²: one decimal below 100, none above."""
    v = value / 1e3
    return f"{v:,.1f}" if v < 100 else f"{v:,.0f}"


def table01() -> str:
    groups = []
    for sample, sess in c.SESSIONS.items():
        rows = []
        for rid, rec in c.plan()[sess]["recordings"].items():
            if (sample, rid) in EXCLUDE:
                continue
            t = telemetry(sample, rec)
            rows.append([
                rec["row"], f"{rec['scan']}#super[2]", f"{c.scan_step(sample, rid):.3f}",
                f"{rec['dwell_us']}", "2×2" if rec["binned"] else "1×1",
                dose_text(dose(sample, rid)),
                "—" if t is None else f"{t['average_fps'] / 1e3:.1f}",
                readout_nm(sample, rid), calibrated_c10(sample, rid),
            ])
        groups.append((GROUPS[sample], rows))
    header = ["No.", "Scan", "Step (Å)", "Dwell (µs)", "Binning", "Dose (10#super[3] e/Å#super[2])",
              "Live rate (kHz)", "Readout (nm)", "$C_(1,0)$ (Å)"]
    return booktabs(header, groups, "left, right, right, right, center, right, right, right, right")


def table_s1() -> str:
    groups = []
    for sample, sess in c.SESSIONS.items():
        rows = []
        for rid, rec in c.plan()[sess]["recordings"].items():
            t = telemetry(sample, rec)
            if (sample, rid) in EXCLUDE or t is None:
                continue
            hb = t.get("host_batch_ms") or {}
            missing = (t.get("integrity") or {}).get("missing")
            gpu = ((t.get("resources") or {}).get("gpus") or [{}])[0]
            rows.append([
                rec["row"], f"{t['average_fps'] / 1e3:.1f}", f"{t['frames'] / 1e6:.1f}",
                f"{t['elapsed_s']:.0f}", "—" if missing is None else f"{missing}",
                f"{hb['p50']:.2f}", f"{hb['p95']:.2f}", f"{gpu.get('memory_mib', 0) / 1024:.1f}",
            ])
        groups.append((GROUPS[sample], rows))
    header = ["No.", "Rate (kHz)", "Frames (10#super[6])", "Run (s)", "Missing",
              "Batch, median (ms)", "Batch, 95th pct. (ms)", "GPU memory (GB)"]
    return booktabs(header, groups, "left, right, right, right, right, right, right, right")


def main() -> None:
    TABLES.mkdir(exist_ok=True)
    for name, text in [("recordings", table01()), ("streaming_statistics", table_s1())]:
        (TABLES / f"{name}.typ").write_text(text)
        print(TABLES / f"{name}.typ")


if __name__ == "__main__":
    main()
