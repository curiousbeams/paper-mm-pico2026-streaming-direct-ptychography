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
```

These data will be deposited on Zenodo at submission. Point `data` at a local copy, e.g.

```bash
ln -s /path/to/live-streaming-sessions_2026-11 data
```

## Reproducing the figures

```bash
uv sync
uv run python scripts/fig03_gd2o3.py
```

Each script writes its panels to `figures/panels/` and, where a figure has no vector art, the
figure itself to `figures/`. Figures 1 and 2 are vector art in `figures/src/*.svg` that places
the panels; `scripts/fig01_concept.py` exports Fig. 1 itself, and both export with
`common.export_svg`, which needs [Inkscape](https://inkscape.org) on the PATH. Figures 1 and 5
read frames of the screen recordings with `ffmpeg`.

The jobs in `analysis/` need the `decode` dependency group (`uv sync --group decode`) to read
the recordings, and the `analysis` group (`uv sync --group decode --group analysis`) for live4d's
reconstruction code and quantem; the GPU replays also need a CUDA device.

| Figure | Script | Inputs computed by |
| --- | --- | --- |
| 1 | `fig01_concept.py` | `analysis/virtual_detectors.py` |
| 2 | `fig02_streaming.py` | `analysis/fig02_streaming.py` |
| 3 | `fig03_gd2o3.py` | `analysis/virtual_detectors.py`, offline reconstructions |
| 4 | `fig04_tuning.py` | offline calibration |
| 5 | `fig05_live.py` | the screen recordings |
| 6 | `fig06_sto.py` | `analysis/virtual_detectors.py`, offline reconstructions |
