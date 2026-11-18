"""Sweep iterative ptychography settings on a small crop of a recording.

    python ptycho_sweep.py --frames r10.npy --scan 512 --crop 115 243 195 323 \
        --step 1.976 --mrad 0.503 --c10 -179.5 --c12 4.0 --phi12 22.0 --rotation 4.71 \
        --flip-cols --hot-pixels 123 180 123 181 150 177 \
        --grid '{"lr_obj": [1e-4, 1e-3], "c10": [-179.5, -256.7]}' --out sweep.npz

Takes every iterative_ptycho.py setting as the base, and runs every combination of the values in
`--grid` (keys are the settings' attribute names). Writes the projected image of each stage of
each run, its losses, its runtime, and its settings to one npz.
"""

import argparse
import itertools
import json
import time

import numpy as np
import torch
from quantem.core import config

import iterative_ptycho as ip


def main() -> None:
    ap = ip.parser()
    ap.add_argument("--grid", required=True, help="JSON: setting name -> list of values")
    ap.add_argument("--out", required=True)
    base = ap.parse_args()
    grid = json.loads(base.grid)
    config.set_device(0)

    frames = ip.load_frames(base.frames, base.scan, base.crop, base.hot_pixels, base.flip_cols)
    results = {}
    runs = []
    for values in itertools.product(*grid.values()):
        args = argparse.Namespace(**{**vars(base), **dict(zip(grid, values))})
        label = ",".join(f"{k}={v}" for k, v in zip(grid, values))
        t0 = time.time()
        try:
            p, stages, losses = ip.reconstruct(frames, args)
        except Exception as err:      # one failed setting should not end the sweep
            print(f"{label}: failed, {err!r}", flush=True)
            continue
        runtime = time.time() - t0
        print(f"{label}: loss {losses[-1]:.6g}, {runtime:.0f} s", flush=True)
        i = len(runs)
        for name, img in stages.items():
            results[f"{i}_{name}"] = img
        results[f"{i}_losses"] = np.asarray(losses)
        results[f"{i}_sampling"] = np.asarray(p.sampling)
        runs.append(dict(label=label, runtime_s=round(runtime, 1),
                         settings={k: v for k, v in vars(args).items() if k != "grid"}))
        del p
        torch.cuda.empty_cache()
        np.savez(base.out, runs=json.dumps(runs), **results)
    print(f"wrote {base.out}", flush=True)


if __name__ == "__main__":
    main()
