# tracker: job and programme applications

This folder tracks every role you find and every application you send, from "saw it on LinkedIn" to offer or rejection. It sits next to `../resume-db`, the source of truth for your experience, and each application records which resume-db profile produced the resume you sent.

Everything is plain YAML, one file per application, so you, a script or an AI agent can read and update it. `tools/track.py` handles the common actions and checks that everything stays consistent.

## Layout

```
tracker/
├── applications/            one file per application: YYYY-MM-DD_company_role-slug.yaml (date = when found)
├── companies.yaml           companies you're tracking (created automatically by `add`)
├── contacts.yaml            recruiters, referrers, interviewers, alumni, with an interaction log
├── portals.yaml             where you find and submit (LinkedIn, job boards, company sites…), with which login you used
├── taxonomy.yaml            stages, event types, kinds, functions, sources, interview and assessment types
├── documents/
│   ├── resumes/             the exact resume files you sent
│   ├── cover-letters/
│   └── postings/            saved copies of job descriptions (postings disappear)
├── templates/application.yaml   every field, with comments
├── tools/track.py           add, log, contact, board, check, export
└── build/                   generated: board.md, tracker.sqlite, tracker.json
```

## What each application records

| Group | Fields |
|---|---|
| The role | company, role, team, **job_id** (the company's requisition ID), level, kind, function, location, work mode, period and duration, compensation, eligibility |
| Discovery | **found_via** (LinkedIn, referral, career fair…), found_date, found_note, posting_url, posting_copy (saved JD) |
| Your view | priority (1 dream, 2 good fit, 3 backup), interest 1-5, fit notes, deadline |
| Submission | **portal**, portal_account (which email or login), application_ref (the confirmation number), applied_date, materials (resume-db profile, exact resume file, cover letter, other) |
| People | referral (who, when requested, when submitted); contacts on this application with their role |
| Process | assessments (type, platform, due, result); interviews (round, date, format, interviewers, topics, **the questions asked**, self-rating, thank-you sent) |
| Result | offer (base, bonus, deadline, decision); outcome (result, date, reason, feedback) |
| Timeline | `events`: an append-only log of everything that happened (applied, OA received, interview done, follow-up sent, message…), each with date, channel, people and a note |
| Next step | `next_action` (what, when). `board` lists them by due date, and `check` warns when one is overdue |
| Extras | tags, notes, evidence (email subjects or file paths) |

## Everyday use

```bash
# found a role
python3 tools/track.py add --company "Acme" --role "Data Analyst Intern" --job-id 7254 \
  --url https://... --found-via linkedin --kind internship --function data-analytics --deadline 2027-01-15 --priority 1

# met a person
python3 tools/track.py contact --name "Sam Lee" --company "Acme" --kind recruiter --title "Campus Recruiter"

# something happened (a unique part of the id is enough)
python3 tools/track.py log acme applied "Sent the data resume" --channel portal
python3 tools/track.py log acme assessment-received "HackerRank, 90 min" --with sam-lee --next "Finish OA" --due 2026-12-20
python3 tools/track.py log acme rejected "After round 2" --date 2027-01-10

python3 tools/track.py board     # next actions and pipeline by stage → build/board.md
python3 tools/track.py check     # validate every file and reference
python3 tools/track.py export    # build/tracker.sqlite (views v_funnel, v_by_source) and tracker.json
```

Logging an event moves the application to the matching stage, as defined in `taxonomy.yaml`. Anything the commands don't cover, such as interview questions, offer details or fit notes, you edit straight in the application's YAML file, following `templates/application.yaml`.

## Conventions
- Dates are `YYYY-MM-DD`. Ids are lowercase and hyphenated, and are created by the tool.
- Save the job description to `documents/postings/` when you apply.
- Put the exact resume you sent in `documents/resumes/` and set `materials.resume_profile` to the resume-db profile you used.
- Never store passwords. `portal_account` is just which email you used.
- Set your default `currency` in `taxonomy.yaml`.
- To add a new stage, source or event type, add it to `taxonomy.yaml` first.
