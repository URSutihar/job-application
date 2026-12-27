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
| `profiles/` | Resume recipes. `master.yaml` is the Master Resume |
| `style.yaml` | How resumes look: which lines of the owner's Word resume to copy, date format |
| `template/` | The owner's own Word resume, used as the template |
| `templates/` | Blank entry, course and profile |
| `tools/` | `sot.py` (check, search, preview, export), `build_docx.py` (make a Word resume), `word_template.py` (read the owner's Word format) |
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
| `resume.award_line` | `Name: result (Issuer)`, used in the awards section |
| `resume.additional_line` | `Label – text`, used in the additional section |
| `bullets` | Text, `status` (`draft` or `approved`) and `lens` |
| `people` | Id and role of everyone involved |
| `modules` | Course codes, in quotes |
| `evidence` | Source id, `path` or `url`, and `what` it proves |
| `decisions` | What the owner decided, with dates |

You can add your own fields. The tools ignore ones they don't know.

## How a resume is made

A **profile** lists sections in order, the heading for each, and which entries go in. For every entry the generator:

1. takes the approved bullets (the master also shows drafts)
2. puts bullets matching the profile's `lens` first
3. prints up to `max_bullets`, or the `summary` if there are none

It stops if the result contains a word from `never_print`.

## Extending it

- New category or section: add it to `taxonomy.yaml` or `sections.yaml`.
- New skill: add it to `skills.yaml`.
- Different look: change the template file or `style.yaml` ([how](../workflow/4-master-resume.md#setting-up-the-template)).
- Queries: run `export`, then for example `sqlite3 build/sot.sqlite "select * from v_master"`.
