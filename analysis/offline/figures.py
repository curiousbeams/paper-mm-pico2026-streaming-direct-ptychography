"""Review figures of the offline reconstructions -> offline/figures/.

    python -P figures.py SESSIONS_ROOT

  sets_<session>_<id>.png    parallax (phase-flipped) and OBF at every parameter set (pre, post,
                             readout, calibrated...) at the live upsampling, each with its power
                             spectrum
  overview_<session>.png     every recording: pre-tuning and calibrated, parallax and OBF
  upsampling_<session>_<id>.png  the calibrated set at x1/2/4/8, a crop where the lattice is strongest

Images are shown as reconstructed (no display filter), contrast from the 0.5-99.5 percentiles.
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

root = Path(sys.argv[1])
off = root / "offline"
plan = json.loads((off / "plan.json").read_text())
calj = off / "calibrated.json"
cal = json.loads(calj.read_text())["sessions"] if calj.exists() else {}
FIG = off / "figures"
FIG.mkdir(exist_ok=True)
INK, MUTED = "#0b0b0b", "#52514e"
plt.rcParams.update({"font.size": 8, "axes.titlesize": 8, "axes.titlecolor": INK,
                     "figure.facecolor": "#fcfcfb"})
CH = (("phase_flipped", "parallax"), ("obf", "OBF"))


def load(sid, rid, name, u, ch):
    f = off / sid / "recon" / rid / f"{name}_U{u}" / f"parallax_{ch}.npy"
    return np.load(f).astype(np.float64) if f.exists() else None


def show(ax, img, title, step_A):
    ax.set_xticks([]), ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_title(title, fontsize=7.5)
    if img is None:
        ax.text(0.5, 0.5, "missing", ha="center", va="center", color=MUTED, transform=ax.transAxes)
        return
    lo, hi = np.percentile(img, [0.5, 99.5])
    ax.imshow(img, cmap="gray", vmin=lo, vmax=hi, interpolation="antialiased")
    h, w = img.shape
    fov_nm = w * step_A / 10
    bar = next((b for b in (0.5, 1, 2, 5, 10, 20, 50) if b >= fov_nm / 8), 100)
    n = bar * 10 / step_A
    ax.plot([0.05 * w, 0.05 * w + n], [0.94 * h] * 2, color="w", lw=2.5, solid_capstyle="butt")
    ax.text(0.05 * w + n / 2, 0.91 * h, f"{bar:g} nm", color="w", ha="center", va="bottom", fontsize=7)


def spectrum(ax, img, step_A, qmax):
    ax.set_xticks([]), ax.set_yticks([])
    if img is None:
        ax.axis("off")
        return
    ny, nx = img.shape
    w = np.outer(np.hanning(ny), np.hanning(nx))
    p = np.fft.fftshift(np.abs(np.fft.fft2((img - img.mean()) * w)) ** 2)
    lp = np.log10(p + p.mean() * 1e-6)
    fy, fx = np.fft.fftshift(np.fft.fftfreq(ny, step_A)), np.fft.fftshift(np.fft.fftfreq(nx, step_A))
    v0, v1 = np.percentile(lp, [40, 99.95])
    ax.imshow(lp, cmap="gray", vmin=v0, vmax=v1, extent=[fx[0], fx[-1], fy[-1], fy[0]],
              interpolation="antialiased")
    ax.set_xlim(-qmax, qmax), ax.set_ylim(qmax, -qmax)
    ax.text(0.03, 0.04, f"±{qmax:.2f} 1/Å", color="w", fontsize=6.5, transform=ax.transAxes)


def sets_of(sid, rid, rec):
    out = [(k, v) for k, v in rec["sets"].items()]
    for k, v in (cal.get(sid, {}).get(rid, {}).get("sets") or {}).items():
        out.append((k, v))
    return out


def qmax_of(sid, rec, u):
    step = rec["base"]["scan_sampling"] / u
    return min(0.5 / step, 0.6 if "Gd2O3" in sid else 1.15)


for sid, s in plan["sessions"].items():
    over = []
    for rid, rec in s["recordings"].items():
        u = rec["upsampling_live"]
        step = rec["base"]["scan_sampling"] / u
        sets = sets_of(sid, rid, rec)
        fig, axs = plt.subplots(4, len(sets), figsize=(2.6 * len(sets), 10.6), squeeze=False)
        for j, (name, g) in enumerate(sets):
            for i, (ch, label) in enumerate(CH):
                img = load(sid, rid, name, u, ch)
                show(axs[2 * i, j], img, f"{label}: {name}\nC10 {g['c10']:.0f} Å, rot {g['rotation']:.2f}°"
                     + (f", C12 {g['c12']:.0f} Å" if g.get("c12") else ""), step)
                spectrum(axs[2 * i + 1, j], img, step, qmax_of(sid, rec, u))
        fig.suptitle(f"{sid} {rid} (row {rec['row']}, ×{u}): parameter sets", fontsize=9.5, color=INK)
        fig.tight_layout(rect=(0, 0, 1, 0.97))
        fig.savefig(FIG / f"sets_{sid}_{rid}.png", dpi=120)
        plt.close(fig)
        calname = next((n for n, _ in sets if n in ("calibrated_lattice", "calibrated", "calibrated_prlx")), None)
        over.append((rid, rec, calname))
        # upsampling series of the calibrated set
        if calname:
            fig, axs = plt.subplots(2, 4, figsize=(11, 5.9))
            ref = load(sid, rid, calname, max(1, u), "phase_flipped")
            for j, uu in enumerate((1, 2, 4, 8)):
                for i, (ch, label) in enumerate(CH):
                    img = load(sid, rid, calname, uu, ch)
                    if img is not None:
                        n = img.shape[0]
                        c = n // 4                        # the central quarter (half the field of view per axis)
                        img = img[n // 2 - c:n // 2 + c, n // 2 - c:n // 2 + c]
                    show(axs[i, j], img, f"{label} ×{uu}", rec["base"]["scan_sampling"] / uu)
            fig.suptitle(f"{sid} {rid}: {calname} at ×1/2/4/8 (central half of the field of view)",
                         fontsize=9.5, color=INK)
            fig.tight_layout(rect=(0, 0, 1, 0.96))
            fig.savefig(FIG / f"upsampling_{sid}_{rid}.png", dpi=120)
            plt.close(fig)
    fig, axs = plt.subplots(len(over), 4, figsize=(10.4, 2.75 * len(over)), squeeze=False)
    for i, (rid, rec, calname) in enumerate(over):
        u = rec["upsampling_live"]
        step = rec["base"]["scan_sampling"] / u
        cols = [("pre", "phase_flipped", "parallax"), (calname, "phase_flipped", "parallax"),
                ("pre", "obf", "OBF"), (calname, "obf", "OBF")]
        for j, (name, ch, label) in enumerate(cols):
            img = load(sid, rid, name, u, ch) if name else None
            g = dict(rec["sets"]).get(name) or (cal.get(sid, {}).get(rid, {}).get("sets") or {}).get(name)
            show(axs[i, j], img, f"{rid}\n{label} {name or '—'}" + (f" ({g['c10']:.0f} Å)" if g else ""), step)
    fig.suptitle(f"{sid}: pre-tuning vs calibrated, live upsampling", fontsize=10, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.985))
    fig.savefig(FIG / f"overview_{sid}.png", dpi=110)
    plt.close(fig)
    print(f"{sid}: figures -> {FIG}")
