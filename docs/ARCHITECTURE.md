# Architecture

## One app, three places to run

`src/core/platform.ts` hides where Synaptik runs. The laboratories never ask.

| | Inside Claude | Own server | Demo (device only) |
|---|---|---|---|
| Account | The viewer's Claude account | E-mail and password | None |
| Saved work | Private space per person in the page's database | PostgreSQL | IndexedDB in the browser |
| Sharing | `gallery` documents, one per person | `shared_trails`, groups | Export a file |
| Literature | The viewer's PubMed connector | Europe PMC through the server | PubMed directly |
| AI | The viewer's own Claude usage, on a click | One key on the server, with limits | Off |

If a place offers less, the feature says so and the rest keeps working.

## Decisions that differ from the blueprint, and why

- **Vite, not Next.js.** Nothing needs server rendering. A static build runs anywhere, including inside Claude and from the FastAPI server.
- **One clock for all movement.** The homepage is one scroll-driven film in `src/home`. GSAP's ticker is the only loop: it moves the scroll (Lenis), then the timelines (ScrollTrigger), then draws the 3D world (React Three Fiber with `frameloop="never"`). Scroll changes the numbers in `show.ts`, and the 3D world only reads them. Motion handles opening and closing parts of the interface. When the person leaves the homepage, everything is removed. The laboratories still use View Transitions and CSS.
- **Slow computers.** Few processor cores, small screens or the “light” preference give a smaller mesh, fewer fibres and fewer cells. If frames stay slow, the picture resolution drops in steps. The 3D world is not drawn while an opaque panel covers it.
- **Less motion.** With reduced motion there is no smooth scroll, no pinning and no scrubbing: every scene stands still in its final state. Without 3D graphics, all text, charts, the trail and the map still work.
- **SVG map, not MapLibre.** Fourteen regions need no tile server, and the map works with a weak connection.
- **Own small models, not Brian 2 in the browser.** They start at once and give identical numbers on every device. Brian 2 and NEURON are used to check them.
- **No PostGIS yet.** Borders are drawn, never queried.

## Research Trail

A trail is one JSON object (`src/core/types.ts`). Steps have a kind and an author (person, source or AI). Links have a type, a statement and a required limit. An evidence link needs a source. Runs store settings and a SHA-256 fingerprint of the output. `readTrail` checks every imported file.

The Hodgkin-Huxley model uses only addition, multiplication and division, with its own exponential function. So its fingerprint is the same in every browser. Models that use the browser's own maths functions can differ in the last digit, and are then compared by value.

## AI

AI is optional, starts only on a click, and is counted twice: by the person's own limit and by the server's. In Discovery, each AI finding must quote exact words from the abstract. `checkExtraction` deletes findings whose words are not there. AI text stays marked until a person confirms it.

## Server

FastAPI with PostgreSQL. Passwords use scrypt. Sessions are random tokens in an HttpOnly cookie, and only their hash is stored. Changing requests need a custom header, which blocks cross-site forgery. Group trails carry a revision number, so nobody overwrites another person's work without noticing. The interactive API description is at `/api/docs`.

The evidence registry (`/api/evidence`) enforces the NeuroMap rules in the database: a national estimate cannot be attached to a region, a gap has no number, and two different people must check a record before it is published. It has no screen yet.

## Adding a country to NeuroMap

1. Add borders: a file like `public/data/uzbekistan.json`, from Natural Earth or another open source.
2. Add region codes, populations and evidence to `src/content/neuromap.ts`, using the five evidence classes.
3. Add the places to a new migration.
4. Never copy a value from a country to its regions.
