# Content that needs an expert

Everything below was written from papers and general textbook knowledge by the developers with AI help. The app says that it was not reviewed.

| Content | Where | Who should check | First look at |
|---|---|---|---|
| 46 lessons and their questions | `src/learn/lessons0.ts` to `lessons3.ts` | A teacher of neuroscience | Action potential, synaptic transmission, epilepsy |
| 58 ideas, 251 words | `src/learn/concepts.ts` | Same | Definitions that simplify |
| 59 structure descriptions, 4 circuits, 4 tours | `src/content/structures.ts`, `tours.ts` | An anatomist | Basal ganglia pathways, hippocampus |
| Two labels in the source atlas that we corrected | `docs/SCIENTIFIC_VALIDATION.md` | An anatomist | Left and right |
| Membrane position of six proteins | `src/content/micro.ts` | A structural biologist | Potassium channel |
| Model descriptions and what they leave out | `src/content/models.tsx`, `models2.tsx` | A computational neuroscientist | Adaptive neuron, cortical neuron types |
| Traced neurons: channels, standard axon, what is left out | `src/labs/Traced.tsx`, `src/sim/cable.ts` | A computational neuroscientist | Blocking the M-current, dendrites without channels |
| EEG cleaning: sizes, advice about filters, scores | `src/labs/EEG.tsx`, `src/sim/eeg.ts` | An EEG researcher | High-pass from 0.3 Hz |
| Flaws in “Break the experiment” | `src/labs/Break.tsx`, `src/sim/confound.ts` | An experimental psychologist | Words after the answer |
| The question about ion channels and firing, with its links and limits | `src/content/trails.ts` | An electrophysiologist | “What it does not show” |
| 6 conditions, evidence classes, gaps | `src/content/neuromap.ts` | An epidemiologist who knows Uzbekistan | Stroke first, then epilepsy |
| Interpretation texts of the statistics | `src/stats/analyse.ts`, `format.ts` | A statistician | Words about p-values and small samples |
| Quality rules for experiments | `src/labs/tasks.tsx` | An experimental psychologist | Limits for reaction times |
| Rules that rate treatment evidence | `src/labs/Treatments.tsx` | A clinical pharmacologist | Words for early trials |
| Consent text and study rules | `src/labs/Research.tsx` | An ethics committee | Minors |

When a person has checked something, write the name (with permission), the date and what was checked, and change the note in the app.
