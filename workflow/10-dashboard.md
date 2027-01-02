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
- **Never sent:** passwords, resumes, form answers, notes, salary, contacts. Names of saved contacts and email addresses are taken out of the next step, but don't write private things there.
- **Logos** come from the company's `website` in `companies.yaml`. Fill it in for each new company (`find.py visited --website`, or edit the file).
- Change things here, not on the site. To delete what is on the site, the owner uses Settings, Delete account.
