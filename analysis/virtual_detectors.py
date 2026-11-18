"""Virtual detector images, the mean diffraction pattern, and a few raw frames of a recording.

    uv run --group decode python analysis/virtual_detectors.py Gd2O3 r07_512_bin_10us

Reads the raw `.dstream` (every frame, in scan order by image id), masks the hot pixels listed
in the registry, and writes `data/derived/<session>/<rid>/virtual.npz` with:

- `bf`, `adf`: virtual bright-field (inside the disk) and annular dark-field (from 1.1 disk radii
  to the largest circle that fits on the detector) images, in counts per frame;
- `mean_pattern`: the mean diffraction pattern;
- `frames`, `frame_ids`: raw frames at a few scan positions;
- `center`, `radius`, `adf_inner`, `adf_outer` (detector pixels) and `angular_sampling` (mrad/px).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import common  # noqa: E402

from live4d.parallax.ingest.codec import decode_message  # noqa: E402
from live4d.parallax.ingest.dstream import iter_records  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sample", choices=sorted(common.SESSIONS))
    parser.add_argument("rid")
    parser.add_argument("--n-frames", type=int, default=4, help="raw frames to keep")
    args = parser.parse_args()

    rec = common.recording(args.sample, args.rid)
    path = common.DATA / rec["file"]
    n_scan = int(rec["scan"])
    n_pos = n_scan * n_scan
    center = np.asarray(rec.get("centre_audit") or rec["sets"]["pre"]["center"], dtype=float)
    radius = float(rec.get("radius_audit_px") or 0.0)
    hot = [tuple(p) for p in rec.get("hot_pixels", [])]  # in the recording's own pixels

    keep_ids = set(np.linspace(0, n_pos - 1, args.n_frames + 2, dtype=int)[1:-1].tolist())
    bf = adf = None
    total = None
    frames, frame_ids = [], []
    count = 0
    for raw in iter_records(path):
        msg = decode_message(raw)
        if msg is None or msg[0] != "image":
            continue
        _, image_id, frame = msg[:3]
        frame = frame.astype(np.float32)
        if bf is None:
            ny, nx = frame.shape
            yy, xx = np.mgrid[:ny, :nx]
            rr = np.hypot(yy - center[0], xx - center[1])
            if radius <= 0:
                raise SystemExit("registry has no disk radius for this recording")
            outer = min(center[0], center[1], ny - 1 - center[0], nx - 1 - center[1])
            bf_mask = rr <= radius
            adf_mask = (rr >= 1.1 * radius) & (rr <= outer)
            valid = np.ones((ny, nx), bool)
            for r, c in hot:
                valid[r, c] = False
            bf_mask &= valid
            adf_mask &= valid
            bf = np.zeros(n_pos, np.float32)
            adf = np.zeros(n_pos, np.float32)
            total = np.zeros((ny, nx), np.float64)
        pos = int(image_id) % n_pos
        bf[pos] = frame[bf_mask].sum()
        adf[pos] = frame[adf_mask].sum()
        total += frame
        if pos in keep_ids:
            frames.append(frame.copy())
            frame_ids.append(pos)
        count += 1
        if count % 50_000 == 0:
            print(f"{count} frames", flush=True)

    mean_pattern = (total / max(count, 1)).astype(np.float32)
    mean_pattern[~valid] = 0
    out = common.DERIVED / common.SESSIONS[args.sample] / args.rid / "virtual.npz"
    out.parent.mkdir(parents=True, exist_ok=True)
    angular = float(rec["base"]["angular_sampling"])  # already per pixel of this recording
    np.savez_compressed(
        out,
        bf=bf.reshape(n_scan, n_scan), adf=adf.reshape(n_scan, n_scan),
        mean_pattern=mean_pattern, frames=np.asarray(frames), frame_ids=np.asarray(frame_ids),
        center=center, radius=radius, adf_inner=1.1 * radius, adf_outer=outer,
        angular_sampling=angular,
    )
    print(f"{count} frames -> {out}")


if __name__ == "__main__":
    main()
