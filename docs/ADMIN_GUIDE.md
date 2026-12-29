# Administrator guide

The control center is at `/admin`. The account with the address in `ADMIN_EMAIL` is the super administrator.

| Section | What you do there |
|---|---|
| Overview | Numbers of people, work and activity, open reviews, problems |
| People | Find a person, change the role, confirm an address, sign out everywhere, suspend, restore, delete, set limits |
| Roles and permissions | See and change what each role may do. Only a super administrator can change this. Nobody can give a permission they do not have |
| Moderation | Approve or reject trails and projects, answer reports, hide comments. Every rejection needs a reason, and the author gets it |
| Institutions | Confirm that an institution is what it says. Check outside Synaptik first |
| Courses | Write, preview, review and publish. See docs/CONTENT_GUIDE.md |
| Texts | Homepage texts, news, help, legal pages, announcements. With revisions: open an earlier one and save it to go back |
| Datasets | Upload, check, compare, publish and archive datasets |
| Papers | Cached searches and papers that people cite |
| Settings | Name, contact, registration, closing the site, laboratories, functions, upload limits |
| AI | Provider, model, key, limits, use by person. The key is sealed and never shown again |
| Analytics | How many people opened what. No person is followed |
| Audit log | Who did what. Entries are chained, so a changed or removed entry is found by the check button |
| System | Database, e-mail, jobs, disk, outside services, errors |

## Roles

| Role | In short |
|---|---|
| Super administrator | Everything |
| Administrator | Daily work, without roles and permissions |
| Scientific editor | Datasets, evidence, courses, texts |
| Research moderator | Reviews what people publish |
| Researcher | Own projects and institutions |
| Educator | Own classes and institutions |
| Student | Learning and own work |
| Standard user | Own work |

The server checks every request. Hiding a button is only a courtesy.

## Common tasks

**Closing the site for an update.** Settings, Access, turn on “Close the site for visitors”, write a message, save. Administrators can still work.

**A person lost the phone for two-step sign-in.** They can use a recovery code. If they have none, make sure it is really them, then open the person and turn it off.

**Something was published by mistake.** Texts: open the earlier revision, save and publish. Datasets: archive. Trails and projects: Moderation, Take down.

**AI costs too much.** AI: lower the daily limit for each person or the monthly limit for everybody. Nothing else stops working when the limit is reached.
