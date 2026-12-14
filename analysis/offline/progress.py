"""Reconstruction progress through a scan: parallax (phase-flipped) and OBF after 1/8, 1/4, 1/2 and
all of the frames, at a recording's calibrated parameters.

    python3 -P progress.py --plan plan.json --calibrated calibrated.json --session SID --rec RID \
        --set NAME --data-root DATA --out OUT.npz [--device cuda] [--stops 0.125 0.25 0.5 1]

The frames go through offline.replay's own loop (ParallaxRuntime, the ingest's batcher,
accumulate latest); at each stop the batcher is flushed and the snapshot taken:
  parallax  the accumulator's live channels (what the viewer shows mid-scan)
  OBF       reconstruct_once on the frames held so far (obf_once.obf_image): the image the live OBF
            channel converges to when it keeps up with the frames
Writes OUT.npz: stops, frames_at_stop, phase_flipped (n_stops, H, W) and obf (float16), and the
geometry used.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import write_yaml  # noqa: E402
from obf_once import obf_image  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", type=Path, required=True)
    ap.add_argument("--calibrated", type=Path, required=True)
    ap.add_argument("--session", required=True)
    ap.add_argument("--rec", required=True)
    ap.add_argument("--set", required=True)
    ap.add_argument("--data-root", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--stops", type=float, nargs="+", default=(0.125, 0.25, 0.5, 1.0))
    a = ap.parse_args()

    import cbor2
    from live4d.config import load_config
    from live4d.parallax.ingest.codec import decode_message
    from live4d.parallax.ingest.dstream import iter_records
    from live4d.parallax.ingest.python_ingest import _Batcher
    from live4d.parallax.runtime import ParallaxRuntime

    rec = json.loads(a.plan.read_text())["sessions"][a.session]["recordings"][a.rec]
    geom = json.loads(a.calibrated.read_text())["sessions"][a.session][a.rec]["sets"][a.set]
    u = rec["upsampling_live"]
    a.out.parent.mkdir(parents=True, exist_ok=True)
    cfg = write_yaml(a.out.with_suffix(".yaml"), rec, geom, u, str(a.out.with_suffix("")) + "_final",
                     compute_obf=False)
    rt = ParallaxRuntime(load_config(cfg), device=a.device)
    rt.open()
    n_pos = rec["scan"] ** 2
    targets = [int(round(s * n_pos)) for s in a.stops]
    pf, ob, at = [], [], []
    count, batcher = 0, None
    try:
        for raw in iter_records(a.data_root / rec["file"]):
            kind, image_id, frame = decode_message(raw)
            if kind == "start":
                meta = cbor2.loads(raw)
                rt.args.dtype = meta["image_dtype"]
                rt.start_series((meta["image_size_y"], meta["image_size_x"]), (rec["scan"], rec["scan"]))
                batcher = _Batcher(rt.sink, rt.acc, rt.config.batch_size, 0.05, rt.args.dtype)
            elif kind == "image":
                batcher.push(image_id, frame)
                count += 1
                if targets and count == targets[0]:
                    batcher.flush()
                    pf.append(rt.acc.channels()["phase_flipped"].float().cpu().numpy())
                    ob.append(obf_image(rt.acc))
                    at.append(count)
                    print(f"[progress] {count} frames ({count / n_pos:.3f} of the scan)", flush=True)
                    targets.pop(0)
            elif kind == "end":
                batcher.flush()
                rt.finish_series()
                batcher = None
    finally:
        rt.close()
    np.savez(a.out, stops=np.array(a.stops), frames_at_stop=np.array(at),
             phase_flipped=np.array(pf, np.float16), obf=np.array(ob, np.float16),
             geometry=json.dumps(geom), upsampling=u, scan_sampling=rec["base"]["scan_sampling"])
    print(f"[progress] wrote {a.out}", flush=True)


if __name__ == "__main__":
    main()
