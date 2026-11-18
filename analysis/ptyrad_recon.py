"""Iterative ptychography of a recording with PtyRAD (Lee et al. 2025), at its calibrated geometry.

    python ptyrad_recon.py --frames sto_r09.npy --scan 256 --crop 64 192 64 192 \
        --step 0.98793 --mrad 0.503 --c10 -143.76 --rotation 4.76 --flip-cols \
        --hot-pixels 123 180 123 181 150 177 --probes 4 --iters 100 --out r09_mixed4.h5

The frames are prepared as for iterative_ptycho.py: the hot pixels (saturated in every frame, in
raw detector coordinates) are zeroed and the columns flipped when the detector is (live4d's
`flip_cols`). On those frames, quantem's scan rotation θ (live4d's) is PtyRAD's scan rotation −θ,
with no further flip (`meas_flipT` 0 0 0), and PtyRAD's object lies in the detector frame, turned
from the scan frame by the scan rotation. C10 follows the abTEM sign (as quantem and live4d). For
several slices, the given C10 is taken at the middle of the object, so the probe at the entrance
surface has C10 less half the total thickness.

Optionally, the patterns are padded beyond the detector with PtyRAD's power-law fit to the mean
pattern's high-angle tail (--pad), so that scattering past the detector's edge does not wrap
around in the model, and the positions and a global object tilt are refined (--pos-start,
--tilt-start).

By default the probe is refined from the first iteration, in batches of 64 positions, with the
object's amplitude and phase both free and the probe's intensity fixed. Delaying the probe
(--probe-start) or confining it in Fourier space to the aperture (--probe-mask-k, in PtyRAD's units
of the detector's maximum spatial frequency) strengthened the raster-grid ambiguity of a regular
scan, in which the probe and the object trade a factor periodic with the scan step, on these data.
With many probe modes, check their weights: on recording 9, eight modes came to share the weight
almost evenly and smoothed the object, while four kept a dominant mode.

Writes an h5 file in the layout of iterative_ptycho.py: the projected phase (image_pixelated, the
first object mode summed over slices, over the scanned field), the probe modes, the sampling, the
losses, and the settings as attributes.
"""

import argparse
import json
import time
from pathlib import Path

import h5py
import numpy as np
import yaml

ENERGY_KV = 200
SEMIANGLE = 30.0
SCRATCH = Path("/tmp") / f"{Path.home().name}_ptyrad_sto"


def load_frames(path: str, scan: int, crop=None, hot_pixels=(), flip_cols: bool = False
                ) -> np.ndarray:
    """The (scan, scan, H, W) frames, optionally cropped, with the hot pixels zeroed and the
    columns flipped."""
    frames = np.load(path, mmap_mode="r")
    frames = frames.reshape(scan, scan, *frames.shape[-2:])
    if crop:
        r0, r1, c0, c1 = crop
        frames = frames[r0:r1, c0:c1]
    frames = np.array(frames, dtype=np.float32)
    hot = np.asarray(hot_pixels, dtype=int).reshape(-1, 2)
    frames[..., hot[:, 0], hot[:, 1]] = 0
    return frames[..., ::-1] if flip_cols else frames


def data_file(args, crop) -> tuple[Path, int, int]:
    """The frames as PtyRAD reads them, (N, H, W) float32, written once per crop."""
    tag = (Path(args.frames).stem + ("_flip" if args.flip_cols else "")
           + ("" if crop is None else "_crop{}-{}_{}-{}".format(*crop)))
    f = SCRATCH / "data" / f"{tag}.h5"
    rows = args.scan if crop is None else crop[1] - crop[0]
    cols = args.scan if crop is None else crop[3] - crop[2]
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        d = load_frames(args.frames, args.scan, crop, args.hot_pixels, args.flip_cols)
        with h5py.File(f.with_suffix(".tmp"), "w") as h:
            h.create_dataset("dp", data=np.ascontiguousarray(d.reshape(-1, *d.shape[2:])))
        f.with_suffix(".tmp").rename(f)
    return f, rows, cols


def params(args, crop, iters, out: Path) -> dict:
    path, rows, cols = data_file(args, crop)
    with h5py.File(path) as h:
        npix = h["dp"].shape[-1]
    thickness = args.slices * args.slice_thickness
    c10 = args.c10 - (thickness / 2 if args.slices > 1 else 0.0)
    off = {"start_iter": None, "step": 1, "end_iter": None}
    constraints = {
        "ortho_pmode": {"start_iter": 1, "step": 1, "end_iter": None},
        "fix_probe_int": {"start_iter": 1, "step": 1, "end_iter": None},
        "obj_zblur": off, "obja_thresh": off, "obj_rblur": off, "objp_postiv": off,
    }
    if args.probe_mask_k:
        constraints["probe_mask_k"] = {"start_iter": 1, "step": 1, "end_iter": None,
                                       "radius": args.probe_mask_k, "width": 0.05,
                                       "power_thresh": 0.95}
    if args.slices > 1 and args.kz_filter:
        constraints["kz_filter"] = {"start_iter": 1, "step": 1, "end_iter": None,
                                    "obj_type": "both", "beta": args.kz_filter, "alpha": 1.0}
    return {
        "init_params": {
            "random_seed": args.seed,
            "probe_kv": ENERGY_KV, "probe_conv_angle": SEMIANGLE,
            "probe_aberrations": {"C10": c10, "C12": args.c12, "phi12": args.phi12},
            "meas_calibration": {"mode": "da", "value": args.mrad},
            "meas_Npix": npix, "pos_N_scan_slow": rows, "pos_N_scan_fast": cols,
            "pos_scan_step_size": args.step, "probe_pmode_max": args.probes,
            "obj_Nlayer": args.slices, "obj_slice_thickness": args.slice_thickness,
            "meas_flipT": list(args.flipT),
            "pos_scan_affine": [1, 0, -args.rotation, 0], "pos_scan_rand_std": None,
            "meas_params": {"path": str(path), "key": "dp"},
            **({"meas_pad": {"mode": "on_the_fly", "padding_type": "power",
                             "target_Npix": args.pad, "value": None, "threshold": 70}}
               if args.pad else {}),
        },
        "model_params": {"update_params": {
            "obja": {"start_iter": 1 if args.lr_amp != 0 else None,
                     "lr": args.lr_obj if args.lr_amp is None else args.lr_amp, "end_iter": None},
            "objp": {"start_iter": 1, "lr": args.lr_obj, "end_iter": None},
            "probe": {"start_iter": args.probe_start or None, "lr": args.lr_probe,
                      "end_iter": None},
            "obj_tilts": {"start_iter": args.tilt_start or None, "lr": args.lr_tilt,
                          "end_iter": None},
            "probe_pos_shifts": {"start_iter": args.pos_start or None, "lr": args.lr_pos,
                                 "end_iter": None}}},
        "loss_params": {"loss_single": {"state": True, "weight": 1.0, "dp_pow": 0.5}},
        "constraint_params": constraints,
        "recon_params": {
            "NITER": iters, "BATCH_SIZE": {"size": args.batch, "grad_accumulation": 1},
            "GROUP_MODE": "random", "SAVE_ITERS": iters,
            "output_dir": str(out), "prefix_time": False, "prefix": "run",
            "save_result": ["model"], "selected_figs": [], "copy_params": True},
    }


def run(p: dict):
    from ptyrad.params import load_params
    from ptyrad.runtime.device import set_gpu_device
    from ptyrad.solver import PtyRADSolver
    f = Path(p["recon_params"]["output_dir"]) / "run.yaml"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(yaml.safe_dump(p, sort_keys=False))
    solver = PtyRADSolver(load_params(str(f), validate=True), device=set_gpu_device(gpuid=0),
                          seed=p["init_params"]["random_seed"])
    solver.run()
    return solver.reconstruct_results


def losses(model) -> np.ndarray:
    for name in ("loss_iters", "iter_losses", "losses"):
        v = getattr(model, name, None)
        if v is not None:
            return np.array([x[1] if isinstance(x, (tuple, list)) else x for x in v], float)
    return np.array([])


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--scan", type=int, required=True)
    ap.add_argument("--crop", type=int, nargs=4, default=None, metavar=("R0", "R1", "C0", "C1"))
    ap.add_argument("--step", type=float, required=True, help="scan step, Å")
    ap.add_argument("--mrad", type=float, required=True, help="detector sampling, mrad/px")
    ap.add_argument("--c10", type=float, required=True, help="Å, abTEM sign, mid-object")
    ap.add_argument("--c12", type=float, default=0.0, help="Å")
    ap.add_argument("--phi12", type=float, default=0.0, help="degrees")
    ap.add_argument("--hot-pixels", type=int, nargs="*", default=[], metavar="Y X")
    ap.add_argument("--rotation", type=float, required=True, help="degrees (live4d's)")
    ap.add_argument("--flip-cols", action="store_true")
    ap.add_argument("--flipT", type=int, nargs=3, default=[0, 0, 0],
                    help="PtyRAD's own flips of the frames (up-down, left-right, transpose)")
    ap.add_argument("--probes", type=int, default=1)
    ap.add_argument("--slices", type=int, default=1)
    ap.add_argument("--slice-thickness", type=float, default=20.0, help="Å")
    ap.add_argument("--kz-filter", type=float, default=0.0, help="beta of the kz filter, 0: off")
    ap.add_argument("--probe-start", type=int, default=1, help="first iteration refining the probe; 0: fixed probe")
    ap.add_argument("--probe-mask-k", type=float, default=None,
                    help="Fourier probe mask radius, relative to the detector's kMax")
    ap.add_argument("--pad", type=int, default=0,
                    help="pad the patterns to this many pixels (power-law background), 0: off")
    ap.add_argument("--pos-start", type=int, default=0,
                    help="first iteration refining the positions, 0: fixed positions")
    ap.add_argument("--lr-pos", type=float, default=5e-4)
    ap.add_argument("--tilt-start", type=int, default=0,
                    help="first iteration refining a global object tilt, 0: no tilt")
    ap.add_argument("--lr-tilt", type=float, default=1e-4)
    ap.add_argument("--lr-obj", type=float, default=5e-4)
    ap.add_argument("--lr-amp", type=float, default=None,
                    help="object amplitude step size (default: --lr-obj; 0: a pure-phase object)")
    ap.add_argument("--lr-probe", type=float, default=1e-4)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--iters", type=int, default=50)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=None)
    return ap


def main() -> None:
    args = parser().parse_args()
    from ptyrad.analysis import Analyzer
    t0 = time.time()
    out = SCRATCH / "output" / Path(args.out).stem
    model = run(params(args, args.crop, args.iters, out))
    saved = sorted(out.glob("run*/model_iter*.hdf5"), key=lambda f: int(f.stem.split("iter")[-1]))
    a = Analyzer(str(saved[-1]))
    phase = np.asarray(a.get_object_phase(fov="crop"))           # (omode, Nz, Ny, Nx)
    probe = np.asarray(a.get_probe(space="real"))                # (pmode, Ny, Nx)
    loss = losses(model)
    print(f"pixelated: loss {loss[-1] if len(loss) else np.nan:.6g}, {time.time() - t0:.0f} s",
          flush=True)
    with h5py.File(args.out, "w") as f:
        f.create_dataset("image_pixelated", data=phase[0].sum(0).astype(np.float32),
                         compression="gzip")
        f.create_dataset("obj", data=phase[0].astype(np.float32), compression="gzip")
        f.create_dataset("probe", data=probe.astype(np.complex64))
        f.create_dataset("sampling", data=[float(a.dx)] * 2)
        f.create_dataset("iter_losses", data=loss)
        f.attrs.update(settings=json.dumps({**vars(args), "engine": "ptyrad"}),
                       runtime_s=round(time.time() - t0, 1))
    print(f"wrote {args.out}", flush=True)


if __name__ == "__main__":
    main()
