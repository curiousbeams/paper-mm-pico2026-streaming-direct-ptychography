"""Which detector orientation quantem's iterative ptychography needs for a recording.

    python orientation_scan.py --frames r10.npy --scan 512 --crop 128 224 160 256 \
        --step 1.976 --mrad 0.503 --c10 -256.7 --rotation 4.71 \
        --hot-pixels 123 180 123 181 150 177 --iters 10

Runs a few iterations on a small crop for every combination of the column flip (live4d's
`flip_cols`), the rotation's sign and a half turn, and the transpose, and reports the loss of
each, lowest first. Also reports the rotation quantem fits from the centre of mass when none is
forced. live4d's rotation and quantem's iterative CoM rotation need not share a sign.
"""

import argparse
import itertools

import numpy as np
from quantem.core import config

import iterative_ptycho as ip


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--scan", type=int, required=True)
    ap.add_argument("--crop", type=int, nargs=4, required=True)
    ap.add_argument("--step", type=float, required=True)
    ap.add_argument("--mrad", type=float, required=True)
    ap.add_argument("--c10", type=float, required=True)
    ap.add_argument("--c12", type=float, default=0.0)
    ap.add_argument("--phi12", type=float, default=0.0)
    ap.add_argument("--rotation", type=float, required=True)
    ap.add_argument("--hot-pixels", type=int, nargs="*", default=[])
    ap.add_argument("--iters", type=int, default=10)
    args = ap.parse_args()
    config.set_device(0)

    raw = ip.load_frames(args.frames, args.scan, args.crop, args.hot_pixels)

    # the settings iterative_ptycho.model reads from its arguments
    opts = argparse.Namespace(c10=args.c10, c12=args.c12, phi12=args.phi12, probes=2,
                              obj_type="complex", slices=1, slice_thickness=20.0,
                              middle_focus=False, identical_slices=False, fix_baseline=None,
                              tv_z=0.0, padding=64, lr_obj=5e-3, lr_probe=1e-3, batch=512)
    results = []
    for flip, sign, half, transpose in itertools.product((True, False), (1, -1), (0, 180),
                                                         (False, True)):
        rotation = sign * args.rotation + half
        frames = np.ascontiguousarray(raw[..., ::-1]) if flip else raw
        p = ip.model(ip.dataset(frames, args.step, args.mrad, rotation, transpose), opts, 0)
        p.reconstruct(num_iters=args.iters, reset=True, lr_obj=opts.lr_obj, learn_probe=True,
                      lr_probe=opts.lr_probe, batch_size=opts.batch, device="gpu",
                      verbose=False)
        results.append((float(p.iter_losses[-1]), flip, rotation, transpose))
        print(f"flip {flip!s:5s} rotation {rotation:8.2f} transpose {transpose!s:5s} "
              f"loss {p.iter_losses[-1]:.6g}", flush=True)
    print("lowest first:")
    for loss, flip, rotation, transpose in sorted(results):
        print(f"  {loss:.6g}  flip {flip}  rotation {rotation:g}  transpose {transpose}")

    # quantem's own CoM rotation fit, from the column-flipped and the raw frames
    for flip in (True, False):
        frames = np.ascontiguousarray(raw[..., ::-1]) if flip else raw
        dc = ip.Dataset4dstem.from_array(frames.astype(np.float32), origin=(0, 0, 0, 0),
                                         sampling=(args.step, args.step, args.mrad, args.mrad),
                                         units=["A", "A", "mrad", "mrad"])
        pdset = ip.PtychographyDatasetRaster.from_dataset4dstem(dc)
        pdset.preprocess(com_fit_function="constant", plot_rotation=False, plot_com=False,
                         probe_energy=ip.ENERGY)
        fitted = {k: getattr(pdset, k) for k in dir(pdset)
                  if "rotation" in k.lower() or "transpose" in k.lower()}
        print(f"quantem CoM fit, flip {flip}:",
              {k: v for k, v in fitted.items() if isinstance(v, (int, float, bool, np.floating))},
              flush=True)


if __name__ == "__main__":
    main()
