# Data and licences

| Material | Source | Terms | What we changed |
|---|---|---|---|
| Brain model | Browne K, Schlehlein H. 3D Reference Organ for Brain, Male, v1.3 (2023), Human Reference Atlas, https://doi.org/10.48539/HBM929.XKCL.339 | CC BY 4.0 | Fewer triangles, corrected sides, one pair of parts removed, an outline added |
| Homepage cortex | Made from the brain model above | CC BY 4.0 | Parts joined into one solid, smoothed, reduced to 170,000 and 52,000 triangles, light and shadow computed in advance (`scripts/hero`) |
| Homepage fibres | Drawn by Synaptik | CC BY 4.0 | For illustration only. They stay inside the brain but are not measured connections |
| Homepage globe | Natural Earth 1:50m through world-atlas | Public domain (world-atlas: ISC) | Turned into dots |
| Homepage typeface | Mona Sans, GitHub | SIL OFL 1.1 | None |
| CA1 neuron n120 | Turner DA group; Pyapali and colleagues, J Comp Neurol 1998;391:335-352. Duke-Southampton archive, standardised by NeuroMorpho.Org, copied from the Jaxley repository | NeuroMorpho.Org asks users to cite the archive and the paper. Confirm the terms before commercial use | Points removed; lengths about 2% shorter. Turned upright, lightly smoothed, cell body joined into one surface |
| Human pyramidal, Martinotti and basket cell (`cell-human-pyramidal`, `-martinotti`, `-basket`) | Allen Cell Types Database, Allen Institute for Brain Science, https://celltypes.brain-map.org. Copies taken from the Brain Modeling ToolKit examples (HL5PN1) and from the model code of Guet-McCreight and colleagues, Cereb Cortex 2023;33(8):4360-4373, https://doi.org/10.1093/cercor/bhac348 (HL5MN1, HL5BN1) | Allen Institute terms of use: citation, **non-commercial use only. Ask the institute or remove these files before any commercial use** | Turned upright, lightly smoothed along each branch, straight points dropped, cell body joined into one surface (`scripts/cells/build-cells.py`) |
| Human Purkinje cell (`cell-human-purkinje`) | Masoli S and colleagues, Commun Biol 2024;7:5, https://doi.org/10.1038/s42003-023-05689-y. File from their model code, ModelDB 267694 | CC BY-NC-SA 4.0. **Non-commercial use only; the changed file keeps this licence** | As above. The cell body outline became a sphere of the same area |
| Channels and receptors (`channel-*`) | Protein Data Bank entries 7DTD, 3LUT, 8X90, 5WEO, 7EU7, 6X3X. The papers are named in the app and in `src/content/micro.ts` | CC0 | A surface was calculated from the atoms and placed in a membrane by our own calculation (`scripts/cells/build-channels.py`). Antibody pieces and drugs are left out |
| Sizes in the synapse | Schikorski and Stevens 1997, Tao and colleagues 2018, Savtchenko and Rusakov 2007, Nair and colleagues 2013 | Facts, cited in the app | None. The outline of the cells and all positions are ours |
| Borders | Natural Earth 1:10m and 1:50m | Public domain | Coordinates rounded |
| Neurologists by region | National Statistics Committee of Uzbekistan, dataset 2.04.07.0086 | CC BY 4.0 | Rates calculated |
| Population and circulatory diagnoses | stat.uz publications | Cite the source | Rates calculated |
| Global Burden of Disease estimates | IHME, as reported in the cited papers | Non-commercial use only. **Remove or license these values before any commercial use** | None |
| Paper records | Europe PMC, PubMed, OpenAlex (CC0), Crossref | Facts; no abstracts are stored in this repository | None |
| Protein structures and facts, asked when a person searches | RCSB PDB (CC0), UniProt (CC BY 4.0) | As named. The page shows the source | Not stored |
| Molecules, asked when a person searches | PubChem, US National Library of Medicine | Mostly free of restrictions; some records come from others with their own terms | Not stored |
| Targets and medicines, asked when a person searches | Open Targets Platform | CC0 | Not stored |
| Trials, asked when a person searches | ClinicalTrials.gov, US National Library of Medicine | Public. Name the source and the date | Not stored |
| Outside reference results for “Repeat a result” | Calculated by us with SciPy, Brian 2 and NEURON (`scripts/challenges.py`) | CC BY 4.0 | |
| Typeface | IBM Plex | SIL Open Font License 1.1 | None |

Values that we could not trace to a method are not shown as values. The app lists them and says why.

The files `public/data/cell-human-*.json` are **not** covered by the Apache License of this repository. They keep the terms in the table above.

Terms can change. Read the page of each source again before a commercial use.
