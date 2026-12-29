# Known issues and limits

**Science**

- No outside expert has reviewed the lessons, descriptions, trail links or NeuroMap wording. See EXPERT_REVIEW.md.
- The neuron models are simple. Every model page lists what is left out. One model neuron does not explain a disease.
- The four traced neurons have the shape of real cells, but their channels come from a published model of 1996. They show what shape can do, not how these cells fired.
- The EEG recordings and the people in “Break the experiment” are invented. Their sizes were chosen for teaching.
- Reaction times include delays of screen, keyboard and browser.
- NeuroMap shows how little is published. It cannot say how common a disease is in a region without data.

**Licences**

- Four human neurons and the Global Burden of Disease values are for non-commercial use only. Ask the owners or remove them before any commercial use. DATA_AND_LICENCES.md names the files.

**Accounts on the public website**

- No e-mail is sent, so an address is not checked, and a lost recovery code cannot be replaced.
- The free Supabase plan pauses after a quiet week and makes no backups. While it is paused, nobody can sign in. The rest of the site works.
- The note about stored data was written by the developers. A lawyer has not read it, and has not said whether data about people in Uzbekistan may be kept in Germany. So accounts need an invitation.

**Technical**

- Never measured on a real phone or a low-cost Android device. Phone sizes were checked in a desktop browser.
- The speed of the 3D pages in version 2 was not measured again on a real laptop. Version 1.1 ran the homepage at 49 to 58 frames per second with Intel Iris Xe graphics.
- `start.bat` was not tried on Windows.
- Docker, Caddy and Render files were not run.
- A free Render service sleeps. The first visitor waits.
- Files are stored in the database. That is simple to back up and enough for thousands of small files, not for recordings of many gigabytes.
- The server limits sign-in attempts in the database, so several copies of the server share the limits. The limit for all requests from one address is counted by each copy for itself.
- Safari and Firefox were not tested by hand. The automatic tests use Chrome.
- Inside Claude, molecule, trial and most literature searches are off, because pages there cannot ask other sites. PubMed works through the reader's own connection.
