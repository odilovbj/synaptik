# Writing courses and evidence

## Courses

Control center, Courses, New course. A course has parts, and parts have lessons. Four steps: **draft, scientific review, editorial review, published**. The author cannot do the scientific review. Readers keep seeing the last published version until a new one passes both reviews. Every save makes a revision.

A lesson needs all of these before it can be sent for review. The page lists what is missing.

| Part | Tip |
|---|---|
| Why it matters | One or two sentences a beginner cares about |
| Learning objectives | Start with a verb: explain, predict, compare. Not “know” |
| Explanation | One idea in each section. Put the everyday picture under “for beginners”, details under “more detail” and “for experts” |
| Something to do | A model, a drawing or a structure. Say what to try and what to look for |
| Words to know | The words that a beginner does not know yet |
| Often misunderstood | What people think, then what is right |
| Questions | Each wrong answer explains the mistake behind it. Never only “wrong” |
| Summary | Three to five sentences |
| Sources | With a DOI or an address. Open each one yourself |

Kinds of questions: one answer, order, pairs, label a drawing, short text (checked by key words), number.

## Rules for all writing

- Plain English, short sentences. Explain a word when it first appears.
- Say what is measured, what is modelled and what is debated.
- Never cite a paper that you did not open. Never copy text from a source.
- Do not say that one cell, one channel or one region “causes” a disease or a behaviour.
- No medical advice, no promise of a cure.
- Drawings that are not to scale say so.

## Evidence for NeuroMap

Control center, Datasets, New dataset. Upload the CSV template or type records by hand. Each record needs a condition, a measure with its unit, a value or the class “no data found”, a range or the reason why there is none, a place, years, who was counted, how a case was defined, and the method.

A second person opens the source and compares every record. Then the dataset can be published. The database itself refuses a national estimate that is attached to a region, a gap with a number, and a record that its author checked.

To change published values, make a new version. The old one stays readable, and anyone can compare the two.

## Built-in content

The 18 built-in paths are files in `src/learn`. Structures are in `src/content/structures.ts`, tours in `tours.ts`, NeuroMap in `neuromap.ts`. After a change run `npm test`: it checks that every link, structure name, answer and reference exists. Then run `npm run courses`, which gives the server the list of lessons for certificates.
