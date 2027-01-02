#!/usr/bin/env python3
"""Send progress to the dashboard website.

  python3 tools/sync.py connect https://your-dashboard.example    asks for the sync key from the site's Settings page
  python3 tools/sync.py now                                       send now
  python3 tools/sync.py show [profile]                            print exactly what would be sent (profile: as if the profile page were on)
  python3 tools/sync.py profile on|off                            also send the profile page, or remove it from the site. Off until the owner asks
  python3 tools/sync.py files on|off                              also send small copies of each application's files, or remove them. Off until the owner asks
  python3 tools/sync.py off                                       stop sending (what is on the site stays until you delete it there)

Once connected, track.py and find.py send by themselves after every change. Each send is the full current picture, so a missed one doesn't matter.

Sent:       company and its website (for the logo), role, location, link, stage, dates, deadline, next step; openings found; search progress.
Profile page, only if turned on: see portfolio.py.
Files, only if turned on: each application's resume, cover letter, saved posting and materials.other, if they are in documents/.
PDFs go as low-quality grey pictures, notes (.md, .txt) as they are. Only new or changed ones are sent.
Never sent: passwords, form answers, notes, salary, contacts.
"""
import getpass, hashlib, json, pathlib, re, sys, tempfile, urllib.error, urllib.request
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import track as T  # noqa: E402
import connections  # noqa: E402

STATE = T.BUILD / 'sync.json'
TRACKING = re.compile(r'^(utm_.*|source|src|ref|referr.*|shared_id|gh_src|lever-source|token|email)$', re.I)


def link(url):
    """Without tracking and referral codes."""
    if not re.match(r'https?://', str(url or ''), re.I):
        return None
    u = urlsplit(str(url))
    return urlunsplit((u.scheme, u.netloc.rpartition('@')[2], u.path, urlencode([(k, v) for k, v in parse_qsl(u.query) if not TRACKING.match(k)]), ''))


def day(v):
    return str(v) if v and T.DAY.match(str(v)) else None


# Application systems and job boards: their address says nothing about the company
HOSTED = ('myworkdayjobs', 'myworkdaysite', 'workday', 'greenhouse', 'lever', 'ashbyhq', 'successfactors', 'sapsf', 'icims', 'taleo', 'oraclecloud', 'smartrecruiters',
          'workable', 'bamboohr', 'eightfold', 'avature', 'jobvite', 'recruitee', 'teamtailor', 'personio', 'breezy', 'google', 'notion', 'bit')


def domain(db, company, url):
    """The company's own web address, for its logo: from companies.yaml, else from the posting if it is on the company's site."""
    site = company.get('website')
    host = (urlsplit(site if '//' in str(site) else f'//{site}').hostname if site else urlsplit(str(url or '')).hostname) or ''
    if not site and (set(host.split('.')) & set(HOSTED) or T.job_board(db, url)):
        return None
    host = re.sub(r'^(www\d?|careers?|jobs?|apply|recruit(ing|ment)?)\.', '', host.lower())
    return host if re.fullmatch(r'[a-z0-9-]+(\.[a-z0-9-]+)+', host) and len(host) <= 100 else None


def payload(with_profile=False):
    import find
    db = find.load()
    firms = {c['id']: c for c in db['companies']}
    names = {k: c['name'] for k, c in firms.items()}
    kinds = {t['id']: t.get('name') or t['id'] for t in db['targets']}
    people = [c['name'] for c in db['contacts'] if c.get('name')]
    people += [n.split()[0] for n in people if len(n.split()[0]) > 2]

    def clean(text):
        text = re.sub(r'[\w.+-]+@[\w-]+\.\S+', 'email', str(text))
        for n in sorted(people, key=len, reverse=True):
            text = re.sub(rf'\b{re.escape(n)}\b', 'contact', text, flags=re.I)
        return text[:300]

    apps = []
    for a in db['apps']:
        na = a.get('next_action') or {}
        apps.append(dict(id=a['id'], company=names.get(a['company'], a['company']), role=a['role'], location=a.get('location'), url=link(a.get('posting_url')),
                         stage=a['stage'], found_date=day(a.get('found_date')), applied_date=day(a.get('applied_date')), deadline=day(a.get('deadline')),
                         next_action=clean(na['what']) if na.get('what') else None, next_due=day(na.get('due')), domain=domain(db, firms.get(a['company'], {}), a.get('posting_url')),
                         events=[dict(date=day(e['date']), type=e['type']) for e in a.get('events') or [] if day(e.get('date'))]))
    openings = [dict(id=o['id'], company=names.get(o['company'], o['company']), role=o['role'], location=o.get('location'), url=link(o.get('url')), target=kinds.get(o.get('target'), o.get('target')),
                     fit=o.get('fit'), status=o['status'], deadline=day(o.get('deadline')), found_date=day(o.get('found')),
                     domain=domain(db, firms.get(o['company'], {}), o.get('url'))) for o in db['openings']]
    searches = [dict(id=s['id'], status=s['status'], wanted=s['count'], found=len(find.counted(db, s))) for s in db['searches']]
    out = dict(applications=apps, openings=openings, searches=searches)
    if with_profile is None:    # turned off: the site removes it
        out['profile'] = None
    elif with_profile:
        import portfolio
        try:
            out['profile'] = portfolio.build()
        except (Exception, SystemExit) as e:  # noqa: BLE001  progress still goes; the site keeps the last profile
            print(f'dashboard: profile page not updated ({e})')
    return out


PRIVATE = ('portal-form.md', 'application-answers.md')    # form answers stay here


def files():
    """Every file the dashboard may show: {application, kind, name, hash, type}, and hash -> where it is."""
    out, where = [], {}
    for a in T.load()['apps']:
        m = a.get('materials') or {}
        for kind, name in [('resume', m.get('resume_file')), ('cover-letter', m.get('cover_letter_file')), ('posting', a.get('posting_copy')), *(('other', x) for x in m.get('other') or [])]:
            f = (T.ROOT / name).resolve() if isinstance(name, str) and len(name) < 300 else None
            if f and f.suffix.lower() in ('.docx', '.doc'):
                f = f.with_suffix('.pdf')
            kinds = {'.pdf': 'jpg', '.md': 'txt', '.txt': 'txt'}
            if not f or T.DOCS.resolve() not in f.parents or 'review' in f.parts or f.name in PRIVATE or f.suffix.lower() not in kinds or not f.is_file():
                continue
            kind_of = kinds[f.suffix.lower()]
            h = hashlib.sha256(f'1{kind_of}'.encode() + f.read_bytes()).hexdigest()[:32]    # raise the 1 to send all again
            out.append(dict(application=a['id'], kind=kind, name=f.name, hash=h, type=kind_of))
            where[h] = f
    return out, where


def send_files(conn, listed, where, timeout):
    """Tell the site which files there are, then send the ones it lacks. None when it worked, else what went wrong."""
    sys.path.insert(0, str(T.RESUME_DB / 'tools'))
    import to_images
    body = json.dumps(dict(files=listed), ensure_ascii=False).encode()
    answer, bad = post(conn, '/api/files', body, timeout)
    for h in [] if bad else answer['missing']:
        f = where[h]
        with tempfile.TemporaryDirectory() as tmp:
            try:
                pages = [f] if f.suffix.lower() != '.pdf' else to_images.images(f, tmp)
                for n in range(len(pages), 0, -1):    # page 1 last: it marks the file as complete
                    kind = 'txt' if pages[0] is f else 'jpg'
                    _, bad = post(conn, f'/api/files?path={answer["folder"]}/{h}/{n}.{kind}', pages[n - 1].read_bytes(), timeout, 'PUT')
                    if bad:
                        return f'{f.name}: {bad}'
            except Exception as e:  # noqa: BLE001
                return f'{f.name}: {e}'
    if not bad and answer['missing']:
        answer, bad = post(conn, '/api/files', body, timeout)    # now they count as stored
        bad = bad or ('some files did not arrive' if answer['missing'] else None)
    return f'files: {bad}' if bad else None


def send(conn, body, timeout):
    """Progress, then files if turned on. None when it worked, else what went wrong."""
    _, bad = post(conn, '/api/sync', body, timeout)
    if not bad and conn.get('files'):
        bad = send_files(conn, *files(), timeout)
    if not bad:
        T.BUILD.mkdir(exist_ok=True)
        STATE.write_text(json.dumps(dict(sent=digest(conn, body))))
    return bad


def post(conn, path, body, timeout, method='POST'):
    """(answer, None) when it worked, else (None, what went wrong)."""
    req = urllib.request.Request(conn['url'] + path, data=body, method=method, headers={
        'Authorization': f'Bearer {conn["key"]}', 'Content-Type': 'application/json', 'User-Agent': 'job-application-tool'})
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=timeout) as r:
            return json.load(r), None
    except urllib.error.HTTPError as e:
        try:
            return None, json.load(e).get('error') or f'error {e.code}'
        except (ValueError, AttributeError):
            return None, f'error {e.code}'
    except (OSError, ValueError) as e:
        return None, str(getattr(e, 'reason', e))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """The key must not follow a redirect to another site."""
    def redirect_request(self, *a):
        return None


def digest(conn, body):
    listed = json.dumps(files()[0]) if conn.get('files') else ''
    return hashlib.sha256(conn['url'].encode() + conn['key'].encode() + body + listed.encode()).hexdigest()


def auto():
    """Called by track.py and find.py. Does nothing if not connected or unchanged, and never gets in the way of their work."""
    try:
        conn = connections.read('dashboard')
        if not conn.get('key'):
            return
        body = json.dumps(payload(conn.get('profile')), ensure_ascii=False).encode()
        if STATE.exists() and json.loads(STATE.read_text()).get('sent') == digest(conn, body):
            return
        bad = send(conn, body, 8)
        print(f'dashboard: not updated ({bad}); the next change sends everything' if bad else 'dashboard: updated')
    except Exception as e:  # noqa: BLE001
        print(f'dashboard: not updated ({type(e).__name__}); the next change sends everything')


def connect(url):
    u = urlsplit(url)
    if u.scheme != 'https' and u.hostname not in ('localhost', '127.0.0.1'):
        sys.exit('the address must start with https://')
    key = getpass.getpass('Sync key from the Settings page (it stays hidden as you paste): ').strip()
    if not re.fullmatch(r'jad_[0-9a-f]{64}', key):
        sys.exit('that is not a sync key; it starts with jad_')
    conn = dict(url=f'{u.scheme}://{u.netloc}', key=key)
    bad = send(conn, json.dumps(payload(), ensure_ascii=False).encode(), 30)
    if bad:
        sys.exit(f'not connected: {bad}')
    connections.write('dashboard', conn)
    print('connected, and your progress is on the dashboard')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'connect' and len(sys.argv) == 3:
        connect(sys.argv[2])
    elif cmd == 'now':
        c = connections.read('dashboard') or sys.exit('not connected: run connect first')
        bad = send(c, json.dumps(payload(c.get('profile')), ensure_ascii=False).encode(), 30)
        sys.exit(f'not updated: {bad}' if bad else print('dashboard: updated'))
    elif cmd == 'profile' and sys.argv[2:] in (['on'], ['off']):
        c = connections.read('dashboard') or sys.exit('not connected: run connect first')
        on = sys.argv[2] == 'on'
        data = payload(on or None)
        if on and 'profile' not in data:
            sys.exit(1)
        bad = send(c, json.dumps(data, ensure_ascii=False).encode(), 30)
        if bad:
            sys.exit(f'not updated: {bad}')
        connections.write('dashboard', {**c, 'profile': on})
        print('the profile page is on the dashboard' if on else 'the profile page is off and removed from the dashboard')
    elif cmd == 'files' and sys.argv[2:] in (['on'], ['off']):
        c = connections.read('dashboard') or sys.exit('not connected: run connect first')
        on = sys.argv[2] == 'on'
        listed, where = files() if on else ([], {})
        bad = send_files(c, listed, where, 30)
        if bad:
            sys.exit(f'not updated: {bad}')
        connections.write('dashboard', {**c, 'files': on})
        print(f'{len(listed)} files of {len({x["application"] for x in listed})} applications are on the dashboard' if on else 'files are off and removed from the dashboard')
    elif cmd == 'show':
        print(json.dumps(payload(sys.argv[2:] == ['profile'] or connections.read('dashboard').get('profile') or False), indent=1, ensure_ascii=False))
    elif cmd == 'off':
        connections.write('dashboard', None)
        print('disconnected')
    else:
        print(__doc__)
