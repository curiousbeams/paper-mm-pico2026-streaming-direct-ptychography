"""Streamed replay of a cryo apoferritin acquisition through live4d (the apoferritin figure).

    uv run --group decode --group analysis python analysis/apoferritin_replay.py prepare
    uv run --group decode --group analysis python analysis/apoferritin_replay.py run --ups 1 2 4

The acquisition is Küçükoğlu et al.'s (EMPIAR-12236; 300 kV, 4 mrad, 20 Å step recorded, ARINA),
as calibrated and deposited on Zenodo (10.5281/zenodo.18449975, apo_arina_calibrated.zip). Its
geometry was fitted with quantem's direct ptychography (quantem PR #339): C10, C12, φ12 and the
rotation from the shift of the shadow image between neighbouring positions
(fit_hyperparameters_ronchigram), then the scan step against the detector sampling from the Thon
rings of that shadow image (fit_scan_sampling, method="shadow_image"). That gave m = 0.9469, a step
of 21.12 Å rather than the recorded 20 Å, relative to a detector sampling that takes the
bright-field disk as 4 mrad; the aberrations below are the ones refitted at that step.

`prepare` rounds the calibrated frames to integer counts (uint16, as a detector streams them),
finds the bright-field disk centre, and writes data/derived/apoferritin/frames.npy.
`run` writes one live4d YAML per upsampling factor and replays the frames through live4d's
offline path (the numerical code run live), with OBF on, into data/derived/apoferritin/recon/.
`progress` replays them through live4d's runtime and batcher (as offline/analysis/progress.py does
for the recordings) and keeps, after each fraction of the frames, the parallax channel the viewer
shows mid-scan and the OBF of the frames held (reconstruct_once, the image the live OBF channel
converges to when it keeps up), in data/derived/apoferritin/progress_U<u><tag>.npz.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import common  # noqa: E402

ZIP = Path.home() / "Documents/papers/mrs-bulletin-phase-retrieval-abcs/notebooks/data/apo_arina_calibrated.zip"
OUT = common.DERIVED / "apoferritin"
ENERGY = 300e3
SEMIANGLE = 4.0
# fitted with quantem (PR #339): fit_hyperparameters_ronchigram, then fit_scan_sampling
SCAN_STEP = 21.122  # Å; recorded as 20 Å
C10 = 15805.7
C12 = 435.6
PHI12_DEG = -5.79
ROTATION_DEG = -89.517


def prepare(zip_path: Path) -> None:
    import zarr

    group = zarr.open_group(zarr.storage.ZipStore(str(zip_path), mode="r"), mode="r")
    data = np.asarray(group["_array"][:])
    sampling = np.asarray(group["_sampling"][:])
    counts = np.clip(np.round(data), 0, 65535).astype(np.uint16)
    mean = counts.reshape(-1, *counts.shape[-2:]).mean(0)
    disk = mean > 0.5 * np.percentile(mean, 99)
    rows, cols = np.nonzero(disk)
    center = (float(rows.mean()), float(cols.mean()))
    radius = float(np.sqrt(disk.sum() / np.pi))
    OUT.mkdir(parents=True, exist_ok=True)
    np.save(OUT / "frames.npy", counts)
    info = dict(scan_shape=list(counts.shape[:2]), detector_shape=list(counts.shape[2:]),
                scan_step_A=float(sampling[0]), angular_sampling_mrad=float(sampling[2]),
                center=center, radius_px=radius,
                mean_counts_per_frame=float(counts.sum(axis=(2, 3), dtype=np.int64).mean()),
                rounding_rms=float(np.sqrt(np.mean((counts - data) ** 2))))
    (OUT / "frames.json").write_text(json.dumps(info, indent=1))
    print(json.dumps(info, indent=1))


def config(ups: int, c10: float, semiangle: float, tag: str) -> str:
    info = json.loads((OUT / "frames.json").read_text())
    ny, nx = info["scan_shape"]
    out_dir = OUT / f"recon{tag}" / f"U{ups}"
    return f"""transport: zmq
batch_size: 512
execute:
  mode: finite
scan:
  width: {nx}
  height: {ny}
zmq:
  endpoint: tcp://127.0.0.1:31001
parallax:
  enabled: true
  energy: {ENERGY:.0f}
  semiangle: {semiangle}
  angular_sampling: {info["angular_sampling_mrad"]}
  scan_sampling: {SCAN_STEP}
  defocus: {c10}
  rotation: {ROTATION_DEG}
  flip_cols: false
  center: [{info["center"][0]:.3f}, {info["center"][1]:.3f}]
  c12: {C12}
  phi12: {PHI12_DEG}
  upsampling: {ups}
  accumulate: latest
  compute_obf: true
  viewer_port: 0
  out_dir: {out_dir}
"""


def run(ups_list, c10: float, semiangle: float, tag: str, device: str) -> None:
    for ups in ups_list:
        yaml = OUT / f"U{ups}{tag}.yaml"
        yaml.write_text(config(ups, c10, semiangle, tag))
        cmd = [sys.executable, "-m", "live4d.parallax.offline", "--config", str(yaml),
               "--source", str(OUT / "frames.npy"), "--device", device]
        print(" ".join(cmd), flush=True)
        log = subprocess.run(cmd, capture_output=True, text=True)
        (OUT / f"U{ups}{tag}.log").write_text(log.stdout + log.stderr)
        print("\n".join((log.stdout + log.stderr).strip().splitlines()[-4:]), flush=True)


def obf_image(acc) -> np.ndarray:
    """OBF of the frames a `latest` accumulator holds, with the readout filters live4d applies
    (as offline/analysis/obf_once.py)."""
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
    return img.float().cpu().numpy()


def progress(ups: int, c10: float, semiangle: float, tag: str, device: str,
             stops=(0.25, 0.5, 0.75, 1.0)) -> None:
    from live4d.config import load_config
    from live4d.parallax.ingest.python_ingest import _Batcher
    from live4d.parallax.runtime import ParallaxRuntime

    yaml = OUT / f"U{ups}{tag}_progress.yaml"
    yaml.write_text(config(ups, c10, semiangle, f"{tag}_progress").replace(
        "compute_obf: true", "compute_obf: false"))
    frames = np.load(OUT / "frames.npy", mmap_mode="r")
    scan = frames.shape[:2]
    frames = frames.reshape(-1, *frames.shape[-2:])
    runtime = ParallaxRuntime(load_config(yaml), device=device)
    runtime.open()
    targets = [int(round(f * len(frames))) for f in stops]
    parallax, obf, at = [], [], []
    try:
        runtime.args.dtype = "uint16"
        runtime.start_series(frames.shape[1:], scan)
        batcher = _Batcher(runtime.sink, runtime.acc, runtime.config.batch_size, 0.05, "uint16")
        for image_id in range(len(frames)):
            batcher.push(image_id, np.asarray(frames[image_id]))
            if targets and image_id + 1 == targets[0]:
                batcher.flush()
                parallax.append(runtime.acc.channels()["phase_flipped"].float().cpu().numpy())
                obf.append(obf_image(runtime.acc))
                at.append(image_id + 1)
                print(f"{image_id + 1} frames ({(image_id + 1) / len(frames):.2f})", flush=True)
                targets.pop(0)
        batcher.flush()
        runtime.finish_series()
    finally:
        runtime.close()
    out = OUT / f"progress_U{ups}{tag}.npz"
    np.savez_compressed(out, stops=np.asarray(stops), frames_at_stop=np.asarray(at),
                        phase_flipped=np.asarray(parallax, np.float32),
                        obf=np.asarray(obf, np.float32), upsampling=ups, scan_step=SCAN_STEP)
    print(f"-> {out}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("step", choices=["prepare", "run", "progress"])
    parser.add_argument("--zip", type=Path, default=ZIP)
    parser.add_argument("--ups", type=int, nargs="+", default=[1, 2, 4])
    parser.add_argument("--c10", type=float, default=C10)
    parser.add_argument("--semiangle", type=float, default=SEMIANGLE,
                        help="mrad; sets the bright-field mask (and OBF's model aperture)")
    parser.add_argument("--tag", default="", help="suffix of the output folder recon<tag>/")
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    if args.step == "prepare":
        prepare(args.zip)
    elif args.step == "run":
        run(args.ups, args.c10, args.semiangle, args.tag, args.device)
    else:
        for ups in args.ups:
            progress(ups, args.c10, args.semiangle, args.tag, args.device)


if __name__ == "__main__":
    main()
