"""Run a JSON list of jobs on the GPUs given, one worker per GPU, resumably.

    python3 -P run_queue.py JOBS.json --gpus 0 1

Each job is {"name", "cmd": [...], "log": path, "done": path}. A job whose `done` file exists is
skipped; a finished job (exit 0) writes it. Jobs with "heavy": true never run two at a time on
one GPU (there is one worker per GPU anyway). Progress goes to stdout.
"""
import argparse
import json
import os
import queue
import subprocess
import threading
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("jobs", type=Path)
ap.add_argument("--gpus", nargs="+", default=["0"])
args = ap.parse_args()
jobs = json.loads(args.jobs.read_text())
q: "queue.Queue[dict]" = queue.Queue()
for j in jobs:
    if not Path(j["done"]).exists():
        q.put(j)
total, lock, failed = q.qsize(), threading.Lock(), []
print(f"[queue] {total} of {len(jobs)} jobs to run on GPUs {args.gpus}", flush=True)


def worker(gpu: str):
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=gpu)
    while True:
        try:
            j = q.get_nowait()
        except queue.Empty:
            return
        Path(j["log"]).parent.mkdir(parents=True, exist_ok=True)
        t = time.time()
        with open(j["log"], "w") as fh:
            rc = subprocess.run(j["cmd"], stdout=fh, stderr=subprocess.STDOUT, env=env).returncode
        if rc == 0:
            Path(j["done"]).parent.mkdir(parents=True, exist_ok=True)
            Path(j["done"]).write_text(time.strftime("%Y-%m-%dT%H:%M:%S") + "\n")
        with lock:
            if rc:
                failed.append(j["name"])
            print(f"[queue] gpu {gpu} {'OK  ' if rc == 0 else f'FAIL rc={rc}'} {j['name']} "
                  f"{time.time() - t:6.1f} s ({total - q.qsize()}/{total} started)", flush=True)


threads = [threading.Thread(target=worker, args=(g,)) for g in args.gpus]
for th in threads:
    th.start()
for th in threads:
    th.join()
print(f"[queue] done; failed: {failed or 'none'}", flush=True)
