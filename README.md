# Streaming Parallax Imaging and Direct Ptychography for Tuning Defocused, Large-Step 4D-STEM Scans

Manuscript sources and figure scripts for the paper of the same title (Microscopy and
Microanalysis, PICO 2026 special issue). The data are on Zenodo at
[10.5281/zenodo.25185685](https://doi.org/10.5281/zenodo.25185685).

The live reconstructions were made with [live4d](https://github.com/electronmicroscopy/live4d)
at commit `e49f09c` (branch `parallax-obf`), the version run at the microscope.

## Layout

| Path | Contents |
| --- | --- |
| `main.typ`, `si.typ`, `references.bib` | manuscript and supplementary information (Typst), bibliography |
| `scripts/` | one script per figure, named after it, plus `tables.py` and the shared helpers in `common.py` |
| `figures/` | rendered figures, their data panels (`panels/`), and vector art (`src/`) |
| `tables/` | the tables, as written by `scripts/tables.py` |
| `analysis/` | jobs that decode the recordings or replay them through live4d; their outputs go to `data/derived/` |
| `analysis/offline/` | the offline calibration and reconstruction of the recordings, whose outputs are in `data/offline/` |
| `data/` | the Zenodo record, unzipped (not tracked, see below) |

## Data

Download the five archives of the Zenodo record (`Gd2O3.zip`, `STO.zip`, `derived.zip`,
`offline.zip`, `navigation.zip`), unzip them into one folder, and link it as `data`:

```bash
for f in Gd2O3 STO derived offline navigation; do unzip $f.zip -d streaming-data; done
ln -s "$PWD/streaming-data" /path/to/this/repo/data
```

The record's `README.md` describes every file. The apoferritin acquisition is EMPIAR-12236,
replayed from the copy deposited on Zenodo
([10.5281/zenodo.18449975](https://doi.org/10.5281/zenodo.18449975)).

## Reproducing the figures

```bash
uv sync
uv run python scripts/gd2o3.py
```

Each script writes its figure to `figures/<script name>.pdf`, and any panels to
`figures/panels/`. The concept and streaming figures are vector art in `figures/src/*.svg` that
places the panels; `scripts/concept.py` exports its figure itself, and both export with
`common.export_svg`, which needs [Inkscape](https://inkscape.org) on the PATH. The concept and
live-stills figures read frames of the screen recordings with `ffmpeg`. `scripts/tables.py`
writes the tables to `tables/`.

In the order of the paper:

| Script | Inputs computed by |
| --- | --- |
| `apoferritin.py` | `analysis/apoferritin_replay.py` |
| `concept.py` | `analysis/virtual_detectors.py` |
| `streaming.py` | `analysis/streaming_frame.py` |
| `gd2o3.py` | `analysis/virtual_detectors.py`, offline reconstructions |
| `live_stills.py` | the screen recordings |
| `defocus_tuning.py` | offline calibration |
| `autotune.py` | a recording streamed through the detector simulator (`data/derived/autotune/walk`) |
| `srtio3.py` | `analysis/virtual_detectors.py`, offline reconstructions |
| `iterative_ptychography.py` | multislice reconstructions in `data/derived/iterative/sto_multislice` |
| `serialem_navigation.py` | the SerialEM montage stacks in `data/navigation/2026-12-08_mef` |

## Recomputing the inputs

The jobs in `analysis/` need the `decode` dependency group (`uv sync --group decode`) to read
the recordings, and the `analysis` group (`uv sync --group decode --group analysis`) for live4d's
reconstruction code and quantem; the GPU replays also need a CUDA device.

The scripts in `analysis/offline/` calibrated and reconstructed every recording with live4d's
offline path (`python -m live4d.parallax.offline`), writing a live4d YAML next to each
reconstruction. They ran from the live4d repository with `PYTHONPATH=holoscan_pipeline/python`,
on NVIDIA A40 GPUs in the `live4d.sif` Apptainer image, in this order: `build_plan.py`,
`calibrate_all.py`, `geometries.py`, `make_jobs.py … 1` (C10 sweeps; run with `run_queue.py`),
`choose_c10.py`, `make_jobs.py … 2` (the calibrated reconstructions), and
`autoscript_model.py --with-calibrated`. Their results are `data/offline/plan.json` (the
recordings and their acquisition values), `data/offline/calibrated.json` (the calibrated
geometry of each recording), and the reconstructions under `data/offline/<session>/recon/`.
