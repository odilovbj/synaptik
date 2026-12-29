# Environment variables

Nothing secret has a default. Values that the control center can also set win over these.

| Name | Needed | Meaning |
|---|---|---|
| `DATABASE_URL` | yes | `postgresql://user:password@host:5432/name` |
| `SECRET_KEY` | for two-step sign-in and saved AI keys | Long random text. `python -m synaptik_server secret` makes one. Do not change it later |
| `SITE_URL` | for e-mail links | The public address, with https. On Render the address of the service is used when this is empty |
| `ADMIN_EMAIL` | first start | The account with this address becomes super administrator |
| `ENVIRONMENT` | no | `production` (default), `staging` or `development` |
| `BEHIND_PROXY` | behind Caddy or Render | `1` trusts the address that the proxy reports |
| `INSECURE_COOKIES` | only on localhost | `1` allows sign-in without https |
| `OPEN_REGISTRATION` | no | `0` stops new accounts. The address in `ADMIN_EMAIL` can still make the first super administrator |
| `SESSION_DAYS` | no | How long a sign-in lasts. 30 |
| `REQUESTS_PER_MINUTE` | no | For one address. 1800, because a school can share one address. 0 turns it off |
| `STATIC_DIR` | in the image: set | Folder of the built web app |
| `HOST`, `PORT` | no | 127.0.0.1 and 8000 |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_TLS` | for e-mail | `SMTP_TLS` is `starttls`, `ssl` or `none` |
| `MAIL_DIR` | instead of SMTP | Writes messages to a folder. For development |
| `CONTACT_EMAIL` | polite | Told to Crossref and Europe PMC |
| `ANTHROPIC_API_KEY`, `AI_MODEL` | for AI | Or set in the control center |
| `AI_URL` | no | Another service with the same kind of interface |
| `AI_DAILY_REQUESTS_PER_USER`, `AI_MONTHLY_TOKENS` | no | 20 and 2,000,000 |
| `FILE_MAX_MB`, `FILE_QUOTA_MB` | no | 10 for one file, 200 for one person |
| `CLAMD_HOST` | no | `host:port` of ClamAV, to scan uploads |
| `WORKER` | no | `inline` (default) or `separate`, with `python -m synaptik_server worker` in its own process |
| `RELEASE` | no | A label shown on the System page |
