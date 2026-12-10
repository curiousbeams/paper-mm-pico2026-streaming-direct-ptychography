"""Streaming figure data panels: what one frame contributes to streaming parallax and direct ptychography.

Reads data/derived/streaming_frame.npz (analysis/streaming_frame.py) and writes
figures/panels/streaming_frame.svg; the figure is figures/src/streaming.svg, exported to
figures/streaming.pdf.

(b) parallax: the frame on the detector, the parallax shift of each bright-field pixel, and the
    frame's deposit on the ×4 output grid, a disk of radius |C10|α around its scan position
    (scan positions as gray dots).
(c) OBF: the frame's bright-field pixels normalized, V = I/m − 1; its contribution to the OBF
    image (the patch it deposits on the detector-aligned canvas, two probe fields of view wide,
    read out through the Gram); and the Gram, the data-independent normalization applied once
    per spatial frequency at readout.
"""

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle

import common as c

DEPOSIT_FIELD = 20          # field of the deposit panel, in scan steps
DEPOSIT_AT = (7, 7)         # the frame's scan position in that field (row, col), in scan steps


def detector_image(offsets: np.ndarray, values: np.ndarray, shape, center) -> np.ndarray:
    img = np.full(shape, np.nan)
    img[np.round(center[0] + offsets[:, 0]).astype(int),
        np.round(center[1] + offsets[:, 1]).astype(int)] = values
    return img


def main() -> None:
    c.set_style()
    d = np.load(c.DERIVED / "streaming_frame.npz")
    frame = d["frame"][:, ::-1]                           # the canonical (unflipped) frame
    center = (d["center"][0], frame.shape[1] - 1 - d["center"][1])
    offsets, shifts = d["bf_offsets"], d["shifts"]
    mrad = float(d["angular_sampling"])
    fine = float(d["scan_step"]) / int(d["upsampling"])
    up = int(d["upsampling"])

    fig, axes = plt.subplots(1, 6, figsize=(c.DOUBLE_COL, 1.45),
                             gridspec_kw=dict(wspace=0.08))

    # (b1) the frame
    ax = axes[0]
    log = np.log1p(frame)
    ax.imshow(log, cmap="gray", vmin=0, vmax=np.percentile(log, 99.9))
    radius = np.abs(offsets).max()
    ax.add_patch(Circle(center[::-1], radius + 0.5, fill=False, edgecolor="#1f6fb4", lw=0.6))
    ax.set_title("frame")
    c.add_scalebar(ax, mrad, 20, unit="Å", label="20 mrad")

    # (b2) parallax shifts over the bright-field disk
    ax = axes[1]
    ax.imshow(np.zeros_like(frame), cmap="gray", vmin=0, vmax=1)
    keep = (offsets[:, 0] % 6 == 0) & (offsets[:, 1] % 6 == 0)
    # arrows in detector pixels: the longest shift drawn 6 pixels long
    scale = np.abs(shifts).max() / 6
    ax.quiver(center[1] + offsets[keep, 1], center[0] + offsets[keep, 0],
              shifts[keep, 1], shifts[keep, 0], color="white", angles="xy", scale_units="xy",
              scale=scale, width=0.01, headwidth=3.5, headlength=3.5, headaxislength=3)
    ax.add_patch(Circle(center[::-1], radius + 0.5, fill=False, edgecolor="#1f6fb4", lw=0.6))
    ax.set_title("parallax shifts")
    c.add_scalebar(ax, mrad, 20, unit="Å", label="20 mrad")

    # (b3) the frame's deposit on the ×4 grid, a disk of radius |C10|α around its scan position,
    # shown off-center in a field of DEPOSIT_FIELD scan steps with the scan positions as dots
    ax = axes[2]
    size = DEPOSIT_FIELD * up
    origin = np.array(DEPOSIT_AT) * up                    # the frame's scan position
    canvas = np.zeros((size, size))
    np.add.at(canvas, (shifts[:, 0] + origin[0], shifts[:, 1] + origin[1]), d["bf_values"])
    hit = canvas[canvas > 0]
    ax.imshow(np.where(canvas > 0, canvas, np.nan), cmap="gray",
              vmin=np.percentile(hit, 1), vmax=np.percentile(hit, 99))
    ax.set_facecolor("black")
    grid = np.arange(0, size, up)
    gy, gx = np.meshgrid(grid, grid, indexing="ij")
    clear = ~((gy > 0.78 * size) & (gx < 0.36 * size))    # no dots under the scale bar
    gy, gx = gy[clear], gx[clear]
    ax.plot(gx, gy, ".", color="0.6", ms=1.3, mew=0)
    ax.plot(origin[1], origin[0], "+", color="#d1592a", ms=5, mew=0.8)
    radius_px = np.hypot(*shifts.T).max()                 # |C10| α in ×4 pixels
    angle = np.radians(40)
    tip = origin + radius_px * np.array([-np.sin(angle), np.cos(angle)])
    ax.plot([origin[1], tip[1]], [origin[0], tip[0]], color="#d1592a", lw=0.7)
    ax.text(tip[1] + 1.5, tip[0] - 1.5, "|C$_{1,0}$|α", color="#d1592a", fontsize=6,
            ha="left", va="bottom", bbox=dict(fc="black", ec="none", pad=0.4))
    ax.set_xlim(-0.5, size - 0.5)
    ax.set_ylim(size - 0.5, -0.5)
    ax.set_title("deposit, ×4 grid")
    c.add_scalebar(ax, fine, 10, unit="Å")

    # (c1) normalized bright-field values
    ax = axes[3]
    v = detector_image(offsets, d["normalized"], frame.shape, center)
    lim = np.nanpercentile(np.abs(v), 99)
    ax.imshow(v, cmap="RdBu_r", vmin=-lim, vmax=lim)
    ax.set_facecolor("black")
    ax.set_title("V = I/m − 1")
    c.add_scalebar(ax, mrad, 20, unit="Å", label="20 mrad")

    # (c2) the frame's contribution to the OBF image, in the same field and at the same scan
    # position as (b3), cropped to the field
    ax = axes[4]
    contribution = d["contribution"]
    lim = np.percentile(np.abs(contribution), 99.5)
    n = contribution.shape[0] // 2
    field = np.zeros((size, size))
    lo = origin - n
    src = tuple(slice(max(-l, 0), min(size - l, contribution.shape[0])) for l in lo)
    dst = tuple(slice(max(l, 0), min(l + contribution.shape[0], size)) for l in lo)
    field[dst] = contribution[src]
    ax.imshow(field, cmap="RdBu_r", vmin=-lim, vmax=lim)
    ax.plot(gx, gy, ".", color="0.6", ms=1.3, mew=0)
    ax.plot(origin[1], origin[0], "+", color="black", ms=5, mew=0.8)
    ax.set_title("contribution, ×4 grid")
    c.add_scalebar(ax, fine, 10, unit="Å", color="black")

    # (c3) the Gram
    ax = axes[5]
    gram = d["gram"]
    q = float(d["gram_q"])
    half = int(round(1.0 / q))
    n0 = gram.shape[0] // 2
    g = np.log10(gram[n0 - half:n0 + half, n0 - half:n0 + half] + gram.max() * 1e-6)
    ax.imshow(g, cmap="magma", vmin=g.max() - 4, vmax=g.max())
    ax.set_title("Gram (log)")
    c.add_scalebar(ax, q, 0.5, unit="1/Å")

    for ax in axes:
        ax.set_xticks([])
        ax.set_yticks([])
    out = c.PANELS / "streaming_frame.svg"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, bbox_inches="tight", pad_inches=0.01)
    fig.savefig(out.with_suffix(".pdf"), bbox_inches="tight", pad_inches=0.01)
    plt.close(fig)
    print(out)


if __name__ == "__main__":
    main()
