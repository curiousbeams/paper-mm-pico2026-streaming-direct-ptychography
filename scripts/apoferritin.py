"""Apoferritin figure: a cryo apoferritin acquisition streamed through live4d.

The acquisition of Küçükoğlu et al. (EMPIAR-12236; 300 kV, 4 mrad, 128² positions at a 21.1 Å
step, recorded as 20 Å; C10 ≈ 1.58 µm, a probe about 126 Å across), replayed frame by frame
through live4d with the bright-field mask at 3.85 mrad, just inside the 4.03 mrad disk: the
outermost ring of pixels drifts across the 270 nm scan (residual descan), which OBF, normalized
by the Gram, would turn into low-frequency contrast (analysis/apoferritin_replay.py).

Top: the phase-flipped parallax channel at ×4 as the viewer shows it mid-scan, after a quarter,
half, three quarters, and all of the frames (each panel's contrast set from the part scanned so
far). Bottom: OBF at ×4 of all the frames; the boxed region in parallax at ×2 and ×4; and the
power spectrum of the ×4 parallax image, with the scan's Nyquist frequency marked.
"""

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Rectangle

import common as c

APO = c.DERIVED / "apoferritin"
UPS = 4
ZOOM_UPS = (2, 4)
CROP = (16, 64, 40)              # row, col, size in scan pixels
LOWPASS = 1 / 20                 # 1/Å, display low-pass of the full fields of view
ZOOM_LOWPASS = 1 / 12            # 1/Å, of the zooms (beyond the ×2 grid's Nyquist, 1/20)
SPECTRUM_HALF = 0.08             # 1/Å


def final(ups: int, channel: str) -> np.ndarray:
    return np.load(APO / "recon_inner" / f"U{ups}" / f"parallax_{channel}.npy")


def box(ax, ups: int) -> None:
    i0, j0, n = CROP
    # the panels are binned 2×2 for display
    ax.add_patch(Rectangle((j0 * ups / 2, i0 * ups / 2), n * ups / 2, n * ups / 2, fill=False,
                           edgecolor="yellow", lw=0.6))


def main() -> None:
    c.set_style()
    progress = np.load(APO / "progress_U4_inner.npz")
    step = float(progress["scan_step"])  # Å, the calibrated step the replay used
    px = step / UPS
    n_scan = progress["phase_flipped"].shape[1] // UPS
    fig, axes = plt.subplots(2, 4, figsize=(c.DOUBLE_COL, c.DOUBLE_COL / 2 + 0.25),
                             gridspec_kw=dict(wspace=0.04, hspace=0.14))
    letters = iter("abcdefgh")

    # top: parallax through the scan
    for col, frames in enumerate(progress["frames_at_stop"]):
        img = c.lowpass(progress["phase_flipped"][col], px, LOWPASS)
        rows_done = int(frames) // n_scan * UPS
        limits = c.robust_limits(img[:max(rows_done, 1)])
        if rows_done < img.shape[0]:
            img = img.copy()
            img[rows_done:] = np.mean(limits)
        ax = axes[0][col]
        c.show_image(ax, c.bin2(img), 2 * px, scalebar=50, unit="nm", limits=limits)
        ax.set_title(f"{int(frames):,} frames ({frames / n_scan ** 2:.0%})")
        if col == 0:
            ax.set_ylabel(f"parallax ×{UPS}")
        if col == 3:
            box(ax, UPS)
        c.panel_label(ax, next(letters))

    # bottom: OBF, zooms, spectrum
    ax = axes[1][0]
    c.show_image(ax, c.bin2(c.lowpass(final(UPS, "obf"), px, LOWPASS)), 2 * px, scalebar=50,
                 unit="nm")
    box(ax, UPS)
    ax.set_title(f"direct ptychography ×{UPS}")
    c.panel_label(ax, next(letters))

    i0, j0, n = CROP
    for ax, ups in zip(axes[1][1:3], ZOOM_UPS):
        img = final(ups, "phase_flipped")[i0 * ups:(i0 + n) * ups, j0 * ups:(j0 + n) * ups]
        size = step / ups
        c.show_image(ax, c.lowpass(img, size, ZOOM_LOWPASS), size, scalebar=20, unit="nm")
        ax.set_title(f"parallax ×{ups}")
        c.panel_label(ax, next(letters))

    ax = axes[1][3]
    prlx = final(UPS, "phase_flipped")
    spec = c.power_spectrum(prlx)
    q = np.fft.fftshift(np.fft.fftfreq(prlx.shape[0], px))
    keep = np.abs(q) <= SPECTRUM_HALF
    spec = spec[np.ix_(keep, keep)]
    ax.imshow(spec, cmap="gray", extent=(q[keep][0], q[keep][-1], q[keep][-1], q[keep][0]),
              vmin=np.percentile(spec, 50), vmax=np.percentile(spec, 99.9))
    nyquist = 1 / (2 * step)
    ax.add_patch(Circle((0, 0), nyquist, fill=False, edgecolor="cyan", lw=0.6, ls="--"))
    ax.text(0, -nyquist - 0.003, f"scan Nyquist, {nyquist:.3f} Å$^{{-1}}$", color="cyan",
            ha="center", va="bottom", fontsize=6)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title(f"power spectrum, parallax ×{UPS}")
    x1 = 0.9 * SPECTRUM_HALF
    ax.plot([x1 - 0.02, x1], [0.9 * SPECTRUM_HALF] * 2, color="white", lw=2,
            solid_capstyle="butt")
    ax.text(x1, 0.84 * SPECTRUM_HALF, "0.02 Å$^{-1}$", color="white", ha="right", va="bottom",
            fontsize=6)
    c.panel_label(ax, next(letters))

    print(c.savefig(fig, "apoferritin", panel=False))


if __name__ == "__main__":
    main()
