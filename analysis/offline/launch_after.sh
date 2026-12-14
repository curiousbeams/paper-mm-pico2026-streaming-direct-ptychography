#!/bin/bash
# Start a run_queue.py runner on one GPU once the listed done-marker files all exist.
#   launch_after.sh GPU JOBS.json LOG MARKER [MARKER ...]     (paths as seen inside the container)
# The work tree (data/, offline/, py/) is bound as /work; it lives in the home directory
# (LIVE4D_OFFLINE_BASE, default ~/live4d-offline/2026-11), not /tmp.
base=${LIVE4D_OFFLINE_BASE:-$HOME/live4d-offline/2026-11}
gpu=$1; jobs=$2; log=$3; shift 3
host() { echo "$base${1#/work}"; }
for m in "$@"; do
  until [ -f "$(host "$m")" ]; do sleep 30; done
done
exec apptainer exec --nv --cleanenv --no-home --env PYTHONNOUSERSITE=1 --env PYTHONPATH=/work/py \
  -B "$base":/work "$HOME/live4d-docker/live4d.sif" \
  python3 -P /work/offline/analysis/run_queue.py "$jobs" --gpus "$gpu" > "$(host "$log")" 2>&1 < /dev/null
