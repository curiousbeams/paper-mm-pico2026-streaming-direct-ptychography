"""Through-focus (C10) sweep of one recording with parallax (phase-flipped) and OBF.

    python3 -P sweep_c10.py --plan plan.json --session SID --rec RID --data-root DATA \
        --geometry GEOM.json --out OUT --device cuda [--c10 START STOP STEP] [--skip-zero]

The frames are replayed once through live4d's offline path (ParallaxRuntime + offline.replay,
accumulate latest, OBF on, finite: OBF finished at END), at the geometry in GEOM.json. Then C10
is retuned to each grid value as the viewer does: ParallaxAlgorithm.retune -> set_geometry
re-renders every frame held for parallax, and ObfTracker.finalize rebuilds OBF's weights for the
new geometry and covers every frame held (the image reconstruct_once gives). Everything but C10
stays at GEOM.json's values.

Writes OUT/: c10.npy, phase_flipped.npy and obf.npy (stacks over C10, float32, float16 above
1024^2 pixels), metrics.json (spectral metrics per band and channel, common.spectral_metrics),
config.yaml (the replay's YAML) and base/ (the replay's own saved images at GEOM's C10).
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import bands, spectral_metrics, write_yaml  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", type=Path, required=True)
    ap.add_argument("--session", required=True)
    ap.add_argument("--rec", required=True)
    ap.add_argument("--data-root", type=Path, required=True)
    ap.add_argument("--geometry", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--c10", type=float, nargs=3, required=True, metavar=("START", "STOP", "STEP"))
    ap.add_argument("--skip-zero", action="store_true", help="leave C10 = 0 out of the grid")
    ap.add_argument("--obf-once", action="store_true",
                    help="OBF by reconstruct_once in chunks (obf_once.py) instead of the tracker's "
                         "finalize: for stores whose finish does not fit the GPU")
    args = ap.parse_args()

    from live4d.config import load_config
    from live4d.parallax.offline import replay
    from live4d.parallax.runtime import ParallaxRuntime

    rec = json.loads(args.plan.read_text())["sessions"][args.session]["recordings"][args.rec]
    geom = json.loads(args.geometry.read_text())
    u = rec["upsampling_live"]
    args.out.mkdir(parents=True, exist_ok=True)
    cfg_path = write_yaml(args.out / "config.yaml", rec, geom, u, str(args.out / "base"),
                          compute_obf=not args.obf_once)
    if args.obf_once:
        from obf_once import obf_image
    start, stop, step = args.c10
    grid = np.round(np.arange(start, stop + step / 2, step), 6)
    if args.skip_zero:
        grid = grid[np.abs(grid) > 1e-9]
    np.save(args.out / "c10.npy", grid)

    t0 = time.perf_counter()
    runtime = ParallaxRuntime(load_config(cfg_path), device=args.device)
    runtime.open()
    replay(runtime, args.data_root / rec["file"])
    acc, alg, rargs = runtime.acc, runtime.algorithm, runtime.args
    print(f"[sweep] replayed {rec['frames']} frames in {time.perf_counter() - t0:.1f} s", flush=True)

    ref = acc.images()["phase_flipped"]
    shape = ref.shape
    dtype = np.float16 if shape[0] * shape[1] > 1024 ** 2 else np.float32
    stacks = {c: np.lib.format.open_memmap(args.out / f"{c}.npy", mode="w+", dtype=dtype,
                                           shape=(len(grid), *shape))
              for c in ("phase_flipped", "obf")}
    out_step = rec["base"]["scan_sampling"] / u
    band_defs = bands(args.session, rec)
    metrics = {"recording": args.rec, "session": args.session, "geometry": geom, "upsampling": u,
               "out_step_A": out_step, "bands_per_A": band_defs, "c10": grid.tolist(),
               "phase_flipped": [], "obf": [], "obf_s": [], "note": []}
    for i, c in enumerate(grid):
        t = time.perf_counter()
        note = alg.retune(acc, rargs, {"c10": float(c)})
        pf = acc.images()["phase_flipped"]
        if args.obf_once:
            obf = obf_image(acc)
        else:
            obf = acc.obf.finalize(timeout_s=1800.0)
            if obf is None or acc.obf.coverage < 1.0:
                raise RuntimeError(f"OBF incomplete at C10 {c}: coverage {acc.obf.coverage}")
        dt = time.perf_counter() - t
        stacks["phase_flipped"][i] = pf
        stacks["obf"][i] = obf
        for name, img in (("phase_flipped", pf), ("obf", obf)):
            metrics[name].append(spectral_metrics(img, out_step, rec["base"]["scan_sampling"], band_defs))
        metrics["obf_s"].append(round(dt, 2))
        metrics["note"].append(note)
        print(f"[sweep] C10 {c:8.1f} Å  {dt:5.1f} s  pf lattice prom {metrics['phase_flipped'][-1]['lattice']['prominence']:.3g}"
              f"  obf lattice prom {metrics['obf'][-1]['lattice']['prominence']:.3g}", flush=True)
    for s in stacks.values():
        s.flush()
    metrics["total_s"] = round(time.perf_counter() - t0, 1)
    (args.out / "metrics.json").write_text(json.dumps(metrics, indent=1) + "\n")
    if not args.obf_once:
        runtime.saved_obf = runtime._obf_stamp()     # keep base/ as the replay saved it
    runtime.close()
    print(f"[sweep] done in {metrics['total_s']} s -> {args.out}", flush=True)


if __name__ == "__main__":
    main()
