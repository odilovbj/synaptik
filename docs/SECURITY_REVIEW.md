# Security and privacy review

Written for version 2.0.0 by the developers. It is not an independent audit. Have one done before storing data about many people.

## What protects people

| Risk | Protection | Checked by |
|---|---|---|
| Stolen database | Passwords with scrypt (N=2^17), only hashes of session tokens and e-mail links, AI keys and two-step secrets sealed with AES-GCM | Server tests |
| Guessing passwords | Limits for each address and each account, common passwords refused, same answer time for unknown addresses, two-step sign-in, recovery codes | Server tests |
| Finding out who has an account | Sign-in and “forgot password” answer the same for unknown addresses. Registration tells that an address is taken | Server tests |
| Other sites acting for a signed-in person | SameSite cookie that scripts cannot read, and a header that other sites cannot send | Server tests |
| Script in user text | React escapes text, and the Content Security Policy allows scripts only from Synaptik itself | Server and browser tests |
| SQL injection | Every query has parameters | Server tests |
| Acting above the own role | One table of permissions, checked by the server for each request. Nobody can give what they do not have. The last super administrator cannot be removed | Server and browser tests |
| Private work found by others | Search and pages filter by owner or membership in the query itself | Server tests |
| Dangerous files | Type is read from the content, HTML and SVG are refused, size and quota limits, downloads with `nosniff`. ClamAV is optional | Server tests |
| Floods of requests | A limit for each address, 1800 in a minute, and closer limits for sign-in, e-mail, AI, export and uploads. A large attack needs protection in front of the server | Server tests |
| Administrator hides something | Chained audit log with a check button | Server tests |
| AI costs or leaks | Key only on the server, limits for each person and each month, one request only on a click | Server tests |
| Known holes in packages | `npm audit` and `pip-audit`: none known on 29 December 2026 | By hand, and by CI on every push |

## Personal data

| Stored | Why | How long |
|---|---|---|
| Name, e-mail, password hash | Account | Until the person deletes the account |
| Profile | Only what the person writes. Each part is private until switched on | Same |
| Saved work, files, trails, comments | The purpose of the product | Same. Shared items are removed with the account |
| Sessions with browser name | So that a person can see and end them | 30 days |
| Sign-in attempts | Limits | 1 day |
| Audit log | Safety | Stays and cannot be changed. It holds names of the team only. A deleted person appears as “a person” with a number |
| Usage by day | Numbers for the administrator. No address, no path through the site | 400 days |

- Each person can export everything and delete the account without asking. One exception: somebody who signed published evidence must first hand it to another editor, and the page says so.
- No advertising, no tracking, no outside analytics.
- Searches for papers, molecules and trials go to the public databases named on the page. They see the search words and the address of the browser or server.
- With AI switched on, the text that a person sends goes to the AI provider. The page says so.
- Studies: participants get a code, never a name. Import warns when a column looks like names, e-mails or birth dates.

## Open points

1. No independent test yet.
2. The privacy notice and terms are empty until somebody writes them for the country of use.
3. E-mail addresses are not encrypted inside the database. Protect the server and the backups.
4. A new account works before its address is confirmed. When e-mail is set up, it cannot publish or invite until then. Without e-mail nobody can confirm an address, so set up e-mail before a public start.
5. `style-src` allows inline styles, which the 3D and chart libraries need.
