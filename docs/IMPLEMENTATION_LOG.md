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
- **The whole product (26 December 2026).** The founder asked for the design of the homepage everywhere, accurate 3D models, a menu that can be seen whole, and a homepage that says what Synaptik is for.
  - *Menu.* The last items lay below the window and the wheel could not reach them, because the smooth scrolling of the homepage took the wheel. The menu is now sized from the window, and a test opens it at nine window sizes.
  - *Rooms.* Each laboratory has its own colours, opening and moving picture in one shared system (`src/ui/styles.css`, `src/ui/Opening.tsx`). Every room passes the WCAG AA contrast check.
  - *Neurons.* One hand-assembled view of a rat cell became five real tracings, four of them human, with axons where they were traced.
  - *Synapse.* The old drawing was not to scale. The new scene uses published sizes and the real molecules at the same scale.
  - *Channels.* Six structures from the Protein Data Bank. The program that places the membrane was checked by eye for all six: symmetric axis upright, outer parts outside.
  - *Guide.* It asks what a person wants to do, or who they are, and leads there.
- **Version 2 (26 to 29 December 2026).** Two directives: finish the platform, and make learning the thread through everything.
  - *Server.* Eight roles, two-step sign-in, e-mail links, projects, institutions, moderation, reviewed courses, dataset versions, files, jobs, sealed keys, chained audit log, control center.
  - *Learning.* 46 lessons in 18 paths with exercises that explain mistakes, spaced review, a map of ideas, certificates, and links from every room back to a lesson.
  - *Laboratories.* Molecule and treatment explorers, hypothesis explorer, three more models, large simulations, experiment builder, several predictors, repeat checks against outside programs, all evidence of NeuroMap in one table.
  - *Faults that tests found.* The warning about uneven errors in regressions compared the rows in file order, not along the prediction. Two addresses in the app led nowhere. New people landed in an empty workspace and not at their learning plan. The restore script failed with a newer `pg_dump`. The Docker image lacked the control center. Each has a test or was tried again.

