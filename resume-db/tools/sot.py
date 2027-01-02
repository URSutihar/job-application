#!/usr/bin/env python3
"""resume-db tool: validate the source of truth, export it, and preview resumes.

  python3 tools/sot.py check                 validate everything, incl. that linked files still exist
  python3 tools/sot.py drafts                list bullets the owner has not approved yet
  python3 tools/sot.py list [filters]        e.g. list tier=core section=software domain=web person=jane-doe
  python3 tools/sot.py show <entry-id>       one entry with people and evidence resolved
  python3 tools/sot.py render <profile>      write build/<profile>.md, a plain preview of that resume
  python3 tools/sot.py export                write build/sot.sqlite and build/sot.json (runs check first)

Add --db <folder> to use another database, e.g. --db ../examples/demo
Requires Python 3.9+ and PyYAML.
"""
import json, pathlib, re, sqlite3, sys
import yaml

HOME = pathlib.Path(__file__).resolve().parents[1]
ROOT = HOME
SHARED = {'taxonomy.yaml', 'sections.yaml', 'skills.yaml', 'style.yaml'}  # another --db may reuse these from HOME
DATE = re.compile(r'^\d{4}-(0[1-9]|1[0-2])$')
ID = re.compile(r'^[a-z0-9][a-z0-9._-]*$')
OFF = {'hold', 'removed'}  # bullets kept in the database but never printed
REQUIRED = ['id', 'type', 'title', 'start', 'status', 'summary', 'resume', 'evidence']


def parse_args(argv):
    """Pull --db out of argv, point ROOT at it, and return the remaining arguments."""
    global ROOT
    argv = list(argv)
    if '--db' in argv:
        i = argv.index('--db')
        if i + 1 >= len(argv):
            sys.exit('--db needs a folder')
        ROOT = pathlib.Path(argv[i + 1]).expanduser().resolve()
        if not (ROOT / 'profile.yaml').exists():
            sys.exit(f'no database in {ROOT} (profile.yaml not found)')
        del argv[i:i + 2]
    return argv


def load(rel):
    p = ROOT / rel
    if not p.exists() and str(rel) in SHARED:
        p = HOME / rel
    with open(p, encoding='utf-8') as f:
        return yaml.safe_load(f) or {}


def load_dir(pattern):
    out = []
    for p in sorted(ROOT.glob(pattern)):
        d = load(p.relative_to(ROOT))
        d['_file'] = p.relative_to(ROOT).as_posix()
        out.append(d)
    return out


def load_all():
    return dict(
        taxonomy=load('taxonomy.yaml'), profile=load('profile.yaml'), style=load('style.yaml'),
        sources=load('sources.yaml').get('sources') or [], orgs=load('organizations.yaml').get('organizations') or [],
        people=load('people.yaml').get('people') or [], skills=load('skills.yaml').get('categories') or {},
        education=load('education.yaml').get('education') or [], sections=load('sections.yaml')['sections'],
        courses=load_dir('courses/*.yaml'), profiles=load_dir('profiles/*.yaml'), entries=load_dir('entries/*/*.yaml'))


def expand(path):
    """~ is the home folder; a relative path is relative to the database folder."""
    p = pathlib.Path(path).expanduser()
    return p if p.is_absolute() else ROOT / p


def item_id(x):
    return x if isinstance(x, str) else x['id']


def is_master(pf):
    return pf.get('master') or pf.get('id') == 'master'


def pick_bullets(e, it, lens, drafts):
    """Bullets for one profile item: the exact ones it names (bullets: [key, ...], in that order), else the ones matching the lens."""
    if isinstance(it, dict) and it.get('bullets'):
        by_key = {b.get('key'): b for b in e.get('bullets') or []}
        return [by_key[k] for k in it['bullets']]
    bl = [b for b in e.get('bullets') or [] if b['status'] not in OFF and (drafts or b['status'] != 'draft')]
    return [b for b in bl if lens & set(b.get('lens') or [])] or bl if lens else bl


# ---------------------------------------------------------------- validation

def check(db, verbose=True):
    err, warn = [], []
    T = db['taxonomy']
    src_ids = {s['id'] for s in db['sources']}
    org_ids = {o['id'] for o in db['orgs']}
    ppl_ids = {p['id'] for p in db['people']}
    skill_ids = {s for v in db['skills'].values() for s in v or []}
    sections = {s['id']: s for s in db['sections']}
    course_codes = {m['code'] for t in db['courses'] for m in t.get('modules') or []}
    entries = {e.get('id'): e for e in db['entries']}

    def vocab(where, field, value, allowed):
        if value is not None and value not in allowed:
            err.append(f'{where}: {field} "{value}" is not an allowed value')

    def chk_evidence(where, items):
        for x in items or []:
            if x.get('source') not in src_ids:
                err.append(f'{where}: unknown source "{x.get("source")}"')
            if x.get('path') and not expand(x['path']).exists():
                warn.append(f'{where}: linked file not found: {x["path"]}')
            if x.get('url') and not str(x['url']).startswith('http'):
                err.append(f'{where}: bad url {x["url"]}')
            if not x.get('what'):
                err.append(f'{where}: evidence item without "what"')

    for s in db['sources']:
        vocab(f'source {s["id"]}', 'kind', s.get('kind'), T['source_kinds'])
        if s.get('path') and not expand(s['path']).exists():
            warn.append(f'source {s["id"]}: path not found {s["path"]}')
    for p in db['people']:
        if p.get('affiliation') and p['affiliation'] not in org_ids:
            err.append(f'person {p["id"]}: unknown affiliation {p["affiliation"]}')

    seen = set()
    for e in db['entries']:
        w = e['_file']
        missing = [k for k in REQUIRED if not e.get(k)]
        if missing:
            err.append(f'{w}: missing {", ".join(missing)}')
            continue
        if e['id'] in seen:
            err.append(f'{w}: duplicate id')
        seen.add(e['id'])
        if not ID.match(e['id']) or pathlib.Path(w).stem != e['id']:
            err.append(f'{w}: id must be lowercase and equal the file name')
        if pathlib.Path(w).parent.name != e['type']:
            err.append(f'{w}: file should live in entries/{e["type"]}/')
        vocab(w, 'type', e['type'], T['entry_types'])
        vocab(w, 'subtype', e.get('subtype'), T['subtypes'])
        vocab(w, 'period', e.get('period'), T['periods'])
        vocab(w, 'status', e['status'], T['statuses'])
        for k in ('start', 'end'):
            v = e.get(k)
            if v is not None and v != 'present' and not DATE.match(str(v)):
                err.append(f'{w}: {k} must be YYYY-MM or "present"')
        r = e['resume']
        if r.get('tier') not in T['tiers']:
            err.append(f'{w}: resume.tier must be one of {", ".join(T["tiers"])}')
        vocab(w, 'resume.disclosure', r.get('disclosure'), T['disclosure'])
        if r.get('link') and not str(r['link']).startswith('https://'):
            err.append(f'{w}: resume.link must be an https url')
        if not r.get('sections'):
            err.append(f'{w}: resume.sections must list at least one section')
        for s in r.get('sections') or []:
            vocab(w, 'section', s, sections)
        if e.get('org') and e['org'] not in org_ids:
            err.append(f'{w}: unknown org {e["org"]}')
        for d in e.get('domains') or []:
            vocab(w, 'domain', d, T['domains'])
        for s in e.get('skills') or []:
            if s not in skill_ids:
                err.append(f'{w}: skill "{s}" not in skills.yaml')
        for m in e.get('modules') or []:
            if m not in course_codes:
                err.append(f'{w}: module {m} not in courses/')
        for p in e.get('people') or []:
            if p['id'] not in ppl_ids:
                err.append(f'{w}: unknown person {p["id"]}')
            vocab(w, 'people role', p.get('role'), T['people_roles'])
        for b in e.get('bullets') or []:
            if b.get('status') not in T['bullet_status']:
                err.append(f'{w}: bullet status must be one of {", ".join(T["bullet_status"])}')
            for l in b.get('lens') or []:
                vocab(w, 'bullet lens', l, T['lenses'])
        chk_evidence(w, e['evidence'])

    for t in db['courses']:
        for m in t.get('modules') or []:
            w = f'{t["_file"]} {m["code"]}'
            for i in m.get('instructors') or []:
                if i['id'] not in ppl_ids:
                    err.append(f'{w}: unknown instructor {i["id"]}')
            for pr in m.get('projects') or []:
                if pr not in entries:
                    err.append(f'{w}: unknown project {pr}')
            for s in m.get('skills') or []:
                if s not in skill_ids:
                    err.append(f'{w}: skill "{s}" not in skills.yaml')
            f = (m.get('links') or {}).get('local_folder')
            if f and not expand(f).exists():
                warn.append(f'{w}: folder not found {f}')

    for ed in db['education']:
        if ed.get('institution') not in org_ids:
            err.append(f'education {ed.get("id")}: institution "{ed.get("institution")}" not in organizations.yaml')
        for k in ('start', 'end'):
            if ed.get(k) != 'present' and not DATE.match(str(ed.get(k))):
                err.append(f'education {ed.get("id")}: {k} must be YYYY-MM or "present"')
        chk_evidence(f'education {ed.get("id")}', ed.get('evidence'))
    chk_evidence('profile.yaml', db['profile'].get('evidence'))

    edu_ids = {ed.get('id') for ed in db['education']}
    for pf in db['profiles']:
        w = pf['_file']
        if pathlib.Path(w).stem != pf.get('id'):
            err.append(f'{w}: id must equal the file name')
        for sec in pf.get('sections') or []:
            sid = sec['section']
            if sid not in sections:
                err.append(f'{w}: unknown section {sid}')
                continue
            if sec.get('title') and sec['title'] not in sections[sid]['titles']:
                warn.append(f'{w}: title "{sec["title"]}" is not one of the headings in sections.yaml for {sid}')
            vocab(w, 'render', sec.get('render'), T['render_styles'])
            for it in sec.get('entries') or []:
                eid = item_id(it)
                if sid == 'education':
                    if eid not in edu_ids:
                        err.append(f'{w}: unknown education {eid}')
                    continue
                e = entries.get(eid)
                if not e:
                    err.append(f'{w}: unknown entry {eid}')
                    continue
                r = e.get('resume') or {}
                if isinstance(it, dict):
                    vocab(w, 'render', it.get('render'), T['render_styles'])
                    for k in it.get('bullets') or []:
                        b = next((b for b in e.get('bullets') or [] if b.get('key') == k), None)
                        if not b:
                            err.append(f'{w}: {eid} has no bullet with key "{k}"')
                        elif b.get('status') in OFF:
                            err.append(f'{w}: {eid} uses bullet "{k}", which is {b["status"]}')
                        elif b.get('status') == 'draft' and not is_master(pf):
                            warn.append(f'{w}: {eid} uses the draft bullet "{k}"; get the owner\'s approval')
                if sid not in (r.get('sections') or []):
                    err.append(f'{w}: {eid} is not eligible for section {sid} (add it to resume.sections)')
                if r.get('tier') == 'hidden':
                    err.append(f'{w}: {eid} is tier hidden')
                if is_master(pf) and r.get('tier') not in ('core', 'depth'):
                    err.append(f'{w}: the master resume may only use core/depth entries: {eid}')
            for g in sec.get('groups') or []:
                for code in g.get('modules') or []:
                    if code not in course_codes:
                        err.append(f'{w}: coursework module {code} not in courses/')
        for l in (pf.get('defaults') or {}).get('lens') or []:
            vocab(w, 'lens', l, T['lenses'])
        if is_master(pf):
            used = {item_id(i) for s in pf.get('sections') or [] for i in s.get('entries') or []}
            for e in db['entries']:
                if (e.get('resume') or {}).get('tier') in ('core', 'depth') and e.get('id') not in used:
                    warn.append(f'{w}: does not place {e["id"]} (tier {e["resume"]["tier"]})')
    if verbose:
        for x in err:
            print('ERROR  ', x)
        for x in warn:
            print('WARNING', x)
        print(f'{len(db["entries"])} entries, {len(db["people"])} people, {len(db["orgs"])} organisations, '
              f'{len(course_codes)} modules, {len(db["sources"])} sources, {len(db["profiles"])} profiles: '
              f'{len(err)} errors, {len(warn)} warnings')
    return err, warn


# ---------------------------------------------------------------- resume layout (shared by the preview and the docx)

MONTHS = 'January February March April May June July August September October November December'.split()


def fmt_date(s, style):
    if s == 'present':
        return 'Present'
    y, month = s[:4], MONTHS[int(s[5:7]) - 1]
    forms = {'MM/YYYY': f'{s[5:7]}/{y}', 'Mon YYYY': f'{month[:3]} {y}', 'Month YYYY': f'{month} {y}', 'YYYY': y}
    f = style.get('date_format', 'MM/YYYY')
    return forms[f] if f in forms else sys.exit(f'style.yaml: date_format must be one of {", ".join(forms)}')


def entry_block(heading, role, e, style, link=None):
    a, b = (fmt_date(d, style) if d else '' for d in (e['start'], e.get('end')))
    return ('entry', dict(heading=heading, link=link or '', role=role or '', location=e.get('location') or '', start=a, end=b or a,
                          dates=a if b in ('', a) else a + style.get('date_join', ' to ') + b))


def label_runs(label, text, sep=': '):
    return [(label + sep, True), (text, False)]


def award_runs(line):
    """'Name: result (Issuer)' -> bold name, regular result, bold issuer."""
    m = re.match(r'^(.*?):\s*(.*?)\s*(\([^()]*\))?$', line)
    if not m:
        return [(line, False)]
    name, mid, issuer = m.groups()
    return [(name + ': ', True), (mid + (' ' if issuer else ''), False)] + ([(issuer, True)] if issuer else [])


def get_profile(db, pid):
    pf = next((p for p in db['profiles'] if p.get('id') == pid), None)
    if not pf:
        sys.exit(f'no profile "{pid}"; have: {", ".join(p["id"] for p in db["profiles"]) or "none"}')
    return pf


def contact_items(db):
    """[(text, url or None)] in the order given by style.yaml contact_fields; empty fields are skipped."""
    pr, out = db['profile'], []
    values = {**(pr.get('contact') or {}), **(pr.get('links') or {})}
    for k in db['style']['contact_fields']:
        v = values.get(k)
        if v:
            url = f'mailto:{v}' if k == 'email' else v if str(v).startswith('http') else None
            out.append((re.sub(r'^https?://(www\.)?', '', str(v)).rstrip('/'), url))
    return out


def layout(db, pid):
    """Turn a profile into blocks: ('header', text) ('entry', fields) ('para', runs) ('bullet', runs) ('label', runs) ('blank',).
    fields = heading, link, role, location, start, end, dates. runs = [(text, bold)]. Sections with nothing in them are left out."""
    pf = get_profile(db, pid)
    if not db['profile'].get('name'):
        sys.exit('fill in profile.yaml first (name is empty)')
    E = {e['id']: e for e in db['entries']}
    courses = {m['code']: m for t in db['courses'] for m in t.get('modules') or []}
    orgs = {o['id']: o['name'] for o in db['orgs']}
    d = pf.get('defaults') or {}
    lens, maxb, drafts = set(d.get('lens') or []), d.get('max_bullets', 3), d.get('include_drafts', False)
    out = []
    for sec in pf.get('sections') or []:
        sid, style, body = sec['section'], sec.get('render', 'full'), []
        items = sec.get('entries') or []
        if sid == 'education':
            wanted = [item_id(i) for i in items]
            chosen = [ed for ed in db['education'] if (ed['id'] in wanted if wanted else ed.get('show_on_resume', True))]
            for ed in chosen:
                g = ed.get('gpa') or {}
                line = ed['degree'] + (f' in {ed["major"]}' if ed.get('major') else '')
                if g.get('value') and g.get('show', True):
                    line += f' ({g["value"]:.2f}/{g["scale"]:.2f})'
                body.append(entry_block(orgs[ed['institution']], line, ed, db['style']))
                body += [('para', [(x['label'], True), (db['style'].get('detail_join', ' – ') + ' | '.join(x['items']), False)]) for x in {**{x['label']: x for x in ed.get('details') or []}, **{x['label']: x for x in sec.get('details') or []}}.values()]
                body.append(('blank',))
        elif sid == 'skills':
            body = [('label', label_runs(g['label'], g['items'])) for g in sec.get('groups') or []]
        elif sid == 'coursework':
            body = [('label', label_runs(g['label'], ', '.join(courses[c]['name'] for c in g['modules']))) for g in sec.get('groups') or []]
        elif sid == 'awards':
            body = [('bullet', award_runs(E[item_id(i)]['resume'].get('award_line') or E[item_id(i)]['title'])) for i in items]
        elif sid == 'additional':
            langs = [l for l in db['profile'].get('languages') or [] if l.get('show', True)]
            if sec.get('include_languages') and langs:
                body.append(('bullet', label_runs('Languages', ', '.join(f'{l["name"]} ({l["level"].capitalize()})' for l in langs), ' – ')))
            for i in items:
                line = E[item_id(i)]['resume'].get('additional_line') or E[item_id(i)]['title']
                lab, _, txt = line.partition(' – ')
                body.append(('bullet', label_runs(lab, txt, ' – ') if txt else [(line, False)]))
        else:
            for it in items:
                e = E[item_id(it)]
                r, opt = e['resume'], it if isinstance(it, dict) else {}
                st = opt.get('render', style)
                if st == 'line':
                    body.append(('bullet', [(r.get('award_line') or e['title'], False)]))
                    continue
                bl = pick_bullets(e, it, lens, drafts)
                n = 1 if st == 'compact' else opt.get('max_bullets', maxb)
                role = r.get('subheading') or (e.get('role') if st == 'full' and e['type'] != 'project' else None)
                body.append(entry_block(opt.get('heading') or r.get('heading') or e['title'], role, e, db['style'], r.get('link')))
                body += [('bullet', [(b['text'], False)]) for b in bl[:n]] or [('bullet', [(e['summary'], False)])]
                body.append(('blank',))
        if body:
            if body[-1] != ('blank',):
                body.append(('blank',))
            out += [('header', sec.get('title') or sid.upper())] + body
    guard(db, out)
    return out


def guard(db, blocks):
    """Refuse to write a resume containing a word the owner listed under never_print in profile.yaml (NDA names etc.)."""
    text = json.dumps(blocks, ensure_ascii=False).lower()
    hits = [w for w in db['profile'].get('never_print') or [] if re.search(rf'(?<!\w){re.escape(str(w).lower())}(?!\w)', text)]
    if hits:
        sys.exit(f'STOPPED: this text contains never_print words: {", ".join(map(str, hits))}')


def unapproved(db, pid):
    """How many entries in this resume show a draft bullet, or fall back to their summary because none is approved."""
    pf = get_profile(db, pid)
    ids = {item_id(i) for s in pf.get('sections') or [] if s['section'] not in ('education', 'awards', 'additional') for i in s.get('entries') or []}
    return sorted(e['id'] for e in db['entries'] if e['id'] in ids and not any(b['status'] not in {'draft', *OFF} for b in e.get('bullets') or []))


def render(db, pid):
    blocks = layout(db, pid)
    md = lambda runs: ''.join(f'**{t.strip()}**{" " if t.endswith(" ") else ""}' if b else t for t, b in runs)
    out = [f'# {db["profile"]["name"]}', '', ' | '.join(t for t, _ in contact_items(db)), '']
    for b in blocks:
        out += {'header': lambda: [f'## {b[1]}', ''], 'para': lambda: [md(b[1]) + '  '], 'blank': lambda: [''],
                'entry': lambda: [f'**{b[1]["heading"]}** ({b[1]["dates"]})  '] + ([f'*{b[1]["role"]}*', ''] if b[1]['role'] else [])}.get(
                    b[0], lambda: ['- ' + md(b[1])])()
    build = ROOT / 'build'
    build.mkdir(exist_ok=True)
    (build / f'{pid}.md').write_text('\n'.join(out), encoding='utf-8')
    print(f'wrote {build / (pid + ".md")}')
    if unapproved(db, pid):
        print('no approved bullet yet for: ' + ', '.join(unapproved(db, pid)))


# ---------------------------------------------------------------- export and queries

def export(db):
    build = ROOT / 'build'
    build.mkdir(exist_ok=True)
    (build / 'sot.json').write_text(json.dumps(db, indent=1, ensure_ascii=False, default=str), encoding='utf-8')
    dbp = build / 'sot.sqlite'
    if dbp.exists():
        dbp.unlink()
    c = sqlite3.connect(dbp)
    master = next((p['id'] for p in db['profiles'] if is_master(p)), 'master')
    c.executescript('''
    CREATE TABLE sources(id TEXT PRIMARY KEY, kind TEXT, name TEXT, path TEXT, url TEXT, what TEXT);
    CREATE TABLE organizations(id TEXT PRIMARY KEY, name TEXT, kind TEXT, url TEXT, what TEXT);
    CREATE TABLE people(id TEXT PRIMARY KEY, name TEXT, kind TEXT, title TEXT, affiliation TEXT, profile TEXT, what TEXT);
    CREATE TABLE skills(id TEXT PRIMARY KEY, category TEXT);
    CREATE TABLE entries(id TEXT PRIMARY KEY, type TEXT, subtype TEXT, title TEXT, org TEXT, role TEXT, start TEXT, end TEXT, period TEXT,
        status TEXT, location TEXT, summary TEXT, tier TEXT, disclosure TEXT, home_section TEXT, priority INTEGER, metrics TEXT, notes TEXT, file TEXT);
    CREATE TABLE entry_sections(entry TEXT, section TEXT, is_home INTEGER);
    CREATE TABLE entry_domains(entry TEXT, domain TEXT);
    CREATE TABLE entry_skills(entry TEXT, skill TEXT);
    CREATE TABLE entry_modules(entry TEXT, module TEXT);
    CREATE TABLE entry_people(entry TEXT, person TEXT, role TEXT);
    CREATE TABLE bullets(entry TEXT, position INTEGER, text TEXT, status TEXT, lens TEXT);
    CREATE TABLE links(entry TEXT, label TEXT, url TEXT);
    CREATE TABLE evidence(owner TEXT, source TEXT, path TEXT, url TEXT, what TEXT);
    CREATE TABLE decisions(entry TEXT, text TEXT);
    CREATE TABLE courses(code TEXT, term TEXT, name TEXT, grade TEXT, credits REAL, area TEXT, topics TEXT, course_page TEXT, note TEXT);
    CREATE TABLE course_instructors(code TEXT, person TEXT, confidence TEXT);
    CREATE TABLE course_skills(code TEXT, skill TEXT);
    CREATE TABLE course_projects(code TEXT, entry TEXT);
    CREATE TABLE profile_items(profile TEXT, position INTEGER, section TEXT, title TEXT, entry TEXT);
    CREATE VIEW v_master AS SELECT pi.position, pi.title AS section_title, e.title, e.start, e.end, e.tier
        FROM profile_items pi JOIN entries e ON e.id = pi.entry WHERE pi.profile = '{master}' ORDER BY pi.position;
    CREATE VIEW v_people_by_entry AS SELECT e.title, p.name, ep.role
        FROM entry_people ep JOIN entries e ON e.id = ep.entry JOIN people p ON p.id = ep.person;
    '''.replace('{master}', master))

    def put(table, *vals):
        c.execute(f'INSERT INTO {table} VALUES({",".join("?" * len(vals))})', vals)

    for s in db['sources']:
        put('sources', s['id'], s.get('kind'), s.get('name'), s.get('path'), s.get('url'), s.get('what'))
    for o in db['orgs']:
        put('organizations', o['id'], o['name'], o.get('kind'), o.get('url'), o.get('what'))
    for p in db['people']:
        put('people', p['id'], p['name'], p.get('kind'), p.get('title'), p.get('affiliation'), p.get('profile'), p.get('what'))
    for cat, ids in db['skills'].items():
        for s in ids or []:
            put('skills', s, cat)
    for e in db['entries']:
        r, i = e['resume'], e['id']
        put('entries', i, e['type'], e.get('subtype'), e['title'], e.get('org'), e.get('role'), e['start'], e.get('end'), e.get('period'),
            e['status'], e.get('location'), e['summary'], r['tier'], r.get('disclosure', 'full'), r['sections'][0], r.get('priority'),
            json.dumps(e['metrics'], default=str) if e.get('metrics') else None, e.get('notes'), e['_file'])
        for n, s in enumerate(r['sections']):
            put('entry_sections', i, s, int(n == 0))
        for x in e.get('domains') or []:
            put('entry_domains', i, x)
        for x in e.get('skills') or []:
            put('entry_skills', i, x)
        for x in e.get('modules') or []:
            put('entry_modules', i, x)
        for x in e.get('people') or []:
            put('entry_people', i, x['id'], x.get('role'))
        for n, b in enumerate(e.get('bullets') or []):
            put('bullets', i, n, b['text'], b['status'], ','.join(b.get('lens') or []))
        for x in e.get('links') or []:
            put('links', i, x.get('label'), x.get('url'))
        for x in e['evidence']:
            put('evidence', i, x['source'], x.get('path'), x.get('url'), x['what'])
        for x in e.get('decisions') or []:
            put('decisions', i, str(x))
    for ed in db['education']:
        for x in ed.get('evidence') or []:
            put('evidence', 'education:' + ed['id'], x['source'], x.get('path'), x.get('url'), x['what'])
    for t in db['courses']:
        for m in t.get('modules') or []:
            put('courses', m['code'], t.get('term'), m['name'], m.get('grade'), m.get('credits'), m.get('area'), '; '.join(m.get('topics') or []),
                (m.get('links') or {}).get('course_page'), m.get('note'))
            for x in m.get('instructors') or []:
                put('course_instructors', m['code'], x['id'], x.get('confidence'))
            for x in m.get('skills') or []:
                put('course_skills', m['code'], x)
            for x in m.get('projects') or []:
                put('course_projects', m['code'], x)
    for pf in db['profiles']:
        pos = 0
        for sec in pf.get('sections') or []:
            for it in sec.get('entries') or []:
                put('profile_items', pf['id'], pos, sec['section'], sec.get('title'), item_id(it))
                pos += 1
    c.commit()
    c.close()
    print(f'wrote {dbp} and {build / "sot.json"}')


def list_entries(db, filters):
    bad = [a for a in filters if '=' not in a]
    if bad:
        sys.exit(f'filters look like tier=core; got: {" ".join(bad)}')
    f = dict(a.split('=', 1) for a in filters)
    many = {'section': lambda e: e['resume']['sections'], 'domain': lambda e: e.get('domains') or [], 'skill': lambda e: e.get('skills') or [],
            'person': lambda e: [p['id'] for p in e.get('people') or []]}
    one = {'type': lambda e: e['type'], 'tier': lambda e: e['resume']['tier'], 'period': lambda e: e.get('period'), 'org': lambda e: e.get('org')}
    unknown = set(f) - set(many) - set(one)
    if unknown:
        sys.exit(f'unknown filter {", ".join(unknown)}; use: {", ".join([*one, *many])}')
    for e in sorted(db['entries'], key=lambda e: e['start']):
        if all(v in many[k](e) if k in many else one[k](e) == v for k, v in f.items()):
            print(f"{e['start']}  {e['type']:<13} {e['resume']['tier']:<6} {e['id']}")


def drafts(db):
    n = 0
    for e in db['entries']:
        for i, b in enumerate(e.get('bullets') or []):
            if b['status'] == 'draft':
                n += 1
                print(f'{e["id"]} [{i}]\n    {b["text"]}')
    print(f'{n} draft bullets waiting for the owner')


def show(db, eid):
    e = next((e for e in db['entries'] if e['id'] == eid), None)
    if not e:
        sys.exit(f'no entry {eid}')
    ppl = {p['id']: p['name'] for p in db['people']}
    src = {s['id']: s.get('name', s['id']) for s in db['sources']}
    e = {k: v for k, v in e.items() if k != '_file'}
    e['people'] = [f"{ppl[p['id']]} ({p.get('role')})" for p in e.get('people') or []]
    e['evidence'] = [dict(v, source=src[v['source']]) for v in e['evidence']]
    print(yaml.safe_dump(e, sort_keys=False, allow_unicode=True, width=110))


def checked(db):
    """Stop with the error list if the database is invalid."""
    if check(db, verbose=False)[0]:
        check(db)
        sys.exit('fix the errors first')
    return db


def utf8_output():
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, 'reconfigure'):
            s.reconfigure(encoding='utf-8')


if __name__ == '__main__':
    utf8_output()
    args = parse_args(sys.argv[1:])
    cmd, rest = (args[0], args[1:]) if args else ('check', [])
    if cmd not in ('check', 'export', 'render', 'list', 'show', 'drafts') or (cmd in ('render', 'show') and len(rest) != 1):
        sys.exit(__doc__)
    db = load_all()
    if cmd == 'check':
        sys.exit(1 if check(db)[0] else 0)
    checked(db)
    if cmd == 'export':
        export(db)
    elif cmd == 'drafts':
        drafts(db)
    else:
        {'render': lambda: render(db, rest[0]), 'show': lambda: show(db, rest[0]), 'list': lambda: list_entries(db, rest)}[cmd]()
