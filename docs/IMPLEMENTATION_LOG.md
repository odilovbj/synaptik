# Implementation log

- **M1, engines.** Six models and ten statistical tests, checked against independent tools. Own exponential function so that results are identical on every device.
- **M2, assets.** 281 brain parts packed into 1.8 MB. A first neuron file turned out to be a cut-down test version with 250 points, so it was replaced with the full tracing. Sides and one label in the source atlas were wrong and were corrected.
- **M3, core.** Trail format with validation, three platform modes, design system.
- **M4 and M5, laboratories.** All six.
- **M6, server.** Tested with a real PostgreSQL. The tests found that work waiting to be saved could go to the next account after signing out; each save now remembers its own place.
- The guided experiment asks for a prediction before it shows any result.
- Kilichev 2023, Alaev 1992 and the Global Burden of Disease papers were checked again at the source. The 1992 abstract calls its numbers incidence, so NeuroMap no longer calls them prevalence.
