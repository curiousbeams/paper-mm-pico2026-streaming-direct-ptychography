#import "@preview/pubmatter:0.2.2"
#import "@preview/lovelace:0.3.0": pseudocode-list
#import "@preview/equate:0.3.2": equate

#let fm = pubmatter.load(
  (
    authors: (
      (
        name: "Berk Küçükoğlu",
        // email: "kucukogluberk@gmail.com",
        orcid: "0000-0002-5544-4392",
        affiliations: "DECTRIS AG, Baden-Daettwil, Switzerland",
      ),
      (
        name: "Shengbo You",
        // email: "shengbo.you@fau.de",
        orcid: "0009-0008-0739-9903",
        affiliations: "Institute of Micro- and Nanostructure Research (IMN) & Center for Nanoanalysis and Electron Microscopy (CENEM), Friedrich Alexander-UniversitätErlangen-Nürnberg, IZNF, Erlangen, Germany",
      ),
      (
        name: "[Stanford / Dectris / NVIDIA authors]",
        affiliations: "Department of Materials Science and Engineering, Stanford University, Stanford, CA, USA",
      ),
      (
        name: "Philipp Pelz",
        email: "philipp.pelz@fau.de",
        orcid: "0000-0002-8009-4515",
        affiliations: "Institute of Micro- and Nanostructure Research (IMN) & Center for Nanoanalysis and Electron Microscopy (CENEM), Friedrich Alexander-UniversitätErlangen-Nürnberg, IZNF, Erlangen, Germany",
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
      Streaming Direct Ptychography
    ],
    subtitle: [
      Live parallax and optimum bright-field imaging to guide defocused, large step-size 4D-STEM acquisitions
    ],
    abstract: [
      Some thoughts (not all necessary in abstract, some in introduction, methods, results etc):
      - Phase retrieval powerful technique.
      - Direct methods shown to be very robust, often comparable to iterative methods but much much faster.
      - Ability to record data live on the microscope, as the beam is scanned -- very very useful, especially for dose-sensitive samples (also make connection with direct ptycho dose-efficiency)
      - Usually, live imaging is done with the HAADF detector for two reasons, (both of which redundant now):
        - monolithic detectors can keep up with \<100 us dwell times; modern pixelated detectors scan />100 kHz 
        - processing is trivial (integration); fast GPU-accelerated algorithms (parallax, OBF) etc exist now
      - Long history of live 4D methods: rICOM (EMAT), iCOM, SSB, WDD (Julich), more recently OBF (Tokyo group, but not for pixelated yet?), most recently event-based WDD (EMAT), see also references in all these
        - These all work well for in-focus, Nyquist-sampled acquisitions, where the HAADF channel is already sufficient in most cases..
        - Recent work (Varnavides) showed that parallax imaging and direct ptycho can work well at large step-sizes, using upsampling (vBF diversity, not Fourier-upsampling). 
      - This is much more amenable to recent acquisition modalities, where one has a large defocused probe and takes large step-sizes -- which are processed offline using iterative ptychography.
        - Usually, those acquisitions are "blind". You find your ROI, focus using the HAADF, blank the beam, defocus to a nominal value, un-blank and acquire 4D-STEM dataset.
      - This work introduces live parallax and OBF streaming, which can keep up with the fastest frame-based detector, Dectris ARINA \@120 kHz, by streaming the counted electrons straight from the detector to GPU VRAM, using the NVIDIA holoscan framework.
        - This works equally well at the in-focus, Nyquist acquisitions, the other regimes operate at, but also for the regime explained above, providing live upsampling (and thus atomic resolution recons).
        - This allows the operator to tune the microscope (defocus, residual aberrations like stig) at the acquisition parameters of interest, and ensure matching with the target (not nominal) parameters.
          This is important as defocus is chosen to achieve a specific overlap necessary for offline iterative ptychography processing.
      - We show two live acquisition examples, Gd2O3 nanoparticles (large FOV, upsampling; low spatial frequencies), and fully-periodic FOV of an on-zone STO (near and out-of focus). 
      - Also simulated examples on apoferritin (?), talk about why OBF instead of SSB, explain why real-space convolution kernels are slow when the probe is large / needs truncation / windowing that smooths etc.
    ],
    keywords: (
      "scanning transmission electron microscopy",
      "phase retrieval",
      "direct ptychography",
      "live imaging"
    )
  ),
)

// MyST Theme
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

#show: equate.with(sub-numbering: false,number-mode:"label")
#set math.equation(numbering: "(1)", supplement: "Eq. ")

#show figure: align.with(center)
#show figure: set text(8pt)
#show figure.caption: align.with(left)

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

// #show: word-count
#let diaer = "\u{308}"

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

- Phase retrieval and dose efficiency: direct methods are robust and fast, with statistically reliable information comparable to iterative methods @Varnavides_2026_abcs @Varnavides_2026_ssnr @Bennemann_2026 @Ma_2026_information.
- Practitioners already tune the microscope live with BF/HAADF. It would be useful to have ptychographic imaging live in the same way, as a different signal to tune with.
- "Live" is overloaded, since a whole acquisition can take under a second and full-frame processing is fast. We use "streaming" for methods that can update the reconstruction one probe position at a time; in practice frames are batched, since a 10 µs frame is far faster than any useful display rate.
- Prior live and streaming phase imaging: iDPC @Yucelen_2018, live SSB @Strauch_2021 @Pelz_2022, riCOM @Yu_2022 @Jannis_2022, live WDD @Bangun_2023, LiberTEM with ARINA @Clausen_2023, live iterative ptychography @Weber_2024, streaming to HPC @Welborn_2024, OBF @Ooe_2021 @Ooe_2023 @Ooe_2024 @Ooe_2026, event-driven acquisition and progressive WDD @Annys_2025 @LalandecRobert_2026.
- These demonstrations used a focused probe and dense scan steps. GPRI decouples the reconstruction grid from the scan, but notes that strongly defocused probes make its kernels too large @LalandecRobert_2026.
- Defocused, large step-size acquisitions for iterative ptychography @Hue_2010 @Song_2019 @Chen_2020 @Chen_2021 @Pei_2023 @Kucukoglu_2024: defocus sets the probe overlap @Bunk_2008 @Edo_2013, and the acquisition is taken blind (focus on HAADF, blank, set the nominal defocus, acquire) (@fig:concept).

#figure(
  image("figures/fig01.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    Blind and guided acquisitions for defocused, large step-size ptychography.
    (a) The usual workflow: focus on the HAADF image, blank the beam, set a nominal defocus, and record the 4D-STEM data; the true defocus and astigmatism are known only after offline processing.
    (b) Streaming direct ptychography: the parallax and OBF images are reconstructed frame by frame at the target settings, so the operator can tune C10 and A1 on the microscope until the live image and its power spectrum match the target, and then record.
    (c) Sampling regimes: the scan step relative to the Nyquist step of the full bright-field band, $lambda\/(4 alpha)$, against the probe diameter relative to the diffraction limit $lambda\/alpha$. Diagonal lines mark equal probe overlap. Squares are event-based WDD demonstrations with a focused probe @LalandecRobert_2026, and circles are the acquisitions in this work.
  ],
) <fig:concept>
- Parallax and direct ptychography work at large steps with upsampling @Varnavides_2026_relaxing @Yu_2025 @Ma_2026_aberrations @Zeltmann_2025.
- This work: streaming parallax and OBF that keep up with the detector at up to 120 kHz, with live tuning at the acquisition parameters of interest; demonstrations on Gd#sub[2]O#sub[3] and SrTiO#sub[3]; a streamed replay of cryo apoferritin; and iterative ptychography of a tuned acquisition.

= Methods

== Streaming parallax

- Per-frame deposit of each bright-field pixel at its parallax shift on an upsampled grid; upsampling from virtual-BF diversity @Varnavides_2026_relaxing (@fig:streaming b).

#figure(
  image("figures/fig02.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    Streaming parallax and OBF.
    (a) Detector frames reach GPU memory, compressed over the network or by RDMA, where they are decoded and batched. Each batch updates the virtual BF and ADF images, the parallax deposit, and the OBF numerator. The browser viewer shows the images, their power spectra, and the pipeline's telemetry, and its tuning of C10, C12, and rotation applies between batches. OBF runs in a fixed share of each frame interval.
    (b) Parallax, for one frame of Gd#sub[2]O#sub[3] recording 4: the frame on the detector (bright-field disk outlined), the parallax shift of each bright-field pixel, and the frame's deposit on the ×4 output grid around its scan position (scan grid in gray).
    (c) OBF, for the same frame: its bright-field intensities normalized by the mean pattern $m$, $V = I\/m - 1$; its contribution to the OBF image at ×4; and the Gram, the data-independent normalization applied once per spatial frequency at readout (log scale).
  ],
) <fig:streaming>
- The same construction as the shadow montage @Seifer_2021 @Seifer_2026, which written per frame streams naturally.
- Phase flip and Fourier filters at readout, by linearity; the latest-frame store for continuous scanning and exact retuning.

== Streaming optimum bright-field ptychography

- OBF numerator as a per-frame detector cross-correlation; the Gram normalization applied once per spatial frequency at readout (@fig:streaming c).
- Why OBF rather than SSB (per-pixel normalization breaks the factorization) or the matched filter (noise amplification), with SSNR from @Varnavides_2026_ssnr.
- Real-space kernels grow with the probe size relative to the output pixel; the correlation route's patch is set by the detector sampling.
- No limit on dose: per-frame cost does not depend on counts, so sparse and dense acquisitions scale the same way.

== Streaming pipeline

- Detector frames stream into GPU memory @Holoscan; parallax, OBF, and virtual detectors update per batch; the viewer applies tuning between batches (@fig:streaming a).
- OBF takes a fixed share of each frame interval and yields when the pipeline is busy, so it never stalls ingestion.

== Experimental details

- Spectra 200 kV, 30 mrad, ARINA @Stroppa_2023 @Zambon_2023 at 25 mm camera length, binned and unbinned; H200 GPU.
- Protocol: detuned start, live tuning on the microscope, then a recorded scan; offline calibration of every recording (@tab:recordings).

#figure(
  include "tables/table01_recordings.typ",
  placement: top,
  scope: "parent",
  caption: [
    The recordings. Scan, step, dwell time, detector binning, dose (mean counts per frame over the scan step squared, with the hot pixels masked), the microscope's defocus readout relative to the operator's zero, and the calibrated C10. The near-focus SrTiO#sub[3] recordings are not calibrated (—), since their lattice alone cannot fix the defocus.
  ],
) <tab:recordings>

= Results

== Throughput

Every live run kept up with the scan (@tab:live). The frame rates ranged from 18 to 83 kHz, set by the dwell time and the detector mode, and none of the runs whose telemetry counts missing positions lost one. In all but one run, the median host time per batch of 512 frames was 0.7--1.2 ms, well below the 6--28 ms the detector takes to acquire the batch, and the pipeline held 4--16 GB of GPU memory. Before the sessions, we checked on the same H200 GPU that live4d keeps up with the detector at its maximum frame rate of 120 kHz.

In the unbinned 512#super[2] runs, OBF processed 15--18 thousand frames per second while the detector delivered 18.7 thousand, so it fell behind during the scan. No frames were lost, since parallax kept up throughout and OBF caught up by sweeping the frames held in the store.

#figure(
  include "tables/table02_live.typ",
  placement: top,
  scope: "parent",
  caption: [
    The live runs, from each run's viewer telemetry: the frame rate live4d kept, the frames it processed while the operator tuned, the run's length, missing positions (— where the telemetry does not count them), the host time per 512-frame batch (median and 95th percentile), and the GPU memory in use.
  ],
) <tab:live>

== Gd#sub[2]O#sub[3] nanoparticles

@fig:gd2o3 shows recording 10, a 512#super[2] scan of Gd#sub[2]O#sub[3] nanoparticles at a 1.98 Å step and 50 µs per frame on the full detector, tuned live to the 30 nm under-focus target. The live parallax image (@fig:gd2o3 b), saved at the end of the live run, shows the same particles as the offline reconstructions at the calibrated geometry (@fig:gd2o3 c, d) over the whole 101 nm field of view. At ×4, the output pixel is 0.49 Å, and lattice fringes appear in the particles that lie close to a zone axis (@fig:gd2o3 f, g). Their reflections lie beyond the scan's Nyquist frequency of 0.25 Å#super[−1] (@fig:gd2o3 h), so they are absent from the ×1 image (@fig:gd2o3 e) and are recovered from the diversity of the bright-field pixels @Varnavides_2026_relaxing. Over the full field of view, the OBF image carries less contrast at low spatial frequencies than parallax (@fig:gd2o3 d).

#figure(
  image("figures/fig03_gd2o3.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    Gd#sub[2]O#sub[3] nanoparticles at a 1.98 Å step and 30 nm under-focus (recording 10: 512#super[2] positions, 50 µs, unbinned).
    (a) Virtual ADF image from the recorded frames.
    (b) Live parallax image at ×4, as saved at the end of the live run.
    (c, d) Parallax and OBF images of the recording at the calibrated geometry, at ×4.
    (e--g) The boxed region in parallax at ×1 and ×4, and in OBF at ×4.
    (h) Power spectrum of (f), with the scan's Nyquist frequency marked.
  ],
) <fig:gd2o3>

== Tuning to the target defocus

@fig:live shows four moments of the live run before recording 10, taken from Supplementary Video S3. The run started with the objective 66 nm under-focus by the microscope's readout and with twofold astigmatism (A1) detuned, while live4d reconstructed at the target geometry (C10 = −300 Å). The operator corrected A1 and then defocus on the microscope, guided by the live image and its power spectrum. As the microscope approached the target, the streaks of the astigmatic power spectrum (@fig:live e, f) gave way to an isotropic one (@fig:live g, h), and the particles came into view across the field (@fig:live d).

#figure(
  image("figures/fig05_live.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    Stills from the screen recording of a live run, while the microscope is tuned. The live run before recording 10 (Gd#sub[2]O#sub[3], 512#super[2] positions at 1.98 Å, 50 µs, unbinned, ×4): the viewer's phase-flipped parallax image (a--d) and its power spectrum (e--h), as displayed, at four moments. The run started with the objective 66 nm under-focus by the readout and with A1 detuned; the operator corrected A1 and then defocus on the microscope while live4d kept the target geometry (C10 = −300 Å). Supplementary Video S3 is the whole recording.
  ],
) <fig:live>

@fig:tuning a compares, for every recording preceded by a live run, the defocus when the live run started with the defocus at the recording, both as offsets from the target. The 512#super[2] Gd#sub[2]O#sub[3] runs started 120--190 Å from the target and were recorded 17--43 Å from it, within about 1.5 depths of field ($lambda\/alpha^2 = 28$ Å). The 256#super[2] SrTiO#sub[3] runs started closer and ended within 24 Å of the target, except for recording 8, which was taken 190 Å beyond it.

The calibrations also show why a nominal defocus misses the true one. The microscope's defocus readout is relative to a zero that the operator sets at the sharpest HAADF image, which is not C10 = 0, and its scale overstates changes (@fig:tuning b). Against the calibrated C10, the readout gives 7.26 ± 0.36 Å per nm for Gd#sub[2]O#sub[3] and 7.79 ± 0.60 Å per nm for SrTiO#sub[3], rather than 10 Å per nm. The error of a nominal setting therefore depends on where the zero was set and on how far the lens is driven from it, and tuning at the acquisition parameters removes both.

#figure(
  image("figures/fig04_tuning.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    Tuning the microscope to the target defocus with the live reconstruction.
    (a) Each recording with a live tuning run: the defocus when the live run started (open circles) and at the recording (filled), as offsets from the target C10. The start is the microscope's objective focus at that moment, converted with the session's readout model, and the end is the offline calibration of the recording. The band is ± one depth of field, $lambda\/alpha^2$. The operator chose another defocus on purpose for the recording marked \*.
    (b) The microscope's defocus readout, relative to the operator's zero at the sharpest HAADF image, against the calibrated C10 of every recording that can be calibrated, corrected for each session's drift at a fixed lens setting. Dashed lines are each session's readout model, fitted to its recordings, and the dotted line is the readout taken at face value (10 Å per nm).
  ],
) <fig:tuning>

== SrTiO#sub[3]

@fig:sto shows SrTiO#sub[3] near the [001] zone axis in two regimes. Near focus, at a 0.247 Å step and a 5 nm under-focus target, the scan already samples the full bright-field band, and the live parallax image at ×1 resolves the atomic columns as the offline parallax and OBF images do (@fig:sto b--d). At a four times larger step of 0.988 Å and a 15 nm under-focus target, the ×1 image is aliased (@fig:sto g). At ×4, whose output pixel equals the near-focus step, the lattice is recovered (@fig:sto h, i), with reflections beyond the scan's Nyquist frequency of 0.51 Å#super[−1] (@fig:sto j). At the same dwell time, the large-step acquisition covers the same area with a sixteenth of the dose (@tab:recordings).

The lamella scatters strongly. The shift fit that calibrates the Gd#sub[2]O#sub[3] recordings fails on it, and its diffraction patterns show Kikuchi bands, so the SrTiO#sub[3] recordings were calibrated from defocus sweeps of the reconstruction instead.

#figure(
  image("figures/fig06_sto.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    SrTiO#sub[3] near the [001] zone axis, in two regimes.
    (a--e) The near-focus set (recording 5: 512#super[2] positions at a 0.247 Å step, target 5 nm under-focus, 50 µs, unbinned): virtual ADF over the 12.6 nm field of view; the live parallax image and the offline parallax and OBF images at ×1 over the boxed region; and the power spectrum of (c).
    (f--j) The large-step set (recording 7: 256#super[2] positions at a 0.988 Å step, target 15 nm under-focus, 20 µs, 2×2 binning): virtual ADF over the 25.3 nm field of view; parallax at ×1 and ×4, and OBF at ×4, over the boxed region; and the power spectrum of (h), with the scan's Nyquist frequency marked.
  ],
) <fig:sto>

== Cryo apoferritin

To test streaming with a much larger probe, we replayed an experimental cryo acquisition of apoferritin @Kucukoglu_2024 frame by frame through live4d (@fig:apoferritin). At 300 kV, its 4 mrad probe at 1.56 µm defocus is about 125 Å across, and it was scanned over 128#super[2] positions at a 20 Å step. The parallax image builds up as the scan proceeds (@fig:apoferritin a--d), as it would on the microscope. At ×4 the protein shells are resolved (@fig:apoferritin g), with signal beyond the scan's Nyquist frequency of 0.025 Å#super[−1] (@fig:apoferritin h). The bright-field mask was set at 3.85 mrad, just inside the 4.03 mrad disk, because residual descan moves the outermost ring of pixels across the 256 nm scan, which OBF would turn into low-frequency contrast.

#figure(
  image("figures/fig07_apoferritin.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    A cryo apoferritin acquisition streamed through live4d (EMPIAR-12236 @Kucukoglu_2024; 300 kV, 4 mrad, 128#super[2] positions at 20 Å, C10 ≈ 1.56 µm).
    (a--d) The phase-flipped parallax image at ×4 as the viewer shows it mid-scan, after a quarter, half, three quarters, and all of the frames.
    (e) OBF at ×4 of all the frames.
    (f, g) The boxed region in parallax at ×2 and ×4.
    (h) Power spectrum of the ×4 parallax image, with the scan's Nyquist frequency marked.
  ],
) <fig:apoferritin>

== Iterative ptychography of a tuned acquisition

Acquisitions in the defocused, large-step regime are meant for offline iterative ptychography, which starts from the same geometry as the direct methods: the scan rotation and step, and the defocus and astigmatism of the probe. @fig:iterative takes the central 128#super[2] positions of SrTiO#sub[3] recording 9 (0.988 Å step, 15 nm under-focus target) at the geometry calibrated from its live session (C10 = −144 Å), and reconstructs them with PtyRAD @Lee_2025 as a single slice with four probe modes (mixed state @Thibault_2013 @Chen_2020). The probe starts from the calibrated aberrations and is refined from the first iteration, with no further search over the geometry.

The reconstruction converges to the lattice of the ×4 OBF image, with the same reflections beyond the scan's Nyquist frequency (@fig:iterative c, f). Its signal-to-background ratio at the lattice reflections is a median 1.5 times that of OBF. The median is taken over the reflections clearly present in OBF, leaving out those near the harmonics of the scan grid, which a reconstruction of a regular scan can carry as an artifact. The reconstruction shows no structure that OBF lacks, however: in both, the Sr and TiO columns look alike and the O columns are not resolved. Multislice models @Maiden_2012 @Chen_2021, refined probe positions, a corrected scan step, and patterns padded beyond the edge of the detector, which reaches 1.6 times the convergence semi-angle, did not change this. On this thick, strongly scattering lamella, the iterative reconstruction recovers the lattice with less noise but no further detail. It took 6.5 min on one A40 GPU, while the acquisition of these positions took 0.8 s.

#figure(
  image("figures/fig08_iterative.pdf", width: 100%),
  placement: top,
  scope: "parent",
  caption: [
    Iterative ptychography of a SrTiO#sub[3] recording tuned with live4d, against OBF at the same geometry.
    Recording 9 (256#super[2] positions at a 0.988 Å step, 15 nm under-focus target, 50 µs, unbinned), over its central 128#super[2] positions, at the calibrated C10 = −144 Å.
    (a--c) OBF at ×4 over the field, the boxed region, and the power spectrum of (a), with the scan's Nyquist frequency marked.
    (d--f) The same for the projected phase of a mixed-state reconstruction with PtyRAD (four probe modes, 100 iterations), turned from the detector frame into the scan frame and registered to (a). The corners left by the rotation are cut off.
  ],
) <fig:iterative>

= Discussion

- Model limits (C10 and C12 only, analytic probe, no partial coherence, weak-phase object, dynamical scattering) and practical ones (edges, scan-step calibration, disk-center drift, hot pixels).
- Scan-step calibration: the lattice spacings indicate that the nominal step is about 3% too large for SrTiO#sub[3] and 5% for Gd#sub[2]O#sub[3]. The direct methods fix C10 only relative to the step, so the calibrated C10 carries the same scale error, and an absolute scale needs an internal standard. Correcting the step by 3%, and C10 with it, left the iterative reconstruction of recording 9 unchanged.
- OBF can lag at high upsampling without dropping frames; the store buffers them and OBF catches up.
- Live aberration fitting as a background task with a fixed share, like OBF.
- Event-based detectors: the formalism is linear and applies per electron, which pays off only at low counts per frame @OLeary_2020 @Jannis_2022.

= Conclusions

#bibliography(
  "references.bib",
  style: "american-geophysical-union"
)