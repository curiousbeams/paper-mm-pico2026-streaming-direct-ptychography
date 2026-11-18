"""Decode a .dstream recording into a (N, H, W) uint16 stack of frames, in image-id order.

    python dstream_to_npy.py recording.dstream frames.npy

Needs only live4d (e.g. inside the live4d.sif image on the GPU hosts).
"""

import sys

import numpy as np
from live4d.parallax.ingest.codec import decode_message
from live4d.parallax.ingest.dstream import iter_records


def main(src: str, dst: str) -> None:
    start = None
    frames = {}
    for raw in iter_records(src):
        kind, image_id, frame = decode_message(raw)
        if kind == "start":
            start = raw
        elif kind == "image":
            frames[image_id] = frame
    if start is None or not frames:
        raise SystemExit(f"{src}: no START or no images")
    ids = sorted(frames)
    if ids != list(range(len(ids))):
        raise SystemExit(f"{src}: image ids are not contiguous from 0")
    stack = np.stack([frames[i] for i in ids]).astype(np.uint16)
    np.save(dst, stack)
    print(f"{src}: {stack.shape} {stack.dtype} -> {dst}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
