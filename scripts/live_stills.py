"""Live-stills figure: stills from the screen recording of a live run, while the microscope is tuned.

The live run before recording r10 (Gd2O3, 512² positions at 1.98 Å, 50 µs, unbinned, ×4): the
viewer's phase-flipped parallax image (top) and its power spectrum (bottom), as displayed, at
four moments. The run started with the objective 66 nm under-focus by the readout and with A1
detuned; the operator corrected A1 and then defocus on the microscope while live4d kept the
target geometry (C10 = −300 Å). Supplementary Video S3 is the whole recording.
"""

import matplotlib.pyplot as plt

import common as c

SAMPLE, RID = "Gd2O3", "r10_512_unbin_50us"
TIMES = [(0.5, "0:00, first pass"), (24, "0:24"), (48, "0:48"), (92, "1:32")]
# panels in the 3840×1846 recording: (width, height, x, y)
IMAGE_CROP = (1411, 1411, 474, 100)
SPECTRUM_CROP = (1411, 1411, 1896, 100)
PANEL_PX = 480                      # resampled panel width (about 370 dpi in print)
FOV_A = 1011.6                      # the image panel spans the 101.2 nm field of view
SPECTRUM_HALF = 1.012               # 1/Å: the spectrum panel spans the ×4 grid's Nyquist band


def main() -> None:
    c.set_style()
    video = c.DATA / SAMPLE / (c.recording(SAMPLE, RID)["stem"] + ".mp4")
    fig, axes = plt.subplots(2, 4, figsize=(c.DOUBLE_COL, c.DOUBLE_COL / 2 + 0.2),
                             gridspec_kw=dict(wspace=0.04, hspace=0.04))
    letters = iter("abcdefgh")
    for col, (t, label) in enumerate(TIMES):
        image = c.video_frame(video, t, IMAGE_CROP, PANEL_PX)
        spectrum = c.video_frame(video, t, SPECTRUM_CROP, PANEL_PX)
        ax = axes[0][col]
        ax.imshow(image)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(label)
        c.add_scalebar(ax, FOV_A / image.shape[1], 20, unit="nm")
        ax = axes[1][col]
        ax.imshow(spectrum)
        ax.set_xticks([])
        ax.set_yticks([])
        c.add_scalebar(ax, 2 * SPECTRUM_HALF / spectrum.shape[1], 0.25, unit="1/Å")
    for ax in axes.flat:
        c.panel_label(ax, next(letters))
    axes[0][0].set_ylabel("parallax ×4, live")
    axes[1][0].set_ylabel("power spectrum")
    print(c.savefig(fig, "live_stills", panel=False))


if __name__ == "__main__":
    main()
