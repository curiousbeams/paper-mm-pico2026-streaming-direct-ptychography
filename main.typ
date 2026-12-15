#import "@preview/pubmatter:0.2.2"

#let fm = pubmatter.load(
  (
    authors: (
      (
        name: "Berk Küçükoğlu",
        orcid: "0000-0002-5544-4392",
        affiliations: "DECTRIS AG, Baden-Daettwil, Switzerland",
        equal-contributor: true,
      ),
      (
        name: "Shengbo You",
        orcid: "0009-0008-0739-9903",
        equal-contributor: true,
        affiliations: "Institute of Micro- and Nanostructure Research (IMN) & Center for Nanoanalysis and Electron Microscopy (CENEM), Friedrich-Alexander-Universität Erlangen-Nürnberg, IZNF, Erlangen, Germany",
      ),
      (
        name: "Shahar Seifer",
        orcid: "0000-0002-3168-0577",
        affiliations: "Department of Chemical and Biological Physics, Weizmann Institute of Science, Rehovot, Israel",
      ),
      (
        name: "Denis Leshchev",
        orcid: "0000-0002-8049-3671",
        affiliations: "NVIDIA Corporation, Santa Clara, CA, USA",
      ),
      (
        name: "Sangjoon Lee",
        orcid: "0000-0002-2367-3932",
        affiliations: "Department of Materials Science and Engineering, Stanford University, Stanford, CA, USA",
      ),
      (
        name: "Colin Ophus",
        orcid: "0000-0003-2348-8558",
        affiliations: "Department of Materials Science and Engineering, Stanford University, Stanford, CA, USA",
      ),
      (
        name: "Michael Elbaum",
        orcid: "0000-0001-7915-5512",
        affiliations: "Department of Chemical and Biological Physics, Weizmann Institute of Science, Rehovot, Israel",
      ),
      (
        name: "Philipp Pelz",
        email: "philipp.pelz@fau.de",
        orcid: "0000-0002-8009-4515",
        affiliations: "Institute of Micro- and Nanostructure Research (IMN) & Center for Nanoanalysis and Electron Microscopy (CENEM), Friedrich-Alexander-Universität Erlangen-Nürnberg, IZNF, Erlangen, Germany",
      ),
      (
        name: "Georgios Varnavides",
        email: "g.varnavides@tudelft.nl",
        orcid: "0000-0001-8338-3323",
        affiliations: "Department of Imaging Physics, Delft University of Technology, Delft, The Netherlands",
      ),
  ),
    date: datetime.today(),
    title: [
      Streaming Parallax Imaging and Direct Ptychography for Tuning Defocused, Large-Step 4D-STEM Scans
    ],
    short-title: "Streaming Parallax Imaging and Direct Ptychography",
    abstract: [
      Parallax imaging and direct ptychography recover the specimen phase from four-dimensional scanning transmission electron microscopy (4D-STEM) data dose-efficiently and in a single pass.
      Yet, microscopes are tuned live with annular detectors, and streaming phase imaging has mostly used focused, densely scanned probes.
      Defocused, large-step acquisitions for iterative ptychography are instead taken "blind," at a nominal defocus set with the beam blanked.
      Here we stream both methods at this regime's acquisition parameters, keeping up with the detector's maximum frame rate of 120 kHz.
      Each frame is deposited at its parallax shifts or added as a detector cross-correlation, so the cost per frame grows with neither the scan nor the probe.
      On Gd#sub[2]O#sub[3] nanoparticles and SrTiO#sub[3], manual tuning with the live image reached the target defocus within about 1.5 depths of field, whereas the microscope's readout was off by up to 3.7.
      The pipeline also fits the defocus, astigmatism, and rotation as frames arrive, following defocus changes within a quarter of a depth of field.
      With upsampling, the live images resolve lattice fringes beyond the scan's Nyquist frequency, and the calibrated geometry seeds iterative ptychography.
      Driven by SerialEM, streaming parallax also produces upsampled navigation maps used in biological cryo-EM and tomography.
    ],
    keywords: (
      "phase retrieval",
      "parallax imaging",
      "direct ptychography",
      "live imaging",
      "streaming reconstructions",
    )
  ),
)

#let mm-col = rgb(149,41,33)
#let theme = (color: mm-col, font: "Noto Sans")

#state("THEME").update(theme)

#set page(
  header: pubmatter.show-page-header(fm), 
  footer: pubmatter.show-page-footer(fm),
  columns: 2
)
#show cite: it => text(fill: mm-col, it)
#show ref: it => text(fill: mm-col, it)
#show link: it => text(fill: mm-col, it)

#set text(font: "Noto Serif", size: 9pt)
#set par(justify: true)
#show heading: set text(mm-col)   

#set math.equation(numbering: "(1)", supplement: "Eq. ")

#show figure: align.with(center)
#show figure: set text(8pt)
#show figure.caption: align.with(left)
#show figure.where(kind: table): set figure.caption(position: top)

#show ref: it => {
  if it.element != none and it.element.numbering == none {
    link(
      it.target,
      text(mm-col)[#it.element.supplement #it.element.body]
    )
  } else {
    it
  }
}

#place(
  top + left,
  float: true,
  scope: "parent",
  [
  #pubmatter.show-title-block(fm)
  #pubmatter.show-abstract-block(fm)
]
)

= Introduction

Four-dimensional scanning transmission electron microscopy (4D-STEM), in which a full diffraction pattern is recorded at every probe position @Ophus_2019 @Ophus_2023, has given rise to a family of phase retrieval techniques that recover the phase of the specimen transmission function @Jiang_2018 @Chen_2021 @Varnavides_2023.
Compared with annular dark-field imaging, these techniques use the electron dose more efficiently @Pennycook_2015 @Pennycook_2019 @Dwyer_2024 @Vega_2025 and transfer the specimen phase linearly @Varnavides_2026_abcs.
Direct methods all follow from the same linear forward model and recover the phase in a single pass over the data @Varnavides_2026_abcs.
They include single-sideband (SSB) ptychography @Rodenburg_1993 @Pennycook_2015 @Yang_2016, optimum bright-field (OBF) imaging @Ooe_2021, tilt-corrected bright-field (tcBF) imaging @Spoth_2017 @Varnavides_2024_tcbf @Yu_2025 and its aberration-corrected successor @Ma_2026_aberrations, the shadow montage @Seifer_2026, and parallax imaging with segmented @Seifer_2021 @Kirchweger_2026 or pixelated detectors @Varnavides_2026_relaxing.
Under the weak phase object approximation (WPOA), they carry much the same statistically reliable information as iterative ptychography @Varnavides_2026_ssnr @Bennemann_2026 @Ma_2026_information, at a small fraction of its computational cost.

Microscope operators are already trained to tune the instrument live, adjusting focus and astigmatism while watching the bright-field (BF) or high-angle annular dark-field (HAADF) image as the beam scans.
The motivation for this work is to make ptychographic images available in the same way, as a phase-contrast signal to tune with at the acquisition parameters of interest.
Two recent developments make this practical: pixelated detectors now reach frame rates of up to 120 kHz @Stroppa_2023 @Zambon_2023, with frame times comparable to those used with monolithic detectors, and GPU implementations of the direct methods can process the frames as fast as they arrive.

Since a whole 4D-STEM acquisition can now take under a second and be processed about as quickly, the term "live" covers several different workflows.
Here, we use _streaming_ for processing that overlaps the acquisition, operating on the frames in memory as they arrive rather than on a scan written to disk.
This suits methods in which each frame's contribution is independent of the rest of the scan, so that the reconstruction can be updated as the frames arrive.
In practice, the frames are processed in batches, which lets the GPU work efficiently, and since the contributions add, a batch gives the same result as its frames processed one at a time.
To show what this would look like for a defocused, large-step acquisition, we passed the frames of a recorded cryo acquisition of apoferritin @Kucukoglu_2024 through `live4d`, the GPU streaming framework presented in this work, simulating a streamed acquisition (@fig:apoferritin).
At 300 kV, its 4 mrad probe at 1.58 µm defocus is about 126 Å across, scanned over 128#super[2] positions at a 21.1 Å step.
The parallax image builds up as the scan proceeds (@fig:apoferritin~#box[a--d]), and at ×4 it resolves the protein shells (@fig:apoferritin~g), with signal beyond the scan's Nyquist frequency of 0.024~Å#super[−1], half the inverse of the step (@fig:apoferritin~h).

#figure(
  image("figures/apoferritin.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    *Simulated streaming of a recorded cryo acquisition of apoferritin.* 
    The frames of EMPIAR-12236 @Kucukoglu_2024, acquired at 300 kV and 4 mrad over 128#super[2] positions at a 21.1 Å step with $C_(1,0) approx -1.58$ µm, were passed through `live4d` one batch at a time in scan order.
    (a--d) The phase-flipped parallax image at ×4 upsampling mid-scan, after a quarter, half, three quarters, and all of the frames.
    (e) Direct ptychography at ×4 of all the frames.
    (f, g) The boxed region in parallax at ×2 and ×4.
    (h) Power spectrum of the ×4 parallax image, with the scan's Nyquist frequency marked.
  ],
) <fig:apoferritin>

Live and streaming phase imaging has a long history, from integrated differential phase contrast with segmented detectors @Yucelen_2018 to live SSB @Strauch_2021 @Pelz_2022, real-time integrated center of mass @Yu_2022, event-driven acquisition @Jannis_2022 @Annys_2025, live Wigner distribution deconvolution (WDD) @Bangun_2023, and the LiberTEM framework @Clausen_2023.
OBF has also been developed from segmented to pixelated detectors with live imaging in view @Ooe_2021 @Ooe_2023 @Ooe_2024 @Ooe_2026.
Most recently, an event-based WDD has decoupled the reconstruction grid from the scan @LalandecRobert_2026 and has been run live on a Timepix4 detector @Annys_2027.
Like most of these demonstrations, it used a focused probe and dense scan steps, and it notes that a strongly defocused probe makes its real-space kernels too large for GPU memory.
Beyond the direct methods, iterative ptychography has been run live with X-rays, where stage movement makes acquisitions much more time-consuming @Babu_2023 @Weber_2024 @Gao_2025, and 4D-STEM data have been streamed to a supercomputing facility, electron-counted on arrival, and analyzed afterward @Welborn_2024.

At the same time, a different acquisition regime is becoming increasingly popular for iterative ptychography, in which a defocused probe is scanned with a large step @Hue_2010 @Song_2019 @Chen_2020 @Chen_2021 @Pei_2023 @Kucukoglu_2024.
The defocus sets the size of the probe at the specimen plane and thus the overlap between neighboring positions @Bunk_2008 @Edo_2013, so that a large field of view can be covered with few positions and a low dose.
Such acquisitions are usually taken blind: the operator focuses on the HAADF image, blanks the beam, sets a nominal defocus, and records the scan (@fig:concept~a).
The true defocus and astigmatism are solved for during offline processing, and, as we show below, the defocus can miss the target by several depths of field, here taken as $lambda\/alpha^2$.
The direct methods also work in this regime, as several groups have shown @Varnavides_2026_relaxing @Yu_2025 @Ma_2026_aberrations @Zeltmann_2025 @Seifer_2026.
The scan's Nyquist frequency limits an image formed from a single detector signal, such as the virtual BF or ADF image.
With a defocused probe, however, each bright-field pixel sees the specimen at a different parallax shift, so together the pixels sample it more finely than the scan step, and upsampling recovers frequencies beyond the scan's Nyquist frequency, within the $2 alpha\/lambda$ limit set by the bright-field disk.

In this work, we stream parallax imaging and direct ptychography with `live4d`, which keeps up with the DECTRIS ARINA detector at its maximum frame rate of 120 kHz, and reconstruct at the acquisition parameters of interest, including the defocused, large-step regime (@fig:concept~b).
With the reconstruction set to the target aberrations, the operator tunes the defocus and astigmatism on the microscope until the live image is sharp and its power spectrum isotropic, and then records the scan.
The framework can also fit the defocus, astigmatism, and rotation itself from the frames it holds.
We demonstrate manual tuning on Gd#sub[2]O#sub[3] nanoparticles and on a SrTiO#sub[3] lamella, both near focus and in the defocused, large-step regime (@fig:concept~c), and automatic tuning on a recording streamed back through a detector simulator.
We then reconstruct a tuned acquisition by iterative ptychography at the geometry calibrated from its live session, and finally drive `live4d` from the microscope-control software SerialEM to acquire upsampled navigation maps.

#figure(
  image("figures/concept.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    *Blind and live-tuned acquisitions for defocused, large-step ptychography.*
    (a) The usual workflow: focus on the HAADF image, blank the beam, set a nominal defocus, and record.
    (b) Streaming: the images are reconstructed at the target aberrations as the frames arrive, and the operator tunes $C_(1,0)$ and $C_(1,2)$ on the microscope until the live image is sharp and its power spectrum isotropic.
    (c) The scan step relative to the Nyquist step of the bright-field band, $lambda\/(4 alpha)$, against the probe diameter relative to the diffraction limit $lambda\/alpha$, with diagonals of equal overlap: most earlier live demonstrations (shaded) @Strauch_2021 @Pelz_2022 @Yu_2022 @Annys_2027, the event-based WDD acquisitions with reported steps (squares) @LalandecRobert_2026, and this work (circles).
  ],
) <fig:concept>

= Methods

== Direct ptychography

We briefly introduce direct ptychography algorithms following the notation of @Varnavides_2026_abcs.
At each probe position $bold(R)$, the detector records the intensity $I(bold(R), bold(k))$ at detector frequency $bold(k)$, and its Fourier transform over the scan, $G(bold(q), bold(k)) = cal(F)_(bold(R) arrow bold(q)){I(bold(R), bold(k))}$, is a function of the spatial frequency $bold(q)$.
The probe wavefunction in reciprocal space is given by $tilde(psi)(bold(k)) = A(bold(k)) upright(e)^(-upright(i) chi(bold(k)))$, where $A(bold(k))$ is the top-hat aperture of convergence semiangle $alpha$ and $chi(bold(k))$ is the aberration surface.

Under the WPOA, $G(bold(q), bold(k)) = Gamma(bold(q), bold(k)) tilde(phi)(bold(q))$ for $bold(q) eq.not bold(0)$, where $tilde(phi)(bold(q))$ is the specimen phase and
$
  Gamma(bold(q), bold(k)) = tilde(psi)^*(bold(k)) tilde(psi)(bold(k) - bold(q)) - tilde(psi)(bold(k)) tilde(psi)^*(bold(k) + bold(q))
$ <eq:gamma>
is the aperture overlap function.
We consider only the defocus $C_(1,0)$, with $C_(1,0) < 0$ denoting under-focus, and the twofold astigmatism $C_(1,2)$, the two aberrations whose parallax shifts are linear in $bold(k)$ @Varnavides_2026_relaxing, together with the rotation between the scan and detector axes.

== Streaming parallax

The phase-flipped parallax image is @Varnavides_2026_abcs @Varnavides_2026_relaxing
$
  tilde(phi)_text("prlx")(bold(q)) = op("sgn")[sin chi(bold(q))] sum_bold(k) G(bold(q), bold(k)) upright(e)^(-upright(i) nabla_bold(k) chi(bold(k)) dot bold(q)),
$ <eq:parallax>
in which the phase ramp undoes the lateral shift of each virtual BF image and the sign function corrects the contrast reversals of the transfer function.
Writing $G$ as a sum over the scan positions turns @eq:parallax into a sum over frames,
$
  tilde(phi)_text("prlx")(bold(q)) = op("sgn")[sin chi(bold(q))] sum_(bold(R), bold(k)) I(bold(R), bold(k)) upright(e)^(-2 pi upright(i) bold(q) dot [bold(R) + bold(Delta)(bold(k))]),
$ <eq:deposit>
with the parallax shift $bold(Delta)(bold(k)) = nabla_bold(k) chi(bold(k)) \/ 2 pi$ @Varnavides_2026_abcs.
Each frame therefore contributes its bright-field intensities as point deposits at $bold(R) + bold(Delta)(bold(k))$, its scan position displaced by each pixel's parallax shift (@fig:streaming~b).

We accumulate the deposits on an output grid finer than the scan by a factor $U$, not necessarily an integer, rounding the scan positions and parallax shifts to the nearest output pixel.
Because the shifts differ between pixels, one frame's deposits land on different output sub-pixels, and this diversity recovers frequencies beyond the scan's Nyquist frequency @Varnavides_2026_relaxing.
Written frame by frame, the construction relates to the shadow montage algorithm @Seifer_2026.

Since the phase flip in @eq:deposit and any further Fourier filters act on the accumulated image, by linearity they are applied only when the image is read out.
To follow the microscope while it scans continuously, `live4d` stores the bright-field values of the newest frame at each scan position.
When a position is revisited, the difference between the new and stored frames is deposited, so the image always shows the last complete pass over the scan.
The same stored frames allow exact retuning: when $C_(1,0)$, $C_(1,2)$, or the rotation changes, the held frames are deposited again at their new shifts.

#figure(
  image("figures/streaming.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    *The streaming pipeline and one frame's contribution to each reconstruction.*
    (a) The pipeline: compressed frames from the detector control unit reach GPU memory in batches, and each batch updates the virtual BF and ADF images, the parallax deposit, and the direct ptychography numerator.
    (b) Parallax, for one frame of Gd#sub[2]O#sub[3] recording 4: the frame, the parallax shift of each bright-field pixel, and the frame's deposit on the ×4 grid, a disk of radius $abs(C_(1,0)) alpha$ around its scan position (+), with the scan positions as dots.
    (c) Direct ptychography, for the same frame: its normalized bright-field intensities, its contribution to the ×4 image, and the Gram, the data-independent normalization applied per spatial frequency.
  ],
) <fig:streaming>

== Streaming direct ptychography

Direct ptychography is the umbrella term for a class of algorithms that, under the WPOA, deconvolve the aperture overlap from the measured intensities @Varnavides_2026_abcs.
Here we use the OBF weighting, which normalizes the coherent sum over the bright-field pixels by the root-mean-square overlap @Ooe_2021 @Ooe_2024,
$
  tilde(phi)_text("ptycho")(bold(q)) = (sum_bold(k) Gamma^*(bold(q), bold(k)) G(bold(q), bold(k))) / sqrt(sum_bold(k) abs(Gamma(bold(q), bold(k)))^2),
$ <eq:ptycho>
where $G$ is computed from the frames normalized by their mean pattern $m(bold(k))$, $V = I\/m - 1$.

The usual route transforms each virtual BF image over the scan and contracts over $bold(k)$ afterwards, which requires the entire scan to be acquired before processing can begin.
Exchanging the sums instead writes the numerator as a sum over frames,
$
  sum_bold(k) Gamma^*(bold(q), bold(k)) G(bold(q), bold(k)) &= sum_bold(R) upright(e)^(-2 pi upright(i) bold(q) dot bold(R)) c_bold(R)(bold(q)), \
  c_bold(R)(bold(q)) &= sum_bold(k) Gamma^*(bold(q), bold(k)) V(bold(R), bold(k)).
$ <eq:ptycho-frame>
Since each term of $Gamma^*(bold(q), bold(k))$ is a product of the probe at $bold(k)$ and at $bold(k) minus.plus bold(q)$, $c_bold(R)(bold(q))$ is a cross-correlation of the probe with the probe-weighted frame, which is cheap to compute for all $bold(q)$ using padded detector Fourier transforms (@fig:streaming~c).
Each frame's contribution is placed on a detector-aligned canvas as a patch $2\/Delta k$ across, that is, two probe fields of view for a detector sampling $Delta k$.
It is centered at the frame's scan position and shifted by its sub-pixel offset in Fourier space.
Fourier-transforming the canvas at readout gives the numerator.

Direct ptychography is therefore amenable to streaming, since the numerator accumulates frame by frame and the denominator of @eq:ptycho, the Gram, does not depend on the data.
The Gram is built once per geometry and applied per spatial frequency at readout, so the cost per frame does not grow with the scan.
The streaming implementation is a port of the correlation route of `quantem` @quantem, with which it agrees to numerical precision on identical inputs.

We use the OBF weighting rather than the SSB or matched-filter weighting.
The SSB normalization by $abs(Gamma(bold(q), bold(k)))$ per detector pixel is not a product of probe values and does not reduce to a cross-correlation. 
The matched filter raises the transfer to unity by amplifying the noise where the overlap is weak.
All three have a similar spectral signal-to-noise ratio, and the OBF weighting leaves the noise white @Varnavides_2026_ssnr @Varnavides_2026_abcs.

Real-space formulations instead convolve the data with kernels that span the probe, so their cost grows with the probe diameter $2 abs(C_(1,0)) alpha$ in units of the output pixel, and hence with both the defocus and the upsampling @LalandecRobert_2026.
Here, the patch size is set by the detector sampling alone.
In both streaming algorithms, as in the shadow montage @Seifer_2026, the cost per frame depends on the number of bright-field pixels, not on the counts they hold, so streaming places no limit on the dose, and sparse and dense scans scale alike.

In principle, @eq:ptycho holds for any aberration surface $chi(bold(k))$, so direct ptychography could also correct higher-order aberrations.
We nevertheless restrict both streaming reconstructions to $C_(1,0)$, $C_(1,2)$, and the rotation, so that they share the geometry of parallax imaging, whose shifts are linear in $bold(k)$ only for these, and so that this geometry can be fitted quickly from the parallax shifts as the frames arrive.

#figure(
  include "tables/recordings.typ",
  placement: top,
  scope: "parent",
  caption: [
    *The recordings.* Scan size, step, dwell time, detector binning, dose as mean counts per frame over the step area, the frame rate of the live run, the defocus readout relative to the operator's zero, and the calibrated $C_(1,0)$. 
    The near-focus SrTiO#sub[3] recordings are not calibrated (—). 
    The streaming statistics of the live runs are in Supplementary Table S1.
  ],
) <tab:recordings>

== Streaming pipeline

`live4d` succeeds LiberTEM-parallax @LiberTEM_parallax, which streams the parallax deposit on the CPU as just-in-time-compiled LiberTEM user-defined functions @Clausen_2023.
@fig:streaming~a shows the pipeline of `live4d`, which is built on NVIDIA Holoscan @Holoscan.
The frames arrive from the detector control unit over ZeroMQ, compressed with bitshuffle and LZ4 (bslz4), and are gathered into batches, copied to GPU memory, and decompressed there with nvCOMP @nvCOMP.
Each batch can update the virtual BF and ADF images, the parallax deposit, and the direct ptychography numerator.
A browser viewer shows the images, their power spectra, and the pipeline's streaming statistics, and the operator's changes of $C_(1,0)$, $C_(1,2)$, and the rotation take effect between batches.
Parallax and the virtual images process every batch as it arrives.
Direct ptychography costs more per frame, so it runs on a time budget instead: after each batch, it processes frames for a fixed share of the time since the previous batch, by default 40%, and the share is reduced while parallax falls behind, so that it never delays the ingestion of frames.
If it is slower than the detector, the frames it has not reached remain in the store, and it processes them in later intervals, so that it lags behind the scan rather than dropping frames.
`live4d` can also run as a service, in which one pipeline serves consecutive scans and, if set, stops after a given number of them, so that other programs can start it as one step of an automated acquisition.
A running average of the detector frames, shown in its own viewer, helps to center the bright-field disk.

== Automatic tuning

From the stored frames, `live4d` can also calibrate the aberrations and geometry, with the same method as the offline calibration.
At a set interval, it forms virtual BF images from groups of bright-field pixels and measures their shifts by cross-correlation, as in tcBF imaging @Spoth_2017 @Yu_2025 and in parallax imaging with segmented detectors @Seifer_2021.
It then fits the 2 × 2 matrix that maps the tilt of each group to its shift, whose polar decomposition gives $C_(1,0)$, $C_(1,2)$, and the rotation @Varnavides_2023 @quantem.
In the "measure" mode, the viewer shows the median of the last three valid fits beside the operator's settings.
In the "follow" mode, a fit that departs from the current geometry by more than a threshold, for $C_(1,0)$ the larger of a quarter of a depth of field and two standard errors, is applied between batches like an operator's change.
Fits that lack contrast, as happens too near focus, or that fail the checks of the calibration are reported but not applied, and, like direct ptychography, the fit runs in its own share of the time between batches.

#figure(
  image("figures/gd2o3.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    *Gd#sub[2]O#sub[3] nanoparticles at a 1.98 Å step and 30 nm under-focus.* 
    Recording 10, with 512#super[2] positions at 50 µs, unbinned.
    (a) Virtual ADF image.
    (b) Live parallax image at ×4, as saved at the end of the live run.
    (c, d) Parallax and direct ptychography images of the recording at the calibrated geometry, at ×4.
    (e--g) The boxed region in parallax at ×1 and ×4, and in direct ptychography at ×4.
    (h) Power spectrum of (f), with the scan's Nyquist frequency marked.
  ],
) <fig:gd2o3>

== Experimental details

The recordings were taken on a Spectra microscope (Thermo Fisher Scientific) at 200 kV and a 30 mrad convergence semiangle, with a DECTRIS ARINA detector @Stroppa_2023 @Zambon_2023 at a camera length of 25 mm, unbinned (192 × 192~pixels) or with 2 × 2 binning (96 × 96 pixels).
`live4d` ran on an NVIDIA H200 NVL GPU in a workstation next to the microscope, which received the frames from the detector control unit over a direct network link.
The recordings were copied afterward to a server with NVIDIA A40 GPUs for the offline calibration.
Each live run started from a detuned microscope, with the reconstruction set to the target geometry, and the operator manually tuned the defocus and astigmatism on the microscope using the live image and its power spectrum, before recording the scan as a stream of the detector's frames (@tab:recordings).

We calibrated every recording offline, the Gd#sub[2]O#sub[3] recordings from a fit of the parallax shifts and the SrTiO#sub[3] recordings from defocus sweeps of the reconstruction, since the shift fit fails on this strongly scattering lamella.
Three hot pixels saturate in every frame of these recordings and were masked.
We calibrated the apoferritin data with `quantem` @quantem, the aberrations and rotation from the shift of the shadow image between neighboring positions and the step from its Thon rings @Lorenzen_2026, which gave 21.1 Å for the recorded 20 Å with the disk taken as 4 mrad.
We set its bright-field mask at 3.85 mrad, just inside the 4.03 mrad disk, because residual descan moves the outermost ring of pixels across the 270 nm scan, which direct ptychography would turn into low-frequency contrast.

The navigation map of mouse embryonic fibroblasts treated with oligomycin and vitrified on a holey support film was acquired at cryogenic temperature on a Tecnai F20 microscope (Thermo Fisher Scientific) at 200 kV and 21 µs per position, with an ARINA detector binned to 96 × 96 pixels and a SavvyScan scan generator @Seifer_2021, under the control of SerialEM @Mastronarde_2005.

= Results

== Throughput

Before the sessions, we checked on the same GPU that `live4d` keeps up with the detector's maximum frame rate of 120 kHz.
The live runs reported here used longer dwell times, and every one kept up with the scan, at frame rates of 18--83 kHz set by the dwell time and the detector mode (@tab:recordings).
The viewer checks for missing scan positions at the end of a scan, and in the 11 runs whose statistics include this check, none was missing (Supplementary Table S1).
In all but one run, the median host time per batch of 512 frames was 0.7--1.2 ms, well below the 6--28 ms the detector takes to acquire it, and the pipeline held 4--16 GB of GPU memory.

In the unbinned 512#super[2] runs, direct ptychography processed 15--18 thousand frames per second while the detector delivered 18.7 thousand, so it fell behind.
No frames were lost: parallax kept up throughout, and direct ptychography later processed the frames it had fallen behind on, which remained in the store.
Supplementary Video S1 shows live direct ptychography during one of these runs, before SrTiO#sub[3] recording 5.

== Gd#sub[2]O#sub[3] nanoparticles

@fig:gd2o3 shows recording 10, a 512#super[2] scan of Gd#sub[2]O#sub[3] nanoparticles at a 1.98 Å step and 50 µs per frame on the full detector, tuned live to the 30 nm under-focus target.
The live parallax image (@fig:gd2o3~b), saved at the end of the live run, shows the same particles as the offline reconstructions at the calibrated geometry (@fig:gd2o3~c, d) over the whole 101 nm field of view.
At ×4, the output pixel is 0.49 Å, and lattice fringes appear in the particles that lie close to a zone axis (@fig:gd2o3~f, g).
Their reflections lie beyond the scan's Nyquist frequency of 0.25 Å#super[−1] (@fig:gd2o3~h), so they are absent from the ×1 image (@fig:gd2o3~e) and are recovered from the diversity of the bright-field pixels @Varnavides_2026_relaxing.
Over the full field of view, the direct ptychography reconstruction carries less contrast at low spatial frequencies than the parallax reconstruction (@fig:gd2o3~d).

#figure(
  image("figures/live_stills.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    *Stills from the screen recording of a live run while the microscope is tuned.* 
    The live run before Gd#sub[2]O#sub[3] recording 10, with 512#super[2] positions at a 1.98 Å step, 50 µs, no binning, and ×4: the viewer's phase-flipped parallax image (#box[a--d]) and its power spectrum (e--h) at four moments. 
    The run started with the objective 66 nm under-focus by the readout and with $C_(1,2)$ detuned, and the operator corrected $C_(1,2)$ and then the defocus on the microscope while `live4d` kept the target geometry, $C_(1,0) = -300$ Å. 
    Supplementary Video S2 shows the whole run.
  ],
) <fig:live>

== Manual tuning to the target defocus

@fig:live shows four snapshots from the live run leading up to recording 10, taken from Supplementary Video S2.
The run started with the objective 66~nm under-focus by the microscope's readout and with the twofold astigmatism $C_(1,2)$ detuned, while `live4d` reconstructed at the target geometry, $C_(1,0) = -300$ Å.
The operator corrected $C_(1,2)$ and then the defocus on the microscope, using the live image and its power spectrum.
Before $C_(1,2)$ is corrected, the image is smeared along one direction, which gives the streak through the center of the power spectrum, and the ×4 upsampling cannot cancel the scan-grid aliases along it, which gives the off-center copies (@fig:live~e, f).
As the microscope approached the target, the power spectrum became isotropic (@fig:live~g, h), and the particles came into view across the field (@fig:live~d).

For every recording preceded by a live run, @fig:tuning~a compares the defocus at the start of the live run and at the recording, as offsets from the target.
The 512#super[2] Gd#sub[2]O#sub[3] runs started 120--190 Å from the target and were recorded 17--43 Å from it, within about 1.5 depths of field of $lambda\/alpha^2 = 28$ Å.
The 256#super[2] SrTiO#sub[3] runs started closer and ended within 24 Å of the target, except for recording 8, for which the operator found no clear optimum and which ended 190~Å beyond the target.
Recording 8b, with the same settings, was then taken at the nominal defocus without a live run.

The microscope's nominal defocus readout is relative to a zero that the operator sets at the sharpest HAADF image, which is not necessarily $C_(1,0) = 0$, and its scale overstates changes (@fig:tuning~b).
The calibrated $C_(1,0)$ itself refers to an effective plane near the middle of the specimen, since the WPOA projects the specimen into a single slice, and the sharpest HAADF image need not lie at that plane.
Against the calibrated $C_(1,0)$, the readout gives 7.26 ± 0.36 Å per nm for Gd#sub[2]O#sub[3] and 7.79 ± 0.60 Å per nm for SrTiO#sub[3], instead of 10.
Taken at face value, the readout misses the calibrated $C_(1,0)$ of the recordings by up to 102 Å, or 3.7 depths of field for recording 10, and at the operator's zero, in recording 3, the calibrated defocus is −121 Å.
The error of a nominal setting therefore depends on where the zero was set and on how far the lens is driven from it.
Tuning at the acquisition parameters removes both.

== Automatic tuning

We tested automatic tuning on Gd#sub[2]O#sub[3] recording 2, with 256#super[2] positions at a 1.98 Å step and 2 × 2 binning, streamed back at 40 kHz through the vendor's detector simulator with its defocus changed between passes (@fig:autotune).
Each pair of passes was re-rendered at another $C_(1,0)$: −353, −480, −260, −450, and −353 Å.
`live4d` started in the follow mode, detuned to $C_(1,0) = -200$ Å and a rotation of 4.0°, and fitted the whole field of view every 0.5 s.
It applied each change in two steps within 1.1--1.5 s, the first at an intermediate value while the store still held part of the previous pass, and the second within a quarter of a depth of field, or 7 Å, of the new value (@fig:autotune~a).
While the reconstruction lagged the microscope, the live image lost high-frequency contrast, and following the fit restored it (@fig:autotune~#box[c--f]).
None of the 655,360 frames was dropped.

#figure(
  image("figures/defocus_tuning.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    *Tuning the microscope to the target defocus with the live reconstruction.*
    (a) The defocus at the start of each live run (open circles), from the objective focus and the session's readout model, and at the recording (filled), from its calibration, as offsets from the target, with ± one depth of field shaded.
    Gd#sub[2]O#sub[3] recordings 2 and 6 lack a snapshot before the run, and recording 5 (asterisk) was taken at a larger defocus on purpose, where the live image showed the most detail.
    (b) The defocus readout, relative to the operator's zero, against the drift-corrected calibrated $C_(1,0)$, with each session's readout model (dashed) and the readout at face value (dotted).
  ],
) <fig:tuning>

== SrTiO#sub[3]

@fig:sto shows SrTiO#sub[3] near the [001] zone axis in two regimes.
Near focus, at a 0.247 Å step and a 5 nm under-focus target, the scan already samples the full bright-field band, and the live parallax image at ×1 resolves the atomic columns as the offline parallax and direct ptychography images do (@fig:sto~#box[b--d]).
At a four times larger step of 0.988~Å and a 15 nm under-focus target, the ×1 image is aliased (@fig:sto~g).
At ×4, whose output pixel equals the near-focus step, the lattice is recovered (@fig:sto~h, i), with reflections beyond the scan's Nyquist frequency of 0.51 Å#super[−1] (@fig:sto~j).
At the same dwell time, the large-step acquisition covers the same area with a sixteenth of the dose (@tab:recordings).
The lamella scatters strongly with its diffraction patterns showing Kikuchi bands, so the shift fit fails on it, and the SrTiO#sub[3] recordings were calibrated from defocus sweeps of the reconstruction instead.

== Offline iterative ptychography

Acquisitions in the defocused, large-step regime are often analyzed using offline iterative ptychography, which starts from the same geometry as the direct methods: the scan rotation and step, and the defocus and astigmatism of the probe.
@fig:iterative takes the central 128#super[2] positions of SrTiO#sub[3] recording 9, at a 0.988 Å step and a 15 nm under-focus target, and reconstructs them by multislice ptychography @Maiden_2012 @Chen_2021 with an in-house code under development, at the geometry calibrated from its live session.
The model is 54~nm thick in 18 slices of 3 nm, and the probe, of four mixed-state modes of equal weight @Thibault_2013 @Chen_2020, starts from the calibrated $C_(1,0) = -144$ Å, referred to mid-thickness, with the scan step reduced by 1.5% and 3.8% along the slow and fast axes.
The crystal lies about 5~mrad off the zone axis, which we map over the field from the position-averaged diffraction patterns of the same recording and model as a tilted propagation between the slices.
The probe is refined slowly and held fixed for the last 25 of 125 iterations in batches of 64 positions, and the positions are not refined.
In the last 15 iterations, an L1 step lowers the projected phase above its floor by up to 0.06 rad per iteration.
It removes the faint bridges between neighboring columns but also weakens the O columns, which remain visible without it (Supplementary Figure S1).

#figure(
  image("figures/autotune.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    *Automatic tuning follows the microscope's defocus.*
    Gd#sub[2]O#sub[3] recording 2 streamed through the detector simulator at 40 kHz, with each pair of passes re-rendered at another $C_(1,0)$, while `live4d` fitted the whole field every 0.5 s in the follow mode.
    (a) $C_(1,0)$ of the microscope (gray), of each fit (blue, ± bootstrap error), and in use by the reconstruction (orange).
    (b) The fitted rotation and the rotation in use, against the offline calibration (band: ± one standard error).
    (c--e) The live parallax image at the times marked in (a): matched, after the microscope moved to −480 Å, and after the fit was applied.
    (f) Radial power spectra of (c--e).
  ],
) <fig:autotune>

The reconstruction converges to the lattice of the ×4 direct ptychography image (@fig:iterative~a, e).
Unlike direct ptychography, it resolves the O columns between the cation columns, while the Sr and TiO columns look alike (@fig:iterative~b, f).
In the unit-cell average, the O sites stand out from the bridges between O and cation columns, whereas in direct ptychography they are fainter than the bridges (@fig:iterative~c, g).
We note the reconstruction took 55~min on one H200 GPU shared with other jobs, while the acquisition of these positions took only 0.8 s.

#figure(
  image("figures/srtio3.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    *SrTiO#sub[3] near the [001] zone axis, in two regimes.*
    (a--e) The near-focus set, recording 5, with 512#super[2] positions at a 0.247 Å step, a 5 nm under-focus target, 50 µs, and no binning: virtual ADF over the 12.6 nm field of view, the live parallax image and the offline parallax and direct ptychography images at ×1 over the boxed region, and the power spectrum of (c).
    (f--j) The large-step set, recording 7, with 256#super[2] positions at a 0.988 Å step, a 15 nm under-focus target, 20 µs, and 2 × 2 binning: virtual ADF over the 25.3 nm field of view, parallax at ×1 and ×4 and direct ptychography at ×4 over the boxed region, and the power spectrum of (h), with the scan's Nyquist frequency marked.
  ],
) <fig:sto>

== Rapid navigation with SerialEM

Because `live4d` can run as a service, it can be built into automated acquisitions driven by microscope-control software such as SerialEM @Mastronarde_2005.
One such task is navigation, in which large areas are mapped at low magnification to find the regions of interest before high-resolution imaging or tomography.
Navigation maps can span thousands of square micrometers, yet need a pixel size of a few nanometers to recognize features such as particles, grains, and defects in materials, or organelles and the contacts between them in cells @Wolf_2014.
With an annular detector, the pixel size is the scan step, so the time and dose of a map grow with the square of the sampling.
Upsampled parallax imaging decouples the two, with an output pixel several times finer than the step.

We implemented such a workflow with SavvyScan @Seifer_2021 @Seifer_2023 and SerialEM controlling the acquisition.
Each tile of the montage is a scan of 256#super[2] positions at a step $s = 9.5$~nm, with a 4 mrad convergence semiangle and an angular sampling $lambda Delta k$ of 0.126 mrad per detector pixel.
We set the upsampling to $U = 8$ and started the reconstruction at the defocus
$
  abs(C_(1,0)) = s / (U lambda Delta k),
$ <eq:sync>
at which the parallax shifts of neighboring detector pixels differ by one output pixel, so that each frame's deposits fill the output grid around its scan position without gaps.
This is the synchronization condition of the shadow montage @Seifer_2026, here $abs(C_(1,0)) = 9.5$ µm, where the probe spans about eight steps.
At a smaller defocus, the deposits lie closer together and still fill the grid.
The image is then averaged over 2 × 2 output pixels to raise its signal-to-noise ratio, for an effective ×4 upsampling and a 2.4 nm pixel.
At the start of a session, the operator centers the bright-field disk using the running average of the frames.

A script then reads the microscope and scan settings from SerialEM, calibrates the rotation between the scan and the detector from a scan with a defocused probe, and writes both into the `live4d` configuration.
For each map, the operator defines its center and size in the SerialEM Navigator, and a second script starts `live4d` for the number of tiles in the montage.
`live4d` reconstructs each tile as its frames arrive, and in the follow mode of automatic tuning it sets the $C_(1,0)$ of the reconstruction to the defocus fitted on each tile, while the upsampling stays fixed.
The browser viewer shows each tile as it is streamed and tuned, and once the montage is complete, the script writes the parallax tiles to an MRC stack with their positions in the montage and adds it to the Navigator, where SerialEM assembles it into a map next to the HAADF map of the same scans (@fig:navigation), without any offline processing.

@fig:navigation shows such a map of a vitrified mouse embryonic fibroblast treated with oligomycin, in which the 8 × 8 tiles of 1,024#super[2] output pixels give a map of about 6,700#super[2] pixels at 2.4 nm, covering 16#super[2] µm#super[2] in 8 min with 1,500 electrons per detector frame.
As the bright-field disk moves across the detector during each scan, the background of the parallax tiles ramps by about 5% along each scan axis, which shows as a checkerboard in the assembled map (@fig:navigation~b).
Dividing the tiles by their average background before blending them removes it (@fig:navigation~c).
The organelles and their membranes, which the HAADF map shows only coarsely, are resolved in the parallax map (@fig:navigation~#box[d--g]).
The cell appears partially dehydrated, which enhances this contrast beyond what fully hydrated cells usually show in projection.
An HAADF map at this pixel size would need 16 times as many positions, and shortening the dwell time to compensate is limited at low magnification by the inertia of the scan coils.
Adding each tile to the Navigator map once completed would let the operator navigate during the montage, and more detector pixels across the disk would allow higher upsampling.


#figure(
  image("figures/iterative_ptychography.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    *Multislice ptychography of a SrTiO#sub[3] recording tuned with `live4d`, against direct ptychography.*
    Recording 9, with 256#super[2] positions at a 0.988 Å step, a 15 nm under-focus target, 50 µs, and no binning, over its central 128#super[2] positions.
    (a--d) Direct ptychography at ×4, resampled onto the multislice grid: the field, a 2 nm region with one unit cell, the unit-cell average over the field, and the power spectrum with the scan's Nyquist frequency marked.
    A and B are the cation columns, and O the pure O columns.
    (e--h) The same for the projected phase of the multislice reconstruction, the sum of its 18 slices, with the L1 step.
  ],
) <fig:iterative>

= Discussion

Streaming the reconstructions relies on a few simplifications, which we discuss here together with the practical limits of the current implementation.
The streaming reconstructions use a parametric, fully-coherent probe with only $C_(1,0)$ and $C_(1,2)$, under the WPOA.
This often suffices for tuning defocused, large-step acquisitions intended for iterative ptychography, since defocus and twofold astigmatism dominate the aberrations of a probe-corrected instrument @Varnavides_2026_abcs.
Even on the SrTiO#sub[3] lamella, where multiple scattering defeats the shift fit, the live image showed the lattice clearly enough to tune on.
Higher-order aberrations, partial coherence, and multiple scattering are left to iterative reconstruction.
Including them would complicate the per-frame updates and the fit for little gain in tuning, where defocus and astigmatism are what the operator adjusts.

The deposits wrap around the output grid, so a margin of about one parallax shift at the image edges is unreliable.
Residual descan moves the bright-field disk across the detector in scans over large areas at low magnification, which is why the apoferritin mask was kept inside the disk edge and the navigation tiles needed a flat field.
While `live4d` does not yet correct descan, shifting each frame by the disk displacement calibrated at its position would be straightforward to add.
The three hot pixels lie outside the bright-field disk and so do not enter parallax or direct ptychography, but they must be masked for virtual ADF images, dose estimates, and iterative reconstructions.
With other detectors or camera lengths, dead or hot pixels can fall inside the disk, and would then need to be excluded from the bright-field mask as well.

The direct methods determine the defocus only relative to the scan step, since the parallax shifts measure $C_(1,0)$ over the step.
In our recordings, the lattice spacings indicate that the nominal step is about 3% too large for SrTiO#sub[3] and 5% for Gd#sub[2]O#sub[3], so the calibrated $C_(1,0)$ carries the same error, and an absolute scale needs an internal standard.
Without a lattice, the shadow image in each frame measures the step against the detector's angular sampling instead, since its Thon rings fix the defocus and its shift between neighboring positions then fixes the step @Lorenzen_2026.
The scale then rests on the convergence angle, and Li et al.’s 20.6 Å step for the apoferritin data @Li_2026 would agree with our 21.1 Å for a disk of 4.1 rather than 4 mrad.

Because direct ptychography runs only for its share of the time, it keeps up with the detector only if, while it runs, it processes frames at least 2.5 times as fast as they arrive at the default share of 40%.
In the unbinned 512#super[2] runs its average rate fell short of the frame rate by 4--20%, and binning, lower upsampling, or a larger share would close this gap.
Automatic tuning likewise runs in its own share of the time, and at present it displays the measured geometry or updates the reconstruction to match the microscope.
A natural next step is to drive the lenses from the fitted values, for example through SerialEM or the microscope's scripting interface, so that the pipeline tunes the microscope itself, as automated aberration correction by Bayesian optimization does @Pattison_2025, but with the defocus and astigmatism measured from the frames rather than optimized over.

Event-based detectors, which report individual electron arrivals rather than frames @Jannis_2022, could be streamed in the same way, since both reconstructions are linear in the measured intensities and so apply per electron as well as per frame @Pelz_2022.
Processing per event costs in proportion to a frame's counts, and per frame in proportion to the number of bright-field pixels.
In our recordings, a binned frame holds at least 13,000 counts over about 2,800 bright-field pixels, and an unbinned frame at least 66,000 over about 11,000, so processing per frame is cheaper.

#figure(
  image("figures/serialem_navigation.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    *A navigation map of a vitrified cell, partially dehydrated to enhance contrast, reconstructed live with `live4d` under SerialEM.*
    An 8 × 8 montage of a mouse embryonic fibroblast treated with oligomycin, with tiles of 256#super[2] positions at a 9.5 nm step and a 4 mrad semiangle, reconstructed by `live4d` in the follow mode from $abs(C_(1,0)) = 9.5$ µm (@eq:sync).
    (a) HAADF map, recorded during the same scans and registered to the parallax map.
    (b) Parallax map at ×4 and 2.4 nm per pixel, with the tiles placed as recorded, as in the SerialEM Navigator.
    (c) The same tiles divided by their average background and blended in the overlaps.
    (d--g) The boxed regions, 2 µm and 1 µm across, in HAADF and parallax.
  ],
) <fig:navigation>

= Conclusions

In this work, we have shown that parallax imaging and direct ptychography can be streamed as frames arrive, keeping up with a pixelated detector at its maximum frame rate of 120 kHz providing a phase image at the acquisition parameters of interest.
This includes the defocused, large-step regime, in which acquisitions for iterative ptychography are usually taken blind.
On Gd#sub[2]O#sub[3] nanoparticles and a SrTiO#sub[3] lamella, tuning by hand with the live image brought the defocus to within about 1.5 depths of field of the target, whereas the microscope's readout, taken at face value, was off by up to 3.7.
With upsampling, the live images resolve lattice fringes beyond the scan's Nyquist frequency, and the pipeline can also fit the defocus, astigmatism, and rotation as the frames arrive.
The geometry calibrated from a live session then seeds iterative ptychography, so that a tuned acquisition can go straight to offline reconstruction.
Run under SerialEM, the pipeline also reconstructs navigation maps during the acquisition from a sixteenth of the positions of an HAADF map at the same pixel size.

= Data statement

The recordings, offline reconstructions, and navigation montages supporting the findings of this study are available on Zenodo at #link("https://doi.org/10.5281/zenodo.25185685")[doi.org/10.5281/zenodo.25185685].
The apoferritin data are available on EMPIAR as EMPIAR-12236 @Kucukoglu_2024.
The scripts that generate the figures are available on #link("https://github.com/curiousbeams/paper-mm-pico2026-streaming-direct-ptychography")[GitHub], and `live4d` at #link("https://github.com/electronmicroscopy/live4d")[github.com/electronmicroscopy/live4d].

= Author contributions

G.V. conceived the streaming algorithms in discussion with C.O. and M.E.
B.K. and D.L. implemented the streaming framework, from the DECTRIS detector to NVIDIA GPUs.
B.K. and G.V. tested the system on a microscope with P.P. and S.Y. and obtained the first experimental reconstructions.
B.K., D.L., S.L., and C.O. finalized the streaming framework and tested it on a range of imaging modalities.
P.P. and S.Y. recorded the Gd#sub[2]O#sub[3] and SrTiO#sub[3] data and performed the iterative reconstruction.
S.S. and M.E. recorded the cryo-STEM data and implemented the navigation application.
B.K., S.Y., P.P., and G.V. analyzed the data and wrote the first draft of the manuscript, and all authors commented on it and read and approved the final manuscript.

= Acknowledgments

We thank Dieter Weber and Alexander Clausen (Ernst Ruska-Centre, Forschungszentrum Jülich) for discussions and for their help implementing an early streaming version in #link("https://github.com/LiberTEM/LiberTEM-parallax")[LiberTEM-parallax].
Peter Ercius and Stephanie Ribet (National Center for Electron Microscopy, Lawrence Berkeley National Laboratory) discussed and helped implement an early near-realtime version of parallax imaging in their #link("https://github.com/NERSC/interactEM")[interactEM] framework.
Dasol Yoon, Cedric Lim, Arthur McCray, and Andrew Barnum (Stanford University) and Toma Susi and Clemens Mangler helped test the streaming algorithms on their respective microscopes.
A preprint of this manuscript was previously made available on arXiv:2612.22062 as #cite(<Kucukoglu_2026>, form: "prose").

= Funding sources

SL and CO acknowledge funding support from the Accelerated Materials Design & Discovery Program in the Toyota Research Institute.
This work received funding from the European Research Council (ERC) under the Horizon Europe research and innovation program (Grant Agreement Nos. 101055413, CryoSTEM; 101164581, HyperScaleEM; and 101301679, BEAMSurf).
Views and opinions expressed are, however, those of the authors only and do not necessarily reflect those of the European Union or the European Research Council Executive Agency. Neither the European Union nor the granting authority can be held responsible.

= Declaration of generative AI use

During the preparation of this work, the authors used Claude Opus 5.5 to write and debug scripts for data analysis and reconstruction, to generate code for data visualization and figure plotting, and to edit the manuscript text.
After using this tool, the authors reviewed and edited the content, checked the validity and reproducibility of the generated figures, and take full responsibility for the content of the published article.

= Competing interests

B.K. is an employee of DECTRIS AG, which manufactures the ARINA detector, and D.L. of NVIDIA, whose Holoscan SDK and GPUs this work uses.
The other authors declare no competing interests.

#bibliography(
  "references.bib",
  // style: "american-geophysical-union"
  style: "springer-basic-author-date"
)

