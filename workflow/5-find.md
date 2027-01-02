# Finding openings

Starts when the owner asks for openings or hands over a link. Commands run from `tracker/`.

## Rules

1. **Search company sites only.** Never search job boards (LinkedIn, Indeed, Glassdoor, MyCareersFuture and the rest of `blocked_sites` in `taxonomy.yaml`). A company's own careers page counts, including when it runs on Workday, Greenhouse, Lever, Ashby or SuccessFactors. If a web search shows a job-board result, ignore it and open the company's own site.
2. **Read pages as a person would,** in the browser window or with a web reading tool. No scrapers, scripts or direct requests to a portal's data.
3. **Open every posting before storing it.** Never store one from a search snippet or from memory.
4. **Don't stop early.** Keep going until the search has the total the owner asked for, or 28 in total if they gave none. Stop sooner only if the owner says so.
5. **Don't pad.** Never store a posting that breaks a must (unless it's [exploration](#exploration)), or raise a fit score, to reach the number.
6. **Finding isn't applying.** Openings stay in `openings/` until the owner picks them.

## When the owner hands you a link

Any link is fine, including LinkedIn and other job boards. Open that one posting, but don't browse further on the job board.

1. Note the company, title, location and job ID.
2. Find the same posting on the company's own site and check it there: still open, same role, requirements, deadline.
3. Carry on with that address, for whatever they asked: a fit check, storing it or applying.
   - To store it: `find.py add` with `--given <their link>` and `--url <company posting>`. It needs no open search or target.
   - To apply: `track.py add` with the company address, and `--found-via linkedin` or wherever it came from.
4. **If it only exists on the job board** (LinkedIn Easy Apply, for example), stop and tell the owner:
   > Error: "<role>" at <company> can only be applied to on <job board>. I couldn't find it on the company's own site, so I can't apply with this tool.

   If the company's site shows it as closed, say that instead.

## What to look for

- **Target profiles** (`targets/<id>.yaml`): one per kind of company and job, covering sector, size, location, remote or onsite, seniority, skills and what matters most. Copy `templates/target.yaml` for a new one. It stays `draft` until the owner agrees. If they ask for one kind of job directly, name that target with `--mix`, even if it is a draft.
- **The mix:** each target has a `share` (percent) and a `rank`. A search is split by share or by rank, and the owner can give a different mix for one search.
- **Musts** (`search.yaml`, plus any in the target): hard rules. Everything else is a preference and only changes the fit score.

### Exploration

Some owners want a small share of openings from outside their preferences, in every area: kind of job, country, pay and so on. Each one is listed under `explore` in `search.yaml` with its share, what it means, and the musts it may break.

- `find.py status` says how many of each this search needs. Shares add up over searches, so a small search may need none.
- Look for these early, not at the end. One opening can count for several: `--explore india-us pay-high`.
- If it's a kind of job outside every target, leave out `--target`.
- Answer the musts honestly, with `no` where it fails. For a job abroad, read the work pass must as "the owner could get the right to work there".
- A fit of 2 is fine here. Say in `why` what makes it worth a look, and point these out when you show the list.
- A search with `--mix` doesn't explore: the owner asked for something specific.

**First time:** ask for their musts (work permit, start date, location, lowest pay) and write them in `search.yaml`. Ask if they want to explore outside their preferences, and how much. Then draft one to three targets from `resume-db` and what they say they want, and get their yes.

## Steps

### 1. Ask, in one go
- How many in total? 28 across all companies if they don't say.
- The usual mix, or a different one this time? Show it with `find.py targets`.
- Per company: their number if they gave one, otherwise every posting that matches. Say which; don't hold up the search for it.
- **Don't spam one office.** At most 2 applications to the same office of a company (the same team, lab, department or hiring manager), 3 only in extreme cases. Count the ones already sent. A different office or project of that company has its own count. Keep the best fits.
- **Company total.** Even across different offices or projects, allow 10 applications per company unless the owner specifies another number. Count prior submissions and the planned batch together. Ask before exceeding the owner's limit. Always respect a stricter employer cap. This limits applications, not discovery.
- When verified, record consistent `--office` and `--project` labels on `find.py add` or `track.py add`. Different titles or job IDs alone do not prove different projects.

```bash
python3 tools/find.py start --count 40 --per-company 2 --mix ai=60 quant=40
```
Leave out any of them to use the defaults. An open search carries on in a new chat: `find.py status` says what is still needed.

### 2. Choose companies
- Start with the target's `examples`, then companies like them: competitors, customers and suppliers, members of industry associations, companies in an index, a science park or an investor's portfolio.
- Skip `avoid`, `exclude_companies`, and any company whose careers page was checked in the last two weeks (`careers_checked` in `companies.yaml`).
- Take turns between targets, so that stopping early still leaves a fair mix.

### 3. Check each company
- Open its careers page and filter by location and level. Search for the target's `titles`.
- Open each posting that looks right. Check that it is still open, then answer every must with `yes`, `no` or `unclear`. Use `unclear` when the page doesn't say; don't guess.
- Give a fit score from 1 to 5 using `prefer` and the owner's real experience in `resume-db`. 5 means it meets nearly everything asked for; 3 means a fair chance with gaps; don't store 1 or 2.
- `why` is one sentence: the best match and the biggest gap.

```bash
python3 tools/find.py add --target ai --company "Acme" --role "ML Engineer" --url https://... --job-id R1 --location Singapore \
  --fit 4 --why "Asks for LLM agents, which the owner has built; wants cloud experience they lack" --must work-pass=unclear salary=yes
```
- Store every match at a company before moving on, up to the owner's number if they gave one. This may take the total a little over.
- Record every company you checked, also when nothing fitted:
```bash
python3 tools/find.py visited --company "Acme" --careers https://... --industry software --size startup --note "no graduate roles"
```

- Save whether applying there needs an account, when you can see it: `find.py site --company "Acme" --login yes` (or `no`), with `--apply-limit 2` if the company caps applications. Workday, Greenhouse and similar systems are known already. [Applying](7-apply.md#1-logins-first) starts from this.

The tool refuses job boards, failed musts, duplicates, roles already in the tracker, and more than the owner's number per company.

### 4. If a target runs dry
Widen the company list first: smaller companies, nearby sectors, other job titles. If that isn't enough, tell the owner what is short and why, and ask whether to move the rest to another target or relax a preference. Carry on with the other targets meanwhile.

### 5. Show the list
- Run `find.py stop` once it says ENOUGH, then `find.py list new`: best fit first, with close deadlines and anything `unclear` pointed out.
- The owner picks, or says to apply: follow [7-apply](7-apply.md), which starts with the logins. `find.py pick <id>` creates the application.
- They say no: `find.py skip <id> "reason"`. If the same reason comes up again, suggest changing the target.
- Before tailoring, open the posting again. If it's gone: `find.py close <id>`.
