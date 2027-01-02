# Tracking applications

Commands run from `tracker/`. Log only when the owner asks, when they ask you to apply, or if `OWNER.md` says to log automatically.

| What happened | What to do |
|---|---|
| Found a role to save | `track.py add`, then save the job description in `documents/<company>/postings/`, because postings disappear |
| Applied | `track.py log <id> applied`; see "Record" in [7-apply](7-apply.md) |
| Met someone | `track.py contact`, then add them to the application |
| A reply came | Follow "Replies" below |
| "What's next?" | `track.py board` |

- Part of the id is enough if it's unique: `track.py log acme applied`. Use the job ID if a company has several.
- Details the commands don't cover go straight into the application's YAML file. `templates/application.yaml` shows every field.
- Never delete events. The timeline is a record.

## Replies

This starts when the owner tells you about a reply or asks you to check. Don't check on your own.

1. **Get the message.** If the owner told you what it said, use that. If they asked you to check, open the mailbox used for that application (`portal_account`; mailboxes are in `OWNER.md`), through a connected mail tool or the browser window. Search by company name and job ID, and check spam. Leave read and unread as you found it.
2. **Match it to the application.** Compare the job ID, role and company. If one message could fit several, ask.
3. **Check it's real** before acting on a link: does the sender's address belong to the company or its portal? If not, tell the owner.
4. **Log it** with the date on the message:

| The reply | Log |
|---|---|
| "We received your application" | `acknowledged` |
| Test or assessment | `assessment-received`, with the deadline as `--due` |
| Call or interview invitation | `screening-scheduled` or `interview-scheduled`, once a time is agreed; `message` until then |
| Rejection | `rejected`, and fill in `outcome` (date, reason or feedback if given) |
| Offer | `offer`, and fill in `offer` (pay, deadline) |
| Anything else | `message` |

5. **Tell the owner** what it says and what to do next, with any deadline first. Set it with `--next "…" --due YYYY-MM-DD`. Draft a reply if one is needed; send it only on their yes.
   - For a rejection, note it and stop. Mention another open application at that company only if it's affected.
   - If nothing came, say where you looked and up to what date. Log nothing.
