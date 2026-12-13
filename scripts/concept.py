"""Concept figure data panels: the sampling regime map and the thumbnails of the workflow schematic.

The figure itself is figures/src/concept.svg (vector art placing these panels), exported to
figures/concept.pdf with Inkscape.

Regime map: each acquisition's scan step relative to the Nyquist step of the full bright-field
band, λ/(4α), against its probe diameter relative to the diffraction limit λ/α. The probe
diameter combines the geometric spread of a defocused probe and the diffraction limit,
√((2|C10|α)² + (λ/α)²). On these axes the probe overlap (diameter over step) is 4y/x, so lines
of equal overlap are diagonals.
"""

import matplotlib.pyplot as plt
import numpy as np

import common as c

# (label, energy eV, semiangle mrad, step Å, |C10| Å, group)
ACQUISITIONS = [
    # this work, at the target C10 (apoferritin: the C10 fitted to it)
    ("Gd$_2$O$_3$", 200e3, 30, 1.976, 300, "this work"),
    ("SrTiO$_3$, near focus", 200e3, 30, 0.247, 50, "this work"),
    ("SrTiO$_3$, large step", 200e3, 30, 0.988, 150, "this work"),
    ("apoferritin", 300e3, 4, 21.12, 15806, "this work"),
    # event-based progressive WDD (Lalandec Robert et al. 2026), all focused probes
    ("", 200e3, 12, 0.10, 0, "GPRI"),
    ("", 200e3, 21, 0.12, 0, "GPRI"),
    ("", 200e3, 18, 0.06, 0, "GPRI"),
    ("", 200e3, 19, 0.34, 0, "GPRI"),
]


def regime_coordinates(energy, semiangle, step, c10):
    """(step / Nyquist step, probe diameter / diffraction limit, overlap)."""
    lam = c.wavelength(energy)
    alpha = semiangle * 1e-3
    nyquist_step = lam / (4 * alpha)
    diameter = np.hypot(2 * abs(c10) * alpha, lam / alpha)
    return step / nyquist_step, diameter / (lam / alpha), diameter / step


# label placement: (dx, dy) in points, horizontal alignment
LABEL_OFFSETS = {
    "Gd$_2$O$_3$": ((-5, -2), "right"),
    "SrTiO$_3$, near focus": ((5, -2), "left"),
    "SrTiO$_3$, large step": ((-5, -2), "right"),
    "apoferritin": ((0, 6), "center"),
}


def regime_map() -> None:
    fig, ax = plt.subplots(figsize=(2.35, 2.45))
    xlim, ylim = (0.1, 40), (0.7, 60)
    ax.axvline(1.0, color="0.5", lw=0.6, ls="--")
    ax.text(0.9, 50, "Nyquist-\nsampled", color="0.35", fontsize=6, ha="right", va="top")
    ax.text(1.12, 50, "under-\nsampled", color="0.35", fontsize=6, ha="left", va="top")
    xs = np.geomspace(*xlim, 50)
    for overlap in (1, 4):
        ax.plot(xs, overlap * xs / 4, color="0.75", lw=0.6, zorder=1)
        ax.text(xlim[1] / 1.08, overlap * xlim[1] / 4 / 1.7, f"{overlap} step" + "s" * (overlap > 1),
                color="0.5", fontsize=5.5, ha="right", va="top")
    # earlier live phase imaging: focused probes and dense steps, mostly without reported steps,
    # so shown as a region; the event-based WDD acquisitions, whose steps are reported, as squares
    ax.fill_between([xlim[0], 1.5], ylim[0], 2.8, color="0.9", lw=0, zorder=0)
    ax.text(0.12, 2.65, "earlier live\ndemonstrations\n(focused probe)", color="0.35", fontsize=5.5,
            va="top", linespacing=1.0)
    for label, energy, semiangle, step, c10, group in ACQUISITIONS:
        x, y, _ = regime_coordinates(energy, semiangle, step, c10)
        if group == "this work":
            ax.plot(x, y, "o", color="#1f6fb4", ms=4.5, zorder=3)
            offset, ha = LABEL_OFFSETS[label]
            ax.annotate(label, (x, y), xytext=offset, textcoords="offset points", fontsize=6,
                        color="#1f6fb4", ha=ha, va="center" if offset[1] < 3 else "bottom")
        else:
            ax.plot(x, y, "s", mfc="white", mec="0.35", ms=3.5, mew=0.8, zorder=3)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_xlabel("scan step / Nyquist step")
    ax.set_ylabel("probe diameter / diffraction limit")
    for ext in ("svg", "pdf"):
        out = c.PANELS / f"concept_regime.{ext}"
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def save_thumbnail(img: np.ndarray, name: str, cmap: str | None = "gray",
                   limits: tuple[float, float] | None = None) -> None:
    out = c.PANELS / f"concept_{name}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    if img.ndim == 3:
        plt.imsave(out, np.clip(img, 0, 1))
    else:
        vmin, vmax = limits if limits is not None else c.robust_limits(img)
        plt.imsave(out, np.clip((img - vmin) / (vmax - vmin), 0, 1), cmap=cmap)


def thumbnails() -> None:
    # the HAADF-like view used to focus: virtual ADF of the in-focus Gd2O3 recording
    adf = np.load(c.DERIVED / c.SESSIONS["Gd2O3"] / "r03_256_bin_20us_infocus" / "virtual.npz")["adf"]
    save_thumbnail(adf, "adf")
    # one raw frame of the recording in the Gd2O3 figure (log scale)
    frames = np.load(c.DERIVED / c.SESSIONS["Gd2O3"] / "r10_512_unbin_50us" / "virtual.npz")["frames"]
    frame = np.log1p(frames[len(frames) // 2])
    save_thumbnail(frame, "frame", cmap="gray", limits=(0, np.percentile(frame, 99.9)))
    # the live viewer before and after tuning (the live-stills figure)
    video = c.DATA / "Gd2O3" / (c.recording("Gd2O3", "r10_512_unbin_50us")["stem"] + ".mp4")
    for t, tag in [(24, "detuned"), (92, "tuned")]:
        save_thumbnail(c.video_frame(video, t, (1411, 1411, 474, 100), 400), f"live_{tag}")
        save_thumbnail(c.video_frame(video, t, (1411, 1411, 1896, 100), 400), f"fft_{tag}")


def main() -> None:
    c.set_style()
    regime_map()
    thumbnails()
    print(c.export_svg("concept"))
    for label, energy, semiangle, step, c10, group in ACQUISITIONS:
        x, y, overlap = regime_coordinates(energy, semiangle, step, c10)
        print(f"{group:10s} {label:28s} step/Nyquist {x:6.2f}  diameter/limit {y:6.1f}"
              f"  diameter/step {overlap:6.1f}")


if __name__ == "__main__":
    main()
