# What works and what does not

Version 2.0.0. Each line was tried, not only built. “Tested” names a test that runs by itself.

- **Working**: finished and tested
- **Needs setup**: finished and tested with a stand-in, waits for an account, a key or a program
- **Partly**: usable, with a named gap
- **Not built**

## Learning

| Feature | State | Notes |
|---|---|---|
| 18 learning paths, 46 lessons with objectives, exercises, explained mistakes, sources | Working | Tested. Not reviewed by an outside expert |
| Learning plan from a person's goals and level | Working | Fixed rules, no AI |
| Spaced review, map of 58 ideas, 251 words explained | Working | Tested |
| Certificates that anyone can check by code | Working | Own server only. They show that lessons were finished, not a qualification |
| Classes with a teacher | Working | Own server only |
| Courses written in the control center, with two reviews | Working | Tested from draft to readers |
| Learning companion, paper explainer | Needs setup | Needs an AI key or Claude. Prepared help works without AI |
| Uzbek and Russian | Not built | Needs a scientist who checks the terms |

## Atlas

| Feature | State | Notes |
|---|---|---|
| Brain with 281 parts, search, layers, cuts, circuits, pins, notes, compare | Working | Tested. 59 parts have a written description, the others have name and place |
| Four guided tours | Working | |
| Five traced neurons, a synapse at true scale, six channels and receptors from the Protein Data Bank | Working | Human cells: non-commercial use only |

## Simulator

| Feature | State | Notes |
|---|---|---|
| Nine models in the browser with settings, playback, predictions, exports, NeuroML | Working | Compared with SciPy, Brian 2, NEURON or formulas |
| Large simulations with Brian 2 | Needs setup | Runs and tested here. Hosting needs the package `brian2` |
| Four traced neurons simulated with all their dendrites | Working | Compared with NEURON. Channels and the standard axon follow a published model of 1996, not measurements of these cells |

## Discovery

| Feature | State | Notes |
|---|---|---|
| Papers from PubMed, Europe PMC, OpenAlex, Crossref; library, reading lists, findings, disagreements, graph, DOI and retraction check | Working | The services answered from the public site's address. Tests use recorded answers |
| Semantic Scholar | Not built | Needs a key |
| Molecule explorer (RCSB PDB, UniProt, PubChem), treatment evidence (Open Targets, ClinicalTrials.gov) | Working | Same. Inside Claude they are off, because pages there cannot ask other sites |
| Hypothesis explorer | Working | Fixed rules. AI ideas need setup |
| AI findings, kept only when their exact words are in the abstract | Needs setup | Tested with a stand-in |

## Research

| Feature | State | Notes |
|---|---|---|
| Four built-in tasks, experiment builder with versions and quality checks | Working | Timing was not checked with a photodiode |
| Clean an EEG recording: three made-up cases and your own mixture | Working | Filters compared with SciPy. Real recordings cannot be loaded |
| Break the experiment: a small study with one hidden flaw | Working | The people and the sizes of the flaws are invented, and the page says so |
| Studies with consent, plan, deletion of a person | Working | Ethics approval is the researcher's duty |
| Data: import, clean, 10 tests, several predictors, planned or exploratory, code to repeat it | Working | Compared with SciPy and statsmodels |
| Repeat a result, including against outside programs | Working | |
| Projects with roles, tasks, files, invitations, publishing | Working | Own server only |
| Live editing by two people at the same moment | Partly | Changes are never lost: the second person is told and compares. There is no shared cursor |

## NeuroMap Uzbekistan

| Feature | State | Notes |
|---|---|---|
| Map, 6 conditions, evidence classes, gaps, methods, explanation of the numbers | Working | Little regional evidence exists. Empty places stay empty |
| Published datasets with versions and comparison, checked by a second person | Working | Own server only |
| Other countries | Not built | |

## Platform

| Feature | State | Notes |
|---|---|---|
| Accounts, two-step sign-in, sessions, export and deletion of own data | Working | |
| E-mail for confirmation and new passwords | Needs setup | Needs an SMTP account. Tested with messages written to a folder |
| Sign in with Google and others | Not built | |
| Eight roles, permissions checked by the server | Working | |
| Trails: create, edit, copy, archive, delete, versions, compare, import, export, share, comment | Working | |
| Community, institutions, profiles, news, search, inbox | Working | Own server only |
| Control center | Working | 14 sections |
| Virus scan of uploads | Needs setup | Needs ClamAV. The connection was written but not tried with a real one |
| Accounts on the public website, with an invitation: work on every device, recovery code, download, deletion | Working | Through Supabase, see `cloud/README.md`. No e-mail is sent. Projects, community, classes and certificates still need the full server |
| Hosting of the full server | Needs setup | See DEPLOYMENT.md |
