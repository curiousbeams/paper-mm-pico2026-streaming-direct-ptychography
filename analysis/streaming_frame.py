"""Quantities for the streaming figure: what one frame contributes to streaming parallax and direct ptychography.

    uv run --group decode --group analysis python analysis/streaming_frame.py

Uses recording r04 of Gd2O3 (256² positions, 2×2 binning) at its calibrated geometry and ×4,
with live4d's own geometry and OBF code (CPU). Writes data/derived/streaming_frame.npz with:

- `frame`: the raw frame at `position` (row, col) of the scan;
- `bf_offsets` (M, 2): each bright-field pixel's detector offset from the disk centre (pixels);
- `shifts` (M, 2): its parallax shift on the ×4 output grid (pixels), as live4d deposits it;
- `bf_values` (M,): the frame's counts at the bright-field pixels;
- `normalized` (M,): V = I/m − 1, with m each pixel's mean over the scan;
- `patch_real`, `patch_imag`: the OBF numerator one frame deposits on the detector-aligned
  canvas, cropped around it, and `patch_step` its pixel size (Å);
- `contribution`: that frame's contribution to the OBF image (the deposit read out through the
  Gram onto the ×4 output grid), cropped around its position;
- `gram`: the OBF Gram on the canvas lattice (fftshifted), and `gram_q` its frequency step (1/Å);
- geometry scalars: `scan_step`, `upsampling`, `c10`, `angular_sampling`, `center`.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import common  # noqa: E402

from live4d.algorithms.obf.core import ObfSetup, bf_offsets  # noqa: E402
from live4d.algorithms.parallax.engine import preprocess_geometry  # noqa: E402
from live4d.parallax.ingest.codec import decode_message  # noqa: E402
from live4d.parallax.ingest.dstream import iter_records  # noqa: E402

SAMPLE, RID = "Gd2O3", "r04_256_bin_20us"
UPSAMPLING = 4
POSITION = (96, 112)            # scan (row, col): on the particles


def read_frame(path: Path, image_id: int) -> np.ndarray:
    for raw in iter_records(path):
        kind, iid, frame = decode_message(raw)
        if kind == "image" and iid == image_id:
            return frame.astype(np.float64)
    raise ValueError(f"image {image_id} not found")


def main() -> None:
    rec = common.recording(SAMPLE, RID)
    cal = common.calibrated()[common.SESSIONS[SAMPLE]][RID]["sets"]["calibrated_lattice"]
    base = rec["base"]
    n = int(rec["scan"])
    step = float(base["scan_sampling"])
    geometry = preprocess_geometry(
        det_shape=(96, 96), scan_shape=(n, n), scan_sampling=(step, step),
        energy=float(base["energy"]), semiangle_cutoff=float(base["semiangle"]),
        angular_sampling=(float(base["angular_sampling"]),) * 2,
        aberration_coefs={"C10": cal["c10"], "C12": cal["c12"], "phi12": math.radians(cal["phi12"])},
        rotation_angle=math.radians(cal["rotation"]), upsampling_factor=UPSAMPLING,
        probe_center=tuple(cal["center"]), flip_cols=bool(cal["flip_cols"]))

    virtual = np.load(common.DERIVED / common.SESSIONS[SAMPLE] / RID / "virtual.npz")
    mean = virtual["mean_pattern"].reshape(-1)[geometry.bf_flat_inds]
    pos = POSITION[0] * n + POSITION[1]
    frame = read_frame(common.DATA / rec["file"], pos)
    values = frame.reshape(-1)[geometry.bf_flat_inds]
    normalized = np.where(mean > 0, values / np.where(mean > 0, mean, 1) - 1, 0)

    setup = ObfSetup.build(geometry, device="cpu", dtype=torch.float64)
    print(f"OBF setup: {setup.placement}, canvas {setup.inner_shape}, {setup.build_s:.1f} s")
    buffer = setup.buffer()
    setup.deposit(buffer, torch.as_tensor(normalized[None]), torch.as_tensor([pos]))
    canvas = torch.view_as_complex(buffer.view(*setup.inner_shape, 2).contiguous()).numpy()
    rows, cols = np.nonzero(np.abs(canvas) > 0)
    half = max(rows.max() - rows.min(), cols.max() - cols.min()) // 2 + 2
    rc, cc = int(np.round(rows.mean())), int(np.round(cols.mean()))
    canvas = np.roll(canvas, (canvas.shape[0] // 2 - rc, canvas.shape[1] // 2 - cc), (0, 1))
    c0, c1 = canvas.shape[0] // 2, canvas.shape[1] // 2
    patch = canvas[c0 - half:c0 + half, c1 - half:c1 + half]
    # the canvas pixel (Å), from the patch grid's frequencies: q = fftfreq(grid, step)
    patch_step = 1.0 / (setup.grid_shape[0] * float(setup._q[0][1]))
    gram_q = 1.0 / (setup.inner_shape[0] * patch_step)        # 1/Å per Gram pixel

    image = setup.image(buffer).numpy()
    r0, c0 = POSITION[0] * UPSAMPLING, POSITION[1] * UPSAMPLING
    reach = int(round(patch.shape[0] * patch_step / (step / UPSAMPLING) / 2))
    image = np.roll(image, (image.shape[0] // 2 - r0, image.shape[1] // 2 - c0), (0, 1))
    m0, m1 = image.shape[0] // 2, image.shape[1] // 2
    contribution = image[m0 - reach:m0 + reach + 1, m1 - reach:m1 + reach + 1]

    out = common.DERIVED / "streaming_frame.npz"
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        out, frame=frame.astype(np.float32), position=np.asarray(POSITION),
        bf_offsets=bf_offsets(geometry), shifts=np.asarray(geometry.shifts),
        bf_values=values.astype(np.float32), normalized=normalized.astype(np.float32),
        patch_real=patch.real.astype(np.float32), patch_imag=patch.imag.astype(np.float32),
        patch_step=patch_step, contribution=contribution.astype(np.float32),
        gram=np.fft.fftshift(setup.gram.numpy()).astype(np.float32), gram_q=gram_q,
        scan_step=step, upsampling=UPSAMPLING, c10=cal["c10"],
        angular_sampling=float(base["angular_sampling"]), center=np.asarray(cal["center"]))
    print(f"-> {out}")


if __name__ == "__main__":
    main()
