#set page(paper: "a4", margin: 2cm)
#set text(font: "Noto Serif", size: 9pt)
#set par(justify: true)
#show figure: set text(8pt)
#show figure.caption: align.with(left)
#show figure.where(kind: table): set figure.caption(position: top)

#align(center, text(14pt)[*Supplementary Information*])
#align(center, text(11pt)[Streaming Parallax Imaging and Direct Ptychography for Tuning Defocused, Large-Step 4D-STEM Scans])

#figure(
  include "tables/streaming_statistics.typ",
  kind: table,
  supplement: [Supplementary Table],
  numbering: "S1",
  caption: [
    The live runs, from the streaming statistics each run's viewer logged: the frame rate `live4d` kept, the frames it processed while the operator tuned, the length of the run, missing positions (— where the run did not count them), the host time per 512-frame batch (median and 95th percentile), and the GPU memory in use.
  ],
) <tab:streaming-statistics>

== Supplementary Videos

The videos are screen recordings of the `live4d` viewer, in which direct ptychography is labeled OBF.
Both are also in the Zenodo record of the data, #link("https://doi.org/10.5281/zenodo.25185685")[doi.org/10.5281/zenodo.25185685], as `SI_videos.zip`.

*Supplementary Video S1.* The live run before SrTiO#sub[3] recording 5 (512#super[2] positions at 0.247 Å, 50 µs, unbinned, target 5 nm under-focus, ×1), with the viewer showing the direct ptychography image and its power spectrum, and the parallax image at the end.

*Supplementary Video S2.* The live run before Gd#sub[2]O#sub[3] recording 10 (512#super[2] positions at 1.98 Å, 50 µs, unbinned, target 30 nm under-focus, ×4), with the viewer showing the phase-flipped parallax image and its power spectrum while the operator corrects $C_(1,2)$ and then the defocus on the microscope.

#figure(
  image("figures/si/iterative_ptychography_l1.pdf", width: 94%),
  supplement: [Supplementary Figure],
  numbering: "S1",
  placement: bottom,
  scope: "parent",
  caption: [
    *Multislice ptychography of SrTiO#sub[3] recording 9 without and with the L1 step.*
    (a--d) Without the L1 step: the same run as in Figure 9 of the main text up to iteration 110, then 15 plain iterations.
    (e--h) With the L1 step, as in Figure 9.
    The L1 step removes the faint bridges between O and cation columns but also weakens the O columns.
  ],
) <fig:l1>