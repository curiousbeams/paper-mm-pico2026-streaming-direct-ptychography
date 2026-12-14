"""Shared by the offline analysis scripts: live4d YAMLs for a recording and a parameter set, the
frequency bands of each session, and the spectral focus metrics of a reconstruction."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

WAVELENGTH_200KV = 0.025079   # Å, relativistic, 200 keV


def write_yaml(path: Path, rec: dict, geom: dict, upsampling: int, out_dir: str,
               compute_obf: bool = True) -> Path:
    """A finite, viewer-less live4d YAML: the recording's acquisition values (plan "base") with
    the geometry `geom` (c10, rotation, c12, phi12, center, optional flip_cols)."""
    import yaml

    b = rec["base"]
    p = {"enabled": True, "energy": b["energy"], "semiangle": b["semiangle"],
         "angular_sampling": b["angular_sampling"], "scan_sampling": b["scan_sampling"],
         "defocus": float(geom["c10"]), "rotation": float(geom["rotation"]),
         "flip_cols": bool(geom.get("flip_cols", b["flip_cols"])),
         "center": [float(v) for v in geom["center"]],
         "upsampling": int(upsampling), "accumulate": "latest", "compute_obf": bool(compute_obf),
         "viewer_port": 0, "out_dir": str(out_dir)}
    if geom.get("c12"):
        p["c12"], p["phi12"] = float(geom["c12"]), float(geom["phi12"])
    cfg = {"transport": "zmq", "batch_size": 512, "execute": {"mode": "finite"},
           "scan": {"width": rec["scan"], "height": rec["scan"]},
           "zmq": {"endpoint": "tcp://127.0.0.1:31001"},     # unused offline
           "parallax": p}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(cfg, sort_keys=False))
    return path


def bands(session: str, rec: dict) -> dict[str, tuple[float, float]]:
    """(1/Å) "low": below calibrate_parallax's default shift low-pass (15 % of the disk radius in
    1/Å), what the shift fit sees (a support film, thickness, bend contours); "lattice": where
    each specimen's reflections are (Gd2O3: calibrate_parallax's refinement band, from the scan's
    Nyquist frequency to 0.95x the scan frequency; STO [001]: (110) 0.362 ... (330) 1.086 1/Å
    within the output grid)."""
    step = rec["base"]["scan_sampling"]
    low_hi = min(0.15 * rec["base"]["semiangle"] * 1e-3 / WAVELENGTH_200KV, 0.5 / step)
    out = {"low": (0.02, low_hi)}
    if "Gd2O3" in session:
        out["lattice"] = (0.5 / step, 0.95 / step)
    elif rec["scan"] == 512:
        out["lattice"] = (0.30, 1.10)
    else:
        out["lattice"] = (0.30, 0.95)
    return out


def spectral_metrics(img: np.ndarray, out_step: float, scan_step: float,
                     band_defs: dict[str, tuple[float, float]], n_rings: int = 16,
                     top: float = 1e-3) -> dict:
    """Per band: `power`, the mean power of the Hann-windowed image's spectrum, and `prominence`,
    the mean of the top `top` fraction of the band's pixels each divided by its ring's median
    (calibrate_parallax._lattice_prominence's definition, here on the whole output image). Disks
    about the scan lattice's reciprocal points (±1/scan_step), where low-frequency aliases land
    when upsampling, are left out as in refine_c10."""
    a = np.asarray(img, dtype=np.float64)
    ny, nx = a.shape
    w = np.outer(np.hanning(ny), np.hanning(nx))
    p = np.abs(np.fft.fft2((a - a.mean()) * w)) ** 2
    fy = np.fft.fftfreq(ny, out_step)[:, None]
    fx = np.fft.fftfreq(nx, out_step)[None, :]
    q = np.hypot(fy, fx)
    keep = np.ones_like(q, dtype=bool)
    r_alias = 0.15 / scan_step
    for ky in (-1, 0, 1):
        for kx in (-1, 0, 1):
            if ky or kx:
                keep &= np.hypot(fy - ky / scan_step, fx - kx / scan_step) > r_alias
    out = {}
    for name, (lo, hi) in band_defs.items():
        m = keep & (q >= lo) & (q < hi)
        if not m.any():
            out[name] = {"power": float("nan"), "prominence": float("nan")}
            continue
        pv, qv = p[m], q[m]
        ring = np.minimum(((qv - lo) / (hi - lo) * n_rings).astype(int), n_rings - 1)
        med = np.array([np.median(pv[ring == k]) if (ring == k).any() else np.nan
                        for k in range(n_rings)])
        rel = pv / np.maximum(med[ring], 1e-300)
        k = max(8, int(top * rel.size))
        out[name] = {"power": float(pv.mean()),
                     "prominence": float(np.sort(rel)[-k:].mean())}
    return out


def depth_of_field(semiangle_mrad: float) -> float:
    return WAVELENGTH_200KV / (semiangle_mrad * 1e-3) ** 2
