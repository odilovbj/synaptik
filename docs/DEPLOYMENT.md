# Putting Synaptik online

You need a small Linux server (2 GB of memory is enough), Docker, and a domain name that points to it.

1. Copy this folder to the server.
2. `cp .env.example .env`, then set `POSTGRES_PASSWORD` (long and random), `SITE` (your domain) and `ADMIN_EMAIL`.
3. `docker compose up -d --build`. Caddy gets a certificate by itself. Migrations run at start.
4. Open your address and create the account with `ADMIN_EMAIL`. It becomes the administrator.
5. For AI, set `ANTHROPIC_API_KEY` and `AI_MODEL`, set limits, and restart. Set a spending limit in the provider's console too.
6. Back up every day: `0 3 * * * /path/to/synaptik/scripts/backup.sh`. Copy the files to another place. Test a restore with `scripts/restore.sh`.

**Not tested here:** the Docker images and Caddy were written but could not be built in the place where Synaptik was developed, because Docker was not available there. The server itself was tested with a real PostgreSQL. Try step 3 on a test machine first.

## Before you invite the public

- Write a privacy notice and terms for your country. If people from Uzbekistan use it, ask a lawyer about the law on personal data, including where data may be stored.
- There is no e-mail sending, so there is no password reset by e-mail. An administrator has to delete the account or set a new password in the database.
- Get ethics approval before any real study.

## Updating

`git pull`, back up, then `docker compose up -d --build`. Never edit a migration that has run. Add a new file.
