"""Iterative ptychography of a recording with quantem, at its calibrated geometry.

    python iterative_ptycho.py --frames r10.npy --scan 512 --crop 32 288 96 352 \
        --step 1.976 --mrad 0.503 --c10 -179.5 --c12 4.0 --phi12 22.0 --rotation 4.71 \
        --flip-cols --hot-pixels 123 180 123 181 150 177 --out r10.h5

The detector's hot pixels (saturated in every frame, given in raw detector coordinates as in the
recording registry) are zeroed first. The frames are then column-flipped on the dataset itself when
the detector is (live4d's `flip_cols`), which gives the canonical frames quantem's rotation refers
to; the rotation is live4d's calibrated one, in degrees, with no transpose.

The stages follow the quantem tutorials (quantem-tutorials, diffractive_imaging): PtychoLite on a
pixelated potential with a plateau scheduler; for several slices, a first run of identical slices
with a fixed potential baseline, then free slices; then optionally a PtychoLiteDIP refinement,
pretrained on the pixelated object, again with identical and then free slices.

Writes an h5 file with the projected potential of each stage, the raw object, the probe modes,
the losses, and the settings as attributes.
"""

import argparse
import json
import time

import h5py
import numpy as np

from quantem.core import config
from quantem.core.datastructures import Dataset4dstem
from quantem.diffractive_imaging import PtychoLiteDIP
from quantem.diffractive_imaging.dataset_models import PtychographyDatasetRaster
from quantem.diffractive_imaging.ptychography_lite import PtychoLite

ENERGY = 200e3
SEMIANGLE = 30.0


def load_frames(path: str, scan: int, crop=None, hot_pixels=(), flip_cols: bool = False
                ) -> np.ndarray:
    """The (scan, scan, H, W) frames, optionally cropped, with the hot pixels zeroed and the
    columns flipped."""
    frames = np.load(path, mmap_mode="r")
    frames = frames.reshape(scan, scan, *frames.shape[-2:])
    if crop:
        r0, r1, c0, c1 = crop
        frames = frames[r0:r1, c0:c1]
    frames = np.array(frames)
    hot = np.asarray(hot_pixels, dtype=int).reshape(-1, 2)
    frames[..., hot[:, 0], hot[:, 1]] = 0
    if flip_cols:
        frames = frames[..., ::-1]
    return np.ascontiguousarray(frames)


def dataset(frames: np.ndarray, step: float, mrad: float, rotation: float,
            transpose: bool = False) -> PtychographyDatasetRaster:
    dc = Dataset4dstem.from_array(frames.astype(np.float32), origin=(0, 0, 0, 0),
                                  sampling=(step, step, mrad, mrad),
                                  units=["A", "A", "mrad", "mrad"])
    pdset = PtychographyDatasetRaster.from_dataset4dstem(dc)
    pdset.preprocess(com_fit_function="constant", plot_rotation=False, plot_com=False,
                     probe_energy=ENERGY, force_com_rotation=rotation,
                     force_com_transpose=transpose)
    return pdset


def model(pdset, args, seed: int = 0) -> PtychoLite:
    polar = {"C10": args.c10, "C12": args.c12, "phi12": np.deg2rad(args.phi12)}
    extra = {}
    if args.slices > 1:
        extra = dict(slice_thicknesses=args.slice_thickness, middle_focus=args.middle_focus)
    return PtychoLite.from_dataset(
        dset=pdset, num_slices=args.slices, obj_type=args.obj_type, num_probes=args.probes,
        energy=ENERGY, semiangle_cutoff=SEMIANGLE, obj_padding_px=(args.padding,) * 2,
        device="cpu", polar_parameters=polar, rng=seed, verbose=False, **extra)


def constraints(potential: bool, identical: bool = False, baseline=None, positivity=None,
                tv_z: float = 0.0, surface_zero: float = 0.0, q_lowpass=None,
                clamp: bool = True) -> dict:
    obj = {}
    if potential and not clamp:
        obj["positivity"] = False
    if identical:
        obj["identical_slices"] = True
    if potential and baseline is not None:
        obj["fix_potential_baseline"] = True
        obj["fix_potential_baseline_factor"] = baseline
    if potential and positivity:
        obj["positivity_mode"] = positivity
    if tv_z:
        obj["tv_weight_z"] = tv_z
    if surface_zero:
        obj["surface_zero_weight"] = surface_zero
    if q_lowpass:
        obj["q_lowpass"] = q_lowpass
    return {"object": obj}


def staged(p, iters: int, identical_iters: int, common: dict, identical: dict, free: dict
           ) -> None:
    """`iters` iterations, the first `identical_iters` of them with identical slices."""
    k = min(identical_iters, iters) if p.obj_model.num_slices > 1 else 0
    if k:
        p.reconstruct(num_iters=k, reset=True, constraints=identical, **common)
    if iters > k:
        p.reconstruct(num_iters=iters - k, reset=k == 0, constraints=free, **common)


def projected(p, obj_type: str) -> np.ndarray:
    obj = np.asarray(p.obj_cropped)
    if obj_type == "potential":
        return obj.sum(0).astype(np.float32)
    return np.angle(obj).sum(0).astype(np.float32)


def reconstruct(frames: np.ndarray, args) -> tuple:
    """The final model, the projected image after each stage, and the losses."""
    pot = args.obj_type == "potential"
    p = model(dataset(frames, args.step, args.mrad, args.rotation), args, args.seed)
    staged(p, args.iters, args.identical_iters,
           dict(lr_obj=args.lr_obj, learn_probe=True, lr_probe=args.lr_probe,
                batch_size=args.batch, scheduler_type=args.scheduler, device="gpu",
                verbose=False),
           constraints(pot, True, args.identical_baseline, q_lowpass=args.q_lowpass,
                       clamp=not args.no_positivity),
           constraints(pot, False, args.fix_baseline, args.positivity, args.tv_z,
                       args.surface_zero, args.q_lowpass, clamp=not args.no_positivity))
    stages = {"pixelated": projected(p, args.obj_type)}
    losses = list(p.iter_losses)
    if args.dip_pretrain:
        p = PtychoLiteDIP.from_ptycholite(ptycholite=p, pretrain_iters=args.dip_pretrain,
                                          pretrain_object_lr=args.dip_pretrain_lr,
                                          device=config.get_device(), verbose=False)
        staged(p, args.dip_iters, args.dip_identical_iters,
               dict(lr_obj=args.dip_lr, lr_probe=args.dip_lr, batch_size=args.batch,
                    scheduler_type="plateau", verbose=False),
               constraints(pot, True, 1.0, q_lowpass=args.dip_q_lowpass),
               constraints(pot, False, 1.0, None, args.dip_tv_z, args.dip_surface_zero,
                           args.dip_q_lowpass))
        stages["dip"] = projected(p, args.obj_type)
        losses += list(p.iter_losses)
    return p, stages, losses


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--scan", type=int, required=True)
    ap.add_argument("--crop", type=int, nargs=4, default=None, metavar=("R0", "R1", "C0", "C1"),
                    help="reconstruct only these scan rows and columns")
    ap.add_argument("--step", type=float, required=True, help="scan step, Å")
    ap.add_argument("--mrad", type=float, required=True, help="detector sampling, mrad/px")
    ap.add_argument("--c10", type=float, required=True, help="Å, abTEM sign")
    ap.add_argument("--c12", type=float, default=0.0, help="Å")
    ap.add_argument("--phi12", type=float, default=0.0, help="degrees")
    ap.add_argument("--rotation", type=float, required=True, help="degrees (live4d's)")
    ap.add_argument("--flip-cols", action="store_true")
    ap.add_argument("--hot-pixels", type=int, nargs="*", default=[], metavar="Y X",
                    help="raw detector coordinates of hot pixels, as y x pairs")
    ap.add_argument("--obj-type", default="potential",
                    choices=["complex", "pure_phase", "potential"])
    ap.add_argument("--slices", type=int, default=1)
    ap.add_argument("--slice-thickness", type=float, default=20.0, help="Å")
    ap.add_argument("--middle-focus", action="store_true")
    ap.add_argument("--probes", type=int, default=2)
    ap.add_argument("--padding", type=int, default=32)
    ap.add_argument("--lr-obj", type=float, default=1e-4)
    ap.add_argument("--lr-probe", type=float, default=1e-3)
    ap.add_argument("--batch", type=int, default=512)
    ap.add_argument("--scheduler", default="plateau", choices=["plateau", "exp", "none"])
    ap.add_argument("--iters", type=int, default=50)
    ap.add_argument("--identical-iters", type=int, default=0,
                    help="first iterations with identical slices (several slices only)")
    ap.add_argument("--identical-baseline", type=float, default=0.75)
    ap.add_argument("--fix-baseline", type=float, default=None,
                    help="fix_potential_baseline_factor of the free-slice iterations")
    ap.add_argument("--positivity", default=None, choices=["clamp", "shrink"])
    ap.add_argument("--no-positivity", action="store_true",
                    help="no non-negativity of the potential (quantem clamps it by default)")
    ap.add_argument("--tv-z", type=float, default=0.0)
    ap.add_argument("--surface-zero", type=float, default=0.0)
    ap.add_argument("--q-lowpass", type=float, default=None, help="object low-pass, 1/Å")
    ap.add_argument("--dip-pretrain", type=int, default=0, help="0: no DIP stage")
    ap.add_argument("--dip-pretrain-lr", type=float, default=5e-3)
    ap.add_argument("--dip-lr", type=float, default=1e-3)
    ap.add_argument("--dip-iters", type=int, default=20)
    ap.add_argument("--dip-identical-iters", type=int, default=0)
    ap.add_argument("--dip-tv-z", type=float, default=0.0)
    ap.add_argument("--dip-surface-zero", type=float, default=0.0)
    ap.add_argument("--dip-q-lowpass", type=float, default=None)
    ap.add_argument("--seed", type=int, default=0)
    return ap


def main() -> None:
    ap = parser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    config.set_device(0)              # CUDA_VISIBLE_DEVICES picks the GPU

    frames = load_frames(args.frames, args.scan, args.crop, args.hot_pixels, args.flip_cols)
    t0 = time.time()
    p, stages, losses = reconstruct(frames, args)
    print(f"{', '.join(stages)}: loss {losses[-1]:.6g}, {time.time() - t0:.0f} s", flush=True)

    with h5py.File(args.out, "w") as f:
        for name, img in stages.items():
            f.create_dataset(f"image_{name}", data=img, compression="gzip")
        obj = np.asarray(p.obj_cropped)
        f.create_dataset("obj", data=obj.astype(np.complex64 if np.iscomplexobj(obj)
                                                 else np.float32), compression="gzip")
        f.create_dataset("probe", data=np.asarray(p.probe).astype(np.complex64))
        f.create_dataset("sampling", data=np.asarray(p.sampling))
        f.create_dataset("iter_losses", data=np.asarray(losses))
        f.attrs.update(settings=json.dumps(vars(args)), runtime_s=round(time.time() - t0, 1))
    print(f"wrote {args.out}", flush=True)


if __name__ == "__main__":
    main()
