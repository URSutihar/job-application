#!/usr/bin/env python3
"""Application tracker CLI.

  python3 tools/track.py add --company "Acme" --role "Data Analyst Intern" [--job-id R123] [--url URL]
        [--found-via linkedin] [--kind internship] [--function data-analytics] [--location "Remote"]
        [--office "North Campus"] [--project "Forecasting"] [--deadline 2027-01-15] [--priority 1] [--portal workday] [--date 2026-12-10]
  python3 tools/track.py log <app-id|unique-fragment> <event-type> ["note"] [--date YYYY-MM-DD] [--with contact-id ...]
        [--channel email] [--next "what" --due YYYY-MM-DD]
  python3 tools/track.py contact --name "Sam Lee" --company "Acme" --kind recruiter [--title ...] [--linkedin URL]
  python3 tools/track.py board          # write build/board.md: pipeline by stage, upcoming deadlines and next actions
  python3 tools/track.py check          # validate all files and cross-references
  python3 tools/track.py export         # write build/tracker.sqlite and build/tracker.json

Event types and stages are defined in taxonomy.yaml. Logging an event updates the application's stage.
Job finding (targets, searches, openings) has its own tool: tools/find.py. check covers both.
Files are kept per company: applications/<company>/ and documents/<company>/{resumes,postings,cover-letters}/.
Set TRACKER_ROOT to run against another folder.
"""
import argparse, datetime as dt, json, os, pathlib, re, sqlite3, sys
import yaml
from urllib.parse import urlsplit

ROOT = pathlib.Path(os.environ.get('TRACKER_ROOT') or pathlib.Path(__file__).resolve().parents[1])
RESUME_DB = ROOT.parent / 'resume-db'
APPS = ROOT / 'applications'            # applications/<company>/<id>.yaml
DOCS = ROOT / 'documents'               # documents/<company>/{resumes,postings,cover-letters}/
DOC_KINDS = ('resumes', 'postings', 'cover-letters')
BUILD = ROOT / 'build'
DAY = re.compile(r'^\d{4}-\d{2}-\d{2}$')


class Dumper(yaml.SafeDumper):
    pass


Dumper.add_representer(str, lambda d, s: d.represent_scalar('tag:yaml.org,2002:str', s, style='|' if '\n' in s else None))


def rd(p):
    with open(p, encoding='utf-8') as f:
        return yaml.safe_load(f) or {}


def wr(p, data, header):
    with open(p, 'w', encoding='utf-8') as f:
        f.write(header + '\n\n')
        yaml.dump(data, f, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=110)


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def job_board(db, url):
    """The job board this address belongs to, or None. Applications and openings must point at the company's own posting."""
    labels = (urlsplit(str(url or '')).hostname or '').lower().split('.')
    return next((b for b in db['tax'].get('blocked_sites') or [] if b in labels), None)


def today():
    return dt.date.today().isoformat()


def load():
    logins = ROOT / 'portals.yaml'  # Git ignores it, so a fresh copy has none
    db = dict(tax=rd(ROOT / 'taxonomy.yaml'), portals=(rd(logins) if logins.exists() else {}).get('portals') or [],
              companies=rd(ROOT / 'companies.yaml').get('companies') or [], contacts=rd(ROOT / 'contacts.yaml').get('contacts') or [], apps=[])
    for p in sorted(APPS.rglob('*.yaml')):
        a = rd(p)
        a['_file'] = p
        db['apps'].append(a)
    return db


def save_app(a):
    p = a.pop('_file', APPS / a['company'] / f"{a['id']}.yaml")
    p.parent.mkdir(parents=True, exist_ok=True)
    wr(p, a, f"# Application: {a.get('role')} at {a.get('company')}  (stage: {a.get('stage')})")
    a['_file'] = p


def save_registry(name, key, items, header):
    wr(ROOT / name, {key: items}, header)


def find_app(db, frag):
    hits = [a for a in db['apps'] if a['id'] == frag] or [a for a in db['apps'] if frag in a['id']]
    if len(hits) != 1:
        sys.exit(f'"{frag}" matches {len(hits)} applications: ' + ', '.join(a['id'] for a in hits))
    return hits[0]


def ensure_company(db, name):
    cid = slug(name)
    if not any(c['id'] == cid for c in db['companies']):
        db['companies'].append(dict(id=cid, name=name, industry=None, website=None, careers_page=None, office=None, notes=None))
        save_registry('companies.yaml', 'companies', db['companies'],
                      '# Companies you are tracking. Referenced by applications (company) and contacts (company).')
        print(f'added company {cid}')
    return cid


def cmd_add(db, a):
    if job_board(db, a.url):
        sys.exit(f'ERROR: {job_board(db, a.url)} is a job board. Find this posting on the company\'s own site and use that address '
                 '(--found-via can still name the job board). If it only exists there, such as Easy Apply, it can\'t be applied to with this tool: tell the owner')
    cid = ensure_company(db, a.company)
    d = a.date or today()
    aid = f'{d}_{cid}_{slug(a.role)}'
    if any(x['id'] == aid for x in db['apps']):
        sys.exit(f'{aid} already exists')
    app = dict(id=aid, company=cid, role=a.role, team=None, job_id=a.job_id, application_ref=None, posting_url=a.url, posting_copy=None,
               kind=a.kind, function=a.function, level=None, location=a.location, office=a.office, project=a.project,
               work_mode=None, period=None, duration=None,
               compensation=dict(stated=None, expected=None, currency=db['tax'].get('currency')), eligibility=None,
               found_via=a.found_via, found_date=d, found_note=None, deadline=a.deadline, priority=a.priority, interest=None, fit_notes=None,
               stage='interested', applied_date=None, portal=a.portal, portal_account=None,
               materials=dict(resume_profile=None, resume_file=None, cover_letter_file=None, other=[]),
               referral=dict(contact=None, requested=None, submitted=None, notes=None),
               contacts=[], assessments=[], interviews=[], offer={}, outcome={},
               next_action=dict(what='Decide and apply' if not a.deadline else f'Apply before {a.deadline}', due=a.deadline),
               events=[dict(date=d, type='found', channel=None, with_=None, note=a.note)], tags=[], notes=None, evidence=[])
    app['events'][0] = {k.rstrip('_'): v for k, v in app['events'][0].items() if v}
    save_app(app)
    for k in DOC_KINDS:
        (DOCS / cid / k).mkdir(parents=True, exist_ok=True)
    print(f'created applications/{cid}/{aid}.yaml; put its files in documents/{cid}/')


def cmd_log(db, a):
    app = find_app(db, a.app)
    ev = db['tax']['event_types']
    if a.type not in ev:
        sys.exit(f'unknown event type {a.type}; use one of: {", ".join(ev)}')
    d = a.date or today()
    e = dict(date=d, type=a.type)
    if a.channel:
        e['channel'] = a.channel
    if a.with_:
        e['with'] = a.with_
    if a.note:
        e['note'] = a.note
    app.setdefault('events', []).append(e)
    stage = (ev[a.type] or {}).get('stage')
    if stage:
        app['stage'] = stage
    if a.type in ('applied', 'referral-submitted') and not app.get('applied_date'):
        app['applied_date'] = d
        if str((app.get('next_action') or {}).get('what')).startswith(('Decide and apply', 'Apply before')):
            app['next_action'] = dict(what=None, due=None)  # the reminder add wrote is done
    if a.type in db['tax']['terminal_stages']:
        app['outcome'] = dict(app.get('outcome') or {}, result=a.type, date=d)
        app['next_action'] = dict(what=None, due=None)
    if a.next:
        app['next_action'] = dict(what=a.next, due=a.due)
    save_app(app)
    print(f'{app["id"]}: logged {a.type} on {d}; stage = {app["stage"]}')


def cmd_contact(db, a):
    cid = slug(a.name)
    if any(c['id'] == cid for c in db['contacts']):
        sys.exit(f'contact {cid} exists')
    comp = ensure_company(db, a.company) if a.company else None
    db['contacts'].append(dict(id=cid, name=a.name, company=comp, title=a.title, kind=a.kind, linkedin=a.linkedin, email=a.email,
                               how_met=a.how_met, notes=None, interactions=[]))
    save_registry('contacts.yaml', 'contacts', db['contacts'],
                  '# People met during the search: recruiters, referrers, interviewers, alumni.\n'
                  '# Referenced by applications (contacts, events, interviews). Keep only what you need to follow up.')
    print(f'added contact {cid}')


def check(db, verbose=True):
    T, err, warn = db['tax'], [], []
    comp = {c['id'] for c in db['companies']}
    cont = {c['id'] for c in db['contacts']}
    portals = {p['id'] for p in db['portals']}
    profiles = {p.stem for p in (RESUME_DB / 'profiles').glob('*.yaml')} if RESUME_DB.exists() else set()
    for c in db['contacts']:
        if c.get('company') and c['company'] not in comp:
            err.append(f'contact {c["id"]}: unknown company {c["company"]}')
        if c.get('kind') and c['kind'] not in T['contact_kinds']:
            err.append(f'contact {c["id"]}: kind {c["kind"]} not in taxonomy')
    for a in db['apps']:
        w = str(a['_file'].relative_to(ROOT))
        if a.get('id') != a['_file'].stem:
            err.append(f'{w}: id must equal file name')
        if a['_file'].parent != APPS / str(a.get('company')):
            err.append(f'{w}: must be in applications/{a.get("company")}/')
        if a.get('company') not in comp:
            err.append(f'{w}: unknown company {a.get("company")}')
        for k, vocab in (('stage', T['stages']), ('kind', T['kinds']), ('function', T['functions']), ('work_mode', T['work_modes']),
                         ('level', T['levels']), ('found_via', T['found_via'])):
            if a.get(k) and a[k] not in vocab:
                err.append(f'{w}: {k} "{a[k]}" not in taxonomy')
        if a.get('portal') and a['portal'] not in portals:
            err.append(f'{w}: portal "{a["portal"]}" not in portals.yaml')
        for k in ('found_date', 'applied_date', 'deadline'):
            if a.get(k) and not DAY.match(str(a[k])):
                err.append(f'{w}: {k} must be YYYY-MM-DD')
        rp = (a.get('materials') or {}).get('resume_profile')
        if rp and profiles and rp not in profiles:
            err.append(f'{w}: resume_profile {rp} not in ../resume-db/profiles')
        files = dict(a.get('materials') or {}, posting_copy=a.get('posting_copy'))
        for k, kind in (('resume_file', 'resumes'), ('cover_letter_file', 'cover-letters'), ('posting_copy', 'postings')):
            f = files.get(k)
            if f and str(f).startswith('documents/') and not str(f).startswith(f'documents/{a.get("company")}/{kind}/'):
                warn.append(f'{w}: {k} should be in documents/{a.get("company")}/{kind}/: {f}')
            if f and not (ROOT / f).exists() and not pathlib.Path(os.path.expanduser(f)).exists():
                warn.append(f'{w}: {k} not found: {f}')
        for c in a.get('contacts') or []:
            if c.get('id') not in cont:
                err.append(f'{w}: unknown contact {c.get("id")}')
        for e in a.get('events') or []:
            if e.get('type') not in T['event_types']:
                err.append(f'{w}: event type {e.get("type")} not in taxonomy')
            if not DAY.match(str(e.get('date'))):
                err.append(f'{w}: event date must be YYYY-MM-DD')
            for c in e.get('with', []) or []:
                if c not in cont:
                    err.append(f'{w}: event mentions unknown contact {c}')
        na = a.get('next_action') or {}
        if na.get('due') and str(na['due']) < today() and a.get('stage') not in T['terminal_stages']:
            warn.append(f'{w}: next action overdue since {na["due"]}: {na.get("what")}')
    if (ROOT / 'targets').exists():
        import find  # job finding: targets, searches and openings
        e, w = find.check(find.load())
        err, warn = err + e, warn + w
    if verbose:
        for x in err:
            print('ERROR  ', x)
        for x in warn:
            print('WARNING', x)
        print(f'{len(db["apps"])} applications, {len(db["companies"])} companies, {len(db["contacts"])} contacts: '
              f'{len(err)} errors, {len(warn)} warnings')
    return err, warn


def cmd_board(db):
    T = db['tax']
    names = {c['id']: c['name'] for c in db['companies']}
    out = [f'# Application board ({today()})', '']
    active = [a for a in db['apps'] if a.get('stage') not in T['terminal_stages']]
    out.append(f'{len(db["apps"])} applications: {len(active)} active, {len(db["apps"]) - len(active)} closed.')
    out += ['', '## Next actions', '']
    todo = sorted((a for a in active if (a.get('next_action') or {}).get('what')), key=lambda a: str((a['next_action'] or {}).get('due') or '9999'))
    out += [f'- {(a["next_action"].get("due") or "no date")}: {a["next_action"]["what"]} ({names.get(a["company"], a["company"])}, {a["role"]})' for a in todo] or ['- none']
    out += ['', '## Pipeline', '']
    for st in T['stages']:
        xs = [a for a in db['apps'] if a.get('stage') == st]
        if xs:
            out.append(f'### {st} ({len(xs)})')
            out += [f'- {names.get(a["company"], a["company"])}: {a["role"]}  [{a.get("job_id") or "no job id"}]  '
                    f'applied {a.get("applied_date") or "-"}, deadline {a.get("deadline") or "-"}' for a in xs]
            out.append('')
    BUILD.mkdir(exist_ok=True)
    (BUILD / 'board.md').write_text('\n'.join(out), encoding='utf-8')
    print('\n'.join(out))


def cmd_export(db):
    BUILD.mkdir(exist_ok=True)
    apps = [{k: v for k, v in a.items() if k != '_file'} for a in db['apps']]
    (BUILD / 'tracker.json').write_text(json.dumps(dict(companies=db['companies'], contacts=db['contacts'], portals=[{k: v for k, v in p.items() if k != 'password'} for p in db['portals']],
                                                        applications=apps), indent=1, default=str, ensure_ascii=False), encoding='utf-8')
    p = BUILD / 'tracker.sqlite'
    if p.exists():
        p.unlink()
    c = sqlite3.connect(p)
    c.executescript('''
    CREATE TABLE companies(id TEXT PRIMARY KEY, name TEXT, industry TEXT, website TEXT, careers_page TEXT, office TEXT, notes TEXT);
    CREATE TABLE contacts(id TEXT PRIMARY KEY, name TEXT, company TEXT, title TEXT, kind TEXT, linkedin TEXT, email TEXT, how_met TEXT, notes TEXT);
    CREATE TABLE portals(id TEXT PRIMARY KEY, name TEXT, url TEXT, account TEXT);
    CREATE TABLE applications(id TEXT PRIMARY KEY, company TEXT, role TEXT, team TEXT, job_id TEXT, application_ref TEXT, posting_url TEXT,
        kind TEXT, function TEXT, level TEXT, location TEXT, work_mode TEXT, period TEXT, found_via TEXT, found_date TEXT, deadline TEXT,
        priority INTEGER, interest INTEGER, stage TEXT, applied_date TEXT, portal TEXT, resume_profile TEXT, resume_file TEXT,
        cover_letter_file TEXT, referral_contact TEXT, next_action TEXT, next_due TEXT, outcome TEXT, outcome_date TEXT, notes TEXT, raw TEXT);
    CREATE TABLE events(application TEXT, date TEXT, type TEXT, channel TEXT, with_contacts TEXT, note TEXT);
    CREATE TABLE application_contacts(application TEXT, contact TEXT, role TEXT);
    CREATE TABLE interviews(application TEXT, round INTEGER, date TEXT, format TEXT, interviewers TEXT, topics TEXT, questions TEXT, self_rating INTEGER, notes TEXT);
    CREATE TABLE assessments(application TEXT, type TEXT, platform TEXT, received TEXT, due TEXT, completed TEXT, result TEXT, notes TEXT);
    CREATE VIEW v_funnel AS SELECT stage, count(*) n FROM applications GROUP BY stage;
    CREATE VIEW v_by_source AS SELECT found_via, count(*) n, sum(stage IN ('interviewing','final','offer','accepted')) reached_interview FROM applications GROUP BY found_via;
    ''')
    q = c.execute
    for x in db['companies']:
        q('INSERT INTO companies VALUES(?,?,?,?,?,?,?)', (x['id'], x['name'], x.get('industry'), x.get('website'), x.get('careers_page'), x.get('office'), x.get('notes')))
    for x in db['contacts']:
        q('INSERT INTO contacts VALUES(?,?,?,?,?,?,?,?,?)', (x['id'], x['name'], x.get('company'), x.get('title'), x.get('kind'), x.get('linkedin'), x.get('email'), x.get('how_met'), x.get('notes')))
    for x in db['portals']:
        q('INSERT INTO portals VALUES(?,?,?,?)', (x['id'], x['name'], x.get('url'), x.get('account')))
    for a in apps:
        m, ref, na, oc = a.get('materials') or {}, a.get('referral') or {}, a.get('next_action') or {}, a.get('outcome') or {}
        q('INSERT INTO applications VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (
            a['id'], a.get('company'), a.get('role'), a.get('team'), a.get('job_id'), a.get('application_ref'), a.get('posting_url'), a.get('kind'),
            a.get('function'), a.get('level'), a.get('location'), a.get('work_mode'), a.get('period'), a.get('found_via'), a.get('found_date'),
            a.get('deadline'), a.get('priority'), a.get('interest'), a.get('stage'), a.get('applied_date'), a.get('portal'), m.get('resume_profile'),
            m.get('resume_file'), m.get('cover_letter_file'), ref.get('contact'), na.get('what'), na.get('due'), oc.get('result'), oc.get('date'),
            a.get('notes'), json.dumps(a, default=str)))
        for e in a.get('events') or []:
            q('INSERT INTO events VALUES(?,?,?,?,?,?)', (a['id'], str(e.get('date')), e.get('type'), e.get('channel'), ','.join(e.get('with') or []), e.get('note')))
        for x in a.get('contacts') or []:
            q('INSERT INTO application_contacts VALUES(?,?,?)', (a['id'], x.get('id'), x.get('role')))
        for x in a.get('interviews') or []:
            q('INSERT INTO interviews VALUES(?,?,?,?,?,?,?,?,?)', (a['id'], x.get('round'), str(x.get('date')), x.get('format'), ','.join(x.get('interviewers') or []),
              '; '.join(x.get('topics') or []), '; '.join(x.get('questions') or []), x.get('self_rating'), x.get('notes')))
        for x in a.get('assessments') or []:
            q('INSERT INTO assessments VALUES(?,?,?,?,?,?,?,?)', (a['id'], x.get('type'), x.get('platform'), str(x.get('received')), str(x.get('due')),
              str(x.get('completed')), x.get('result'), x.get('notes')))
    c.commit()
    c.close()
    print(f'wrote {BUILD / "tracker.sqlite"} and {BUILD / "tracker.json"}')


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd')
    x = sp.add_parser('add')
    x.add_argument('--company', required=True); x.add_argument('--role', required=True); x.add_argument('--job-id'); x.add_argument('--url')
    x.add_argument('--found-via'); x.add_argument('--kind'); x.add_argument('--function'); x.add_argument('--location')
    x.add_argument('--office'); x.add_argument('--project')
    x.add_argument('--deadline'); x.add_argument('--priority', type=int); x.add_argument('--portal'); x.add_argument('--date'); x.add_argument('--note')
    x = sp.add_parser('log')
    x.add_argument('app'); x.add_argument('type'); x.add_argument('note', nargs='?'); x.add_argument('--date'); x.add_argument('--channel')
    x.add_argument('--with', dest='with_', nargs='*'); x.add_argument('--next'); x.add_argument('--due')
    x = sp.add_parser('contact')
    x.add_argument('--name', required=True); x.add_argument('--company'); x.add_argument('--kind'); x.add_argument('--title')
    x.add_argument('--linkedin'); x.add_argument('--email'); x.add_argument('--how-met')
    for n in ('board', 'check', 'export'):
        sp.add_parser(n)
    args = ap.parse_args()
    db = load()
    if args.cmd == 'add':
        cmd_add(db, args)
    elif args.cmd == 'log':
        cmd_log(db, args)
    elif args.cmd == 'contact':
        cmd_contact(db, args)
    elif args.cmd == 'board':
        cmd_board(db)
    elif args.cmd == 'export':
        e, _ = check(db, verbose=False)
        if e:
            check(db)
            sys.exit('fix errors before exporting')
        cmd_export(db)
    elif args.cmd in (None, 'check'):
        e, _ = check(db)
        if e:
            sys.exit(1)
    if args.cmd in ('add', 'log', 'check', None):
        import sync  # the dashboard, if connected
        sync.auto()
