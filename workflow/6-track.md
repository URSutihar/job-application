# Tracking applications

Log only when the owner asks, or if `OWNER.md` says to log automatically. Commands run from `tracker/`.

| What happened | What to do |
|---|---|
| Found a role to save | `track.py add`, then save the job description in `documents/postings/`, because postings disappear |
| Applied | `track.py log <id> applied`; fill in the portal, login email, confirmation number, resume profile and exact file sent |
| Met someone | `track.py contact`, then add them to the application |
| Test or interview | `track.py log`; afterwards write down the questions asked |
| Offer or rejection | `track.py log`; note the reason or feedback |
| "What's next?" | `track.py board` |

- Part of the id is enough if it's unique: `track.py log acme applied`.
- Set a next step with `--next "Follow up" --due YYYY-MM-DD`. `check` warns when one is overdue.
- Details the commands don't cover go straight into the application's YAML file. `templates/application.yaml` shows every field.
- Never delete events. The timeline is a record.
- Never store passwords.
- Never submit an application or send a message yourself without the owner's clear yes.
