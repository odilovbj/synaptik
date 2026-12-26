<p align="center"><img src="brand/synaptik-icon.png" width="150" alt="Synaptik logo: two neurons with five transmitters between them"></p>

<h1 align="center">Synaptik</h1>

<p align="center">An open laboratory for the brain. Explore. Simulate. Discover.<br><a href="https://odilovbj.github.io/synaptik/"><b>Open the website</b></a></p>

![The Synaptik homepage](docs/pictures/home.jpg)

One app with six laboratories: Atlas, Simulator, Discovery, Research, NeuroMap Uzbekistan and Academy. Research Trails join them, so one question can be followed from anatomy, to a model, to evidence, to people.

| | |
|---|---|
| ![A real human Purkinje cell](docs/pictures/neuron.jpg) | ![A synapse built to scale from real molecules](docs/pictures/synapse.jpg) |
| ![A potassium channel, cut open](docs/pictures/channel.jpg) | ![A model neuron that runs live](docs/pictures/simulator.jpg) |
| ![Findings for and against one question](docs/pictures/evidence.jpg) | ![Uzbekistan and its evidence](docs/pictures/neuromap.jpg) |

Synaptik is for learning and research planning. It does not diagnose and gives no treatment advice.

## The website

https://odilovbj.github.io/synaptik/ is built from this repository on every push to `main` (`.github/workflows/pages.yml`). It is a static site: all laboratories, simulations, statistics, lessons and PubMed search work, and your work stays in your browser. Accounts, groups, sharing and AI need the server below.

## Try it on your computer (Windows, macOS or Linux)

1. Install Node.js 22 or newer from https://nodejs.org. Accept the defaults.
2. Open a terminal in this folder. On Windows: open the folder, click the address bar, type `powershell` and press Enter.
3. Run these two commands:

```
npm install
npm run dev
```

4. Open the address it shows, usually http://localhost:5173.

This is demo mode. It needs no account and no paid service. Your work stays in your browser. AI is off.

## Run the full server (accounts, groups, sharing, AI)

You need Docker. See docs/DEPLOYMENT.md for a real address with HTTPS.

```
cp .env.example .env        (Windows: copy .env.example .env)
```

Set `POSTGRES_PASSWORD` in `.env`, then:

```
docker compose up --build
```

Open https://localhost. AI stays off until you add `ANTHROPIC_API_KEY` and `AI_MODEL`.

## Tests

| Command | What it checks |
|---|---|
| `npm run check` | Types, in strict mode |
| `npm test` | Models and statistics against SciPy, Brian 2 and formulas; evidence checks; file formats |
| `npm run e2e` | The whole app in a real browser, with accessibility and a 360-pixel phone (run `npm run build` first; needs Python and `server/requirements-dev.txt`) |
| `cd server && python -m pytest` | The server against a real PostgreSQL |

## Where things are

| Folder | Holds |
|---|---|
| `src/sim`, `src/stats` | Models and statistics. No user interface, no dependencies |
| `src/core` | Trails, storage, the three platform modes, evidence checks |
| `src/content` | Everything written: structures, lessons, models, NeuroMap evidence |
| `src/labs`, `src/ui` | The laboratories and shared parts |
| `server` | FastAPI server and database migrations |
| `scripts` | Asset building, backup and restore |
| `src/home` | The homepage film and the opening animation |
| `brand` | The logo as SVG and PNG |
| `docs` | Architecture, validation, data, deployment, roadmap |

## Licences

Code: Apache 2.0. Original content: CC BY 4.0. The Synaptik name and logo (`brand`, `src/ui/Logo.tsx`, `public/icons`) are not covered by these licences: please do not use them for another product. Data and models from others keep their own terms: see docs/DATA_AND_LICENCES.md.
