# The dashboard website

Optional. Each user has an account on the dashboard and sees only their own progress there. The files in this folder stay the real record; the site is a copy to look at.

## Connect (once, by the owner)

1. Get the site address and an invite code from whoever runs the dashboard. Without them, skip this guide.
2. On the site, create an account, open Settings and create a key.
3. In a terminal, from `tracker/`: `python3 tools/sync.py connect <site address>`, and paste the key when asked.

The owner does both, because the key is a secret. Never ask for it in chat.

## After that

Nothing to do. `track.py` (add, log, check) and `find.py` send by themselves when something changed. Each send is the full current picture, so if one fails, carry on; the next one catches up. Mention it only if it keeps failing.

- `sync.py now` sends straight away, `sync.py show` prints exactly what is sent, `sync.py off` disconnects.
- **Sent:** company and its website, role, location, link, stage, dates, deadline, next step, openings found, search progress.
- **Never sent:** passwords, form answers, notes, salary, contacts. Names of saved contacts and email addresses are taken out of the next step, but don't write private things there.
- **Logos** come from the company's `website` in `companies.yaml`. Fill it in for each new company (`find.py visited --website`, or edit the file).
- Change things here, not on the site. To delete what is on the site, the owner uses Settings, Delete account.

## Files of each application (optional)

Shows the resume, cover letter, saved job posting and other files when the owner opens an application on the site. Off until the owner asks: resumes hold their phone and email, and whoever runs the site can open its storage.

- `sync.py files on` sends them and keeps them up to date; `sync.py files off` removes them from the site.
- It reads `materials.resume_file`, `materials.cover_letter_file`, `posting_copy` and `materials.other` of the application. To add another file, put it in `documents/<company>/other/` and list its path under `materials.other`.
- Only files inside `tracker/documents/` are sent. Never sent: form answers (`portal-form.md`, `application-answers.md`), pictures in `review/`, and anything elsewhere on the computer.
- PDFs go as small grey pictures (readable, about 110 KB a page, up to 20 pages). For a Word file it takes the PDF next to it. `.md` and `.txt` files go as they are, so don't write private notes in a saved posting.
- On Windows or Linux it needs `pdftoppm` (from poppler).

## Profile page (optional)

A portfolio page built from `resume-db`, seen only by the owner after signing in. Off until the owner asks for it, because it puts their history on the site's database, which whoever runs the site can also read.

To set it up:

1. Once the owner has approved some bullets, offer the page. Ask whether to include contact details, grades, earlier schools and a photo; all are off by default.
2. Fill in `page` in `resume-db/profile.yaml`: focus areas and about six featured items. For those, propose a short `card` title and line.
3. Crop the photo square, save it in `resume-db/images/`, and check its size.
4. Look at the output of `sync.py show profile`, tell the owner what it holds, and turn it on after a yes.

- `sync.py show profile` prints what it would hold. `sync.py profile on` turns it on; `sync.py profile off` removes it from the site.
- **Sent:** name, location, links, languages, education and course names, and every item that isn't hidden, with its approved bullets, dates, skills and link.
- **Only if the owner chooses** (under `page` in `profile.yaml`): phone and email, grades, schools left off resumes, a photo.
- **Never sent:** ID numbers, drafts, held or removed bullets, hidden items, evidence, decisions, other people's records. If a `never_print` word would appear, the profile isn't sent.
- The page is read-only. Changes are made here by the agent, never on the site.
- After changing `resume-db`, run `sync.py now`.
- Settings are under `page` in `resume-db/profile.yaml`; the other fields are in [resume-db/README.md](../resume-db/README.md#profile-page-fields). Short card wording needs the owner's approval, like a bullet.
