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
      Something about guiding large step-size, defocused acquisitions..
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

@Varnavides_2025

#bibliography(
  "references.bib",
  style: "american-geophysical-union"
)