"""SrTiO3 figure: SrTiO3 near the [001] zone axis, in two regimes.

Top row, the near-focus set (512² positions at a 0.247 Å step, target 5 nm under-focus): virtual
ADF over the 12.6 nm field of view, the live parallax image and the offline parallax and OBF
images at ×1 over its central region, and the parallax power spectrum. Bottom row, the large-step set (256² positions at a 0.988 Å step, target
15 nm under-focus): virtual ADF over the 25.3 nm field of view, parallax at ×1 and ×4 and OBF at
×4 over a region of the same size, and the ×4 parallax power spectrum with the scan's Nyquist
frequency marked. At ×4 the output pixel equals the near-focus scan step. The near-focus
recording is unbinned at 50 µs, the large-step one binned at 20 µs (its live reconstruction was
at ×2).
"""

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Rectangle

import common as c

SAMPLE = "STO"
NEAR = "r05_512_unbin_50us"
FAR = "r07_256_bin_20us"
CROP_NM = 6.3            # side of the zoomed regions
# top-left corner of the large-step zoom, in scan pixels (None: the centre). The centre of this
# field of view was damaged by the beam during tuning, so the zoom sits beside it.
FAR_CORNER = (112, 16)
LOWPASS = 1.2            # 1/Å, display low-pass of the zoomed regions
UPS_FAR = 4              # upsampling of the large-step set: its output pixel is the near-focus step
SPECTRUM_HALF = 1.2      # 1/Å, or the image's own Nyquist frequency if lower


def center_crop(img: np.ndarray, pixel_size: float, side_nm: float,
                corner: tuple[int, int] | None = None, upsampling: int = 1):
    """A square crop of `side_nm`: centred, or with its top-left `corner` in scan pixels.

    Returns the crop and its (row, col, size) in scan pixels, for the box on the ADF panel.
    """
    n = int(round(side_nm * 10 / pixel_size))
    if corner is None:
        i0, j0 = (img.shape[0] - n) // 2, (img.shape[1] - n) // 2
    else:
        i0, j0 = corner[0] * upsampling, corner[1] * upsampling
    return img[i0:i0 + n, j0:j0 + n], (i0 // upsampling, j0 // upsampling, n // upsampling)


def spectrum_panel(ax, img: np.ndarray, pixel_size: float, nyquist: float | None, title: str,
                   letter: str) -> None:
    spec = c.power_spectrum(img)
    q = np.fft.fftshift(np.fft.fftfreq(img.shape[0], pixel_size))
    half = min(SPECTRUM_HALF, 0.98 / (2 * pixel_size))
    keep = np.abs(q) <= half
    spec = spec[np.ix_(keep, keep)]
    ax.imshow(spec, cmap="gray", extent=(q[keep][0], q[keep][-1], q[keep][-1], q[keep][0]),
              vmin=np.percentile(spec, 60), vmax=np.percentile(spec, 99.97))
    if nyquist is not None:
        ax.add_patch(Circle((0, 0), nyquist, fill=False, edgecolor="cyan", lw=0.6, ls="--"))
        ax.text(0, -nyquist - 0.05, f"scan Nyquist, {nyquist:.2f} Å$^{{-1}}$", color="cyan",
                ha="center", va="bottom", fontsize=6)
    x1 = 0.88 * half
    ax.plot([x1 - 0.5, x1], [0.88 * half, 0.88 * half], color="white", lw=2, solid_capstyle="butt")
    ax.text(x1 - 0.25, 0.82 * half, "0.5 Å$^{-1}$", color="white", ha="center", va="bottom",
            fontsize=6)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title(title)
    c.panel_label(ax, letter)


def adf_panel(ax, sample_rid: str, box: tuple[int, int, int], letter: str) -> None:
    virtual = np.load(c.DERIVED / c.SESSIONS[SAMPLE] / sample_rid / "virtual.npz")
    step = c.scan_step(SAMPLE, sample_rid)
    adf = virtual["adf"]
    c.show_image(ax, adf, step, scalebar=5 if adf.shape[0] * step > 200 else 2, unit="nm")
    i0, j0, n = box
    ax.add_patch(Rectangle((j0, i0), n, n, fill=False, edgecolor="yellow", lw=0.6))
    ax.set_title("virtual ADF")
    c.panel_label(ax, letter)


def main() -> None:
    c.set_style()
    fig, axes = plt.subplots(2, 5, figsize=(c.DOUBLE_COL, 2 * c.DOUBLE_COL / 5 + 0.3),
                             gridspec_kw=dict(wspace=0.04, hspace=0.14))

    # top row: near focus, Nyquist-sampled, ×1
    step = c.scan_step(SAMPLE, NEAR)
    live = np.load(c.DATA / SAMPLE / (c.recording(SAMPLE, NEAR)["stem"] + "_live")
                   / "parallax_phase_flipped.npy")
    prlx = c.load_recon(SAMPLE, NEAR, "calibrated", 1)
    obf = c.load_recon(SAMPLE, NEAR, "calibrated", 1, "obf")
    crop_l, box = center_crop(live, step, CROP_NM)
    crop_p, _ = center_crop(prlx, step, CROP_NM)
    crop_o, _ = center_crop(obf, step, CROP_NM)
    adf_panel(axes[0][0], NEAR, box, "a")
    for ax, img, title, letter in [(axes[0][1], crop_l, "parallax ×1, live", "b"),
                                   (axes[0][2], crop_p, "parallax ×1, calibrated", "c"),
                                   (axes[0][3], crop_o, "direct ptychography ×1", "d")]:
        c.show_image(ax, c.lowpass(img, step, LOWPASS), step, scalebar=1, unit="nm")
        ax.set_title(title)
        c.panel_label(ax, letter)
    spectrum_panel(axes[0][4], prlx, step, None, "power spectrum of (c)", "e")

    # bottom row: 15 nm under-focus, 4× the step, ×1 and ×2
    step = c.scan_step(SAMPLE, FAR)
    px = step / UPS_FAR
    prlx1 = c.load_recon(SAMPLE, FAR, "calibrated", 1)
    prlxu = c.load_recon(SAMPLE, FAR, "calibrated", UPS_FAR)
    obfu = c.load_recon(SAMPLE, FAR, "calibrated", UPS_FAR, "obf")
    crop1, box = center_crop(prlx1, step, CROP_NM, FAR_CORNER, 1)
    cropu, _ = center_crop(prlxu, px, CROP_NM, FAR_CORNER, UPS_FAR)
    cropo, _ = center_crop(obfu, px, CROP_NM, FAR_CORNER, UPS_FAR)
    adf_panel(axes[1][0], FAR, box, "f")
    for ax, img, size, title, letter in [
            (axes[1][1], crop1, step, "parallax ×1", "g"),
            (axes[1][2], cropu, px, f"parallax ×{UPS_FAR}", "h"),
            (axes[1][3], cropo, px, f"direct ptychography ×{UPS_FAR}", "i")]:
        c.show_image(ax, c.lowpass(img, size, LOWPASS), size, scalebar=1, unit="nm")
        ax.set_title(title)
        c.panel_label(ax, letter)
    spectrum_panel(axes[1][4], prlxu, px, 1 / (2 * step), "power spectrum of (h)", "j")

    print(c.savefig(fig, "srtio3", panel=False))


if __name__ == "__main__":
    main()
