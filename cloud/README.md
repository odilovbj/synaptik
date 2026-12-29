# Accounts on the public website

The public website is a set of files on GitHub Pages. It has no server. For accounts, the browser talks to a Supabase project (free plan, Frankfurt).

- `migrations/` makes the tables and the rules. Row level security lets a person read and change only their own rows. That is the protection, so test every change to it.
- `functions/account/` runs at Supabase. It joins people with an invitation, sets a new password with a recovery code, and deletes accounts. It is the only code that holds the secret key.
- `src/core/cloud.ts` is the part in the browser. The key in it is made to be public.

**Invitations.** The database keeps only the SHA-256 of a code (capital letters and numbers, without the hyphen). To make one, run this in the SQL editor with your own code:

```sql
insert into private.site_invites (code_hash, label, most, expires)
values (encode(sha256('YOURCODE23'::bytea), 'hex'), 'class of March', 30, '2027-06-01');
```

To stop one: `update private.site_invites set most = used where label = 'class of March';`

**Limits.** 2,000 items and 15 MB for one person. The free plan pauses after a quiet week, holds 500 MB and makes no backups. No e-mail is sent, so addresses are not checked, and the recovery code is the only way back into an account.

**What is not here.** Projects with others, community, classes, certificates and the control center need the full server in `server/`.
