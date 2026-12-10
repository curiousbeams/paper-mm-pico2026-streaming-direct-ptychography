"""Navigation figure: a SerialEM montage of a vitrified cell, reconstructed live as parallax at ×4.

Map 6 of the 2026-12-08 session (data/navigation/2026-12-08_mef): 8 × 8 tiles of 256² positions
at a 9.52 nm step on a Tecnai F20, with the HAADF signal (map 6-A) recorded during the same scans
as the ARINA frames that live4d reconstructed as parallax at ×4 (map 6-B, 2.38 nm per pixel).

Top row, the whole montage: HAADF, the parallax map as SerialEM assembles it from the tiles, and
the parallax map with the tiles corrected and blended. Bottom row, the boxed regions at two
scales, HAADF beside parallax.

The parallax tiles hold live4d's raw channel, whose background ramps by about 5% along each scan
axis within every tile as the bright-field disk moves across the mask during the scan (the HAADF
tiles agree to 0.3% in their overlaps). The correction divides every tile by the average tile of
the least structured ones and blends the overlaps with linear weights. The HAADF signal of this
SavvyScan version lags the ARINA frames by a few positions along the fast axis, so the HAADF
montage is registered to the parallax map by cross-correlation.

    uv run python serialem_navigation.py
"""

import re

import matplotlib.pyplot as plt
import mrcfile
import numpy as np
from matplotlib.patches import Rectangle
from scipy import ndimage

import common as c

SRC = c.DATA / "navigation" / "2026-12-08_mef"
STEM = "AD211_2_square5"
UPS = 4
N_FLAT = 20                     # tiles averaged for the flat field (least structured)
ZOOM = (1660, 5840, 840)        # row, col, size of the first zoom, in ×4 pixels (displayed map)
ZOOM2 = (150, 220, 420)         # row, col, size of the second zoom, within the first


def load(name: str) -> tuple[np.ndarray, np.ndarray, float]:
    """Tiles, piece coordinates (x, y in pixels), and pixel size (Å) of a SerialEM montage."""
    with mrcfile.open(SRC / name, permissive=True) as mrc:
        tiles = mrc.data.astype(np.float32)
    mdoc = (SRC / f"{name}.mdoc").read_text(encoding="utf-8-sig")
    pieces = np.array([tuple(map(int, s.split()[:2]))
                       for s in re.findall(r"PieceCoordinates = ([^\n]+)", mdoc)])
    pixel = float(re.search(r"PixelSpacing = ([\d.]+)", mdoc).group(1))
    return tiles, pieces, pixel


def assemble(tiles: np.ndarray, pieces: np.ndarray, weights: np.ndarray | None = None,
             last: bool = False) -> np.ndarray:
    """The montage, displayed as SerialEM does (rows flipped). `last`: each tile overwrites the
    ones before it, as in an unblended map; otherwise the overlaps are averaged with `weights`."""
    n, h, w = tiles.shape
    shape = (pieces[:, 1].max() + h, pieces[:, 0].max() + w)
    acc = np.zeros(shape)
    wsum = np.zeros(shape)
    weights = np.ones((h, w)) if weights is None else weights
    for tile, (x, y) in zip(tiles, pieces):
        if last:
            acc[y:y + h, x:x + w] = tile
            wsum[y:y + h, x:x + w] = 1
        else:
            acc[y:y + h, x:x + w] += tile * weights
            wsum[y:y + h, x:x + w] += weights
    return np.flipud(acc / np.maximum(wsum, 1e-12))


def feather(h: int, w: int, margin: int) -> np.ndarray:
    """Weights rising linearly from the tile edges over `margin` pixels."""
    ry = np.clip((np.minimum(np.arange(h), h - 1 - np.arange(h)) + 0.5) / margin, 0, 1)
    rx = np.clip((np.minimum(np.arange(w), w - 1 - np.arange(w)) + 0.5) / margin, 0, 1)
    return np.outer(ry, rx)


def flat_field(tiles: np.ndarray) -> np.ndarray:
    """The median of the least structured tiles, each divided by its mean."""
    flat = tiles.reshape(len(tiles), -1)
    order = np.argsort(flat.std(1) / flat.mean(1))[:N_FLAT]
    sel = tiles[order]
    return np.median(sel / sel.mean((1, 2))[:, None, None], axis=0)


def register(fixed: np.ndarray, moving: np.ndarray) -> tuple[int, int]:
    """Integer shift (rows, cols) that aligns `moving` onto `fixed`, from the zero-padded
    cross-correlation of their high-passed versions."""
    def prep(img):
        img = img - ndimage.gaussian_filter(img, 8)
        return (img - img.mean()) / img.std()
    a, b = prep(fixed), prep(moving)
    shape = [2 * s for s in a.shape]
    xc = np.fft.irfft2(np.fft.rfft2(a, shape) * np.conj(np.fft.rfft2(b, shape)), shape)
    dy, dx = np.unravel_index(np.argmax(xc), xc.shape)
    return (dy if dy < a.shape[0] else dy - shape[0]), (dx if dx < a.shape[1] else dx - shape[1])


def shift(img: np.ndarray, dy: int, dx: int) -> np.ndarray:
    out = np.full_like(img, np.nan)
    h, w = img.shape
    out[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = \
        img[max(-dy, 0):h - max(dy, 0), max(-dx, 0):w - max(dx, 0)]
    return out


def limits(img: np.ndarray, lo: float = 0.5, hi: float = 99.5) -> tuple[float, float]:
    return tuple(np.nanpercentile(img, [lo, hi]))


def main() -> None:
    c.set_style()
    haadf_tiles, haadf_pieces, haadf_px = load(f"{STEM}.mrc")
    tiles, pieces, px = load(f"{STEM}_upsample.mrc")
    n, h, w = tiles.shape
    overlap = w - int(np.diff(np.unique(pieces[:, 0]))[0])

    raw = assemble(tiles, pieces, last=True)
    corrected = assemble(tiles / flat_field(tiles)[None], pieces, feather(h, w, overlap // 2))
    haadf = assemble(haadf_tiles, haadf_pieces, feather(*haadf_tiles.shape[1:], 8))

    # register the HAADF map to the parallax map, binned to the scan step; HAADF contrast is the
    # reverse of the bright field
    binned = corrected.reshape(haadf.shape[0], UPS, haadf.shape[1], UPS).mean((1, 3))
    dy, dx = register(-binned, haadf)
    haadf = shift(haadf, dy, dx)
    print(f"HAADF shift onto parallax: {dy}, {dx} scan positions")
    haadf_up = np.kron(haadf, np.ones((UPS, UPS)))   # on the ×4 grid, for the zooms

    # three overviews above four zooms, on a 12-column grid
    fig = plt.figure(figsize=(c.DOUBLE_COL, 4.25))
    grid = fig.add_gridspec(2, 12, height_ratios=[4, 3], wspace=0.15, hspace=0.12)
    top = [fig.add_subplot(grid[0, 4 * k:4 * k + 4]) for k in range(3)]
    bottom = [fig.add_subplot(grid[1, 3 * k:3 * k + 3]) for k in range(4)]
    i0, j0, s0 = ZOOM
    i1, j1, s1 = i0 + ZOOM2[0], j0 + ZOOM2[1], ZOOM2[2]
    field_um = corrected.shape[0] * px / 1e4
    print(f"map {corrected.shape[0]}² pixels at {px / 10:.2f} nm, {field_um:.1f} µm; "
          f"zooms {s0 * px / 1e4:.2f} and {s1 * px / 1e4:.2f} µm")

    # the overviews are binned to twice the scan step, about 480 dpi in print
    overview = [(c.bin2(haadf), 2 * haadf_px, "HAADF", "white"),
                (c.bin2(c.bin2(c.bin2(raw))), 2 * UPS * px, "parallax ×4, as recorded", "black"),
                (c.bin2(c.bin2(c.bin2(corrected))), 2 * UPS * px, "parallax ×4, corrected", "black")]
    for ax, (img, size, title, bar_color), letter in zip(top, overview, "abc"):
        c.show_image(ax, img, size, limits=limits(img))
        c.add_scalebar(ax, size, 2000, label="2 µm", color=bar_color)
        f = size / px   # ×4 pixels per displayed pixel
        ax.add_patch(Rectangle((j0 / f - 0.5, i0 / f - 0.5), s0 / f, s0 / f, fill=False,
                               ec="#ffd21f", lw=0.8))
        ax.set_title(title, pad=2)
        c.panel_label(ax, letter)

    zooms = [(haadf_up[i0:i0 + s0, j0:j0 + s0], "HAADF", 500, (i1 - i0, j1 - j0, s1)),
             (corrected[i0:i0 + s0, j0:j0 + s0], "parallax ×4", 500, (i1 - i0, j1 - j0, s1)),
             (haadf_up[i1:i1 + s1, j1:j1 + s1], "HAADF", 200, None),
             (corrected[i1:i1 + s1, j1:j1 + s1], "parallax ×4", 200, None)]
    for ax, (img, title, bar, box), letter in zip(bottom, zooms, "defg"):
        c.show_image(ax, img, px, limits=limits(img))
        c.add_scalebar(ax, px, bar, label=f"{bar:g} nm")
        if box is not None:
            r, q, s = box
            ax.add_patch(Rectangle((q - 0.5, r - 0.5), s, s, fill=False, ec="#ffd21f", lw=0.8))
        ax.set_title(title, pad=2)
        c.panel_label(ax, letter)
    print(c.savefig(fig, "serialem_navigation", panel=False))


if __name__ == "__main__":
    main()
