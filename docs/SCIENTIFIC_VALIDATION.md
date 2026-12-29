# How the science was checked

| Part | Compared with | Result |
|---|---|---|
| Hodgkin-Huxley neuron | SciPy LSODA, relative tolerance 1e-11, 43 settings (3 main, 40 random) | Same number of spikes in all; every spike within 0.01 ms; resting voltage within 0.001 mV |
| Same, 3 main cases | Brian 2.11.0 and NEURON 9.0.2 | Within 0.002 ms and 0.00001 ms of the SciPy solution |
| NeuroML export | jNeuroML, 2 cases, steps of 5, 2.5 and 1 microseconds | Valid NeuroML 2. Difference 0.74, 0.37 and 0.15 ms: it shrinks with jNeuroML's step, as its Euler method predicts |
| Integrate-and-fire | Closed-form rate | 6 decimals |
| Synapse | Closed-form peak, magnesium block and release | Agrees |
| Network | Brian 2, 3 settings with 3 seeds each | Mean rates within 3% |
| Spike-timing plasticity | Closed-form change for one pair | 12 decimals |
| Associative memory | Theory: energy never rises; recall at low load, failure at high load | Agrees |
| Adaptive neuron (AdEx) | SciPy | Spikes within 0.05 ms |
| Cortical neuron types (Izhikevich) | SciPy | Spikes within 0.2 ms |
| Two populations (Wilson-Cowan) | SciPy | 0.0001 |
| Traced neurons with dendrites | NEURON 9.0.2 with the authors' channel files (ModelDB 2488), 4 cells at 2 currents each | Same number of spikes in all; every spike within 0.1 ms; resting voltage within 0.001 mV |
| EEG filters | SciPy: `butter`, `sosfilt`, `sosfiltfilt`, `iirnotch`; 6 filters | Coefficients within 1e-9, signals within 0.000001 |
| Break the experiment | Known truth: 3,000 studies without effect or flaw | About 5% false alarms, as p < 0.05 promises |
| Hodgkin-Huxley on the server | Brian 2 against the browser model | Agree within the tolerance in the test |
| Multiple and logistic regression | statsmodels 0.15.0 | See `tests/unit/models.test.ts` |
| Number perception | Simulated people with a known Weber fraction | The fitted value returns to the true one within the limits in `tests/unit/tasks.test.ts` |
| Statistics (Welch, paired t, Mann-Whitney, Wilcoxon, ANOVA, Kruskal-Wallis, Pearson, Spearman, regression, chi-squared) | SciPy 1.18.1 | 8 decimals |

Reference values are in `tests/fixtures`. The scripts that made them are `scripts/ref-*.py`. Everyone can repeat part of this in the app: Research, Repeat a result.

## Known limits

- The neuron models are simple. Each page in the app lists what its model leaves out.
- The network is small, so its rhythms differ from the published large network.
- Reaction times include delays of the screen, keyboard and browser. They were not checked with a photodiode.
- The cut surface in the Atlas is drawn from the inside walls of each part. It is close to a true section, not exact.

## Not yet reviewed by experts

Structure descriptions, lessons, circuit steps, trail links, NeuroMap wording and evidence choices. They were drafted from sources and general textbook knowledge. The app says so where it matters. EXPERT_REVIEW.md lists each part and who should check it.

## Source problems we found

- The Human Reference Atlas file names the two sides of the brain the wrong way round for a brain that faces forward. We go by the geometry.
- Its part "posteroventral putamen" lies above the corpus callosum, far from the putamen. We left it out.

Both should be reported to the Human Reference Atlas team.
