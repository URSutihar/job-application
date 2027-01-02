"""What the dashboard's profile page shows, built from ../resume-db. Used by sync.py, and only after the owner turns it on.

Included: everything that isn't hidden, with approved bullets only. Settings are under "page" in resume-db/profile.yaml.
Only if page says so: phone and email (show_contact), grades (show_grades), schools left off resumes (show_earlier_schools).
Left out:  ID numbers, evidence, decisions, drafts, hidden items, other people, form answers.
"""
import base64, json, re, sys
from urllib.parse import urlsplit

import track as T

sys.path.insert(0, str(T.RESUME_DB / 'tools'))
import sot  # noqa: E402

PART = {**dict.fromkeys(('work', 'leadership', 'teaching', 'exchange', 'volunteering', 'event'), 'journey'), **dict.fromkeys(('award', 'certification', 'test'), 'recognition')}
SOCIAL = ('instagram', 'linkedin', 'facebook', 'x', 'twitter', 'youtube', 'github', 'google', 'notion')
MONTH = re.compile(r'\d{4}-\d{2}')


def domain(org):
    """The organisation's own web address, for its logo. "logo" wins over "url"."""
    url = (org or {}).get('logo') or (org or {}).get('url')
    host = (urlsplit(url if '//' in str(url) else f'//{url}').hostname or '').removeprefix('www.') if url else ''
    return host if '.' in host and not set(host.split('.')) & set(SOCIAL) else None


def picture(path, most=60):
    """A picture in resume-db as text the page can show. None for a web address."""
    kind = {'.png': 'png', '.jpg': 'jpeg', '.jpeg': 'jpeg', '.webp': 'webp'}.get(('.' + str(path).rsplit('.', 1)[-1]).lower()) if path else None
    if not kind:
        return None
    data = (T.RESUME_DB / path).read_bytes()
    if len(data) > most * 1024:
        raise ValueError(f'{path} is over {most} KB: make it smaller')
    return f'data:image/{kind};base64,{base64.b64encode(data).decode()}'


def score(d):
    if d.get('gpa'):
        return ' · '.join(x for x in (f'GPA {d["gpa"]["value"]}/{d["gpa"]["scale"]}', d.get('honours_band')) if x)
    return str(d['score']) if d.get('score') else None


def month(v):
    return v if v == 'present' else m.group() if (m := MONTH.match(str(v or ''))) else None


def words(slug):
    return slug.replace('-', ' ')[:1].upper() + slug.replace('-', ' ')[1:]


def build():
    db = sot.load_all()
    me, page = db['profile'], db['profile'].get('page') or {}
    if not me.get('name'):
        raise ValueError('fill in resume-db/profile.yaml first')
    orgs = {o['id']: o for o in db['orgs']}
    names = sot.load('skills.yaml').get('names') or {}
    labels = {s['id']: s['label'] for s in db['sections'] if s.get('label')}
    featured = page.get('featured') or []
    grades, contact = page.get('show_grades'), (me.get('contact') or {}) if page.get('show_contact') else {}
    degrees = [d for d in db['education'] if d.get('show_on_resume', True) or page.get('show_earlier_schools')]
    school = orgs.get(degrees[0].get('institution')) if degrees else None
    visible = [e for e in db['entries'] if e['resume'].get('tier') != 'hidden']
    master = next((p for p in db['profiles'] if sot.is_master(p)), {})
    order = [sot.item_id(i) for s in master.get('sections') or [] for i in s.get('entries') or []]

    entries, used, images = [], {}, {}

    def keep(file):
        if file and file not in images and (data := picture(file)):
            images[file] = data

    for e in visible:
        r, org = e['resume'], orgs.get(e.get('org'))
        part = PART.get(e['type'], 'work')
        private = r.get('disclosure') == 'nda-general'
        skills = [] if private else list(e.get('skills') or [])
        if part == 'work':
            for s in skills:
                used[s] = used.get(s, 0) + 1
        file = e.get('logo') or (org or {}).get('logo')
        keep(file)
        logo = None if file in images else domain({'url': e['logo']}) if e.get('logo') else domain(org) or (domain(school) if e.get('modules') and not org else None)
        role = str(r.get('subheading') or (e.get('role') if e['type'] != 'project' else '') or '').split(' | ')[0]
        card = e.get('card') or {}
        base = dict(type=e['type'], org=org['name'] if org else None, domain=logo, image=file if file in images else None, start=month(e.get('start')), end=month(e.get('end')), main=r.get('tier') in ('core', 'depth'),
                    rank=order.index(e['id']) if e['id'] in order else 999)
        award = re.match(r'(.+?): (.+?)(?: \(([^()]*)\))?$', r.get('award_line') or '')
        if part != 'recognition':
            entries.append(dict(base, id=e['id'], part=part, title=card.get('title') or r.get('heading') or e['title'], line=card.get('line'), role=role or None, skills=skills,
                                points=[b['text'] for b in e.get('bullets') or [] if b['status'] not in ('draft', *sot.OFF)],
                                groups=[s for s in r.get('sections') or [] if s in labels], link=None if private else r.get('link'), team=e.get('team_size'),
                                featured=featured.index(e['id']) + 1 if e['id'] in featured else None))
        if part == 'recognition' or award:
            entries.append(dict(base, id=e['id'] + '#award', part='recognition', title=award[1] if award else r.get('heading') or e['title'], role=award[2] if award else None,
                                skills=[], points=[], groups=[], link=None, team=None, featured=None))
    entries.sort(key=lambda e: str(e['start']), reverse=True)

    for d in degrees:
        keep((orgs.get(d.get('institution')) or {}).get('logo'))

    out = dict(
        name=me.get('name'), photo=picture(page.get('photo'), 200), images=images, email=contact.get('email'), phone=contact.get('phone'), headline=page.get('headline') or ', '.join(x for x in (degrees and degrees[0].get('major'), school and school['name']) if x) or None,
        location=me.get('location'), focus=page.get('focus') or [], links={k: v for k, v in (me.get('links') or {}).items() if v and k in ('linkedin', 'github', 'website')},
        languages=[dict(name=x['name'], level=x.get('level')) for x in me.get('languages') or [] if x.get('show', True)],
        education=[dict(school=(orgs.get(d.get('institution')) or {}).get('name') or d.get('institution'), domain=domain(orgs.get(d.get('institution'))),
                        image=next((f for f in [(orgs.get(d.get('institution')) or {}).get('logo')] if f in images), None),
                        degree=' in '.join(x for x in (d.get('degree'), d.get('major')) if x), start=month(d.get('start')), end=month(d.get('end')), expected=bool(d.get('expected')),
                        score=score(d) if grades else None,
                        details=[dict(label=x['label'], items=x['items']) for x in d.get('details') or []]) for d in degrees],
        courses=[dict(term=c.get('name') or c.get('term'), modules=[dict(name=m['name'], grade=str(m['grade']) if grades and m.get('grade') else None) for m in c.get('modules') or []]) for c in sorted(db['courses'], key=lambda c: str(c.get('start')))],
        groups=[dict(id=k, label=v) for k, v in labels.items()], entries=entries,
        skills=[dict(label=names.get(c) or words(c), items=[dict(id=s, name=names.get(s) or words(s)) for s in sorted((s for s in v or [] if s in used), key=lambda s: -used[s])])
                for c, v in db['skills'].items() if set(v or []) & set(used)])
    text = json.dumps(out, ensure_ascii=False)
    if any(re.search(rf'(?<!\w){re.escape(str(w))}(?!\w)', text, re.I) for w in me.get('never_print') or []):
        raise ValueError('the profile page would contain a never_print word')
    return out
