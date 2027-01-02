# resume-db

The record of everything the owner has done. Plain YAML, one file per item. Resumes are generated from here.

## Files

| File | What's in it |
|---|---|
| `profile.yaml` | Name, contact, links, languages, words never to print |
| `education.yaml` | Degrees and schools |
| `entries/<type>/` | One file per item: work, research, project, award… |
| `courses/` | One file per term: modules, grades, topics, instructors (optional) |
| `people.yaml`, `organizations.yaml`, `skills.yaml`, `sources.yaml` | Shared lists that entries point to by id |
| `taxonomy.yaml` | Allowed values for categories |
| `sections.yaml` | Resume sections and the headings each can use |
| `profiles/` | Resume recipes. The one marked `master: true` (or named `master`) is the Master Resume |
| `style.yaml` | How resumes look: which lines of the owner's Word resume to copy, date format |
| `template/` or `archive/` | The owner's own Word resume, used as the template |
| `images/` | Logos and a photo for the dashboard's profile page (optional) |
| `templates/` | Blank entry, course and profile |
| `tools/` | `sot.py` (check, search, preview, export), `build_docx.py` (make a Word resume or cover letter), `to_pdf.py` (Word to PDF), `to_images.py` (small pictures of a PDF), `word_template.py` (read the owner's Word format) |
| `build/` | Generated; safe to delete |

`check` rejects any id that doesn't exist, so typos can't slip through.

## Entry fields

`id`, `type`, `title`, `start`, `status`, `summary`, `resume` and `evidence` are required.

| Field | Meaning |
|---|---|
| `id` | `YYYY-MM_slug`, equal to the file name |
| `start`, `end` | `YYYY-MM`; `end: present` if ongoing |
| `resume.tier` | `core`, `depth`, `jd` or `hidden` (see `taxonomy.yaml`) |
| `resume.sections` | Every section it may appear in; first = home |
| `resume.disclosure` | `nda-general` marks confidential work |
| `resume.heading`, `subheading` | The two bold lines on the resume (default: `title`, `role`) |
| `resume.link` | Public page or repository; makes the title a link |
| `resume.award_line` | `Name: result (Issuer)`, used in the awards section |
| `resume.additional_line` | `Label – text`, used in the additional section |
| `bullets` | Text, `status` (`draft`, `approved`, or `hold` / `removed`, which are never printed), `lens`, and an optional `key` so a profile can pick it |
| `people` | Id and role of everyone involved |
| `modules` | Course codes, in quotes |
| `evidence` | Source id, `path` or `url`, and `what` it proves |
| `decisions` | What the owner decided, with dates |

You can add your own fields. The tools ignore ones they don't know.

## How a resume is made

A **profile** lists sections in order, the heading for each, and which entries go in. For every entry the generator:

1. takes the exact bullets the profile names (`bullets: [key, …]`), if any
2. otherwise takes approved bullets that match the profile's `lens`, or all approved ones if none match (the master also shows drafts)
3. prints up to `max_bullets`, or the `summary` if there are none

A profile can also change an entry's `heading`, or a line under the degree (`details`), for one job. Languages with `show: false` are left out.

It stops if the result contains a word from `never_print`.

## Profile page fields

All optional, used only by the [dashboard's profile page](../workflow/10-dashboard.md#profile-page-optional).

| Where | Field | Meaning |
|---|---|---|
| `profile.yaml` | `page` | `headline`, `focus` (a few words each), `featured` (entry ids, in order), `show_contact`, `show_grades`, `show_earlier_schools`, `photo` (a picture in `images/`, up to 200 KB) |
| an entry | `card` | Short `title` and `line` for its card (default: heading and first approved bullet) |
| an entry or organisation | `logo` | Website whose logo to show, or a picture in `images/` up to 60 KB (default: the organisation's `url`) |
| `sections.yaml` | `label` | Short name for the filter button; no label, no button |
| `skills.yaml` | `names` | How a skill or category is written |

## Extending it

- New category or section: add it to `taxonomy.yaml` or `sections.yaml`.
- New skill: add it to `skills.yaml`.
- Different look: change the template file or `style.yaml` ([how](../workflow/4-master-resume.md#setting-up-the-template)).
- Queries: run `export`, then for example `sqlite3 build/sot.sqlite "select * from v_master"`.
