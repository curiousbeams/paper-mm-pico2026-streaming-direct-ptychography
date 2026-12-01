"""Iterative ptychography figure: multislice ptychography of a live-tuned SrTiO3 acquisition,
against its direct ptychography.

Recording 9 (256² positions at a 0.988 Å step, 15 nm under-focus target, 50 µs, unbinned), over
its central 128² positions. The multislice reconstruction (data/derived/iterative/sto_multislice,
whose README lists its parameters) starts from the geometry calibrated from the live session, with
18 slices of 30 Å, four probe modes, and the crystal tilt in the propagator. Shown is its projected
phase, the sum of the slices, with 12 Å trimmed from each edge, where the object is not
constrained by the data.

Direct ptychography at ×4 is resampled onto the multislice grid with the reconstruction's step
correction (0.985 along the slow axis, 0.962 along the fast axis) and aligned to it by the
translation that best correlates the two; both are in the scan frame.

Columns: the field, a 2 nm region with one unit cell drawn (A and B: the cation columns, Sr and
TiO not told apart; O: the pure O columns), the unit-cell average over the field (2 × 2 cells), and
the power spectrum with the scan's Nyquist frequency marked.

    figures/iterative_ptychography.pdf     direct ptychography, and the reconstruction with the L1 step
    figures/si/iterative_ptychography_l1.pdf   the reconstruction without and with the L1 step

Also prints the unit-cell values at B, at the O columns, and at the cation-O midpoints ("bridge"),
on a scale from 0 (the cell's minimum) to 1 (its maximum). The reflections are not compared: four
scan steps nearly equal the lattice constant here, so each harmonic of the scan grid, and each
alias of a strong reflection, falls within a pixel or two of a lattice reflection.
"""

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Ellipse, Rectangle
from scipy import ndimage as ndi

import common as c

RID = "r09_256_unbin_50us"
UPS = 4
SCAN_CROP = (64, 192)                      # the reconstructed positions, rows and columns
MULTISLICE = c.DERIVED / "iterative" / "sto_multislice"
STEP_SCALE = (0.985, 0.962)                # the reconstruction's step correction, slow and fast axes
MARGIN = 12.0                              # Å trimmed from each edge of the multislice object
REGION = (5.0, 4.0, 2.0)                   # centre (y, x) and side of the 2 nm region, nm
FIELD_LOWPASS = 1.3                        # 1/Å, display low-pass of the field
REGION_LOWPASS = 1.6                       # 1/Å, of the region
SPECTRUM_HALF = 1.3                        # 1/Å, half-width of the spectrum panels
NB = 40                                    # bins per cell edge of the unit-cell average
SITES = (("A", (0.0, 0.0)), ("B", (0.5, 0.5)), ("O", (0.5, 0.0)), ("O", (0.0, 0.5)))
COLOR = {"A": "#ff5050", "B": "#ffd23f", "O": "#3fd8ff"}


def multislice(name: str) -> tuple[np.ndarray, float]:
    """A reconstruction's projected phase with the edge margin trimmed, and its pixel size (Å)."""
    with np.load(MULTISLICE / f"sto_r09_msp_{name}_e125.npz") as f:
        px = float(f["px"])
        proj = f["phase_slices"].astype(np.float64).sum(0)
    m = int(MARGIN / px)
    return proj[m:-m, m:-m], px


def direct(ref: np.ndarray, px: float) -> np.ndarray:
    """Direct ptychography at ×4, resampled onto the multislice grid and aligned with `ref`."""
    step = c.scan_step("STO", RID)
    s0, s1 = SCAN_CROP
    dp = c.load_recon("STO", RID, "calibrated", UPS, "obf")[s0 * UPS:s1 * UPS, s0 * UPS:s1 * UPS]
    dp = ndi.zoom(dp.astype(np.float64), [step * s / UPS / px for s in STEP_SCALE], order=1)
    a, b = (ndi.gaussian_filter(x - x.mean(), 1.0) for x in (ref, dp))
    shape = (a.shape[0] + b.shape[0], a.shape[1] + b.shape[1])
    cc = np.fft.irfft2(np.fft.rfft2(a, shape) * np.conj(np.fft.rfft2(b, shape)), shape)
    dy, dx = (i if i < n // 2 else i - n for i, n in zip(np.unravel_index(cc.argmax(), shape), shape))
    assert dy <= 0 and dx <= 0 and dp.shape[0] + dy >= ref.shape[0] and dp.shape[1] + dx >= ref.shape[1], \
        "direct ptychography does not cover the multislice field"
    return dp[-dy:-dy + ref.shape[0], -dx:-dx + ref.shape[1]]


def ratio_map(img: np.ndarray, px: float):
    """Hann-windowed power spectrum over its local median, with its frequency grid (1/Å)."""
    n = min(img.shape)
    a = img[:n, :n] - img[:n, :n].mean()
    power = np.abs(np.fft.fftshift(np.fft.fft2(a * np.outer(np.hanning(n), np.hanning(n))))) ** 2
    f = np.fft.fftshift(np.fft.fftfreq(n, px))
    return power / ndi.median_filter(power, size=11), f


def peak(img: np.ndarray, y: float, x: float, half: int) -> tuple[int, int]:
    """The brightest pixel within `half` pixels of (y, x)."""
    y0, x0 = int(round(y)), int(round(x))
    win = img[y0 - half:y0 + half + 1, x0 - half:x0 + half + 1]
    dy, dx = np.unravel_index(win.argmax(), win.shape)
    return y0 - half + dy, x0 - half + dx


def lattice(img: np.ndarray, px: float) -> np.ndarray:
    """The reciprocal basis (rows, 1/Å, as (y, x)) of the {100} reflections: from the two strongest
    {110} reflections, refined by least squares on the reflections with h + k even up to order 2,
    and ordered so that row 0 points along +y and row 1 along +x."""
    ratio, f = ratio_map(img, px)
    n, dq = len(f), f[1] - f[0]
    ky, kx = np.meshgrid(f, f, indexing="ij")
    q = np.hypot(ky, kx)
    ring = np.where((q > 1 / 3.1) & (q < 1 / 2.5), ndi.gaussian_filter(ratio, 1), 0)   # {110}
    g1 = np.array(np.unravel_index(ring.argmax(), ring.shape)) - n // 2
    angle = np.degrees(np.arctan2(ky, kx) - np.arctan2(*g1[::-1][::-1])) % 180
    g2 = np.array(np.unravel_index(np.where(abs(angle - 90) < 15, ring, 0).argmax(), ring.shape)) - n // 2
    basis = np.array([(g1 + g2) / 2, (g1 - g2) / 2], dtype=float)                # pixels
    hk = np.array([(h, k) for h in range(-2, 3) for k in range(-2, 3) if (h or k) and (h + k) % 2 == 0])
    for _ in range(2):
        found = np.array([peak(ratio, *(n // 2 + p), 2) for p in hk @ basis]) - n // 2
        basis = np.linalg.lstsq(hk.astype(float), found.astype(float), rcond=None)[0]
    basis = basis * dq
    if abs(basis[0, 1]) > abs(basis[0, 0]):
        basis = basis[::-1].copy()
    basis[0] *= np.sign(basis[0, 0])
    basis[1] *= np.sign(basis[1, 1])
    return basis


def unit_cell(img: np.ndarray, px: float):
    """The real-space cell vectors (rows, Å), the reciprocal basis, the cell origin (fractional,
    on the brightest site of the cell average), and the cell average (NB × NB, from the origin)."""
    basis = lattice(img, px)
    cell_vectors = np.linalg.inv(basis).T
    uv = (np.indices(img.shape).reshape(2, -1).T * px) @ basis.T
    idx = (np.floor(uv % 1 * NB).astype(int) % NB) @ np.array([NB, 1])
    sums = np.bincount(idx, weights=(img - img.mean()).ravel(), minlength=NB * NB)
    average = sums / np.maximum(np.bincount(idx, minlength=NB * NB), 1)
    average = ndi.gaussian_filter(average.reshape(NB, NB), 0.8, mode="wrap")
    origin = np.array(np.unravel_index(average.argmax(), average.shape))
    return cell_vectors, basis, origin / NB, np.roll(average, tuple(-origin), (0, 1))


def cell_values(average: np.ndarray) -> dict:
    """The cell average at B, at the O columns, and at the cation-O midpoints, from 0 to 1."""
    a = (average - average.min()) / (average.max() - average.min())
    at = lambda u, v: ndi.map_coordinates(a, [[u * NB], [v * NB]], order=1, mode="grid-wrap")[0]
    return dict(B=at(0.5, 0.5), O=(at(0.5, 0) + at(0, 0.5)) / 2,
                bridge=(at(0.25, 0) + at(0.75, 0) + at(0, 0.25) + at(0, 0.75)) / 4)


def region_box(px: float) -> tuple[int, int, int]:
    """Top-left corner (y0, x0) and side of the 2 nm region, in pixels."""
    cy, cx, side = REGION
    n = int(round(side * 10 / px))
    return int(cy * 10 / px) - n // 2, int(cx * 10 / px) - n // 2, n


def draw_cell(ax, cell_vectors, basis, origin, y0, x0, n, px) -> None:
    """The unit cell nearest the region's centre, with its sites."""
    corner = origin + np.floor(np.array([y0 + n / 2, x0 + n / 2]) * px @ basis.T - origin)
    to_px = lambda uv: (np.asarray(uv, float) + corner) @ cell_vectors / px - [y0, x0]
    outline = to_px([(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)])
    ax.plot(outline[:, 1], outline[:, 0], color=COLOR["A"], lw=0.6)
    for name, uv in SITES:
        y, x = to_px(uv)
        ax.plot(x, y, "o", ms=4, mfc="none", mec=COLOR[name], mew=0.7)


def spectrum_panel(ax, img: np.ndarray, px: float) -> None:
    n = min(img.shape)
    spec = c.power_spectrum(img[:n, :n])
    f = np.fft.fftshift(np.fft.fftfreq(n, px))
    keep = np.abs(f) <= SPECTRUM_HALF
    spec = spec[np.ix_(keep, keep)]
    ax.imshow(spec, cmap="gray", extent=(f[keep][0], f[keep][-1], f[keep][-1], f[keep][0]),
              vmin=np.percentile(spec, 60), vmax=np.percentile(spec, 99.95))
    step = c.scan_step("STO", RID) * np.array(STEP_SCALE)
    ax.add_patch(Ellipse((0, 0), 1 / step[1], 1 / step[0], fill=False, edgecolor="cyan", lw=0.6,
                         ls="--"))
    ax.text(0, 0.5 / step[0] + 0.05, "scan Nyquist", color="cyan", ha="center", va="top",
            fontsize=6)
    ax.set_xticks([])
    ax.set_yticks([])
    x0 = -0.92 * SPECTRUM_HALF
    ax.plot([x0, x0 + 0.5], [0.88 * SPECTRUM_HALF] * 2, color="white", lw=2, solid_capstyle="butt")
    ax.text(x0, 0.82 * SPECTRUM_HALF, "0.5 Å$^{-1}$", color="white", ha="left", va="bottom",
            fontsize=6)


def figure(rows: list[tuple[str, np.ndarray]], px: float, name: str, si: bool) -> None:
    y0, x0, n = region_box(px)
    fig, axes = plt.subplots(len(rows), 4, figsize=(c.DOUBLE_COL, c.DOUBLE_COL / 4 * len(rows) + 0.25),
                             gridspec_kw=dict(wspace=0.04, hspace=0.06))
    letters = iter("abcdefghijkl")
    for (label, img), ax in zip(rows, axes):
        cell_vectors, basis, origin, average = unit_cell(img, px)
        v = cell_values(average)
        a = np.linalg.norm(cell_vectors, axis=1)
        print(f"{label}: a = {a[0]:.3f} / {a[1]:.3f} Å, cell average B {v['B']:.2f}, "
              f"O {v['O']:.2f}, bridge {v['bridge']:.2f}")
        c.show_image(ax[0], c.lowpass(img, px, FIELD_LOWPASS), px, scalebar=2, unit="nm")
        ax[0].add_patch(Rectangle((x0, y0), n, n, fill=False, edgecolor="yellow", lw=0.6))
        ax[0].set_ylabel(label)
        c.show_image(ax[1], c.lowpass(img, px, REGION_LOWPASS)[y0:y0 + n, x0:x0 + n], px,
                     scalebar=5, unit="Å")
        draw_cell(ax[1], cell_vectors, basis, origin, y0, x0, n, px)
        # 2 × 2 cells from (−1/4, −1/4), so that no site lies on the panel's edge
        shown = np.tile(average, (3, 3))[3 * NB // 4:3 * NB // 4 + 2 * NB, 3 * NB // 4:3 * NB // 4 + 2 * NB]
        c.show_image(ax[2], shown, a.mean() / NB, scalebar=2, unit="Å",
                     limits=(average.min(), average.max()))
        for site, (u, w) in SITES:                                 # the sites of one cell
            ax[2].text((w + 0.25) * NB, (u + 0.25) * NB, site, color=COLOR[site], ha="center",
                       va="center", fontsize=6, fontweight="bold")
        spectrum_panel(ax[3], img, px)
        for a_ in ax:
            c.panel_label(a_, next(letters))
    titles = ("central 128$^2$ positions", "2 nm region", "unit-cell average", "power spectrum")
    for a_, title in zip(axes[0], titles):
        a_.set_title(title)
    print(c.savefig(fig, name, panel=False, si=si))


def main() -> None:
    c.set_style()
    l1, px = multislice("L1")
    no_l1, _ = multislice("noL1")
    dp = direct(l1, px)
    print(f"field {l1.shape[0] * px / 10:.1f} × {l1.shape[1] * px / 10:.1f} nm at {px:.4f} Å")
    figure([("direct ptychography ×4", dp), ("multislice ptychography", l1)], px,
           "iterative_ptychography", si=False)
    figure([("multislice, without L1", no_l1), ("multislice, with L1", l1)], px,
           "iterative_ptychography_l1", si=True)


if __name__ == "__main__":
    main()
