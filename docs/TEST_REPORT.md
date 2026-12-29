# Test report

Version 2.0.0, 29 December 2026. Linux, Node 22, Python 3.13, PostgreSQL 16, Chrome with software graphics.

| Tests | Result |
|---|---|
| Types, strict | No errors |
| Unit: models, statistics, lessons, links, file formats | 256 of 256 |
| Server against a real PostgreSQL, with Brian 2.11.0 and NumPy 2.6.0 | 49 of 49 |
| Browser: pages, trails, data, studies, traced neuron, EEG, hidden flaw, Claude mode | 17 of 17 |
| Browser: journeys with server, database and e-mails written to a folder | 24 of 24 |
| Browser: accounts on the public website, with a stand-in for Supabase | 8 of 8 |
| Rules of the Supabase database, tried in the real one | 22 of 22 |
| Browser: homepage | 6 of 6 |
| Browser: menu, guide, Atlas | 5 of 5 |
| Known holes in packages (`npm audit`, `pip-audit`) | None |

## The 18 journeys

| | Journey | |
|---|---|---|
| 1 | Register, confirm the address, get a learning plan | Passed |
| 2 | Sign in, edit the profile | Passed |
| 3 | Explore the brain with a tour | Passed |
| 4, 5 | Run a simulation, save it, open it on another device | Passed |
| 6 to 8 | Find a paper, join it with a simulation and a structure in a trail | Passed, with recorded answers of the paper service |
| 9 | Export the trail and read it again | Passed |
| 10 | Create a project | Passed |
| 11 | Import a CSV file and analyse it | Passed |
| 12 | Finish a lesson, see the progress | Passed |
| 13 | Use NeuroMap | Passed |
| 14 | Invite a collaborator, who accepts and edits | Passed |
| 15 | Administrator changes a role, suspends, restores | Passed |
| 16 | Editor enters evidence, a second person checks it, it appears on the map | Passed |
| 17 | Close the site and open it again | Passed |
| 18 | People without permission stay out | Passed |

Also: a course through both reviews, sharing with moderation and comments, a class, a new password, AI findings with a stand-in for the AI service, Brian 2 on the server.

## Pages at different sizes

Every public page at 1280, 1024, 844 (a phone held sideways), 390 and 360 pixels: nothing wider than the window, no tab cut off. Every page passes the automatic WCAG 2.1 AA check at 1280 pixels. The menu was checked at 12 window sizes. Account pages and all sections of the control center were checked at 1280, 844, 768 and 390 pixels.

## By hand

- A database made and filled by version 1 was opened by version 2: the person signs in, the saved work is there.
- Start in one step from a clean copy on Linux, second start, backup and restore.
- Every outside database answered a real request from the address of the public website.
- Pages were looked at on photographs in desktop, tablet and phone sizes. That led to repairs: Atlas on tablets, Academy on phones, the menu on a phone held sideways.

## Not tested

Real phones, Safari and Firefox, Windows start file, Docker, Render, a real mail service, a real AI key, ClamAV, many people at once, people with screen readers.
