"""Iterative ptychography figure: a live-tuned SrTiO3 acquisition, against its direct ptychography.

Recording 9 (256² positions at a 0.988 Å step, 15 nm under-focus target, 50 µs, unbinned), over
its central 128² positions, at the geometry calibrated from the live session. Top row: OBF at ×4
over the field, a 2.5 nm region of it, and its power spectrum with the scan's Nyquist frequency
marked. Bottom row: the same for a mixed-state reconstruction with PtyRAD (four probe modes,
100 iterations, analytic probe at the calibrated C10, refined from the first iteration in
batches of 64 positions; analysis/ptyrad_recon.py), as its projected phase. With eight modes the
extra modes share the weight evenly and the image loses the field's slow variation, so four are
used.

PtyRAD's object lies in the detector frame, so the reconstruction is turned by the scan rotation
into the scan frame and registered to the OBF image by the translation that best correlates their
lattices; the rotated corners are left out.

Also prints the signal-to-background ratio at the lattice reflections (the Hann-windowed spectrum
over its local median, at each reflection of the lattice fitted to the OBF image) of the
reconstruction relative to OBF, over the reflections clearly present in OBF and away from the scan
grid's harmonics, which a reconstruction can carry as an artifact of the regular scan.
"""

import h5py
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Rectangle
from scipy.ndimage import median_filter, rotate, zoom

import common as c

RID = "r09_256_unbin_50us"
UPS = 4
SCAN_CROP = (64, 192)              # the reconstructed positions, rows and columns
ITERATIVE = c.DERIVED / "iterative" / "sto_ptyrad" / "r09_mixed4.h5"
ROTATION = 4.76                    # degrees, the scan rotation (detector frame to scan frame)
ZOOM = (150, 150, 2.5)             # row, col (OBF pixels within the shown field), size in nm
FIELD_LOWPASS = 1.3                # 1/Å, display low-pass of the field panels
ZOOM_LOWPASS = 2.0                 # 1/Å, display low-pass of the zooms
SPECTRUM_HALF = 1.3                # 1/Å, half-width of the spectrum panels
Q_MAX = 1.3                        # 1/Å, the highest reflections compared


def register(img: np.ndarray, ref: np.ndarray, fine: float) -> np.ndarray:
    """`img` on the grid of `ref`, at the translation that best correlates their lattices."""
    out = np.zeros(ref.shape, dtype=np.float32)
    m = [min(a, b) for a, b in zip(img.shape, ref.shape)]
    out[:m[0], :m[1]] = img[:m[0], :m[1]]
    a, b = (c.lowpass(x - x.mean(), fine, 1.3) for x in (ref, out))
    cc = np.real(np.fft.ifft2(np.fft.fft2(a) * np.conj(np.fft.fft2(b))))
    return np.roll(out, np.unravel_index(np.argmax(cc), cc.shape), axis=(0, 1))


def iterative(path, ref: np.ndarray, fine: float) -> np.ndarray:
    """A reconstruction's projected phase, in the scan frame, registered onto the OBF grid."""
    with h5py.File(path) as f:
        img = f["image_pixelated"][()]
        sampling = float(f["sampling"][0])
    img = zoom(img - img.mean(), sampling / fine, order=1)
    img = rotate(img, ROTATION, reshape=False, order=1, mode="constant")
    return register(img, ref, fine)


def local_peak(img: np.ndarray, y: float, x: float, half: int) -> tuple[int, int]:
    """The brightest pixel within `half` pixels of (y, x)."""
    y0, x0 = int(round(y)), int(round(x))
    win = img[y0 - half:y0 + half + 1, x0 - half:x0 + half + 1]
    dy, dx = np.unravel_index(np.argmax(win), win.shape)
    return y0 - half + dy, x0 - half + dx


def lattice(ratio: np.ndarray, q: np.ndarray, center: int) -> np.ndarray:
    """The two reciprocal basis vectors (pixels), from the strongest reflections of the {100}
    ring and a least-squares refinement on the reflections up to second order."""
    ring = (q > 0.2) & (q < 0.32)
    p1 = np.unravel_index(np.argmax(np.where(ring, ratio, -np.inf)), ratio.shape)
    g1 = np.array(p1) - center
    angle = np.degrees(np.arctan2(*np.meshgrid(np.arange(ratio.shape[0]) - center,
                                               np.arange(ratio.shape[1]) - center,
                                               indexing="ij")) - np.arctan2(*g1)) % 180
    p2 = np.unravel_index(np.argmax(np.where(ring & (abs(angle - 90) < 20), ratio, -np.inf)),
                          ratio.shape)
    basis = np.array([g1, np.array(p2) - center], dtype=float)
    hk = np.array([(h, k) for h in range(-2, 3) for k in range(-2, 3) if h or k])
    found = np.array([local_peak(ratio, *(center + hk_ @ basis), 2) for hk_ in hk]) - center
    return np.linalg.lstsq(hk.astype(float), found.astype(float), rcond=None)[0]


def reflection_gain(obf: np.ndarray, img: np.ndarray, fine: float, step: float) -> dict:
    """The reconstruction's signal-to-background ratio at the lattice reflections relative to
    OBF's: the median over the reflections up to Q_MAX at which OBF's ratio exceeds 10, leaving out
    those within two pixels of a harmonic of the scan grid."""
    n = obf.shape[0]
    win = np.outer(np.hanning(n), np.hanning(n))
    ratios = []
    for a in (obf, img):
        power = np.abs(np.fft.fftshift(np.fft.fft2((a - a.mean()) * win))) ** 2
        ratios.append(power / median_filter(power, size=11))
    freqs = np.fft.fftshift(np.fft.fftfreq(n, fine))
    dq = freqs[1] - freqs[0]
    q = np.hypot(*np.meshgrid(freqs, freqs, indexing="ij"))
    center = n // 2
    basis = lattice(np.log(ratios[0]), q, center)
    top = int(Q_MAX / (dq * np.linalg.norm(basis, axis=1).min())) + 1
    harmonics = np.array([(a, b) for a in range(-3, 4) for b in range(-3, 4) if a or b]) / step
    gains, kept, grid = [], 0, 0
    for h in range(-top, top + 1):
        for k in range(-top, top + 1):
            p = center + np.array((h, k)) @ basis
            if not (h or k) or dq * np.hypot(*(p - center)) > Q_MAX:
                continue
            if np.min(np.hypot(*(harmonics - (p - center) * dq).T)) < 2 * dq:
                grid += 1
                continue
            r0, r1 = (r[local_peak(r, *p, 1)] for r in ratios)
            if r0 > 10:
                gains.append(r1 / r0)
                kept += 1
    return dict(median=float(np.median(gains)), reflections=kept, near_grid=grid,
                quartiles=np.percentile(gains, [25, 75]).round(2).tolist())


def spectrum_panel(ax, img: np.ndarray, fine: float, step: float) -> None:
    n = img.shape[0]
    spec = c.power_spectrum(img)
    q = np.fft.fftshift(np.fft.fftfreq(n, fine))
    keep = np.abs(q) <= SPECTRUM_HALF
    spec = spec[np.ix_(keep, keep)]
    extent = (q[keep][0], q[keep][-1], q[keep][-1], q[keep][0])
    ax.imshow(spec, cmap="gray", extent=extent, vmin=np.percentile(spec, 60),
              vmax=np.percentile(spec, 99.95))
    nyquist = 1 / (2 * step)
    ax.add_patch(Circle((0, 0), nyquist, fill=False, edgecolor="cyan", lw=0.6, ls="--"))
    ax.text(0, nyquist + 0.05, f"scan Nyquist, {nyquist:.2f} Å$^{{-1}}$", color="cyan",
            ha="center", va="top", fontsize=6)
    ax.set_xticks([])
    ax.set_yticks([])
    x0 = -0.92 * SPECTRUM_HALF
    ax.plot([x0, x0 + 0.5], [0.88 * SPECTRUM_HALF] * 2, color="white", lw=2,
            solid_capstyle="butt")
    ax.text(x0, 0.82 * SPECTRUM_HALF, "0.5 Å$^{-1}$", color="white", ha="left", va="bottom",
            fontsize=6)


def main() -> None:
    c.set_style()
    step = c.scan_step("STO", RID)
    fine = step / UPS
    s0, s1 = SCAN_CROP
    obf = c.load_recon("STO", RID, "calibrated", UPS, "obf")[s0 * UPS:s1 * UPS, s0 * UPS:s1 * UPS]
    recon = iterative(ITERATIVE, obf, fine)
    n = obf.shape[0]
    margin = int(np.ceil(n * np.sin(np.radians(ROTATION)))) + 2 * UPS
    rows = [("direct ptychography ×4", obf[margin:n - margin, margin:n - margin]),
            ("mixed state, PtyRAD", recon[margin:n - margin, margin:n - margin])]
    gain = reflection_gain(*(img for _, img in rows), fine, step)
    print(f"reflection SNR, mixed state / OBF: median {gain['median']:.2f}, quartiles "
          f"{gain['quartiles']}, over {gain['reflections']} reflections "
          f"({gain['near_grid']} left out near the scan harmonics)")
    with h5py.File(ITERATIVE) as f:
        probe = f["probe"][()]
    w = np.sort((np.abs(probe) ** 2).sum((-2, -1)))[::-1]
    print("probe modes (%):", np.round(100 * w / w.sum(), 1).tolist())
    print(f"field {rows[0][1].shape[0] * fine / 10:.1f} nm")

    fig, axes = plt.subplots(2, 3, figsize=(c.DOUBLE_COL, c.DOUBLE_COL * 2 / 3 + 0.2),
                             gridspec_kw=dict(wspace=0.04, hspace=0.1))
    i0, j0, size = ZOOM
    z = int(round(size * 10 / fine))
    letters = iter("abcdef")
    for (title, img), ax_row in zip(rows, axes):
        ax = ax_row[0]
        c.show_image(ax, c.lowpass(img, fine, FIELD_LOWPASS), fine, scalebar=2, unit="nm")
        ax.add_patch(Rectangle((j0, i0), z, z, fill=False, edgecolor="yellow", lw=0.6))
        ax.set_ylabel(title)
        ax_row[1].set_title("" if title != rows[0][0] else "boxed region")
        c.show_image(ax_row[1], c.lowpass(img[i0:i0 + z, j0:j0 + z], fine, ZOOM_LOWPASS), fine,
                     scalebar=0.5, unit="nm")
        spectrum_panel(ax_row[2], img, fine, step)
        if title == rows[0][0]:
            ax.set_title("central 128$^2$ positions")
            ax_row[2].set_title("power spectrum")
        for a in ax_row:
            c.panel_label(a, next(letters))
    print(c.savefig(fig, "iterative_ptychography", panel=False))


if __name__ == "__main__":
    main()
