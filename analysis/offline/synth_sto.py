"""A synthetic 4D-STEM scan of a thin SrTiO3 [001] phase grating at a known C10, on live4d's
detector convention, for validating the C10 estimators.

    python -P synth_sto.py OUT.npy --c10 -150 --scan 96 --step 0.98793 [--dose 16000] [--seed 0]

Exact for a periodic thin object: with t(r) = sum_g T_g exp(2 pi i g.r) and the probe
A(K) = aperture(|K| <= alpha/lambda) exp(-i chi(K)), chi = pi lambda C10 |K|^2 (abTEM's sign: C10 < 0
under-focus), the intensity at detector frequency K for the probe at r0 is
|sum_g T_g A(K - g) exp(2 pi i g.r0)|^2. Detector pixel (i, j) of the raw frame sits at
K = R(rotation) . (i - ci, +/-(j - cj)) . dk (the column offset mirrored with flip_cols), as live4d's
preprocess_geometry maps bright-field pixels. Counts: Poisson about `dose` per frame.
Writes OUT.npy ((N*N, H, W) uint16, raster order) and OUT.json (the truth).
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np

LAM = 0.0250793     # Å, 200 keV (relativistic)


def potential_coefficients(a=3.905, n=64, sigma_A=0.35, phase_max=0.6, hmax=12):
    """T_hk of t = exp(i V), V a sum of Gaussian columns on the [001] projected perovskite cell:
    Sr (0, 0), Ti-O (1/2, 1/2), O (1/2, 0) and (0, 1/2), weights 1, 0.8, 0.3, 0.3."""
    y, x = (np.indices((n, n)) + 0.5) / n * a
    V = np.zeros((n, n))
    for (fy, fx), w in (((0, 0), 1.0), ((0.5, 0.5), 0.8), ((0.5, 0.0), 0.3), ((0.0, 0.5), 0.3)):
        for sy in (-1, 0, 1):
            for sx in (-1, 0, 1):
                V += w * np.exp(-((y - (fy + sy) * a) ** 2 + (x - (fx + sx) * a) ** 2) / (2 * sigma_A ** 2))
    V *= phase_max / V.max()
    T = np.fft.fft2(np.exp(1j * V)) / n ** 2
    hk = [(h, k) for h in range(-hmax, hmax + 1) for k in range(-hmax, hmax + 1)]
    return hk, np.array([T[h % n, k % n] for h, k in hk])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--c10", type=float, required=True)
    ap.add_argument("--scan", type=int, default=96)
    ap.add_argument("--step", type=float, default=0.98793)
    ap.add_argument("--det", type=int, default=96)
    ap.add_argument("--angular-sampling", type=float, default=1.006)
    ap.add_argument("--semiangle", type=float, default=30.0)
    ap.add_argument("--rotation", type=float, default=4.76)
    ap.add_argument("--no-flip", action="store_true")
    ap.add_argument("--center", type=float, nargs=2, default=(48.0, 48.0))
    ap.add_argument("--lattice-angle", type=float, default=0.9, help="deg, lattice vs scan rows")
    ap.add_argument("--dose", type=float, default=16000.0)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    flip = not a.no_flip
    rs = a.angular_sampling / LAM / 1e3
    R = a.semiangle / LAM / 1e3
    # detector pixel -> scan-frame K (row, col)
    ii, jj = np.indices((a.det, a.det))
    oi = ii - round(a.center[0])
    oj = (round(a.center[1]) - jj) if flip else (jj - round(a.center[1]))
    kx, ky = oi * rs, oj * rs
    t = math.radians(a.rotation)
    K = np.stack((math.cos(t) * kx - math.sin(t) * ky, math.sin(t) * kx + math.cos(t) * ky), -1).reshape(-1, 2)
    # reciprocal lattice in the scan frame
    hk, T = potential_coefficients()
    b = math.radians(a.lattice_angle)
    b1 = np.array([math.cos(b), math.sin(b)]) / 3.905
    b2 = np.array([-math.sin(b), math.cos(b)]) / 3.905
    g = np.array([h * b1 + k * b2 for h, k in hk])
    keep = np.hypot(*g.T) <= 2 * R + 4 * rs
    g, T = g[keep], T[keep]
    # M[K, g] = T_g A(K - g)
    D = K[:, None, :] - g[None, :, :]
    d2 = (D ** 2).sum(-1)
    M = (T[None, :] * (d2 <= R ** 2) * np.exp(-1j * math.pi * LAM * a.c10 * d2)).astype(np.complex64)
    yy, xx = np.indices((a.scan, a.scan))
    r0 = np.stack((yy.ravel() * a.step, xx.ravel() * a.step), 1)
    rng = np.random.default_rng(a.seed)
    frames = np.empty((a.scan * a.scan, a.det, a.det), np.uint16)
    scale = None
    for s in range(0, len(r0), 2048):
        P = np.exp(2j * np.pi * (g @ r0[s:s + 2048].T)).astype(np.complex64)     # (ng, B)
        I = np.abs(M @ P) ** 2                                                   # (nK, B)
        if scale is None:
            scale = a.dose / I.sum(0).mean()
        frames[s:s + 2048] = np.minimum(rng.poisson(I.T * scale), 65534).reshape(-1, a.det, a.det)
    np.save(a.out, frames)
    truth = {k: v for k, v in vars(a).items() if k != "out"}
    truth.update(flip_cols=flip, n_g=int(len(g)), mean_counts=float(frames.reshape(len(frames), -1).sum(1).mean()))
    a.out.with_suffix(".json").write_text(json.dumps(truth, indent=1) + "\n")
    print(f"{a.out}: {frames.shape}, {len(g)} reflections, mean counts {truth['mean_counts']:.0f}")


if __name__ == "__main__":
    main()
