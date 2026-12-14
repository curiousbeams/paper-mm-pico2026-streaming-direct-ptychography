"""OBF of a replayed `latest` store in chunks, for the recordings whose OBF finish does not fit an
A40 (unbinned 512^2: ObfTracker.finalize folds every held position at once, ~11 GB of float
values on top of the store and OBF's own copy of it).

    python3 -P obf_once.py --config X.yaml --source F.dstream --device cuda

Replays like `python -m live4d.parallax.offline` with OBF's tracker off (parallax saved as usual),
then computes OBF with live4d.algorithms.obf.core.reconstruct_once (4096 positions at a time, no
second copy of the store), with the readout filter ObfTracker applies (`_ensure_base`), and saves
parallax_obf.npy (+ _scan001) beside the parallax images. ObfTracker.finalize's docstring: its
image is "the image reconstruct_once gives for the store"; check_obf_once.py verifies it.
"""
import argparse
from pathlib import Path

import numpy as np


def obf_image(acc) -> np.ndarray:
    import torch
    from live4d.algorithms.obf.core import reconstruct_once
    from live4d.algorithms.parallax.readout import fourier_filters

    geometry, cfg = acc.geometry, acc.readout_config
    u = int(geometry.upsampling_factor)
    base, _ = fourier_filters(
        geometry.upsampled_scan_gpts, geometry.upsampled_scan_sampling, geometry.wavelength,
        geometry.aberration_coefs, q_lowpass=cfg.q_lowpass, q_highpass=cfg.q_highpass,
        butterworth_order=cfg.butterworth_order,
        suppress_nyquist=(u > 1) if cfg.suppress_nyquist is None else cfg.suppress_nyquist)
    base = None if base is None else torch.as_tensor(base).float().to(acc.device)
    img = reconstruct_once(acc._store, acc._visits, acc._store_kind, geometry,
                           subtract_frame_mean=acc.subtract_frame_mean, base=base)
    out = img.float().cpu().numpy()
    del img
    if acc.device.type == "cuda":
        torch.cuda.empty_cache()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--device", default="cuda")
    args = ap.parse_args()

    from live4d.config import load_config
    from live4d.parallax.offline import replay
    from live4d.parallax.runtime import ParallaxRuntime

    config = load_config(args.config)
    config.parallax["compute_obf"] = False
    config.parallax["precompute_obf_weights"] = False
    runtime = ParallaxRuntime(config, device=args.device)
    runtime.open()
    try:
        replay(runtime, args.source)
        img = obf_image(runtime.acc)
        out = Path(config.parallax["out_dir"])
        np.save(out / "parallax_obf.npy", img)
        np.save(out / "parallax_obf_scan001.npy", img)
        print(f"[obf_once] saved parallax_obf.npy ({img.shape[0]}x{img.shape[1]}) to {out}", flush=True)
    finally:
        runtime.close()


if __name__ == "__main__":
    main()
