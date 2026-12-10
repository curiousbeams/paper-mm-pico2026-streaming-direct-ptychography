"""Gd2O3 figure: Gd2O3 nanoparticles at a 1.98 Å scan step and 30 nm under-focus.

Top row, the whole 101 nm field of view of a 512² recording: virtual ADF from the same frames,
the live parallax image saved at the end of the live run (reconstructed live at ×4), and the
offline parallax and OBF images of the recorded scan at the calibrated geometry, also at ×4.
Bottom row, the boxed region: parallax at ×1 and ×4, OBF at ×4, and the ×4 power spectrum, with
the scan's Nyquist frequency marked.

    uv run python gd2o3.py [rid] [--out PATH]
"""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Rectangle

import common as c

SAMPLE = "Gd2O3"
RID = "r10_512_unbin_50us"       # the recording in the paper
UPS = 4
CROP = (512, 832, 384)           # row, col, size in ×4 pixels
OVERVIEW_LOWPASS = 0.25          # 1/Å, display low-pass of the overview panels
ZOOM_LOWPASS = 0.8               # 1/Å, display low-pass of the zoom panels (above the lattice)
SPECTRUM_HALF = 0.7              # 1/Å, half-width of the spectrum panel


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rid", nargs="?", default=RID)
    parser.add_argument("--out", type=Path, help="write here instead of figures/")
    args = parser.parse_args()
    rid = args.rid

    c.set_style()
    step = c.scan_step(SAMPLE, rid)
    px = step / UPS
    virtual = np.load(c.DERIVED / c.SESSIONS[SAMPLE] / rid / "virtual.npz")
    live_dir = c.DATA / SAMPLE / (c.recording(SAMPLE, rid)["stem"] + "_live")
    live = np.load(live_dir / "parallax_phase_flipped.npy")
    prlx = c.load_recon(SAMPLE, rid, "calibrated_lattice", UPS)
    obf = c.load_recon(SAMPLE, rid, "calibrated_lattice", UPS, "obf")
    prlx1 = c.load_recon(SAMPLE, rid, "calibrated_lattice", 1)

    fig, axes = plt.subplots(2, 4, figsize=(c.DOUBLE_COL, c.DOUBLE_COL / 2 + 0.25),
                             gridspec_kw=dict(wspace=0.04, hspace=0.12))

    # top row: overviews
    # the low-passed overviews are binned 4×4 to the scan step for display: their band ends at the
    # step's Nyquist frequency
    overview = [
        (virtual["adf"], step, "virtual ADF"),
        (c.bin2(c.bin2(c.lowpass(live, px, OVERVIEW_LOWPASS))), 4 * px, "parallax ×4, live"),
        (c.bin2(c.bin2(c.lowpass(prlx, px, OVERVIEW_LOWPASS))), 4 * px, "parallax ×4, calibrated"),
        (c.bin2(c.bin2(c.lowpass(obf, px, OVERVIEW_LOWPASS))), 4 * px, "direct ptychography ×4"),
    ]
    i0, j0, n = CROP
    for ax, (img, size, title), letter in zip(axes[0], overview, "abcd"):
        c.show_image(ax, img, size, scalebar=20, unit="nm")
        ax.set_title(title)
        c.panel_label(ax, letter)
        scale = img.shape[0] / prlx.shape[0]  # box in this panel's pixels
        ax.add_patch(Rectangle((j0 * scale, i0 * scale), n * scale, n * scale,
                               fill=False, edgecolor="yellow", lw=0.6))

    # bottom row: zooms and spectrum
    crop1 = prlx1[i0 // UPS:(i0 + n) // UPS, j0 // UPS:(j0 + n) // UPS]
    crop4 = prlx[i0:i0 + n, j0:j0 + n]
    cropo = obf[i0:i0 + n, j0:j0 + n]
    zooms = [
        (c.lowpass(crop1, step, ZOOM_LOWPASS), step, "parallax ×1"),
        (c.lowpass(crop4, px, ZOOM_LOWPASS), px, "parallax ×4"),
        (c.lowpass(cropo, px, ZOOM_LOWPASS), px, "direct ptychography ×4"),
    ]
    for ax, (img, size, title), letter in zip(axes[1][:3], zooms, "efg"):
        c.show_image(ax, img, size, scalebar=5, unit="nm")
        ax.set_title(title)
        c.panel_label(ax, letter)

    ax = axes[1][3]
    spec = c.power_spectrum(crop4)
    q = np.fft.fftshift(np.fft.fftfreq(n, px))
    keep = np.abs(q) <= SPECTRUM_HALF
    spec = spec[np.ix_(keep, keep)]
    extent = (q[keep][0], q[keep][-1], q[keep][-1], q[keep][0])
    ax.imshow(spec, cmap="gray", extent=extent, vmin=np.percentile(spec, 60),
              vmax=np.percentile(spec, 99.95))
    nyquist = 1 / (2 * step)
    ax.add_patch(Circle((0, 0), nyquist, fill=False, edgecolor="cyan", lw=0.6, ls="--"))
    ax.text(0, nyquist + 0.03, f"scan Nyquist, {nyquist:.2f} Å$^{{-1}}$", color="cyan",
            ha="center", va="top", fontsize=6)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title("power spectrum of (f)")
    c.panel_label(ax, "h")
    ax.plot([0.35, 0.60], [0.62, 0.62], color="white", lw=2, solid_capstyle="butt")
    ax.text(0.475, 0.58, "0.25 Å$^{-1}$", color="white", ha="center", va="bottom", fontsize=6)

    if args.out:
        fig.savefig(args.out, bbox_inches="tight", pad_inches=0.02)
        print(args.out)
    else:
        print(c.savefig(fig, "gd2o3", panel=False))


if __name__ == "__main__":
    main()
