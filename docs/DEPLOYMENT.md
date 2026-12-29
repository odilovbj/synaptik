# Putting Synaptik online

| Way | Cost | Good for | Tested here |
|---|---|---|---|
| Static website (GitHub Pages) | Free | Everything except accounts, sharing, AI, large simulations | Yes, it is the current public site |
| Your own computer (`start.bat`) | Free | Trying everything, teaching in one room | Yes, on Linux from a clean copy. On Windows not yet |
| Render + Supabase | Free to start | A first public version with accounts | Configuration written, not run: it needs your account |
| Linux server with Docker | A small server, 2 GB of memory | A lasting public service | Files written, not run: Docker was not available here |

## Render and Supabase

1. Create a project at supabase.com. Copy the connection string of the **session pooler** or the direct connection. The transaction pooler does not work, because Synaptik uses prepared statements. Add `?sslmode=require`.
2. At render.com choose New, Blueprint, and this repository. `render.yaml` describes the service.
3. Render asks for the values. `SITE_URL` is the address that people will use. `ADMIN_EMAIL` is yours.
4. Open the address, create the account with that e-mail, and go to `/admin`.

The free plan sleeps after 15 quiet minutes. Prices and limits of both companies change, so read their pages first.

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
