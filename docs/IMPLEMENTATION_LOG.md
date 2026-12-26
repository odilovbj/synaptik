# Implementation log

- **M1, engines.** Six models and ten statistical tests, checked against independent tools. Own exponential function so that results are identical on every device.
- **M2, assets.** 281 brain parts packed into 2.4 MB. A first neuron file turned out to be a cut-down test version with 250 points, so it was replaced with the full tracing. Sides and one label in the source atlas were wrong and were corrected.
- **M3, core.** Trail format with validation, three platform modes, design system.
- **M4 and M5, laboratories.** All six.
- **M6, server.** Tested with a real PostgreSQL. The tests found that work waiting to be saved could go to the next account after signing out; each save now remembers its own place.
- The guided experiment asks for a prediction before it shows any result.
- Kilichev 2023, Alaev 1992 and the Global Burden of Disease papers were checked again at the source. The 1992 abstract calls its numbers incidence, so NeuroMap no longer calls them prevalence.
- **Homepage as a film (26 December 2026).** Version 1.0 looked flat: a 16,000-triangle outline without light or shadow, one type size, and scrolling that changed nothing. The homepage is now six scroll-controlled scenes on one 3D canvas. The cortex is a new continuous surface built from the same reference anatomy, with shadows and surface directions computed in advance. The laboratories keep their old design until the homepage is approved.
- The fibres inside the brain are drawn for illustration and labelled so. The cells in the second scene are copies of one real traced neuron, slightly smoothed. The map scene uses only values that NeuroMap already holds.
- The packing script first read a shared memory buffer that was longer than the fibre file, which gave wrong paths. It now copies the file's own bytes.
- **Logo and opening (26 December 2026).** The founder's logo was traced to vector curves (99.4% overlap with the drawing) and is used in the app, the icons and this repository. The opening plays once per visit: two neurons meet, transmitters cross until the brain has loaded, five stay, and the camera flies through the gap. It can be skipped, and it stands still when the person asks for less motion.
- **GitHub Pages.** The site is built and launched from the `main` branch.
- **Speed on a real laptop.** Measured on the live site with Intel Iris Xe graphics. The 3D world ran at 60 frames per second, but large type that changed its width on scroll was redrawn letter by letter and took the page down to 32. Those effects are transforms now. The page also lowered its own resolution for the wrong reason; it now judges speed only while the page rests. Result: 49 to 58 frames per second, with more than twice the resolution.
