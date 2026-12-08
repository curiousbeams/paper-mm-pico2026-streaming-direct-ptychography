# Streaming Direct Ptychography

Manuscript sources and figure scripts for the paper *Streaming Direct Ptychography*
(Microscopy and Microanalysis, PICO 2026 special issue).

The live reconstructions were made with [live4d](https://github.com/electronmicroscopy/live4d)
at commit `e49f09c` (branch `parallax-obf`), the version run at the microscope.

## Layout

| Path | Contents |
| --- | --- |
| `main.typ`, `references.bib` | manuscript (Typst) and bibliography |
| `scripts/` | one script per figure (`figNN_*.py`), plus shared helpers in `common.py` |
| `figures/` | rendered figures (`figNN.pdf`), their data panels (`panels/`), and vector art (`src/`) |
| `analysis/` | jobs that decode the recordings, replay them through live4d, or run iterative ptychography; their outputs go to `data/derived/` |
| `data/` | the recordings and offline reconstructions (not tracked, see below) |

## Data

The figure scripts read from `data/`, a folder holding the recording sessions:

```
data/Gd2O3/      2026-11-03 recordings (.dstream), microscope snapshots, viewer videos and logs
data/STO/        2026-11-04 recordings
data/offline/    offline calibration and reconstructions of every recording
data/derived/    small arrays computed by analysis/ for the figures
data/navigation/ 2026-12-06 SerialEM navigation montage on a Tecnai F20 (see its README)
```

These data will be deposited on Zenodo at submission. Point `data` at a local copy, e.g.

```bash
ln -s /path/to/live-streaming-sessions_2026-11 data
```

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

The jobs in `analysis/` need the `decode` dependency group (`uv sync --group decode`) to read
the recordings, and the `analysis` group (`uv sync --group decode --group analysis`) for live4d's
reconstruction code and quantem; the GPU replays also need a CUDA device.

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
| `iterative_ptychography.py` | multislice reconstructions in `data/derived/iterative/sto_multislice` (see its README) |

The navigation figure, `figures/serialem_navigation.png`, is for now a screenshot of the SerialEM
Navigator (`data/navigation/Fig.10.png`) rather than the output of a script.
