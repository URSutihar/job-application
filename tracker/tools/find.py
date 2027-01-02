#!/usr/bin/env python3
"""Job finding: plan a search, store the openings found, and hand the chosen ones to the tracker.

  python3 tools/find.py targets                       the owner's target profiles and the current mix
  python3 tools/find.py start [--count 40] [--per-company 2] [--mix ai=60 quant=40 | --by-rank]
  python3 tools/find.py add --target ai --company "Acme" --role "ML Engineer" --url https://... --location Singapore --fit 4
        --why "..." [--must sponsors-pass=yes salary=unclear] [--job-id R1] [--kind full-time] [--function ...] [--level ...]
        [--work-mode ...] [--office ...] [--project ...] [--deadline YYYY-MM-DD] [--posted YYYY-MM-DD]
        [--explore india-us pay-high]   outside the owner's preferences on purpose, as listed under "explore" in search.yaml
        [--given LINK]   the link the owner handed over (a job board is fine); --url is still the company's own posting
  python3 tools/find.py visited --company "Acme" [--careers URL] [--website URL] [--industry ...] [--size startup] [--note "no graduate roles"]
  python3 tools/find.py site --company "Acme" [--login yes|no|have] [--apply-limit 2] [--apply-note "shared with Beta"] [--website URL]
        [--owner-limit 12]   only after the owner agrees to change the default of 10 for this company
        [--hold "only one application allowed"]   keep this company's jobs for later: logins leaves them out. --hold "" ends it
  python3 tools/find.py logins [--top 10 | --jobs <id> ...] [--add]    which logins the saved jobs need; --add makes blank entries in portals.yaml
  python3 tools/find.py overlap [id ...]              check for repeated applications before submitting, exit 2 for review
  python3 tools/find.py login --company "Acme" --account a@b.c    save a login; give the password on standard input, never as an argument
  python3 tools/find.py status                        what this search still needs, and whether it may stop
  python3 tools/find.py list [new|picked|skipped|closed]
  python3 tools/find.py pick <opening-id> [...]       the owner wants to apply: creates the application
  python3 tools/find.py skip <opening-id> "reason"    the owner said no
  python3 tools/find.py close <opening-id>            the posting is gone
  python3 tools/find.py stop                          end the search: it has enough, or the owner said so

Targets are in targets/*.yaml, shared rules in search.yaml, openings in openings/<company>.yaml, searches in searches/.
This tool only keeps records. It never opens a website.
"""
import argparse, pathlib, sys
from collections import Counter
from urllib.parse import urlsplit, parse_qsl

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import track as T  # noqa: E402

TARGETS, OPENINGS, SEARCHES = T.ROOT / 'targets', T.ROOT / 'openings', T.ROOT / 'searches'
ANSWERS = ('yes', 'no', 'unclear')
DEFAULT_COMPANY_LIMIT = 10
# Application systems, by a word in their address. The first kind needs an account at each company, the second doesn't.
ACCOUNT = {'myworkdayjobs', 'myworkdaysite', 'successfactors', 'sapsf', 'taleo', 'icims', 'avature'}
OPEN = {'greenhouse', 'lever', 'ashbyhq', 'workable', 'smartrecruiters', 'recruitee', 'teamtailor', 'personio', 'breezy', 'bamboohr'}
NOISE = {'source', 'src', 'ref', 'shared_id', 'gh_src', 'lever-source'}


def load():
    db = T.load()
    db['search'] = T.rd(T.ROOT / 'search.yaml') if (T.ROOT / 'search.yaml').exists() else {}
    for key, folder in (('targets', TARGETS), ('searches', SEARCHES), ('openings', OPENINGS)):
        db[key] = []
        for p in sorted(folder.glob('*.yaml')):
            d = T.rd(p)
            db[key] += d.get('openings') or [] if key == 'openings' else [dict(d, _file=p)]
    return db


def musts(db, target):
    return {**(db['search'].get('must') or {}), **(target.get('must') or {})}


def quotas(weights, count):
    """Split count by weight; leftovers go to the largest remainders."""
    total = sum(weights.values())
    exact = {k: count * w / total for k, w in weights.items()}
    out = {k: int(v) for k, v in exact.items()}
    for k in sorted(exact, key=lambda k: out[k] - exact[k])[:count - sum(out.values())]:
        out[k] += 1
    return out


def explore_due(db, count):
    """How many openings of each exploration kind this search needs. Counted over every search that explored,
    so that a 2% share is still met when each search is small."""
    runs = {s['id'] for s in db['searches'] if s.get('explore') is not None}
    past = [o for o in db['openings'] if o.get('search') in runs and o['status'] != 'closed']
    return {k: max(0, int((len(past) + count) * x['share'] / 100 + 0.5) - sum(k in (o.get('explore') or []) for o in past))
            for k, x in (db['search'].get('explore') or {}).items()}


def explore_left(db, run):
    mine = counted(db, run)
    return {k: max(0, n - sum(k in (o.get('explore') or []) for o in mine)) for k, n in (run.get('explore') or {}).items()}


def rank_weights(targets):
    """Rank 1 of 3 gets weight 3, rank 2 gets 2, rank 3 gets 1. Equal ranks get the same."""
    ranks = sorted({t.get('rank') or 99 for t in targets})
    return {t['id']: len(ranks) - ranks.index(t.get('rank') or 99) for t in targets}


def key(url):
    """The same posting reached through different links should look the same."""
    u = urlsplit(str(url))
    q = sorted((k, v) for k, v in parse_qsl(u.query) if k.lower() not in NOISE and not k.lower().startswith('utm_'))
    return ((u.hostname or '').removeprefix('www.'), u.path.rstrip('/').lower(), tuple(q))


def current(db):
    return next((s for s in db['searches'] if s.get('status') == 'open'), None)


def counted(db, run):
    return [o for o in db['openings'] if o.get('search') == run['id'] and o['status'] != 'closed']


def save_search(s):
    T.wr(s['_file'], {k: v for k, v in s.items() if k != '_file'}, '# One job search. Written by tools/find.py.')


def save_company(db, cid):
    OPENINGS.mkdir(exist_ok=True)
    T.wr(OPENINGS / f'{cid}.yaml', {'openings': [o for o in db['openings'] if o['company'] == cid]}, f'# Openings found at {cid}. Written by tools/find.py.')


def find(db, oid):
    return next((o for o in db['openings'] if o['id'] == oid), None) or sys.exit(f'no opening {oid}')


def cmd_targets(db, a):
    for t in sorted(db['targets'], key=lambda t: t.get('rank') or 99):
        print(f'{t["id"]:<22} {t.get("status"):<7} rank {t.get("rank")}  share {t.get("share")}%  {t.get("name")}')
    print(f'mix by: {db["search"].get("mix_by", "share")}')


def cmd_start(db, a):
    if current(db):
        sys.exit(f'search {current(db)["id"]} is still open: continue it, or run stop if the owner ended it')
    # a draft counts when --mix names it: the owner asked for that kind of job themselves
    active = {t['id']: t for t in db['targets'] if t.get('status') == 'active' or a.mix and t.get('status') == 'draft'}
    if not active:
        sys.exit('no active target profile: agree at least one with the owner first, or name the one they asked for with --mix')
    if a.mix:
        pairs = [m.partition('=') for m in a.mix]
        if any(not v.isdigit() or k not in active for k, _, v in pairs):
            sys.exit(f'--mix looks like ai=60 quant=40; targets: {", ".join(active)}')
        w = {k: int(v) for k, _, v in pairs}
        if sum(w.values()) != 100:
            sys.exit(f'the mix adds up to {sum(w.values())}%, not 100%')
    elif a.by_rank or db['search'].get('mix_by') == 'rank':
        w = rank_weights(active.values())
    else:
        w = {k: t.get('share') or 0 for k, t in active.items()}
        if not sum(w.values()):
            sys.exit('no shares set in targets/*.yaml; give --mix or --by-rank')
    count = a.count or db['search'].get('count') or 28
    if count < 1 or a.per_company is not None and a.per_company < 1:
        sys.exit('--count and --per-company must be at least 1')
    # naming a mix means the owner asked for those jobs only, so nothing is explored
    explore = None if a.mix or not db['search'].get('explore') else explore_due(db, count)
    other = min(count, sum(n for k, n in (explore or {}).items() if db['search']['explore'][k].get('no_target')))
    SEARCHES.mkdir(exist_ok=True)
    n = 1
    while (SEARCHES / f'{T.today()}-{n}.yaml').exists():
        n += 1
    s = dict(id=f'{T.today()}-{n}', status='open', count=count, per_company=a.per_company, quotas=quotas({k: v for k, v in w.items() if v}, count - other), explore=explore, ended=None,
             _file=SEARCHES / f'{T.today()}-{n}.yaml')
    save_search(s)
    db['searches'].append(s)
    cmd_status(db, a)


def cmd_add(db, a):
    run = None if a.given else current(db) or sys.exit('no open search: run start first')
    t = next((t for t in db['targets'] if t['id'] == a.target), None)
    rules, tags = db['search'].get('explore') or {}, a.explore or []
    if [k for k in tags if k not in rules] or tags and run and run.get('explore') is None:
        sys.exit(f'--explore must be one of: {", ".join(rules)}; a search started with --mix doesn\'t explore')
    free = any(rules[k].get('no_target') for k in tags)    # a kind of job outside every target
    if free and a.target:
        sys.exit('leave out --target: this kind of job is outside every target')
    if run and not free and a.target not in run['quotas'] or a.target and not t:
        sys.exit(f'target must be one of: {", ".join(run["quotas"] if run else [t["id"] for t in db["targets"]])}')
    if not a.url.startswith('https://') and not a.url.startswith('http://'):
        sys.exit('--url must be the full address of the posting')
    if T.job_board(db, a.url):
        sys.exit(f'ERROR: {T.job_board(db, a.url)} is a job board. Use the posting on the company\'s own site. If it only exists there, such as Easy Apply, '
                 'it can\'t be applied to with this tool: tell the owner')
    for k, v, vocab in (('kind', a.kind, 'kinds'), ('function', a.function, 'functions'), ('level', a.level, 'levels'), ('work-mode', a.work_mode, 'work_modes')):
        if v and v not in db['tax'][vocab]:
            sys.exit(f'{k} "{v}" is not in taxonomy.yaml')
    got = dict(m.partition('=')[::2] for m in a.must or [])
    need = musts(db, t or {})
    bad = [k for k, v in got.items() if k not in need or v not in ANSWERS]
    missing = [k for k in need if k not in got]
    if bad or missing:
        sys.exit('answer every must with yes, no or unclear. ' + (f'Missing: {", ".join(missing)}. ' if missing else '') + (f'Wrong: {", ".join(bad)}' if bad else ''))
    allowed = {m for k in tags for m in rules[k].get('allows') or []}
    fails = [k for k, v in got.items() if v == 'no' and k not in allowed]
    if fails and run:  # a posting the owner handed over is their call; list shows what it fails
        sys.exit('not stored: it fails ' + ', '.join(need[k] for k in fails))
    full = [k for k in tags if run and not explore_left(db, run)[k] and (rules[k].get('allows') or rules[k].get('no_target'))]
    if full:
        sys.exit(f'enough explored for {", ".join(full)} in this search')
    cid = T.slug(a.company)
    if cid in {T.slug(x) for x in db['search'].get('exclude_companies') or []}:
        sys.exit(f'{a.company} is on the owner\'s exclude list')
    candidate = dict(id=None, company=cid, job_id=a.job_id, url=a.url, office=a.office, project=a.project)
    for o in db['openings']:
        same_role = (T.slug(o['role']), o.get('location')) == (T.slug(a.role), a.location)
        duplicate = (str(o['job_id']) == str(a.job_id) if a.job_id and o.get('job_id')
                     else same_role and overlap_reason(candidate, o))
        if key(o['url']) == key(a.url) or o['company'] == cid and duplicate:
            sys.exit(f'already stored as {o["id"]} ({o["status"]})')
    for x in db['apps']:
        if x.get('posting_url') and key(x['posting_url']) == key(a.url) or x['company'] == cid and a.job_id and x.get('job_id') == a.job_id:
            sys.exit(f'already in the tracker: {x["id"]} ({x["stage"]})')
    mine = counted(db, run) if run else []
    here = sum(o['company'] == cid for o in mine)
    if run and run.get('per_company') and here >= run['per_company']:
        sys.exit(f'{a.company} already has {run["per_company"]} openings in this search; go to another company')
    if run and not here:  # a company that was started may be finished, even past the number
        if len(mine) >= run['count']:
            sys.exit(f'this search has its {run["count"]}: run stop and show the owner the list')
        if not free and not left(db, run)[a.target]:
            sys.exit(f'{a.target} is full ({run["quotas"][a.target]}); look for: ' + ', '.join(k for k, v in left(db, run).items() if v))
    T.ensure_company(db, a.company)
    oid = base = f'{cid}_{T.slug(a.job_id or a.role)}'
    n = 2
    while any(o['id'] == oid for o in db['openings']):
        oid, n = f'{base}-{n}', n + 1
    db['openings'].append(dict(id=oid, company=cid, role=a.role, target=a.target, url=a.url, job_id=a.job_id, location=a.location, kind=a.kind, function=a.function,
                               level=a.level, work_mode=a.work_mode, office=a.office, project=a.project, posted=a.posted, deadline=a.deadline, fit=a.fit, why=a.why, must=got, explore=tags, status='new', reason=None,
                               application=None, search=run['id'] if run else None, given=a.given, found=T.today(), last_seen=T.today()))
    save_company(db, cid)
    print(f'stored {oid}')
    if run:
        cmd_status(db, a)


def left(db, run):
    mine = counted(db, run)
    return {k: max(0, q - sum(o['target'] == k for o in mine)) for k, q in run['quotas'].items()}


def cmd_status(db, a):
    run = current(db)
    if not run:
        return print('no open search')
    n = len(counted(db, run))
    print(f'search {run["id"]}: {n} of {run["count"]} found; per company: {"at most " + str(run["per_company"]) if run.get("per_company") else "every match"}')
    for k, v in left(db, run).items():
        print(f'  {k}: {sum(o["target"] == k for o in counted(db, run))} of {run["quotas"][k]}')
    for k, v in explore_left(db, run).items():
        if run['explore'][k]:
            print(f'  explore {k}: {run["explore"][k] - v} of {run["explore"][k]}  ({db["search"]["explore"].get(k, {}).get("what")})')
    if n >= run['count']:
        print('ENOUGH: store any other matches at the company you are on, then run stop and show the owner the list')
    else:
        print(f'KEEP GOING: {run["count"] - n} more')


def cmd_stop(db, a):
    run = current(db) or sys.exit('no open search')
    n = len(counted(db, run))
    run.update(status='done' if n >= run['count'] else 'stopped', ended=T.today())
    save_search(run)
    print(f'{run["status"]}: {run["id"]} with {n} of {run["count"]}')


def cmd_visited(db, a):
    if a.size and a.size not in db['tax']['company_kinds']:
        sys.exit(f'size must be one of: {", ".join(db["tax"]["company_kinds"])}')
    cid = T.ensure_company(db, a.company)
    c = next(c for c in db['companies'] if c['id'] == cid)
    c.update({k: v for k, v in dict(careers_page=a.careers, website=a.website, industry=a.industry, size=a.size).items() if v})
    c['careers_checked'] = dict(date=T.today(), note=a.note)
    T.save_registry('companies.yaml', 'companies', db['companies'], '# Companies you are tracking. Referenced by applications, contacts and openings.')
    print(f'{cid}: careers page checked {T.today()}')


def cmd_site(db, a):
    if any(n is not None and n < 1 for n in (a.apply_limit, a.owner_limit)):
        sys.exit('application limits must be positive integers')
    cid = T.ensure_company(db, a.company)
    c = next(c for c in db['companies'] if c['id'] == cid)
    c.update({k: v for k, v in dict(website=a.website, login=a.login, apply_limit=a.apply_limit, owner_limit=a.owner_limit,
                                    apply_note=a.apply_note, hold=a.hold).items() if v is not None})
    T.save_registry('companies.yaml', 'companies', db['companies'], '# Companies you are tracking. Referenced by applications, contacts and openings.')
    print(f'{cid}: saved')


def host(url):
    return (urlsplit(str(url or '')).hostname or '').lower().removeprefix('www.')


def login_state(db, c, site):
    """saved, need, none, or check when nobody has looked yet."""
    if c.get('login') == 'have' or any(p.get('account') and host(p.get('url')) == site for p in db['portals']):
        return 'saved'
    words = set(site.split('.'))
    return {'yes': 'need', 'no': 'none'}.get(c.get('login')) or ('need' if words & ACCOUNT else 'none' if words & OPEN else 'check')


def company_limit(company):
    """An owner's exception cannot raise an employer's own cap."""
    owner = company.get('owner_limit')
    if owner is None:
        owner = DEFAULT_COMPANY_LIMIT
    employer = company.get('apply_limit')
    if type(owner) is not int or owner < 1 or (employer is not None and (type(employer) is not int or employer < 1)):
        sys.exit(f'{company["id"]}: application limits must be positive integers')
    if employer is not None and employer <= owner:
        return employer, 'employer'
    return owner, 'owner'


def to_apply(db):
    """Every job not applied to yet, best fit first, then what the owner already picked, then the ones that need no new login."""
    firms, picked = {c['id']: c for c in db['companies']}, {o.get('application'): o for o in db['openings'] if o.get('application')}
    jobs = [dict(id=x['id'], company=x['company'], role=x['role'], url=x.get('posting_url'), fit=(picked.get(x['id']) or {}).get('fit'), picked=True)
            for x in db['apps'] if x['stage'] in ('interested', 'preparing') and not x.get('applied_date')]
    jobs += [dict(id=o['id'], company=o['company'], role=o['role'], url=o['url'], fit=o.get('fit'), picked=False) for o in db['openings'] if o['status'] == 'new']
    for j in jobs:
        j['site'] = host(j['url'])
        j['login'] = login_state(db, firms[j['company']], j['site'])
    jobs.sort(key=lambda j: (-(j['fit'] or 0), not j['picked'], j['login'] in ('need', 'check'), j['company']))
    sent = Counter(x['company'] for x in db['apps'] if x.get('applied_date'))
    reserved = Counter()
    for j in jobs:
        cid = j['company']
        limit, source = company_limit(firms[cid])
        j['held'] = bool(firms[cid].get('hold'))
        j['over'] = j['held'] or sent[cid] + reserved[cid] >= limit
        if not j['over']:
            reserved[cid] += 1
        elif not j['held']:
            action = 'ask the owner before raising it' if source == 'owner' else 'respect the employer limit'
            j['reason'] = f'{source} limit {limit}, {sent[cid]} submitted, {reserved[cid]} queued. {action}'
    return jobs, firms


def overlap_reason(a, b):
    """Use confirmed office and project labels. A location may cover several sites."""
    if a['company'] != b['company'] or a['id'] == b['id']:
        return None
    def label(row, key):
        return ''.join(c for c in str(row.get(key) or '').casefold() if c.isalnum())
    if a.get('job_id') and b.get('job_id') and str(a['job_id']) == str(b['job_id']):
        return 'same job ID'
    left, right = a.get('posting_url') or a.get('url'), b.get('posting_url') or b.get('url')
    if left and right and key(left) == key(right):
        return 'same posting'
    same = []
    for field in ('office', 'project'):
        x, y = label(a, field), label(b, field)
        if x and y and not {x, y} & {'unknown', 'unclear', 'na', 'tbd', 'unspecified'}:
            if x != y:
                return None
            same.append(field)
    return 'same ' + ' and '.join(same) if same else 'office or project unclear'


def show_overlaps(db, jobs, focus=None):
    """Compare each job with submissions and the stronger alternatives in this batch."""
    rows = {o['id']: o for o in db['openings'] if o['status'] == 'new'}
    rows.update({a['id']: a for a in db['apps']})
    earlier = [(a, 'submitted') for a in db['apps'] if a.get('applied_date')]
    matches = []
    for job in jobs:
        row = rows[job['id']]
        conflicts = [(other, state, reason) for other, state in earlier if (reason := overlap_reason(row, other))]
        if conflicts and (not focus or row['id'] in focus):
            matches.append((row, conflicts))
        earlier.append((row, 'earlier in queue'))
    if matches:
        print('\nREVIEW BEFORE SUBMITTING')
        for row, conflicts in matches:
            print(f'  {row["id"]} ({row.get("location") or "location unknown"})')
            for other, state, reason in conflicts:
                print(f'    {reason}: {other["id"]} ({other.get("location") or "location unknown"}, {state})')
    return bool(matches)


def show_limits(jobs, firms, focus=None):
    blocked = {}
    for j in jobs:
        if j['over'] and (not focus or j['id'] in focus):
            blocked.setdefault(j['company'], []).append(j)
    if blocked:
        print('\nON HOLD OR OVER LIMIT')
        for cid, group in blocked.items():
            c = firms[cid]
            print(f'  {c.get("name") or cid}: {len(group)} left out. {c.get("hold") or group[0]["reason"]}')
    return bool(blocked)


def cmd_overlap(db, a):
    jobs, firms = to_apply(db)
    focus = set(a.ids)
    missing = focus - {j['id'] for j in jobs}
    if missing:
        sys.exit('not waiting to be applied to: ' + ', '.join(sorted(missing)))
    blocked = show_limits(jobs, firms, focus)
    review = show_overlaps(db, [j for j in jobs if not j['over']], focus)
    if blocked or review:
        sys.exit(2)
    print('No office or project overlap found. This does not authorise submission.')


def cmd_logins(db, a):
    jobs, firms = to_apply(db)
    if a.jobs:
        wrong = set(a.jobs) - {j['id'] for j in jobs}
        if wrong:
            sys.exit(f'not waiting to be applied to: {", ".join(sorted(wrong))}')
    can = [j for j in jobs if not j['over'] and (not a.jobs or j['id'] in a.jobs)]
    chosen = can[:a.top] if a.top else can
    new = lambda js: {(j['company'], j['site']) for j in js if j['login'] in ('need', 'check')}
    print(f'{len(chosen)} jobs at {len({j["company"] for j in chosen})} companies' + (f' (of {len(can)} that can be applied to)' if a.top else ''))
    groups = {}
    for j in chosen:
        groups.setdefault((j['login'], j['company'], j['site']), []).append(j)
    for state, title in (('need', 'LOGIN NEEDED'), ('check', 'NOT CHECKED YET, MAY NEED A LOGIN'), ('saved', 'LOGIN READY'), ('none', 'NO LOGIN NEEDED')):
        mine = sorted((g for g in groups.items() if g[0][0] == state), key=lambda g: -len(g[1]))
        if mine:
            print(f'\n{title}: {len(mine)} sites, {sum(len(js) for _, js in mine)} jobs')
        for (_, cid, site), js in mine:
            c = firms[cid]
            print(f'  {c["name"]}: {len(js)} job{"s" * (len(js) > 1)}, fit {", ".join(str(j["fit"] or "picked") for j in js)}  ({site})'
                  + (f'  {c["apply_note"]}' if c.get('apply_note') else ''))
            if a.top or a.jobs:
                for j in js:
                    print(f'      {j["id"]}: {j["role"]}')
    show_limits(jobs, firms, a.jobs)
    if not (a.top or a.jobs):
        print('\nNEW LOGINS FOR THE BEST')
        for n in sorted({n for n in (5, 10, 15, 20, 30, 50) if n < len(can)} | {len(can)}):
            print(f'  {n} jobs: {len(new(can[:n]))} logins')
    if chosen:
        show_overlaps(db, [j for j in jobs if not j['over']], {j['id'] for j in chosen})
    if a.add:
        add_entries(db, firms, sorted({(j['company'], j['site']) for j in chosen if j['login'] == 'need'}))


def add_entries(db, firms, sites):
    """Blank entries for the owner to fill in. Only adds lines, and never prints what is in the file."""
    import yaml
    path = T.ROOT / 'portals.yaml'
    text = (path if path.exists() else T.ROOT / 'templates' / 'portals.yaml').read_text(encoding='utf-8').rstrip() + '\n'
    ids = {p['id'] for p in db['portals']}
    have = {host(p.get('url')) for p in db['portals']}
    fresh = [dict(id=f'{cid}-careers', name=f'{firms[cid]["name"]} careers', url=f'https://{site}', account=None, password=None) for cid, site in sites if site not in have and f'{cid}-careers' not in ids]
    if fresh:
        new = text + yaml.safe_dump(fresh, sort_keys=False, allow_unicode=True)
        if len((yaml.safe_load(new) or {}).get('portals') or []) != len((yaml.safe_load(text) or {}).get('portals') or []) + len(fresh):
            sys.exit('portals.yaml has another layout: ask the owner to add the entries')
        path.write_text(new, encoding='utf-8')
    print(f'\nportals.yaml: {len(fresh)} blank entries added' + (f': {", ".join(p["name"] for p in fresh)}' if fresh else ''))


def cmd_login(db, a):
    """Saves one login in portals.yaml and prints nothing of it. Only that entry's two lines change."""
    import json, re
    cid = T.slug(a.company)
    path, pid = T.ROOT / 'portals.yaml', f'{cid}-careers'
    firms = {c['id']: c for c in db['companies']}
    sites = [j['site'] for j in to_apply(db)[0] if j['company'] == cid]
    if not any(p['id'] == pid for p in db['portals']):
        if cid not in firms or not sites:
            sys.exit(f'no job waiting at {a.company}')
        add_entries(db, firms, [(cid, sites[0])])
    password = '' if sys.stdin.isatty() else sys.stdin.read().strip('\r\n')
    text = path.read_text(encoding='utf-8')
    block = re.search(rf'^- id: {re.escape(pid)}\n(?:  .*\n?)*', text, re.M) or sys.exit(f'{pid} has another layout in portals.yaml: ask the owner to fill it in')
    new = block[0]
    for k, v in (('account', a.account), ('password', password)):
        if v:
            new = re.sub(rf'^  {k}:.*$', lambda m: f'  {k}: {json.dumps(v, ensure_ascii=False)}', new, flags=re.M)
    path.write_text(text[:block.start()] + new + text[block.end():], encoding='utf-8')
    got = next(p for p in T.load()['portals'] if p['id'] == pid)
    ok = got.get('account') == a.account and (not password or got.get('password') == password)
    print(f'{pid}: login saved' + ('' if password else ', without a password') if ok else 'ERROR: it did not save correctly')


def cmd_list(db, a):
    xs = [o for o in db['openings'] if not a.status or o['status'] == a.status]
    for o in sorted(xs, key=lambda o: (o['status'], -(o.get('fit') or 0), str(o.get('deadline') or '9999'))):
        unclear, fails = ([k for k, v in (o.get('must') or {}).items() if v == x] for x in ('unclear', 'no'))
        print(f'[{o["status"]}] fit {o.get("fit")}  {o["id"]}: {o["role"]} ({o["target"] or "outside targets"}, {o.get("location") or "?"}, deadline {o.get("deadline") or "-"})'
              + (f'  explore: {", ".join(o["explore"])}' if o.get('explore') else '') + (f'  unclear: {", ".join(unclear)}' if unclear else '') + (f'  FAILS: {", ".join(fails)}' if fails else '') + f'\n    {o.get("why") or ""}\n    {o["url"]}')
    print(f'{len(xs)} openings')


def cmd_pick(db, a):
    for oid in a.ids:
        o = find(db, oid)
        if o['status'] != 'new':
            sys.exit(f'{oid} is {o["status"]}')
        name = next(c['name'] for c in db['companies'] if c['id'] == o['company'])
        role = o['role']
        if any(x['company'] == o['company'] and x['id'].endswith('_' + T.slug(role)) and x['found_date'] == T.today() for x in db['apps']):
            role = f'{role} {o.get("job_id") or o.get("location") or len(db["apps"])}'  # same title twice at one company
        via = T.job_board(db, o.get('given'))  # the job board the owner's link came from, if any
        ns = argparse.Namespace(company=name, role=role, job_id=o.get('job_id'), url=o['url'], office=o.get('office'), project=o.get('project'),
                                found_via=via if via in db['tax']['found_via'] else 'other' if via else 'company-site', kind=o.get('kind'), function=o.get('function'),
                                location=o.get('location'), deadline=o.get('deadline'), priority=None, portal=None, date=None, note=f'From search {o["search"]}' if o.get('search') else f'Link from the owner: {o.get("given")}')
        T.cmd_add(db, ns)
        db['apps'] = T.load()['apps']
        app = next(x for x in db['apps'] if x['id'] == f'{T.today()}_{o["company"]}_{T.slug(role)}')
        t = next((t for t in db['targets'] if t['id'] == o['target']), {})
        unclear = [musts(db, t).get(k, k) for k, v in (o.get('must') or {}).items() if v == 'unclear']
        app.update(role=o['role'], level=o.get('level'), work_mode=o.get('work_mode'), fit_notes=o.get('why'), eligibility='Unclear: ' + '; '.join(unclear) if unclear else None)
        T.save_app(app)
        o.update(status='picked', application=app['id'])
        save_company(db, o['company'])


def cmd_mark(db, a):
    o = find(db, a.id)
    o.update(status={'skip': 'skipped', 'close': 'closed'}[a.cmd], reason=getattr(a, 'reason', None))
    save_company(db, o['company'])
    print(f'{o["id"]}: {o["status"]}')
    run = next((s for s in db['searches'] if s['id'] == o['search'] and s['status'] == 'done'), None)
    if a.cmd == 'close' and run and not current(db) and len(counted(db, run)) < run['count']:
        print(f'search {run["id"]} is now one short; ask the owner if they want a replacement')


def check(db):
    X, err, warn = db['tax'], [], []
    profiles = {p.stem for p in (T.RESUME_DB / 'profiles').glob('*.yaml')}
    ids, comp, apps = {t.get('id') for t in db['targets']}, {c['id'] for c in db['companies']}, {x['id'] for x in db['apps']}
    for t in db['targets']:
        w = f'targets/{t["_file"].name}'
        if t.get('id') != t['_file'].stem:
            err.append(f'{w}: id must equal the file name')
        if t.get('status') not in ('draft', 'active', 'paused'):
            err.append(f'{w}: status must be draft, active or paused')
        if t.get('resume_profile') and t['resume_profile'] not in profiles:
            err.append(f'{w}: resume_profile {t["resume_profile"]} not in ../resume-db/profiles')
        for part, field, vocab in (('company', 'kinds', 'company_kinds'), ('job', 'kinds', 'kinds'), ('job', 'functions', 'functions'), ('job', 'levels', 'levels'), ('job', 'work_modes', 'work_modes')):
            for v in (t.get(part) or {}).get(field) or []:
                if v not in X[vocab]:
                    err.append(f'{w}: {part}.{field} "{v}" not in taxonomy')
    share = sum(t.get('share') or 0 for t in db['targets'] if t.get('status') == 'active')
    if share not in (0, 100) and db['search'].get('mix_by', 'share') == 'share':
        warn.append(f'targets: the shares of active profiles add up to {share}%, not 100%')
    if sum(s.get('status') == 'open' for s in db['searches']) > 1:
        err.append('searches: more than one is open')
    rules = db['search'].get('explore') or {}
    for k, x in rules.items():
        if not isinstance(x.get('share'), (int, float)) or not x.get('what') or [m for m in x.get('allows') or [] if m not in (db['search'].get('must') or {})]:
            err.append(f'search.yaml: explore {k} needs a share, a "what", and "allows" may only name musts')
    seen = {}
    for o in db['openings']:
        w = f'openings/{o.get("company")}.yaml {o.get("id")}'
        for cond, msg in ((o.get('company') not in comp, 'unknown company'), (o.get('target') not in ids and not ((o.get('given') or o.get('explore')) and not o.get('target')), f'unknown target {o.get("target")}'),
                          (o.get('status') not in ('new', 'picked', 'skipped', 'closed'), 'bad status'), (T.job_board(db, o['url']), 'url is a job board'),
                          (o.get('id') in seen, 'duplicate id'), (o.get('status') == 'picked' and o.get('application') not in apps, 'its application is missing')):
            if cond:
                err.append(f'{w}: {msg}')
        seen[o.get('id')] = 1
        if o.get('status') == 'new' and o.get('deadline') and str(o['deadline']) < T.today():
            warn.append(f'{w}: deadline has passed; close it')
    used = {o['company'] for o in db['openings'] if o['status'] in ('new', 'picked')} | {a['company'] for a in db['apps']}
    for c in db['companies']:
        for field in ('apply_limit', 'owner_limit'):
            if c.get(field) is not None and (type(c[field]) is not int or c[field] < 1):
                err.append(f'companies.yaml {c["id"]}: {field} must be a positive integer')
        if c['id'] in used and not c.get('website'):
            warn.append(f'companies.yaml {c["id"]}: no website, so the dashboard may show no logo; add it with find.py site --company "{c["name"]}" --website URL')
    return err, warn


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    for n in ('targets', 'status', 'stop'):
        sp.add_parser(n)
    x = sp.add_parser('start')
    x.add_argument('--count', type=int); x.add_argument('--per-company', type=int); x.add_argument('--mix', nargs='+'); x.add_argument('--by-rank', action='store_true')
    x = sp.add_parser('add')
    x.add_argument('--target'); x.add_argument('--given')
    for n in ('--company', '--role', '--url', '--location', '--why'):
        x.add_argument(n, required=True)
    x.add_argument('--fit', type=int, choices=range(1, 6), required=True); x.add_argument('--must', nargs='*'); x.add_argument('--explore', nargs='+')
    for n in ('--job-id', '--kind', '--function', '--level', '--work-mode', '--office', '--project', '--deadline', '--posted'):
        x.add_argument(n)
    x = sp.add_parser('visited')
    x.add_argument('--company', required=True)
    for n in ('--careers', '--website', '--industry', '--size', '--note'):
        x.add_argument(n)
    x = sp.add_parser('site'); x.add_argument('--company', required=True); x.add_argument('--website')
    x.add_argument('--owner-limit', type=int)
    x.add_argument('--login', choices=('yes', 'no', 'have')); x.add_argument('--apply-limit', type=int); x.add_argument('--apply-note'); x.add_argument('--hold')
    x = sp.add_parser('login'); x.add_argument('--company', required=True); x.add_argument('--account', required=True)
    x = sp.add_parser('logins'); x.add_argument('--top', type=int); x.add_argument('--jobs', nargs='+'); x.add_argument('--add', action='store_true')
    sp.add_parser('list').add_argument('status', nargs='?', choices=('new', 'picked', 'skipped', 'closed'))
    sp.add_parser('pick').add_argument('ids', nargs='+')
    sp.add_parser('overlap').add_argument('ids', nargs='*')
    x = sp.add_parser('skip'); x.add_argument('id'); x.add_argument('reason')
    sp.add_parser('close').add_argument('id')
    args = ap.parse_args()
    for k in ('deadline', 'posted'):
        if getattr(args, k, None) and not T.DAY.match(getattr(args, k)):
            sys.exit(f'--{k} must be YYYY-MM-DD')
    {'targets': cmd_targets, 'start': cmd_start, 'add': cmd_add, 'visited': cmd_visited, 'site': cmd_site, 'logins': cmd_logins, 'login': cmd_login, 'status': cmd_status, 'list': cmd_list, 'pick': cmd_pick,
     'skip': cmd_mark, 'close': cmd_mark, 'stop': cmd_stop, 'overlap': cmd_overlap}[args.cmd](load(), args)
    if args.cmd in ('start', 'add', 'site', 'pick', 'skip', 'close', 'stop'):
        import sync  # the dashboard, if connected
        sync.auto()
