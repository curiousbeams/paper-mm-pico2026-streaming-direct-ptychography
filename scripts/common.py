"""Shared paths, loaders, and plotting helpers for the figure scripts."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OFFLINE = DATA / "offline"
DERIVED = DATA / "derived"
FIGURES = ROOT / "figures"
PANELS = FIGURES / "panels"

SESSIONS = {"Gd2O3": "2026-11-03_Gd2O3", "STO": "2026-11-04_STO"}

# recordings left out of the paper: the first 10 µs Gd2O3 run, whose live view lagged while
# another user's job shared the GPU (recorded again as row 2)
EXCLUDED = {("Gd2O3", "r01_256_bin_10us_take1-gpu-shared")}

# Microscopy and Microanalysis column widths (inches)
SINGLE_COL = 3.35
DOUBLE_COL = 6.9


# ── loaders ─────────────────────────────────────────────────────────────────────────────────

@lru_cache(maxsize=None)
def _json(path: Path) -> dict:
    with open(path) as fh:
        return json.load(fh)


def plan() -> dict:
    """The recording registry: stems, scan, binning, dwell, and the parameter sets per recording."""
    return _json(OFFLINE / "plan.json")["sessions"]


def calibrated() -> dict:
    """Calibrated geometry and sweep peaks per recording."""
    return _json(OFFLINE / "calibrated.json")["sessions"]


def recording(sample: str, rid: str) -> dict:
    """Registry entry of recording `rid` (e.g. "r02_256_bin_10us") of `sample` ("Gd2O3", "STO")."""
    return plan()[SESSIONS[sample]]["recordings"][rid]


def recon_dir(sample: str, rid: str, param_set: str, upsampling: int) -> Path:
    return OFFLINE / SESSIONS[sample] / "recon" / rid / f"{param_set}_U{upsampling}"


def load_recon(sample: str, rid: str, param_set: str, upsampling: int,
               channel: str = "phase_flipped") -> np.ndarray:
    """An offline reconstruction: channel "phase_flipped" (parallax) or "obf"."""
    return np.load(recon_dir(sample, rid, param_set, upsampling) / f"parallax_{channel}.npy")


def scan_step(sample: str, rid: str) -> float:
    """Scan step in Å."""
    return float(recording(sample, rid)["base"]["scan_sampling"])


# ── physics ─────────────────────────────────────────────────────────────────────────────────

def wavelength(energy_ev: float) -> float:
    """Relativistic electron wavelength in Å."""
    m, e, c, h = 9.109383e-31, 1.602177e-19, 299792458.0, 6.62607e-34
    lam = h / np.sqrt(2 * m * e * energy_ev) / np.sqrt(1 + e * energy_ev / 2 / m / c**2)
    return lam * 1e10


# ── plotting ────────────────────────────────────────────────────────────────────────────────

def set_style() -> None:
    mpl.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans"],
        "font.size": 7,
        "axes.titlesize": 7,
        "axes.labelsize": 7,
        "xtick.labelsize": 6,
        "ytick.labelsize": 6,
        "legend.fontsize": 6,
        "axes.linewidth": 0.6,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "lines.linewidth": 1.0,
        "savefig.dpi": 600,
        "pdf.fonttype": 42,
        "image.interpolation": "none",
        "image.origin": "upper",
        "mathtext.fontset": "custom",
        "mathtext.rm": "Arial",
        "mathtext.it": "Arial:italic",
        "mathtext.bf": "Arial:bold",
        "mathtext.cal": "Arial",
        "mathtext.default": "regular",
    })


def robust_limits(img: np.ndarray, lo: float = 0.5, hi: float = 99.5) -> tuple[float, float]:
    return tuple(np.percentile(img, [lo, hi]))


def show_image(ax, img: np.ndarray, pixel_size: float | None = None, *,
               scalebar: float | None = None, unit: str = "nm", cmap: str = "gray",
               limits: tuple[float, float] | None = None, color: str = "white") -> None:
    """Show an image without ticks, with an optional scale bar of `scalebar` (in `unit`).

    `pixel_size` is in Å; `unit` is "nm" or "Å".
    """
    vmin, vmax = limits if limits is not None else robust_limits(img)
    ax.imshow(img, cmap=cmap, vmin=vmin, vmax=vmax)
    ax.set_xticks([])
    ax.set_yticks([])
    if scalebar is not None and pixel_size is not None:
        add_scalebar(ax, pixel_size, scalebar, unit=unit, color=color)


def add_scalebar(ax, pixel_size: float, length: float, *, unit: str = "nm",
                 color: str = "white", pad: float = 0.05, label: str | None = None) -> None:
    """A scale bar in the lower left: `length` in `unit`, `pixel_size` in Å.

    For a reciprocal-space panel give `pixel_size` in 1/Å per pixel, `unit="1/Å"`.
    """
    scale = {"nm": 10.0, "Å": 1.0, "1/Å": 1.0}[unit]
    length_px = length * scale / pixel_size
    ny, nx = ax.images[0].get_array().shape[:2]
    x0, y0 = pad * nx, (1 - pad) * ny
    ax.plot([x0, x0 + length_px], [y0, y0], color=color, lw=2, solid_capstyle="butt")
    if label is None:
        label = f"{length:g} Å$^{{-1}}$" if unit == "1/Å" else f"{length:g} {unit}"
    ax.text(x0, y0 - 0.02 * ny, label, color=color, ha="left", va="bottom")


def lowpass(img: np.ndarray, pixel_size: float, q_cut: float, order: int = 8) -> np.ndarray:
    """Butterworth low-pass at `q_cut` (1/Å) for display, as in the live viewer."""
    ky = np.fft.fftfreq(img.shape[0], pixel_size)
    kx = np.fft.fftfreq(img.shape[1], pixel_size)
    q = np.hypot(*np.meshgrid(ky, kx, indexing="ij"))
    filt = 1.0 / (1.0 + (q / q_cut) ** (2 * order))
    return np.real(np.fft.ifft2(np.fft.fft2(img) * filt)).astype(np.float32)


def bin2(img: np.ndarray) -> np.ndarray:
    """2×2 block average (for display of band-limited images)."""
    ny, nx = (img.shape[0] // 2) * 2, (img.shape[1] // 2) * 2
    return img[:ny, :nx].reshape(ny // 2, 2, nx // 2, 2).mean(axis=(1, 3))


def panel_label(ax, letter: str, color: str = "white") -> None:
    ax.text(0.03, 0.97, letter, transform=ax.transAxes, color=color, fontweight="bold",
            ha="left", va="top", fontsize=8)


def power_spectrum(img: np.ndarray, window: bool = True) -> np.ndarray:
    """Centered log power spectrum of an image, with a Hann window against edge streaks."""
    a = img - img.mean()
    if window:
        a = a * np.outer(np.hanning(a.shape[0]), np.hanning(a.shape[1]))
    return np.log1p(np.abs(np.fft.fftshift(np.fft.fft2(a))) ** 2)


def video_frame(path: Path, t: float, crop: tuple[int, int, int, int] | None = None,
                size: int | None = None) -> np.ndarray:
    """One RGB frame of a video at `t` seconds (needs ffmpeg on the PATH).

    `crop` is (width, height, x, y) in the video's pixels; `size` rescales the crop to that width.
    """
    import subprocess

    filters = []
    if crop is not None:
        w, h, x, y = crop
        filters.append(f"crop={w}:{h}:{x}:{y}")
    if size is not None:
        filters.append(f"scale={size}:-2:flags=area")
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{t}", "-i", str(path), "-frames:v", "1"]
    if filters:
        cmd += ["-vf", ",".join(filters)]
    cmd += ["-f", "image2pipe", "-vcodec", "png", "-"]
    png = subprocess.run(cmd, capture_output=True, check=True).stdout
    return plt.imread(__import__("io").BytesIO(png), format="png")[..., :3]


def _inline_svg_images(svg: str, base: Path) -> str:
    """Replace each <image> linking an .svg panel by that panel, as a nested <svg> element,
    so that it stays vector in the exported PDF (Inkscape rasterizes linked SVG images)."""
    import re

    def nested(match: re.Match) -> str:
        tag = match.group(0)
        attrs = dict(re.findall(r'([\w:-]+)="([^"]*)"', tag))
        panel = (base / attrs["xlink:href"]).resolve().read_text()
        root = re.search(r"<svg\b[^>]*>", panel).group(0)
        root_attrs = dict(re.findall(r'([\w:-]+)="([^"]*)"', root))
        body = panel[panel.index(root) + len(root):panel.rindex("</svg>")]
        keep = " ".join(f'{k}="{attrs[k]}"' for k in ("x", "y", "width", "height") if k in attrs)
        ratio = attrs.get("preserveAspectRatio", "xMidYMid meet")
        return (f'<svg {keep} viewBox="{root_attrs["viewBox"]}" preserveAspectRatio="{ratio}">'
                f"{body}</svg>")

    return re.sub(r'<image\b[^>]*xlink:href="[^"]+\.svg"[^>]*/>', nested, svg)


def export_svg(name: str) -> Path:
    """Export figures/src/<name>.svg (vector art placing the panels) to figures/<name>.pdf."""
    import shutil
    import subprocess

    inkscape = shutil.which("inkscape")
    if inkscape is None:
        raise RuntimeError("exporting the vector art needs Inkscape on the PATH")
    src = FIGURES / "src" / f"{name}.svg"
    tmp = src.with_name(f".{name}_inlined.svg")  # beside the source, so relative links resolve
    tmp.write_text(_inline_svg_images(src.read_text(), src.parent))
    out = FIGURES / f"{name}.pdf"
    try:
        subprocess.run([inkscape, str(tmp), "--export-type=pdf", f"--export-filename={out}"],
                       check=True, capture_output=True)
    finally:
        tmp.unlink(missing_ok=True)
    return out


def savefig(fig, name: str, *, panel: bool = True, si: bool = False) -> Path:
    """Save to figures/panels/<name>.pdf, figures/<name>.pdf (panel=False), or figures/si/<name>.pdf
    (si=True)."""
    out = (FIGURES / "si" if si else PANELS if panel else FIGURES) / f"{name}.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    return out
