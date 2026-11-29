"""Autotune figure: live aberration fitting follows the microscope's focus.

A focus walk made from the Gd2O3 recording r02 (256² at 1.976 Å, 2×2 binned): each pass of the
scan re-rendered at another microscope C10 (live4d.parallax.tools.refocus_dstream), replayed by
DECTRIS daqsim at 40 kHz into the live4d application on an A40, with autotune in follow mode from
a detuned start (C10 −200 Å, rotation 4.0°), fitting the whole field every 0.5 s. The viewer's
server was polled like a page; data/derived/autotune/walk/meta.json has the details.

(a) C10: the microscope's (gray), each fit (the median of the last three valid ones, ± its
    bootstrap error), and the value the reconstruction used (orange), which follow mode sets when
    a fit moves past its threshold. While a pass at the new focus fills the field, the whole-field
    fit lies between the two, so a step is followed in two applications.
(b) The rotation: fitted and used, against the recording's offline calibration (band: ± 1σ).
(c–e) The live phase-flipped image (top of the field, display low-pass 0.35 Å⁻¹) at the times
    marked in (a): matched; after the microscope moved to −480 Å, the newly scanned rows still
    reconstructed at −352 Å; after follow mode applied the fit.
(f) The radial power spectra of (c–e) up to just beyond the scan's Nyquist frequency:
    misaligned parallax shifts damp the transfer at high spatial frequency (d), and following
    restores it (e, the same frames as d).
"""

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import common as c

WALK = c.DERIVED / "autotune" / "walk"
MOMENTS = [(17, "c"), (21, "d"), (34, "e")]
CROP = (slice(0, 220), slice(140, 360))          # output pixels of the 512² (×2) grid
Q_DISPLAY = 0.35                                 # 1/Å, display low-pass of the crops
BLUE, ORANGE, GRAY = "#1f6fb4", "#d1592a", "0.55"


def load():
    meta = json.loads((WALK / "meta.json").read_text())
    t0 = json.loads((WALK / "result.json").read_text())["source_start"]
    states = [json.loads(line) for line in open(WALK / "states.jsonl")]
    rows = []
    for s in states:
        m = s["meta"]
        if m.get("pass", 0) < 1:                 # pass 0: daqsim's 128-frame warm-up
            continue
        a = m.get("autotune", {})
        rows.append(dict(t=s["time"] - t0, seq=s["seq"], x=m["pass"] - 1 + m["progress"],
                         c10=m["C10"], rot=m["rotation_deg"], fits=a.get("fits", 0),
                         fit=a.get("fit")))
    return meta, rows


def pass_clock(rows, period):
    """t = t_start + period · (passes scanned), fitted to the snapshots' scan cursor."""
    x = np.array([r["x"] for r in rows])
    t = np.array([r["t"] for r in rows])
    return float(np.mean(t - period * x))


def fits(rows):
    """Each new fit result: (time it appeared, median C10, σ, rotation, σ)."""
    out, seen = [], 0
    for r in rows:
        if r["fits"] > seen and r["fit"]:
            seen = r["fits"]
            f = r["fit"]
            out.append((r["t"], f["c10"]["value"], f["c10"]["sigma"], f["rotation"]["value"],
                        f["rotation"]["sigma"]))
    return np.array(out)


def radial_power(img, pixel, nbins=40, qmax=0.5):
    a = (img - img.mean()) * np.outer(np.hanning(img.shape[0]), np.hanning(img.shape[1]))
    p = np.abs(np.fft.fft2(a)) ** 2
    q = np.hypot(*np.meshgrid(np.fft.fftfreq(img.shape[0], pixel),
                              np.fft.fftfreq(img.shape[1], pixel), indexing="ij"))
    edges = np.linspace(0.0, qmax, nbins + 1)
    k = np.digitize(q.ravel(), edges) - 1
    ok = (k >= 0) & (k < nbins)
    power = np.bincount(k[ok], p.ravel()[ok], nbins) / np.maximum(np.bincount(k[ok], None, nbins), 1)
    return 0.5 * (edges[1:] + edges[:-1]), power


def main(png: Path | None = None) -> None:
    c.set_style()
    meta, rows = load()
    period = meta["pass_s"]
    start = pass_clock(rows, period)
    schedule = meta["microscope_c10_per_pass_A"]
    cal = meta["recording_calibration"]
    pixel = meta["output_pixel_A"]
    f = fits(rows)
    t = np.array([r["t"] for r in rows])
    times = {seq: r["t"] for r in rows for seq, _ in MOMENTS if r["seq"] == seq}

    fig = plt.figure(figsize=(c.DOUBLE_COL, 4.6))
    grid = fig.add_gridspec(2, 1, height_ratios=[1.35, 1.0], hspace=0.5)
    top = grid[0].subgridspec(2, 1, height_ratios=[2.3, 1.0], hspace=0.08)
    ax_c10 = fig.add_subplot(top[0])
    ax_rot = fig.add_subplot(top[1], sharex=ax_c10)

    # (a) C10
    edges = start + period * np.arange(len(schedule) + 1)
    ax_c10.stairs(schedule, edges, color=GRAY, lw=2.2, label="microscope", baseline=None)
    used_t = np.concatenate(([0.0], t, [edges[-1]]))
    used = np.concatenate(([meta["yaml_start"]["defocus"]], [r["c10"] for r in rows],
                           [rows[-1]["c10"]]))
    ax_c10.step(used_t, used, where="post", color=ORANGE, lw=1.2, label="in use")
    ax_c10.errorbar(f[:, 0], f[:, 1], yerr=f[:, 2], fmt="o", ms=2.2, color=BLUE, lw=0.7,
                    capsize=0, label="fit (± σ)", zorder=3)
    for seq, letter in MOMENTS:
        ax_c10.annotate(letter, (times[seq] + 0.08, -148), ha="left", va="center",
                        fontweight="bold", fontsize=7)
        ax_c10.axvline(times[seq], color="k", lw=0.4, ls=":")
    ax_c10.set_ylim(-520, -130)
    ax_c10.set_ylabel(r"$C_{1,0}$ (Å)")
    ax_c10.legend(loc="upper center", ncols=3, frameon=False, bbox_to_anchor=(0.56, 1.0))
    ax_c10.tick_params(labelbottom=False)
    ax_c10.text(-0.065, 1.0, "a", transform=ax_c10.transAxes, fontweight="bold", fontsize=8,
                va="top")
    passes = ax_c10.secondary_xaxis("top", functions=(lambda x: (x - start) / period,
                                                      lambda p: start + p * period))
    passes.set_xlabel("passes over the scan", labelpad=2)

    # (b) rotation
    rot_used = np.concatenate(([meta["yaml_start"]["rotation"]], [r["rot"] for r in rows],
                               [rows[-1]["rot"]]))
    ax_rot.axhspan(cal["rotation_deg"] - cal["rotation_sigma"],
                   cal["rotation_deg"] + cal["rotation_sigma"], color="0.88", lw=0)
    ax_rot.axhline(cal["rotation_deg"], color=GRAY, lw=0.8, ls="--")
    ax_rot.step(used_t, rot_used, where="post", color=ORANGE, lw=1.2)
    ax_rot.errorbar(f[:, 0], f[:, 3], yerr=f[:, 4], fmt="o", ms=2.2, color=BLUE, lw=0.7,
                    capsize=0, zorder=3)
    ax_rot.set_ylim(3.8, 5.4)
    ax_rot.set_ylabel("rotation (°)")
    ax_rot.set_xlabel("time since the scan started (s)")
    ax_rot.set_xlim(0, edges[-1])
    ax_rot.text(-0.085, 1.05, "b", transform=ax_rot.transAxes, fontweight="bold", fontsize=8,
                va="top")
    ax_rot.text(edges[-1] - 0.1, cal["rotation_deg"] + 0.12, "offline calibration", ha="right",
                va="bottom", color="0.35", fontsize=6)

    # (c–e) crops, (f) spectra
    bottom = grid[1].subgridspec(1, 4, width_ratios=[1, 1, 1, 1.45], wspace=0.06)
    images = {seq: np.load(WALK / "snaps" / f"{seq:05d}.npy") for seq, _ in MOMENTS}
    crops = {seq: images[seq][CROP] for seq in images}
    shown = {seq: c.lowpass(crop, pixel, Q_DISPLAY) for seq, crop in crops.items()}
    limits = c.robust_limits(np.concatenate([v.ravel() for v in shown.values()]))
    labels = {17: "matched", 21: "microscope moved", 34: "followed"}
    passes_of = {r["seq"]: min(int(r["x"]), len(schedule) - 1) for r in rows}
    for col, (seq, letter) in enumerate(MOMENTS):
        ax = fig.add_subplot(bottom[col])
        c.show_image(ax, shown[seq], pixel, scalebar=5, unit="nm", limits=limits)
        r = next(r for r in rows if r["seq"] == seq)
        title = (f"{labels[seq]}\nscope {schedule[passes_of[seq]]} Å · used "
                 f"{r['c10']:.0f} Å").replace("-", "−")
        ax.set_title(title, fontsize=6, pad=3)
        c.panel_label(ax, letter)
    ax = fig.add_subplot(bottom[3])
    colors = {17: GRAY, 21: ORANGE, 34: BLUE}
    for seq, letter in MOMENTS:
        q, p = radial_power(crops[seq], pixel)
        ref = p[(q > 0.02) & (q < 0.05)].mean()
        ax.semilogy(q, p / ref, color=colors[seq], lw=1.0, label=f"({letter}) {labels[seq]}")
    ax.set_xlabel(r"spatial frequency (Å$^{-1}$)")
    ax.set_ylabel("radial power (rel.)")
    ax.yaxis.set_label_position("right")
    ax.yaxis.tick_right()
    ax.set_xlim(0, 0.32)
    ax.axvline(0.5 / (2 * pixel), color="0.7", lw=0.5, ls=":")     # the scan's Nyquist frequency
    ax.text(0.5 / (2 * pixel) + 0.004, 30, "scan\nNyquist", fontsize=5.5, color="0.45",
            va="top")
    ax.legend(frameon=False, loc="lower left")
    ax.text(0.03, 0.97, "f", transform=ax.transAxes, fontweight="bold", fontsize=8, va="top")

    out = c.savefig(fig, "autotune", panel=False) if png is None else None
    if png is not None:
        fig.savefig(png, dpi=220, bbox_inches="tight", pad_inches=0.03, facecolor="white")
        plt.close(fig)
    print(out or png)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--png", type=Path, default=None,
                   help="Write a PNG here instead of figures/autotune.pdf (e.g. for the live4d docs).")
    main(p.parse_args().png)
