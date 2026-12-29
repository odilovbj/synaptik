# API

Written by `scripts/reference-docs.py`. The running server shows the same with every field at `/api/docs`.

- All answers are JSON. Errors have the form `{"detail": "a sentence for people"}`.
- Sign-in is a cookie that scripts of other pages cannot read.
- Every request that changes something needs the header `X-Synaptik: 1`.
- A header `Idempotency-Key` makes a repeated request harmless.
- 401: not signed in. 403: signed in, not allowed. 409: someone else changed it. 422: something is missing. 429: too many requests.

## AI

| Request | What it does |
| --- | --- |
| `POST /api/ai` | Ask |
| `GET /api/ai/use` | Use |

## AI settings

| Request | What it does |
| --- | --- |
| `DELETE /api/admin/ai/key` | Drop Key |
| `PUT /api/admin/ai/key` | Seals the key with SECRET_KEY and saves it. It is never shown again. |
| `POST /api/admin/ai/test` | Sends one very short question to the AI service, to see whether the settings work. |
| `GET /api/admin/ai/use` | Ai Use |

## Academy

| Request | What it does |
| --- | --- |
| `GET /api/certificates/{code}` | Anyone who holds the code can check a certificate. |
| `GET /api/courses` | Published courses that people of this server wrote, with who wrote and reviewed them. |
| `POST /api/courses/{id}/certificate` | Only for a person who finished every lesson of the course. |
| `DELETE /api/courses/{id}/enroll` | Leave |
| `POST /api/courses/{id}/enroll` | Enroll |
| `GET /api/learning` | Learning |

## Accounts

| Request | What it does |
| --- | --- |
| `DELETE /api/auth/account` | Delete Account |
| `POST /api/auth/confirm` | Confirm Email |
| `POST /api/auth/confirm/again` | Again |
| `POST /api/auth/email` | Email |
| `GET /api/auth/export` | Export |
| `POST /api/auth/forgot` | Always gives the same answer, so nobody can find out who has an account. |
| `POST /api/auth/login` | Login |
| `POST /api/auth/logout` | Logout |
| `GET /api/auth/me` | The person who is signed in, or null. |
| `PATCH /api/auth/me` | Change |
| `POST /api/auth/password` | Password |
| `POST /api/auth/register` | Register |
| `POST /api/auth/reset` | Reset |
| `DELETE /api/auth/sessions` | End Others |
| `GET /api/auth/sessions` | Sessions |
| `DELETE /api/auth/sessions/{id}` | End Session |
| `DELETE /api/auth/two-step` | Two Off |
| `POST /api/auth/two-step/finish` | Two Finish |
| `POST /api/auth/two-step/start` | Two Start |

## Analytics

| Request | What it does |
| --- | --- |
| `GET /api/admin/analytics` | Analytics |

## Audit log

| Request | What it does |
| --- | --- |
| `GET /api/admin/audit` | Audit |
| `GET /api/admin/audit/check` | Recalculates every fingerprint. A changed or missing entry breaks the chain. |

## Community

| Request | What it does |
| --- | --- |
| `GET /api/collaboration` | Asked |
| `POST /api/collaboration` | Ask |
| `POST /api/collaboration/{id}` | Reply |
| `GET /api/comments` | Comments |
| `POST /api/comments` | Comment |
| `DELETE /api/comments/{id}` | Delete Comment |
| `PUT /api/comments/{id}` | Edit Comment |
| `GET /api/public/projects` | Discover |
| `POST /api/reports` | Report |

## Content administration

| Request | What it does |
| --- | --- |
| `GET /api/admin/texts` | All Texts |
| `POST /api/admin/texts` | Create |
| `DELETE /api/admin/texts/{id}` | Delete |
| `GET /api/admin/texts/{id}` | One |
| `PUT /api/admin/texts/{id}` | Saves a draft. What visitors see changes only when the text is published. |
| `POST /api/admin/texts/{id}/archive` | Archive |
| `POST /api/admin/texts/{id}/restore/{n}` | Puts an earlier revision into the draft. It goes through review like any other change. |
| `POST /api/admin/texts/{id}/review/{stage}` | Review |
| `POST /api/admin/texts/{id}/submit` | Submit |

## Control center

| Request | What it does |
| --- | --- |
| `GET /api/admin/overview` | Overview |

## Course administration

| Request | What it does |
| --- | --- |
| `GET /api/admin/courses` | All Courses |
| `DELETE /api/admin/courses/{id}` | Delete |
| `GET /api/admin/courses/{id}` | One |
| `PUT /api/admin/courses/{id}` | Saves a draft. A published course stays as it is until the new draft has passed both reviews. |
| `POST /api/admin/courses/{id}/archive` | Archive |
| `POST /api/admin/courses/{id}/review/{stage}` | Review |
| `GET /api/admin/courses/{id}/revisions/{n}` | Revision |
| `POST /api/admin/courses/{id}/submit` | Submit |

## Dataset administration

| Request | What it does |
| --- | --- |
| `POST /api/data` | Create |
| `GET /api/data/list` | All Datasets |
| `DELETE /api/data/records/{id}` | Drop Record |
| `PUT /api/data/records/{id}` | A changed record has to be checked again, and the person who changed it counts as its author. |
| `POST /api/data/records/{id}/check` | Check Record |
| `POST /api/data/records/{id}/return` | Return Record |
| `PUT /api/data/{id}` | Change |
| `POST /api/data/{id}/archive` | Takes the records off the map. The dataset stays readable, with the reason. |
| `POST /api/data/{id}/reject` | Reject |
| `POST /api/data/{id}/submit` | Submit |
| `POST /api/data/{id}/versions` | Send a CSV file (or another supported file) as the body, or give copy_from to start from an earlier version. |
| `DELETE /api/data/{id}/versions/{n}` | Drop Version |
| `POST /api/data/{id}/versions/{n}/publish` | Publish |
| `GET /api/data/{id}/versions/{n}/quality` | Quality Now |
| `POST /api/data/{id}/versions/{n}/records` | Add Record |

## Datasets

| Request | What it does |
| --- | --- |
| `GET /api/datasets` | Datasets |
| `GET /api/datasets-template` | The columns that a NeuroMap file needs. The example row is invented and has to be replaced. |
| `GET /api/datasets/{id}` | Dataset |
| `GET /api/datasets/{id}/compare` | Compare |
| `GET /api/datasets/{id}/versions/{n}` | Records |

## Discovery

| Request | What it does |
| --- | --- |
| `GET /api/literature` | Literature |
| `GET /api/verify` | Looks a DOI up at Crossref and says whether a retraction is listed. |

## Files

| Request | What it does |
| --- | --- |
| `GET /api/files` | Mine |
| `POST /api/files` | Send the file itself as the body of the request. |
| `DELETE /api/files/{id}` | Delete |
| `GET /api/files/{id}` | Download |

## Groups

| Request | What it does |
| --- | --- |
| `GET /api/groups` | Groups |
| `POST /api/groups` | New Group |
| `DELETE /api/groups/{g}` | Drop Group |
| `POST /api/groups/{g}/members` | Add Member |
| `DELETE /api/groups/{g}/members/{m}` | Drop Member |
| `GET /api/groups/{g}/trails/{id}` | Get Group Trail |
| `PUT /api/groups/{g}/trails/{id}` | Put Group Trail |

## Institutions

| Request | What it does |
| --- | --- |
| `GET /api/admin/institutions` | Institutions |
| `POST /api/admin/institutions/{id}` | Confirms who an institution is. The note has to say how this was checked. |
| `GET /api/orgs` | Orgs |
| `POST /api/orgs` | New Org |
| `DELETE /api/orgs/{id}` | Drop Org |
| `GET /api/orgs/{id}` | One Org |
| `PUT /api/orgs/{id}` | Save Org |
| `POST /api/orgs/{id}/invite` | Org Invite |
| `DELETE /api/orgs/{id}/members/{who}` | Org Leave |
| `PUT /api/orgs/{id}/members/{who}` | Org Role |
| `POST /api/orgs/{id}/progress` | Leaders see how many lessons a member finished only when that member allows it. |

## Invitations

| Request | What it does |
| --- | --- |
| `GET /api/invitations` | Invitations |
| `POST /api/invitations/link/{token}` | The secret in the link was sent to one address, so it works for whoever signs in with it. |
| `DELETE /api/invitations/{id}` | Withdraw |
| `POST /api/invitations/{id}` | Respond |

## Moderation

| Request | What it does |
| --- | --- |
| `GET /api/admin/moderation` | Moderation |
| `POST /api/admin/moderation/comment/{id}` | Hide |
| `POST /api/admin/moderation/project/{id}` | Decide Project |
| `POST /api/admin/moderation/report/{id}` | Handle |
| `GET /api/admin/moderation/trail/{owner}/{id}` | Read Trail |
| `POST /api/admin/moderation/trail/{owner}/{id}` | Decide Trail |
| `POST /api/admin/moderation/trail/{owner}/{id}/feature` | Feature |
| `GET /api/admin/publications` | Publications |
| `POST /api/admin/publications/{id}/feature` | Feature Paper |

## NeuroMap

| Request | What it does |
| --- | --- |
| `GET /api/evidence` | Published records only. Each one names its class, source, years, method and uncertainty. |
| `POST /api/evidence` | Add Evidence |
| `POST /api/evidence/{id}/{step}` | Advance |

## Notifications

| Request | What it does |
| --- | --- |
| `GET /api/notifications` | Notifications |
| `POST /api/notifications/read` | Read |
| `DELETE /api/notifications/{id}` | Forget |

## Platform

| Request | What it does |
| --- | --- |
| `GET /api/health` | For monitoring. Gives an error when the database does not answer. |
| `GET /api/site` | Name, laboratories, features and texts of this site. Contains no secrets. |
| `GET /api/texts` | Texts |
| `POST /api/usage` | Usage |

## Platform settings

| Request | What it does |
| --- | --- |
| `POST /api/admin/announce` | Puts a message into the inbox of everyone who has not switched announcements off. |
| `GET /api/admin/settings` | Settings |
| `PUT /api/admin/settings/{key}` | Set Setting |

## Profiles

| Request | What it does |
| --- | --- |
| `GET /api/people` | People |
| `GET /api/people/{username}` | Person |
| `GET /api/profile` | My Profile |
| `PUT /api/profile` | Save Profile |

## Projects

| Request | What it does |
| --- | --- |
| `GET /api/projects` | Projects |
| `POST /api/projects` | New |
| `DELETE /api/projects/{id}` | Delete |
| `GET /api/projects/{id}` | One |
| `PUT /api/projects/{id}` | Change |
| `POST /api/projects/{id}/invite` | Invite |
| `DELETE /api/projects/{id}/members/{who}` | Leave |
| `PUT /api/projects/{id}/members/{who}` | Member |
| `POST /api/projects/{id}/public` | Only the title, question, description, method and member names of a public project are for everyone. |
| `POST /api/projects/{id}/status` | Status |

## Published trails

| Request | What it does |
| --- | --- |
| `GET /api/shared` | Shared |
| `DELETE /api/shared/{id}` | Unshare |
| `PUT /api/shared/{id}` | Share |
| `GET /api/shared/{owner}/{id}/versions` | Shared Versions |

## Roles

| Request | What it does |
| --- | --- |
| `GET /api/admin/roles` | Roles |
| `PUT /api/admin/roles/{id}` | Set Role |

## Saved work

| Request | What it does |
| --- | --- |
| `GET /api/items` | Items |
| `DELETE /api/items/{id}` | Del Item |
| `PUT /api/items/{id}` | Put Item |
| `GET /api/items/{id}/versions` | Versions |

## Search

| Request | What it does |
| --- | --- |
| `GET /api/search` | Only gives what this person may read. Anatomy, models and built-in lessons are searched in the browser. |

## Simulator

| Request | What it does |
| --- | --- |
| `POST /api/simulate/brian2` | Brian |
| `GET /api/simulate/jobs` | My Jobs |
| `POST /api/simulate/jobs` | Start |
| `DELETE /api/simulate/jobs/{id}` | Cancel |
| `GET /api/simulate/jobs/{id}` | My Job |

## System

| Request | What it does |
| --- | --- |
| `POST /api/admin/mail/test` | Test Mail |
| `GET /api/admin/system` | System |
| `POST /api/admin/system/errors/{id}/solved` | Solved |
| `POST /api/admin/system/jobs/{id}/retry` | Retry |
| `POST /api/admin/system/services` | Asks each outside service for a small answer. |

## Users

| Request | What it does |
| --- | --- |
| `GET /api/admin/users` | Users |
| `DELETE /api/admin/users/{id}` | Removes the person and their private work. The e-mail address has to be typed as a safety step. |
| `GET /api/admin/users/{id}` | Counts and account state. The private work of a person is not shown to administrators. |
| `PUT /api/admin/users/{id}/limits` | Takes single permissions away from one person, and sets their own AI limit. |
| `POST /api/admin/users/{id}/reactivate` | Reactivate |
| `PUT /api/admin/users/{id}/role` | Role |
| `POST /api/admin/users/{id}/sign-out` | Sign Out |
| `POST /api/admin/users/{id}/suspend` | Suspend |
| `POST /api/admin/users/{id}/verify` | Confirms an e-mail address by hand, for a server that cannot send e-mail. |
