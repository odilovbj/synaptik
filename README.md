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

https://odilovbj.github.io/synaptik/ is built from this repository on every push to `main` (`.github/workflows/pages.yml`). It is a static site: all laboratories, simulations, statistics, lessons and PubMed search work, and your work stays in your browser. Molecule, trial and literature searches ask the public databases directly from the browser. Accounts, shared projects, courses with certificates, moderation, AI and large simulations need the server below.

## Run everything on your computer

You need [Python](https://www.python.org/downloads/) 3.11 or newer and [Node.js](https://nodejs.org) 22 or newer. Accept the defaults when you install them.

| | |
|---|---|
| Windows | Double-click `start.bat` |
| macOS, Linux | `./start.sh` |

The first start takes a few minutes. Your browser then opens http://localhost:8000. Type the e-mail address that you will use; the account with this address becomes the administrator, and the control center is at http://localhost:8000/admin. A small PostgreSQL runs inside the project, so there is nothing else to install. Your data lies in your home folder, in `synaptik-data`. E-mails are written there too, in `mail`, and not sent.

Only the web app, without accounts: `npm install`, then `npm run dev`.

## Put it online

[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) describes three ways: Render with Supabase, your own Linux server with Docker, or only the static website. [docs/DEPLOYMENT_CHECKLIST.md](docs/DEPLOYMENT_CHECKLIST.md) lists what to do before you invite people.

## Tests

| Command | What it checks |
|---|---|
| `npm run check` | Types, in strict mode |
| `npm test` | Models and statistics against SciPy, statsmodels, Brian 2 and formulas; lessons, links and file formats |
| `npm run e2e` | 18 user journeys against the real server and database, every page at two sizes, accessibility (run `npm run build` first; needs `server/requirements-dev.txt`) |
| `cd server && python -m pytest` | The server against a real PostgreSQL |

## Documents

| For | Read |
|---|---|
| What works and what does not | [DELIVERY](docs/DELIVERY.md), [STATUS](docs/STATUS.md), [KNOWN_ISSUES](docs/KNOWN_ISSUES.md), [TEST_REPORT](docs/TEST_REPORT.md), [ROADMAP](docs/ROADMAP.md) |
| Administrators | [ADMIN_GUIDE](docs/ADMIN_GUIDE.md), [ENVIRONMENT_VARIABLES](docs/ENVIRONMENT_VARIABLES.md) |
| Teachers and scientists who write | [CONTENT_GUIDE](docs/CONTENT_GUIDE.md) |
| Developers | [DEVELOPMENT](docs/DEVELOPMENT.md), [ARCHITECTURE](docs/ARCHITECTURE.md), [API](docs/API.md), [DATABASE](docs/DATABASE.md), [DECISIONS](docs/DECISIONS.md), [CONTRIBUTING](CONTRIBUTING.md) |
| Science | [SCIENTIFIC_VALIDATION](docs/SCIENTIFIC_VALIDATION.md), [EXPERT_REVIEW](docs/EXPERT_REVIEW.md), [DATA_AND_LICENCES](docs/DATA_AND_LICENCES.md) |
| Safety | [SECURITY_REVIEW](docs/SECURITY_REVIEW.md) |

## Licences

Code: Apache 2.0. Original content: CC BY 4.0. The Synaptik name and logo (`brand`, `src/ui/Logo.tsx`, `public/icons`) are not covered by these licences: please do not use them for another product. Data and models from others keep their own terms: see [DATA_AND_LICENCES](docs/DATA_AND_LICENCES.md) and [THIRD_PARTY_LICENSES](THIRD_PARTY_LICENSES.md).
