"""C10 from the double-overlap ("trotter") phases at a crystal's Bragg frequencies.

    python -P trotters.py SOURCE --scan N N --scan-sampling S --angular-sampling A \
        --rotation DEG --center ROW COL [--flip-cols] --energy EV --semiangle MRAD --out PREFIX

For a Bragg frequency Q of the scan (1/Å), each bright-field pixel K (live4d's own pixels and
scan-frame frequencies: the engine's preprocess_geometry mapping, asserted below) gives
G(K, Q) = sum_r V(r, K) exp(-2 pi i Q.r), V = I / <I>_r - 1. In the weak-phase limit G lives
where the disks at 0 and -/+Q overlap, and its phase there is chi(K) - chi(K +/- Q) plus a
constant: for quadratic chi, linear in K with gradient -2 pi lambda C10 Q (the parallax shift
s_K = lambda C10 K seen at frequency Q). live4d's parallax image at Q is
sum_K G(K, Q) exp(-2 pi i lambda C10' Q.K) (the engine deposits at r + s_K), so

    coherence_R(C10') = |sum_{K in R} G(K, Q) exp(-2 pi i lambda C10' Q.K)| / sum_{K in R} |G(K, Q)|

peaks at the C10 of region R. Estimated separately for each lune (K with only one of K +/- Q
inside the aperture: a single term, so no interference between the two sidebands), for the
triple-overlap region, and for the whole disk (what the parallax lattice power sees). Q and -Q
carry the same information (G(K, -Q) = G(K, Q)*), so one of each pair is used.

Writes PREFIX.json (Q vectors and their spacings, per-region estimates and curves) and PREFIX.png.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np


def bf_pixels(det_shape, energy, angular_sampling, rotation_deg, center, flip_cols, semiangle):
    """(flat detector indices, (M, 2) scan-frame K in 1/Å (row, col), wavelength): the engine's
    bright-field pixels and frequencies, checked against preprocess_geometry."""
    from live4d.algorithms.parallax.engine import (_electron_wavelength, _spatial_frequencies,
                                                    preprocess_geometry)
    lam = _electron_wavelength(energy)
    rs = angular_sampling / lam / 1e3
    gpts = tuple(int(v) for v in det_shape)
    sampling = (1.0 / rs / gpts[0], 1.0 / rs / gpts[1])
    kxa, kya = _spatial_frequencies(gpts, sampling, math.radians(rotation_deg))
    bf = np.hypot(kxa, kya) * lam * 1e3 <= semiangle
    ii, jj = np.where(bf)
    off_i = ((ii + gpts[0] // 2) % gpts[0]) - gpts[0] // 2
    off_j = ((jj + gpts[1] // 2) % gpts[1]) - gpts[1] // 2
    ci, cj = int(round(center[0])), int(round(center[1]))
    di, dj = ci + off_i, (cj - off_j if flip_cols else cj + off_j)
    ok = (di >= 0) & (di < gpts[0]) & (dj >= 0) & (dj < gpts[1])
    flat = (di * gpts[1] + dj)[ok].astype(np.int64)
    K = np.stack((kxa[ii, jj], kya[ii, jj]), axis=1)[ok]
    geo = preprocess_geometry(det_shape=gpts, scan_shape=(8, 8), scan_sampling=(1.0, 1.0),
                              energy=energy, semiangle_cutoff=semiangle,
                              angular_sampling=(angular_sampling, angular_sampling),
                              aberration_coefs={"C10": -300.0}, rotation_angle=math.radians(rotation_deg),
                              upsampling_factor=1, probe_center=tuple(center), flip_cols=flip_cols)
    assert np.array_equal(geo.bf_flat_inds, flat), "bright-field pixels differ from the engine's"
    assert np.array_equal(geo.shifts, np.round(lam * -300.0 * K).astype(np.int32)), "K differs from the engine's"
    return flat, K, lam


def batches(source: Path, every: int = 1):
    """(ids, frames (B, H, W)) from a .dstream (live4d's decoder) or a (N, H, W) .npy."""
    if source.suffix == ".npy":
        data = np.load(source, mmap_mode="r")
        data = data.reshape(-1, *data.shape[-2:])
        for s in range(0, len(data), 4096):
            idx = np.arange(s, min(s + 4096, len(data)))
            yield idx, np.asarray(data[idx])
        return
    from live4d.parallax.ingest.codec import decode_message
    from live4d.parallax.ingest.dstream import iter_records
    ids, frames = [], []
    for raw in iter_records(source):
        kind, image_id, frame = decode_message(raw)
        if kind == "image":
            ids.append(image_id)
            frames.append(frame)
            if len(ids) == 4096:
                yield np.asarray(ids), np.stack(frames)
                ids, frames = [], []
    if ids:
        yield np.asarray(ids), np.stack(frames)


def first_pass(source, flat, K, scan, group_px=3, dk=None):
    """Mean of each bright-field pixel, and the vBF images of small square groups of them (about
    `group_px` detector pixels on a side): (M,), (n_groups, ny, nx). A disk-integrated vBF image of
    a thin phase object has little first-order lattice contrast (the phase transfer is odd across
    the disk); each group's image has it in full."""
    ny, nx = scan
    cell = group_px * dk
    key = np.floor(K / cell).astype(np.int64)
    _, gid = np.unique(key[:, 0] * 100003 + key[:, 1], return_inverse=True)
    ng = int(gid.max()) + 1
    onehot = np.zeros((len(flat), ng), np.float32)
    onehot[np.arange(len(flat)), gid] = 1.0
    total = np.zeros(len(flat))
    groups = np.zeros((ny * nx, ng), np.float32)
    n = 0
    for ids, fr in batches(source):
        v = fr.reshape(len(fr), -1)[:, flat].astype(np.float32)
        total += v.sum(0, dtype=np.float64)
        groups[ids % (ny * nx)] = v @ onehot
        n += len(ids)
    return total / n, groups.T.reshape(ng, ny, nx)


def _local_max_peaks(F, mask, k):
    """Indices of the k largest 3x3 local maxima of F inside mask (numpy only)."""
    Fp = np.pad(F, 1, mode="wrap")
    c = Fp[1:-1, 1:-1]
    lm = np.ones_like(c, dtype=bool)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy or dx:
                lm &= c >= Fp[1 + dy:Fp.shape[0] - 1 + dy, 1 + dx:Fp.shape[1] - 1 + dx]
    cand = np.flatnonzero((lm & mask).ravel())
    order = np.argsort(F.ravel()[cand])[::-1]
    return np.unravel_index(cand[order[:k]], F.shape)


def find_bragg(groups, step, n_pairs=4, qmin=0.15, qmax=None):
    """The `n_pairs` strongest peaks (one of each +/- pair) of the summed power spectra of the
    group vBF images, each refined to the maximum of the summed |DFT|^2 on a fine local grid:
    (n, 2) Q in 1/Å, (row, col). qmax defaults to 0.9x the scan's Nyquist frequency, so that a
    reflection just beyond it cannot enter as its alias."""
    ng, ny, nx = groups.shape
    qmax = qmax or 0.9 * 0.5 / step
    w = np.outer(np.hanning(ny), np.hanning(nx)).astype(np.float32)
    imgs = (groups - groups.mean((1, 2), keepdims=True)) * w
    pad = 2
    P = np.zeros((pad * ny, pad * nx))
    for s in range(0, ng, 32):
        P += (np.abs(np.fft.fft2(imgs[s:s + 32], s=(pad * ny, pad * nx))) ** 2).sum(0)
    fy = np.fft.fftfreq(pad * ny, step)
    fx = np.fft.fftfreq(pad * nx, step)
    q = np.hypot(fy[:, None], fx[None, :])
    iy, ix = _local_max_peaks(P, (q > qmin) & (q < qmax), 4 * n_pairs)
    picks = []
    for a, b in zip(iy, ix):
        Q = np.array([fy[a], fx[b]])
        if all(np.hypot(*(Q + Pk)) > 0.02 and np.hypot(*(Q - Pk)) > 0.02 for Pk in picks):
            picks.append(Q)
        if len(picks) == n_pairs:
            break
    yy, xx = np.indices((ny, nx))
    r = np.stack((yy.ravel() * step, xx.ravel() * step), 1)
    V = imgs.reshape(ng, -1).astype(np.complex64)
    out = []
    for Q in picks:                                   # refine on the summed |DFT|^2 near the peak
        d = 1.0 / (pad * ny * step)
        best = Q
        for scale in (1.0, 0.25, 0.0625):
            grid = np.array([best + np.array([a, b]) * d * scale
                             for a in np.linspace(-1, 1, 9) for b in np.linspace(-1, 1, 9)])
            E = np.exp(-2j * np.pi * (r @ grid.T)).astype(np.complex64)     # (npos, ngrid)
            vals = (np.abs(V @ E) ** 2).sum(0)
            best = grid[int(np.argmax(vals))]
        if best[0] < 0 or (best[0] == 0 and best[1] < 0):
            best = -best                              # a canonical half-plane for each pair
        out.append(best)
    return np.array(out)


def accumulate_G(source, flat, mean, scan, step, Qs):
    """G(K, Q) for every Q: (nQ, M) complex128."""
    ny, nx = scan
    G = np.zeros((len(Qs), len(flat)), np.complex128)
    safe = np.where(mean > 0, mean, 1.0)
    for ids, fr in batches(source):
        pos = ids % (ny * nx)
        r = np.stack(((pos // nx) * step, (pos % nx) * step), 1)
        E = np.exp(-2j * np.pi * (r @ Qs.T))                       # (B, nQ)
        V = fr.reshape(len(fr), -1)[:, flat].astype(np.float64) / safe - 1.0
        G += E.T @ V
    return G


def regions(K, Q, R, margin):
    """Masks of the two lunes and the triple overlap for Q (K and Q in 1/Å)."""
    inner = np.hypot(*K.T) <= R - margin
    plus = np.hypot(*(K + Q).T) <= R - margin             # K + Q inside the aperture
    minus = np.hypot(*(K - Q).T) <= R - margin
    out_p = np.hypot(*(K + Q).T) > R + margin
    out_m = np.hypot(*(K - Q).T) > R + margin
    return {"lune_plus": inner & plus & out_m, "lune_minus": inner & minus & out_p,
            "triple": inner & plus & minus, "disk": inner}


def coherence(Gq, K, Q, lam, c10_grid):
    ph = -2j * np.pi * lam * np.outer(c10_grid, K @ Q)            # (nC, M)
    return np.abs(np.exp(ph) @ Gq) / np.abs(Gq).sum()


def peak(c, y):
    k = int(np.argmax(y))
    if 0 < k < len(y) - 1 and (y[k - 1] - 2 * y[k] + y[k + 1]) < 0:
        return float(c[k] + 0.5 * (y[k - 1] - y[k + 1]) / (y[k - 1] - 2 * y[k] + y[k + 1]) * (c[1] - c[0]))
    return float(c[k])


def analyse(source, scan, step, angular_sampling, rotation, center, flip_cols, energy, semiangle,
            c10_grid, n_pairs=4, margin_px=1.0):
    det_shape = next(batches(source))[1].shape[1:]
    flat, K, lam = bf_pixels(det_shape, energy, angular_sampling, rotation, center, flip_cols, semiangle)
    dk = angular_sampling / lam / 1e3
    group_px = 3 * max(1, round(1.006 / angular_sampling))        # ~0.12 1/Å per group either binning
    mean, groups = first_pass(source, flat, K, scan, group_px=group_px, dk=dk)
    vbf = groups.sum(0)
    Qs = find_bragg(groups, step, n_pairs)
    del groups
    G = accumulate_G(source, flat, mean, scan, step, Qs)
    R = semiangle / lam / 1e3
    margin = margin_px * angular_sampling / lam / 1e3
    res = {"wavelength_A": lam, "R_per_A": R, "Q": Qs.tolist(), "spacing_A": (1 / np.hypot(*Qs.T)).tolist(),
           "c10_grid": [float(c10_grid[0]), float(c10_grid[-1]), float(c10_grid[1] - c10_grid[0])],
           "per_Q": []}
    for q, Q in enumerate(Qs):
        entry = {"Q": Q.tolist(), "d_A": float(1 / np.hypot(*Q)), "regions": {}}
        for name, m in regions(K, Q, R, margin).items():
            if m.sum() < 20:
                continue
            y = coherence(G[q, m], K[m], Q, lam, c10_grid)
            entry["regions"][name] = {"n_px": int(m.sum()), "c10": peak(c10_grid, y),
                                      "peak_coherence": float(y.max()), "curve": y.astype(np.float32).tolist()}
        res["per_Q"].append(entry)
    lunes = [e["regions"][n]["c10"] for e in res["per_Q"] for n in ("lune_plus", "lune_minus") if n in e["regions"]]
    res["lunes_c10"] = lunes
    res["lunes_mean"], res["lunes_std"] = float(np.mean(lunes)), float(np.std(lunes))
    return res, G, K, Qs, vbf


def plot(res, G, K, Qs, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    c0, c1, dc = res["c10_grid"]
    c = np.arange(c0, c1 + dc / 2, dc)
    n = len(Qs)
    fig, axs = plt.subplots(3, n, figsize=(3.2 * n, 9.4), squeeze=False)
    colors = {"lune_plus": "#2a78d6", "lune_minus": "#eb6834", "triple": "#1baf7a", "disk": "#52514e"}
    for q in range(n):
        e = res["per_Q"][q]
        a = axs[0, q]
        a.scatter(K[:, 1], K[:, 0], c=np.abs(G[q]), s=4, cmap="gray")
        a.set_title(f"|G(K,Q)|, d = {e['d_A']:.3f} Å", fontsize=8)
        a.set_aspect("equal"), a.invert_yaxis(), a.set_xticks([]), a.set_yticks([])
        lam = res["wavelength_A"]
        best = e["regions"].get("lune_plus", e["regions"].get("disk"))["c10"]
        dem = G[q] * np.exp(-2j * np.pi * lam * best * (K @ Qs[q]))
        a = axs[1, q]
        a.scatter(K[:, 1], K[:, 0], c=np.angle(dem), s=4, cmap="twilight", vmin=-np.pi, vmax=np.pi)
        a.set_title(f"phase after removing C10 {best:.0f} Å", fontsize=8)
        a.set_aspect("equal"), a.invert_yaxis(), a.set_xticks([]), a.set_yticks([])
        a = axs[2, q]
        for name, reg in e["regions"].items():
            a.plot(c, reg["curve"], color=colors[name], lw=1.5, label=f"{name} {reg['c10']:.0f} Å")
        a.set_xlabel("C10 (Å)", fontsize=8), a.legend(fontsize=6.5, frameon=False)
        for sp in ("top", "right"):
            a.spines[sp].set_visible(False)
    fig.suptitle(f"trotter coherence: lunes {res['lunes_mean']:.1f} ± {res['lunes_std']:.1f} Å "
                 f"({len(res['lunes_c10'])} lunes)", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("--scan", type=int, nargs=2, required=True)
    ap.add_argument("--scan-sampling", type=float, required=True)
    ap.add_argument("--angular-sampling", type=float, required=True)
    ap.add_argument("--rotation", type=float, required=True)
    ap.add_argument("--center", type=float, nargs=2, required=True)
    ap.add_argument("--flip-cols", action="store_true")
    ap.add_argument("--energy", type=float, default=200000)
    ap.add_argument("--semiangle", type=float, default=30)
    ap.add_argument("--c10", type=float, nargs=3, default=(-800, 400, 1))
    ap.add_argument("--pairs", type=int, default=4)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    grid = np.arange(a.c10[0], a.c10[1] + a.c10[2] / 2, a.c10[2])
    res, G, K, Qs, vbf = analyse(a.source, tuple(a.scan), a.scan_sampling, a.angular_sampling, a.rotation,
                                 a.center, a.flip_cols, a.energy, a.semiangle, grid, a.pairs)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.with_suffix(".json").write_text(json.dumps(res) + "\n")
    np.save(a.out.with_suffix(".G.npy"), G)
    plot(res, G, K, Qs, a.out.with_suffix(".png"))
    for e in res["per_Q"]:
        print(f"d {e['d_A']:.3f} Å: " + ", ".join(f"{n} {r['c10']:.1f} Å ({r['peak_coherence']:.2f}, {r['n_px']} px)"
                                                for n, r in e["regions"].items()))
    print(f"lunes: {res['lunes_mean']:.1f} ± {res['lunes_std']:.1f} Å over {len(res['lunes_c10'])}")


if __name__ == "__main__":
    main()
