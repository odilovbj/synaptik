# Database

Written by `scripts/reference-docs.py` from a freshly migrated PostgreSQL.

62 tables. Migrations are the numbered files in `server/migrations`. They run at start, in order, each once and inside a transaction. Never change a file that has run: add a new one.

| Migration | Holds |
| --- | --- |
| `001_accounts_and_work.sql` | People, sessions, saved work, shared trails, groups |
| `002_evidence_registry.sql` | Sources, places and observations for NeuroMap, with the evidence rules as constraints |
| `003_platform.sql` | Roles and permissions, profiles, e-mail links, two-step sign-in, files, jobs, projects, institutions, moderation, courses and reviews, datasets and versions, settings, sealed secrets, audit chain, statistics |

## active_days

| Column | Type | Points to |
| --- | --- | --- |
| `day` | date, required |  |
| `user_id` | uuid, required | `users` |

## ai_use

| Column | Type | Points to |
| --- | --- | --- |
| `day` | date, required |  |
| `user_id` | uuid, required | `users` |
| `requests` | integer, required |  |
| `tokens` | bigint, required |  |
| `tokens_in` | bigint, required |  |
| `tokens_out` | bigint, required |  |
| `cost` | numeric, required |  |
| `errors` | integer, required |  |

## api_stats

| Column | Type | Points to |
| --- | --- | --- |
| `hour` | timestamp with time zone, required |  |
| `route` | text, required |  |
| `n` | integer, required |  |
| `errors` | integer, required |  |
| `ms` | double precision, required |  |
| `slowest` | double precision, required |  |

## attempts

| Column | Type | Points to |
| --- | --- | --- |
| `key` | text, required |  |
| `at` | timestamp with time zone, required |  |

## audit_log

| Column | Type | Points to |
| --- | --- | --- |
| `n` | bigint, required |  |
| `at` | timestamp with time zone, required |  |
| `who` | uuid |  |
| `who_name` | text, required |  |
| `action` | text, required |  |
| `target` | text, required |  |
| `before` | jsonb |  |
| `after` | jsonb |  |
| `result` | text, required |  |
| `request` | jsonb, required |  |
| `previous` | text, required |  |
| `hash` | text, required |  |

## certificates

| Column | Type | Points to |
| --- | --- | --- |
| `code` | text, required |  |
| `user_id` | uuid, required | `users` |
| `course_id` | text, required |  |
| `course_title` | text, required |  |
| `person` | text, required |  |
| `issued` | timestamp with time zone, required |  |

## citations

| Column | Type | Points to |
| --- | --- | --- |
| `publication_id` | text, required | `publications` |
| `user_id` | uuid, required | `shared_trails` |
| `trail_id` | text, required | `shared_trails` |

## collaboration_requests

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `from_user` | uuid, required | `users` |
| `to_user` | uuid, required | `users` |
| `project_id` | uuid | `projects` |
| `message` | text, required |  |
| `status` | text, required |  |
| `created` | timestamp with time zone, required |  |
| `answered` | timestamp with time zone |  |

## comments

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `target` | text, required |  |
| `user_id` | uuid | `users` |
| `parent` | uuid | `comments` |
| `body` | text, required |  |
| `status` | text, required |  |
| `created` | timestamp with time zone, required |  |
| `edited` | timestamp with time zone |  |

## content

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `kind` | text, required |  |
| `slug` | text, required |  |
| `title` | text, required |  |
| `body` | text, required |  |
| `data` | jsonb, required |  |
| `sort` | integer, required |  |
| `status` | text, required |  |
| `live` | jsonb |  |
| `science_by` | uuid | `users` |
| `published` | timestamp with time zone |  |
| `starts` | timestamp with time zone |  |
| `ends` | timestamp with time zone |  |
| `updated_by` | uuid | `users` |
| `updated` | timestamp with time zone, required |  |
| `created` | timestamp with time zone, required |  |

## content_revisions

| Column | Type | Points to |
| --- | --- | --- |
| `content_id` | uuid, required | `content` |
| `n` | integer, required |  |
| `title` | text, required |  |
| `body` | text, required |  |
| `data` | jsonb, required |  |
| `by_user` | uuid | `users` |
| `at` | timestamp with time zone, required |  |

## course_modules

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `course_id` | text, required | `courses` |
| `n` | integer, required |  |
| `title` | text, required |  |

## course_revisions

| Column | Type | Points to |
| --- | --- | --- |
| `course_id` | text, required | `courses` |
| `n` | integer, required |  |
| `doc` | jsonb, required |  |
| `by_user` | uuid | `users` |
| `at` | timestamp with time zone, required |  |

## courses

| Column | Type | Points to |
| --- | --- | --- |
| `id` | text, required |  |
| `title` | text, required |  |
| `about` | text, required |  |
| `path` | text, required |  |
| `level` | text, required |  |
| `objectives` | jsonb, required |  |
| `needs` | jsonb, required |  |
| `byline` | text, required |  |
| `source` | text, required |  |
| `status` | text, required |  |
| `live` | jsonb |  |
| `author` | uuid | `users` |
| `science_by` | uuid | `users` |
| `science_at` | timestamp with time zone |  |
| `editor_by` | uuid | `users` |
| `published` | timestamp with time zone |  |
| `updated` | timestamp with time zone, required |  |

## dataset_versions

| Column | Type | Points to |
| --- | --- | --- |
| `dataset_id` | uuid, required | `datasets` |
| `n` | integer, required |  |
| `note` | text, required |  |
| `file_id` | uuid | `files` |
| `columns` | jsonb, required |  |
| `rows` | integer, required |  |
| `quality` | jsonb, required |  |
| `status` | text, required |  |
| `created_by` | uuid | `users` |
| `created` | timestamp with time zone, required |  |
| `published` | timestamp with time zone |  |

## datasets

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `slug` | text, required |  |
| `title` | text, required |  |
| `about` | text, required |  |
| `topic` | text, required |  |
| `licence` | text, required |  |
| `source_title` | text, required |  |
| `source_url` | text, required |  |
| `source_doi` | text |  |
| `released` | date |  |
| `status` | text, required |  |
| `status_note` | text |  |
| `created_by` | uuid | `users` |
| `created` | timestamp with time zone, required |  |
| `updated` | timestamp with time zone, required |  |

## editorial_reviews

| Column | Type | Points to |
| --- | --- | --- |
| `id` | bigint, required |  |
| `target` | text, required |  |
| `stage` | text, required |  |
| `decision` | text, required |  |
| `note` | text, required |  |
| `by_user` | uuid | `users` |
| `at` | timestamp with time zone, required |  |

## email_tokens

| Column | Type | Points to |
| --- | --- | --- |
| `token` | bytea, required |  |
| `user_id` | uuid, required | `users` |
| `kind` | text, required |  |
| `payload` | text |  |
| `expires` | timestamp with time zone, required |  |
| `used` | timestamp with time zone |  |

## enrollments

| Column | Type | Points to |
| --- | --- | --- |
| `course_id` | text, required | `courses` |
| `user_id` | uuid, required | `users` |
| `started` | timestamp with time zone, required |  |
| `finished` | timestamp with time zone |  |

## error_log

| Column | Type | Points to |
| --- | --- | --- |
| `id` | text, required |  |
| `place` | text, required |  |
| `message` | text, required |  |
| `n` | integer, required |  |
| `first_seen` | timestamp with time zone, required |  |
| `last_seen` | timestamp with time zone, required |  |
| `solved` | boolean, required |  |

## file_data

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required | `files` |
| `data` | bytea, required |  |

## files

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `owner` | uuid, required | `users` |
| `name` | text, required |  |
| `kind` | text, required |  |
| `mime` | text, required |  |
| `size` | integer, required |  |
| `sha256` | text, required |  |
| `version` | integer, required |  |
| `previous` | uuid | `files` |
| `scan` | text, required |  |
| `created` | timestamp with time zone, required |  |

## geography

| Column | Type | Points to |
| --- | --- | --- |
| `id` | text, required |  |
| `name` | text, required |  |
| `level` | text, required |  |

## group_members

| Column | Type | Points to |
| --- | --- | --- |
| `group_id` | uuid, required | `groups` |
| `user_id` | uuid, required | `users` |
| `role` | text, required |  |

## group_trails

| Column | Type | Points to |
| --- | --- | --- |
| `group_id` | uuid, required | `groups` |
| `id` | text, required |  |
| `title` | text, required |  |
| `data` | jsonb, required |  |
| `rev` | integer, required |  |
| `saved_by` | uuid | `users` |
| `updated` | timestamp with time zone, required |  |

## groups

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `name` | text, required |  |
| `created` | timestamp with time zone, required |  |

## idempotency

| Column | Type | Points to |
| --- | --- | --- |
| `user_id` | uuid, required | `users` |
| `key` | text, required |  |
| `response` | jsonb, required |  |
| `at` | timestamp with time zone, required |  |

## invitations

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `token` | bytea, required |  |
| `kind` | text, required |  |
| `target` | uuid, required |  |
| `email` | text, required |  |
| `role` | text, required |  |
| `invited_by` | uuid | `users` |
| `created` | timestamp with time zone, required |  |
| `expires` | timestamp with time zone, required |  |
| `answered` | timestamp with time zone |  |
| `accepted` | boolean |  |

## item_versions

| Column | Type | Points to |
| --- | --- | --- |
| `user_id` | uuid, required | `items` |
| `id` | text, required | `items` |
| `at` | timestamp with time zone, required |  |
| `title` | text, required |  |
| `data` | jsonb, required |  |

## items

| Column | Type | Points to |
| --- | --- | --- |
| `user_id` | uuid, required | `users` |
| `id` | text, required |  |
| `kind` | text, required |  |
| `title` | text, required |  |
| `updated` | timestamp with time zone, required |  |
| `data` | jsonb, required |  |

## jobs

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `kind` | text, required |  |
| `payload` | jsonb, required |  |
| `user_id` | uuid | `users` |
| `status` | text, required |  |
| `tries` | integer, required |  |
| `result` | jsonb |  |
| `error` | text |  |
| `run_after` | timestamp with time zone, required |  |
| `created` | timestamp with time zone, required |  |
| `started` | timestamp with time zone |  |
| `finished` | timestamp with time zone |  |

## lesson_progress

| Column | Type | Points to |
| --- | --- | --- |
| `user_id` | uuid, required | `users` |
| `lesson_id` | text, required |  |
| `finished` | timestamp with time zone, required |  |

## lessons

| Column | Type | Points to |
| --- | --- | --- |
| `id` | text, required |  |
| `module_id` | uuid, required | `course_modules` |
| `n` | integer, required |  |
| `title` | text, required |  |
| `intro` | text, required |  |
| `minutes` | integer, required |  |
| `doc` | jsonb, required |  |
| `built_in` | boolean, required |  |

## literature_cache

| Column | Type | Points to |
| --- | --- | --- |
| `q` | text, required |  |
| `at` | timestamp with time zone, required |  |
| `data` | jsonb, required |  |

## moderation

| Column | Type | Points to |
| --- | --- | --- |
| `id` | bigint, required |  |
| `target` | text, required |  |
| `about_user` | uuid | `users` |
| `action` | text, required |  |
| `note` | text |  |
| `by_user` | uuid | `users` |
| `at` | timestamp with time zone, required |  |

## notifications

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `user_id` | uuid, required | `users` |
| `kind` | text, required |  |
| `title` | text, required |  |
| `body` | text, required |  |
| `link` | text, required |  |
| `created` | timestamp with time zone, required |  |
| `read` | timestamp with time zone |  |

## observation

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `condition_code` | text, required |  |
| `measure` | text, required |  |
| `unit` | text, required |  |
| `value` | numeric |  |
| `low` | numeric |  |
| `high` | numeric |  |
| `interval_note` | text |  |
| `geography_id` | text, required | `geography` |
| `geography_level` | text, required | `geography` |
| `period_start` | integer, required |  |
| `period_end` | integer, required |  |
| `population` | text |  |
| `case_definition` | text |  |
| `method` | text |  |
| `evidence_class` | text, required |  |
| `estimate_release` | text |  |
| `source_id` | uuid, required | `source` |
| `status` | text, required |  |
| `extracted_by` | uuid | `users` |
| `checked_by` | uuid | `users` |
| `signed_off_by` | uuid | `users` |
| `created` | timestamp with time zone, required |  |
| `dataset_id` | uuid | `datasets` |
| `dataset_version` | integer |  |
| `verification` | text, required |  |
| `rejected_note` | text |  |

## org_members

| Column | Type | Points to |
| --- | --- | --- |
| `org_id` | uuid, required | `orgs` |
| `user_id` | uuid, required | `users` |
| `role` | text, required |  |
| `share_progress` | boolean, required |  |
| `joined` | timestamp with time zone, required |  |

## orgs

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `slug` | text, required |  |
| `name` | text, required |  |
| `kind` | text, required |  |
| `about` | text, required |  |
| `website` | text |  |
| `public` | boolean, required |  |
| `verified` | timestamp with time zone |  |
| `verified_by` | uuid | `users` |
| `verified_note` | text |  |
| `created_by` | uuid | `users` |
| `created` | timestamp with time zone, required |  |

## permissions

| Column | Type | Points to |
| --- | --- | --- |
| `id` | text, required |  |
| `name` | text, required |  |
| `area` | text, required |  |

## profiles

| Column | Type | Points to |
| --- | --- | --- |
| `user_id` | uuid, required | `users` |
| `username` | text, required |  |
| `bio` | text, required |  |
| `affiliation` | text, required |  |
| `research` | ARRAY, required |  |
| `learning` | ARRAY, required |  |
| `links` | jsonb, required |  |
| `public` | boolean, required |  |
| `show` | jsonb, required |  |
| `portfolio` | text, required |  |
| `avatar` | uuid | `files` |
| `updated` | timestamp with time zone, required |  |

## project_files

| Column | Type | Points to |
| --- | --- | --- |
| `project_id` | uuid, required | `projects` |
| `file_id` | uuid, required | `files` |

## project_log

| Column | Type | Points to |
| --- | --- | --- |
| `id` | bigint, required |  |
| `project_id` | uuid, required | `projects` |
| `user_id` | uuid | `users` |
| `did` | text, required |  |
| `at` | timestamp with time zone, required |  |

## project_members

| Column | Type | Points to |
| --- | --- | --- |
| `project_id` | uuid, required | `projects` |
| `user_id` | uuid, required | `users` |
| `role` | text, required |  |

## projects

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `title` | text, required |  |
| `question` | text, required |  |
| `doc` | jsonb, required |  |
| `rev` | integer, required |  |
| `status` | text, required |  |
| `visibility` | text, required |  |
| `review` | text, required |  |
| `review_note` | text |  |
| `org_id` | uuid | `orgs` |
| `created_by` | uuid | `users` |
| `created` | timestamp with time zone, required |  |
| `updated` | timestamp with time zone, required |  |

## publications

| Column | Type | Points to |
| --- | --- | --- |
| `id` | text, required |  |
| `doi` | text |  |
| `pmid` | text |  |
| `title` | text, required |  |
| `authors` | text, required |  |
| `journal` | text, required |  |
| `year` | integer |  |
| `retracted` | boolean, required |  |
| `checked` | timestamp with time zone |  |
| `featured` | boolean, required |  |
| `first_seen` | timestamp with time zone, required |  |

## reports

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `target` | text, required |  |
| `reason` | text, required |  |
| `by_user` | uuid | `users` |
| `status` | text, required |  |
| `handled_by` | uuid | `users` |
| `note` | text |  |
| `created` | timestamp with time zone, required |  |
| `handled` | timestamp with time zone |  |

## role_permissions

| Column | Type | Points to |
| --- | --- | --- |
| `role` | text, required | `roles` |
| `permission` | text, required | `permissions` |

## roles

| Column | Type | Points to |
| --- | --- | --- |
| `id` | text, required |  |
| `name` | text, required |  |
| `rank` | integer, required |  |
| `self_service` | boolean, required |  |
| `about` | text, required |  |

## schema_migrations

| Column | Type | Points to |
| --- | --- | --- |
| `name` | text, required |  |
| `sha256` | text, required |  |
| `at` | timestamp with time zone, required |  |

## secrets

| Column | Type | Points to |
| --- | --- | --- |
| `name` | text, required |  |
| `sealed` | bytea, required |  |
| `hint` | text, required |  |
| `updated_by` | uuid | `users` |
| `updated` | timestamp with time zone, required |  |

## sessions

| Column | Type | Points to |
| --- | --- | --- |
| `token` | bytea, required |  |
| `user_id` | uuid, required | `users` |
| `created` | timestamp with time zone, required |  |
| `expires` | timestamp with time zone, required |  |
| `id` | uuid, required |  |
| `agent` | text, required |  |
| `last_seen` | timestamp with time zone, required |  |
| `remember` | boolean, required |  |

## settings

| Column | Type | Points to |
| --- | --- | --- |
| `key` | text, required |  |
| `value` | jsonb, required |  |
| `updated_by` | uuid | `users` |
| `updated` | timestamp with time zone, required |  |

## shared_trail_versions

| Column | Type | Points to |
| --- | --- | --- |
| `user_id` | uuid, required | `shared_trails` |
| `id` | text, required | `shared_trails` |
| `n` | integer, required |  |
| `title` | text, required |  |
| `data` | jsonb, required |  |
| `at` | timestamp with time zone, required |  |

## shared_trails

| Column | Type | Points to |
| --- | --- | --- |
| `user_id` | uuid, required | `users` |
| `id` | text, required |  |
| `title` | text, required |  |
| `data` | jsonb, required |  |
| `at` | timestamp with time zone, required |  |
| `status` | text, required |  |
| `reviewed_by` | uuid | `users` |
| `review_note` | text |  |
| `reviewed` | timestamp with time zone |  |
| `featured` | boolean, required |  |
| `summary` | text, required |  |

## simulation_runs

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `user_id` | uuid, required | `users` |
| `item_id` | text |  |
| `model` | text, required |  |
| `engine` | text, required |  |
| `model_version` | text, required |  |
| `params` | jsonb, required |  |
| `fingerprint` | text |  |
| `at` | timestamp with time zone, required |  |

## source

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `title` | text, required |  |
| `url` | text, required |  |
| `doi` | text |  |
| `published_year` | integer |  |
| `licence` | text, required |  |
| `retrieved_on` | date, required |  |
| `released` | date |  |

## trail_links

| Column | Type | Points to |
| --- | --- | --- |
| `user_id` | uuid, required | `items` |
| `trail_id` | text, required | `items` |
| `link_id` | text, required |  |
| `from_node` | text, required |  |
| `to_node` | text, required |  |
| `type` | text, required |  |

## trail_nodes

| Column | Type | Points to |
| --- | --- | --- |
| `user_id` | uuid, required | `items` |
| `trail_id` | text, required | `items` |
| `node_id` | text, required |  |
| `kind` | text, required |  |
| `title` | text, required |  |
| `author` | text, required |  |
| `target` | text |  |

## usage_counts

| Column | Type | Points to |
| --- | --- | --- |
| `day` | date, required |  |
| `area` | text, required |  |
| `what` | text, required |  |
| `n` | integer, required |  |

## users

| Column | Type | Points to |
| --- | --- | --- |
| `id` | uuid, required |  |
| `email` | text, required |  |
| `name` | text, required |  |
| `password` | text, required |  |
| `role` | text, required | `roles` |
| `created` | timestamp with time zone, required |  |
| `status` | text, required |  |
| `status_note` | text |  |
| `verified` | timestamp with time zone |  |
| `last_seen` | timestamp with time zone |  |
| `prefs` | jsonb, required |  |
| `restricted` | ARRAY, required |  |
| `totp` | bytea |  |
| `totp_on` | boolean, required |  |
| `totp_step` | bigint, required |  |
| `recovery` | ARRAY, required |  |
| `ai_daily` | integer |  |

## workers

| Column | Type | Points to |
| --- | --- | --- |
| `id` | text, required |  |
| `seen` | timestamp with time zone, required |  |
| `started` | timestamp with time zone, required |  |
