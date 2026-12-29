# Architecture

## One app, three places to run

`src/core/platform.ts` hides where Synaptik runs. The laboratories never ask.

| | Inside Claude | Own server | Demo (device only) |
|---|---|---|---|
| Account | The viewer's Claude account | E-mail and password | None |
| Saved work | Private space per person in the page's database | PostgreSQL | IndexedDB in the browser |
| Sharing | `gallery` documents, one per person | `shared_trails`, groups | Export a file |
| Papers | The viewer's PubMed connector | Through the server, with a cache | PubMed, Europe PMC, OpenAlex and Crossref directly |
| Molecules and trials | Off, pages there cannot ask other sites | Directly from the browser | Directly from the browser |
| Projects, community, courses, control center | Off | On | Off |
| AI | The viewer's own Claude usage, on a click | One sealed key on the server, with limits | Off |

If a place offers less, the feature says so and the rest keeps working.

## How the web app works

- **One clock for all movement.** The homepage is one scroll-driven film in `src/home`. GSAP's ticker is the only loop: it moves the scroll (Lenis), then the timelines (ScrollTrigger), then draws the 3D world (React Three Fiber with `frameloop="never"`). Scroll changes the numbers in `show.ts`, and the 3D world only reads them. Motion handles opening and closing parts of the interface. When the person leaves the homepage, everything is removed. The laboratories still use View Transitions and CSS.
- **Slow computers.** Few processor cores, small screens or the “light” preference give a smaller mesh, fewer fibres and fewer cells. If frames stay slow, the picture resolution drops in steps. The 3D world is not drawn while an opaque panel covers it.
- **Less motion.** With reduced motion there is no smooth scroll, no pinning and no scrubbing: every scene stands still in its final state. Without 3D graphics, all text, charts, the trail and the map still work.
- **SVG map, not MapLibre.** Fourteen regions need no tile server, and the map works with a weak connection.
- **Own small models, not Brian 2 in the browser.** They start at once and give identical numbers on every device. Brian 2 and NEURON are used to check them.
- **No PostGIS.** Borders are drawn, never queried.
- **Addresses.** `#room-rest` in `src/core/router.ts`. A unit test follows every address in the code.
- **Learning.** Lessons are data (`src/learn`). `Related.tsx` joins a structure, a model or an idea with its lessons, so every room leads back to learning. Progress is saved like other work.
- **Outside databases.** Only `src/core/science.ts` asks them. Each answer is checked and turned into Synaptik's own types.

The reasons for the large choices are in DECISIONS.md.

## Research Trail

A trail is one JSON object (`src/core/types.ts`). Steps have a kind and an author (person, source or AI). Links have a type, a statement and a required limit. An evidence link needs a source. Runs store settings and a SHA-256 fingerprint of the output. `readTrail` checks every imported file.

The Hodgkin-Huxley model uses only addition, multiplication and division, with its own exponential function. So its fingerprint is the same in every browser. Models that use the browser's own maths functions can differ in the last digit, and are then compared by value.

## AI

AI is optional, starts only on a click, and is counted twice: by the person's own limit and by the server's. In Discovery, each AI finding must quote exact words from the abstract. `checkExtraction` deletes findings whose words are not there. AI text stays marked until a person confirms it.

## Server

FastAPI with PostgreSQL. `core.py` holds what every part shares: the current person, permissions, limits, audit, settings, notifications. Each file in `routes` is one area. API.md and DATABASE.md are written from the running code.

- **Permissions.** Tables `roles`, `permissions` and `role_permissions`. A route names the permission it needs. The control center only shows what the server allows.
- **Jobs.** Long work (Brian 2, e-mail, cleaning) is a row in `jobs`. A worker takes it, tries again after a failure and reports. It runs inside the server or in its own process.
- **Reviewed content.** Texts and courses have revisions and states. Readers see the last published revision.
- **Datasets.** A dataset has versions, a version has observations. A published version never changes.
- **Shared work.** Projects carry a revision number. A save on an old revision is refused with the newer one, so nobody overwrites another person without noticing.
- **Audit.** Each entry holds the hash of the one before.

The control center is a separate small app (`admin.html`, `src/admin`). The server sends it only to people with a permission for it.

## Adding a country to NeuroMap

1. Add borders: a file like `public/data/uzbekistan.json`, from Natural Earth or another open source.
2. Add region codes, populations and evidence to `src/content/neuromap.ts`, using the five evidence classes.
3. Add the places to a new migration.
4. Never copy a value from a country to its regions.
