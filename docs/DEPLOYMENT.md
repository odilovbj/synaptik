# Putting Synaptik online

| Way | Cost | Good for | Tested here |
|---|---|---|---|
| Static website (GitHub Pages) with accounts through Supabase | Free | Everything except sharing, community, AI, large simulations | Yes, it is the current public site. See `cloud/README.md` |
| Your own computer (`start.bat`) | Free | Trying everything, teaching in one room | Yes, on Linux from a clean copy. On Windows not yet |
| Render + Supabase | Free to start | A first version with accounts | Database made. The server was not run on Render yet |
| Linux server with Docker | A small server, 2 GB of memory | A lasting public service | Files written, not run: Docker was not available here |

## Render and Supabase

Both have a free plan. The free plans have limits that change, so read their pages first: Render sleeps after 15 quiet minutes, Supabase pauses a project after a quiet week and makes no backups.

1. Create a project at supabase.com. In its SQL editor, take the automatic web API away from the tables. Synaptik's own server is the only door:
   `alter default privileges for role postgres in schema public revoke all on tables from anon, authenticated; alter default privileges for role postgres in schema public revoke all on sequences from anon, authenticated;`
   Do this before the first start, because it counts for tables made afterwards.
2. Press Connect and copy the string of the **session pooler** (port 5432). The transaction pooler (port 6543) does not work, because Synaptik uses prepared statements. The direct connection needs IPv6, which Render does not have. Put the database password in it and add `?sslmode=require`.
3. At render.com choose New, Blueprint, and this repository. `render.yaml` describes the service. Render asks for `DATABASE_URL` and `ADMIN_EMAIL`.
4. When it says Live, open the address and create the account with `ADMIN_EMAIL` **at once**. The server starts closed: nobody else can register, and this works only until there is a super administrator. Turn on two-step sign-in and go to `/admin`.
5. To let others in, open registration in the control center under Settings.
6. E-mail: Render's free plan blocks the usual ports 25, 465 and 587. Use a service that also listens on 2525, and set `SMTP_PORT=2525`.

## Linux server with Docker

1. Point a domain name to the server and copy this folder there.
2. `cp .env.example .env`. Set `POSTGRES_PASSWORD`, `SITE`, `ADMIN_EMAIL` and `SECRET_KEY`.
3. `docker compose up -d --build`. Caddy gets a certificate by itself. Migrations run at start.
4. Create the account with `ADMIN_EMAIL`.

To check large simulations, add `brian2` in the Dockerfile where the comment says so.

## Three environments

Templates are in `deploy/`: `development`, `staging` and `production`. Staging closes registration and writes e-mails to a folder. Never copy real people's data to staging.

## Backup and restore

- `scripts/backup.sh` saves the database and keeps the newest 14 files. Run it daily: `0 3 * * * /path/to/synaptik/scripts/backup.sh`. Copy the files to another place.
- `scripts/restore.sh FILE` puts one back. Everything happens in one step: if anything fails, the database stays as it was. This was tested here with PostgreSQL 16.
- On your own computer: stop Synaptik and copy the folder `synaptik-data`.
- Keep `SECRET_KEY` with the backups, but in another place. Without it, saved AI keys and two-step sign-in cannot be read.

## Updating and going back

Back up first. `git pull`, then start again. Migrations only go forward. To go back, check out the earlier version and restore the backup that was made before the update.
