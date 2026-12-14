"""live4d's own parallax and OBF through focus on a synthetic scan (synth_sto.py), with the trotter
estimate beside: validates the sign and frame conventions of the synthetic data and of trotters.py
against the engine, and shows what the lattice metrics do on a thin crystal of known C10.

    python -P validate_synth.py SYNTH.npy OUT_PREFIX [--upsampling U] [--device cpu]

Writes OUT_PREFIX.json (peaks of the lattice-band power and prominence for parallax and OBF) and
OUT_PREFIX.png (the curves).
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import spectral_metrics, write_yaml  # noqa: E402
from trotters import peak  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("synth", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--upsampling", type=int, default=2)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--c10", type=float, nargs=3, default=(-400, 100, 10))
    a = ap.parse_args()
    t = json.loads(a.synth.with_suffix(".json").read_text())
    rec = {"scan": t["scan"], "base": {"energy": 200000, "semiangle": t["semiangle"],
                                       "angular_sampling": t["angular_sampling"],
                                       "scan_sampling": t["step"], "flip_cols": t["flip_cols"]}}
    geom = {"c10": t["c10"], "rotation": t["rotation"], "center": t["center"], "c12": 0.0, "phi12": 0.0}
    from live4d.config import load_config
    from live4d.parallax.offline import replay
    from live4d.parallax.runtime import ParallaxRuntime
    cfg = write_yaml(a.out.with_suffix(".yaml"), rec, geom, a.upsampling, str(a.out) + "_base")
    rt = ParallaxRuntime(load_config(cfg), device=a.device)
    rt.open()
    replay(rt, a.synth)
    grid = np.arange(a.c10[0], a.c10[1] + a.c10[2] / 2, a.c10[2])
    grid = grid[np.abs(grid) > 1e-9]
    step = t["step"]
    lattice = (0.30, min(1.10, 0.95 * 0.5 * a.upsampling / step))
    bands = {"lattice": lattice}
    m = {"phase_flipped": [], "obf": []}
    for c in grid:
        rt.algorithm.retune(rt.acc, rt.args, {"c10": float(c)})
        imgs = {"phase_flipped": rt.acc.images()["phase_flipped"], "obf": rt.acc.obf.finalize(600.0)}
        for ch, img in imgs.items():
            m[ch].append(spectral_metrics(img, step / a.upsampling, step, bands)["lattice"])
    rt.saved_obf = rt._obf_stamp()
    rt.close()
    res = {"truth_c10": t["c10"], "upsampling": a.upsampling, "band": lattice, "c10": grid.tolist(),
           "peaks": {ch: {k: peak(grid, np.array([v[k] for v in m[ch]])) for k in ("power", "prominence")}
                     for ch in m}, "metrics": m}
    a.out.with_suffix(".json").write_text(json.dumps(res) + "\n")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.2))
    for j, k in enumerate(("power", "prominence")):
        for ch, (lab, col) in {"phase_flipped": ("parallax", "#2a78d6"), "obf": ("OBF", "#eb6834")}.items():
            y = np.array([v[k] for v in m[ch]])
            axs[j].plot(grid, y / y.max(), color=col, lw=1.6, label=f"{lab} (peak {res['peaks'][ch][k]:.0f} Å)")
        axs[j].axvline(t["c10"], color="#52514e", ls="--", lw=0.9)
        axs[j].set_title(f"lattice-band {k}, synthetic C10 {t['c10']:.0f} Å (×{a.upsampling})", fontsize=8.5)
        axs[j].set_xlabel("C10 (Å)"), axs[j].legend(fontsize=7, frameon=False)
    fig.tight_layout()
    fig.savefig(a.out.with_suffix(".png"), dpi=120)
    print(json.dumps(res["peaks"]))


if __name__ == "__main__":
    main()
