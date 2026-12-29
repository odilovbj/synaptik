# Development

```
npm install
npm run dev                                  the web app on http://localhost:5173, without a server
./start.sh  (Windows: start.bat)             everything, on http://localhost:8000
```

With both running, start the web app with the server behind it: `vite.config.ts` sends `/api` to port 8000.

## Folders

| Folder | Holds |
|---|---|
| `src/sim`, `src/stats` | Models and statistics. Pure functions, no user interface |
| `src/core` | Trails, storage, platform modes, evidence rules, clients for open databases (`science.ts`), repeat checks (`repeat.ts`) |
| `src/learn` | Lessons, ideas, exercises, companion, review |
| `src/content` | Structures, tours, models, NeuroMap, prepared trails |
| `src/labs` | One file for each room or large page |
| `src/admin` | The control center, a separate entry (`admin.html`) |
| `src/home` | The homepage film |
| `server/synaptik_server/routes` | One file for each area of the API |
| `server/migrations` | Numbered SQL files. Only add |
| `scripts` | Building assets, reference values, backup, starting, photographs of pages |

## Rules

- A screen never decides about permissions. The server does, and a test proves it.
- Outside databases are asked only in `src/core/science.ts`, `platform.ts` and on the server.
- A new model needs reference values from another program in `tests/fixtures`, and a sentence about what it leaves out.
- A new address in the app is checked by `tests/unit/links.test.ts`.
- No text says more than its source.
- After changing the API or the database run `python scripts/reference-docs.py`.

## Photographs of pages

`node scripts/shots.mjs OUT 1440x900 atlas research-data` photographs pages of the built app and reports anything wider than the window. `look-stub.mjs` does it with recorded answers of the outside databases.
