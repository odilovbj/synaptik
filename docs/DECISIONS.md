# Decisions

| Decision | Reason |
|---|---|
| Vite, not Next.js | Nothing needs server rendering. A static build runs on GitHub Pages, inside Claude and from the server |
| One server program, not many services | One person can run it. Jobs can move to a second process with `WORKER=separate` |
| PostgreSQL only: no Redis, no object store | Fewer parts to pay for and to secure. Jobs, limits and files live in the database |
| Own session cookie, not JWT | A session can be ended at once, everywhere |
| Rules inside the database for evidence | A mistake in the code cannot publish a national value as a regional one |
| Two people for evidence and courses | The author does not see the own mistake |
| Audit entries in a chain | A changed or removed entry is found |
| Small own models in the browser | They start at once and give the same numbers on every device. Independent programs check them |
| AI is optional, starts on a click, and its claims need exact words from the source | A wrong AI sentence looks as convincing as a right one |
| Certificates say “finished the lessons” | More would be a promise that nobody has checked |
| Outside databases are asked from the reader's browser | No key is needed, and the server learns nothing about searches. In accounts mode the literature search goes through the server, which caches it |
| English only for now | A wrong scientific term in Uzbek or Russian harms more than a missing translation |
| No diagnosis, no personal treatment advice | Outside the purpose. It would need clinical partners, approval and evidence |
