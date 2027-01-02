#!/usr/bin/env python3
"""Use the owner's own Word resume as the template, so generated resumes look like theirs.

  python3 tools/word_template.py inspect <resume.docx>     show how the resume is built, block by block

A block is a paragraph or table. Each block's text is split into numbered pieces wherever the formatting changes or a tab
or table cell comes between. style.yaml says which block is the model for each kind of line, and what goes into which piece.
build_docx.py then copies those blocks, so fonts, sizes, colours, spacing, bullets and lines stay exactly as in the original.
"""
import pathlib, posixpath, re, sys, zipfile
from xml.dom import minidom

REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PKG_REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
BULLET = re.compile(r'^\s*[•●▪■◦‣∙·*➢–-]\s+')
AFTER_TABS = {'suppressAutoHyphens', 'kinsoku', 'wordWrap', 'overflowPunct', 'topLinePunct', 'autoSpaceDE', 'autoSpaceDN', 'bidi',
              'adjustRightInd', 'snapToGrid', 'spacing', 'ind', 'contextualSpacing', 'mirrorIndents', 'suppressOverlap', 'jc',
              'textDirection', 'textAlignment', 'textboxTightWrap', 'outlineLvl', 'divId', 'cnfStyle', 'rPr', 'sectPr', 'pPrChange'}
SKIP = {'w:del', 'w:moveFrom', 'mc:AlternateContent', 'w:drawing', 'w:pict', 'w:object', 'w:instrText'}  # not ordinary text


def kids(node, *names):
    return [c for c in node.childNodes if c.nodeType == c.ELEMENT_NODE and (not names or c.tagName in names)] if node else []


def kid(node, name):
    return next(iter(kids(node, name)), None)


def val(node, name, attr='w:val'):
    k = kid(node, name)
    return k.getAttribute(attr) if k else ''


class Template:
    def __init__(self, path):
        path = pathlib.Path(path)
        if path.suffix.lower() != '.docx' or not path.exists():
            sys.exit(f'{path}: need an existing .docx (open other formats in Word and save as .docx first)')
        with zipfile.ZipFile(path) as z:
            self.files = {i.filename: z.read(i) for i in z.infolist() if not i.is_dir()}
        rels = minidom.parseString(self.files['_rels/.rels'])
        self.main = next(r.getAttribute('Target').lstrip('/') for r in rels.getElementsByTagName('Relationship') if r.getAttribute('Type').endswith('/officeDocument'))
        self.dom = minidom.parseString(self.files[self.main])
        self.body = self.dom.getElementsByTagName('w:body')[0]
        self.sect = kid(self.body, 'w:sectPr')
        self.blocks = self._flatten(self.body)
        st = self.files.get(posixpath.join(posixpath.dirname(self.main), 'styles.xml'))
        self.links = {}  # url -> relationship id, for hyperlinks added to the text
        self.styles = {s.getAttribute('w:styleId'): s for s in minidom.parseString(st).getElementsByTagName('w:style')} if st else {}

    def _flatten(self, node):
        out = []
        for c in kids(node):
            if c.tagName in ('w:p', 'w:tbl'):
                out.append(c)
            elif c.tagName == 'w:sdt':  # content control: use what is inside it
                out += self._flatten(kid(c, 'w:sdtContent'))
        return out

    def block(self, n, what):
        if not isinstance(n, int) or not 0 <= n < len(self.blocks):
            sys.exit(f'style.yaml template: {what} points to block {n}, but blocks go from 0 to {len(self.blocks) - 1}')
        return self.blocks[n]

    # ---- reading

    def tokens(self, p):
        """Paragraph -> [('text', rPr, text) | ('tab', rPr, None) | ('br', rPr, None)]"""
        out = []

        def walk(node):
            for c in kids(node):
                if c.tagName in SKIP or c.tagName == 'w:pPr':
                    continue
                if c.tagName != 'w:r':
                    walk(c)
                    continue
                rpr = kid(c, 'w:rPr')
                for x in kids(c):
                    if x.tagName == 'w:t':
                        out.append(('text', rpr, ''.join(t.data for t in x.childNodes)))
                    elif x.tagName in ('w:tab', 'w:ptab'):
                        out.append(('tab', rpr, None))
                    elif x.tagName in ('w:br', 'w:cr'):
                        out.append(('br', rpr, None))
                    elif x.tagName == 'w:noBreakHyphen':
                        out.append(('text', rpr, '-'))
        walk(p)
        return out

    @staticmethod
    def look(rpr):
        """What makes two runs look different."""
        return ''.join(sorted(c.toxml() for c in kids(rpr) if c.tagName not in ('w:lang', 'w:noProof', 'w:rStyle', 'w:webHidden')))

    def pieces(self, p):
        """Merge neighbouring runs that look the same. Blank runs join the piece before them."""
        out = []
        for kind, rpr, text in self.tokens(p):
            if kind == 'text' and out and out[-1][0] == 'text' and (not text.strip() or not out[-1][2].strip() or self.look(rpr) == self.look(out[-1][1])):
                prev = out[-1]
                out[-1] = ('text', prev[1] if prev[2].strip() else rpr, prev[2] + text)
            elif kind != 'text' or text:
                out.append((kind, rpr, text))
        return out

    def paragraphs(self, block):
        return [block] if block.tagName == 'w:p' else list(block.getElementsByTagName('w:p'))

    def style_tabs(self, p):
        """Tab stops set by the paragraph's style chain: {position: kind}"""
        out, sid, seen = {}, val(kid(p, 'w:pPr'), 'w:pStyle'), set()
        while sid in self.styles and sid not in seen:
            seen.add(sid)
            for t in kids(kid(kid(self.styles[sid], 'w:pPr'), 'w:tabs'), 'w:tab'):
                out.setdefault(t.getAttribute('w:pos'), t.getAttribute('w:val'))
            sid = val(self.styles[sid], 'w:basedOn')
        return out

    # ---- writing

    def el(self, name, **attrs):
        e = self.dom.createElement(name)
        for k, v in attrs.items():
            e.setAttribute('w:' + k, str(v))
        return e

    def run(self, rpr, text=None, bold=None, what='w:t'):
        r = self.el('w:r')
        rpr = rpr.cloneNode(True) if rpr else self.el('w:rPr')
        for c in kids(rpr, 'w:rPrChange', *(['w:b', 'w:bCs'] if bold is not None else [])):
            rpr.removeChild(c)
        if bold is not None:
            first = next((c for c in kids(rpr) if c.tagName not in ('w:rStyle', 'w:rFonts')), None)
            for name in ('w:b', 'w:bCs'):  # written both ways, so a bold paragraph style can't leak in
                rpr.insertBefore(self.el(name) if bold else self.el(name, val=0), first)
        r.appendChild(rpr)
        x = self.el(what)
        if text is not None:
            x.setAttribute('xml:space', 'preserve')
            x.appendChild(self.dom.createTextNode(text))
        r.appendChild(x)
        return r

    def hyperlink(self, rpr, text, url):
        """A run wrapped in a link. It uses the document's Hyperlink style if there is one."""
        r = self.run(rpr, text)
        if 'Hyperlink' in self.styles:
            props = kid(r, 'w:rPr')
            for c in kids(props, 'w:rStyle', 'w:color', 'w:u'):
                props.removeChild(c)
            props.insertBefore(self.el('w:rStyle', val='Hyperlink'), props.firstChild)
        h = self.el('w:hyperlink', history=1)
        h.setAttribute('xmlns:r', REL)
        h.setAttribute('r:id', self.links.setdefault(url, f'linkTitle{len(self.links) + 1}'))
        h.appendChild(r)
        return h

    def save_links(self):
        folder, name = posixpath.split(self.main)
        path = posixpath.join(folder, '_rels', name + '.rels')
        dom = minidom.parseString(self.files.get(path, f'<Relationships xmlns="{PKG_REL}"/>'.encode()))
        for url, rid in self.links.items():
            e = dom.createElement('Relationship')
            for k, v in (('Id', rid), ('Type', REL + '/hyperlink'), ('Target', url), ('TargetMode', 'External')):
                e.setAttribute(k, v)
            dom.documentElement.appendChild(e)
        self.files[path] = dom.toxml(encoding='UTF-8')

    def empty_copy(self, p):
        """Same paragraph formatting, no content."""
        q = self.el('w:p')
        ppr = kid(p, 'w:pPr')
        if ppr:
            ppr = ppr.cloneNode(True)
            for c in kids(ppr, 'w:sectPr', 'w:pPrChange'):
                ppr.removeChild(c)
            q.appendChild(ppr)
        return q

    def text_width(self):
        size, mar = kid(self.sect, 'w:pgSz'), kid(self.sect, 'w:pgMar')
        n = lambda e, a, d: int(float(e.getAttribute(a) or d)) if e else d
        return n(size, 'w:w', 12240) - n(mar, 'w:left', 1440) - n(mar, 'w:right', 1440) - n(mar, 'w:gutter', 0)

    def right_tab(self, src, q):
        """One right tab stop at the text margin, replacing any others."""
        ppr = kid(q, 'w:pPr')
        if not ppr:
            ppr = self.el('w:pPr')
            q.insertBefore(ppr, q.firstChild)
        for c in kids(ppr, 'w:tabs'):
            ppr.removeChild(c)
        tabs, end = self.el('w:tabs'), str(self.text_width())
        for pos in sorted((x for x in self.style_tabs(src) if x != end), key=float):
            tabs.appendChild(self.el('w:tab', val='clear', pos=pos))
        tabs.appendChild(self.el('w:tab', val='right', pos=end))
        ppr.insertBefore(tabs, next((c for c in kids(ppr) if c.tagName[2:] in AFTER_TABS), None))

    def fill_line(self, n, fill, what, links=None):
        """Copy block n with new text in its pieces: {piece number: text}. Other pieces are dropped. links = {piece number: url}."""
        src, count = self.block(n, what), 0
        out = src.cloneNode(True) if src.tagName == 'w:tbl' else None
        targets = self.paragraphs(out) if out else [None]
        for p, target in zip(self.paragraphs(src), targets):
            q, ps = self.empty_copy(p), self.pieces(p)
            line, tabs = [], sum(k == 'tab' for k, _, _ in ps)
            for kind, rpr, text in ps:
                if kind == 'text':
                    if fill.get(count):
                        line.append(('link' if (links or {}).get(count) else 'text', rpr, (fill[count], links[count]) if (links or {}).get(count) else fill[count]))
                    count += 1
                else:
                    line.append((kind, rpr, None))
            while line and line[-1][0] not in ('text', 'link'):
                line.pop()
            # A row of tabs, or a tab with no right-aligned stop, only lined up for the original text.
            stops = {**self.style_tabs(p), **{t.getAttribute('w:pos'): t.getAttribute('w:val') for t in kids(kid(kid(p, 'w:pPr'), 'w:tabs'), 'w:tab')}}
            if not target and tabs and any(k == 'tab' for k, _, _ in line) and (tabs > 1 or not {'right', 'end'} & set(stops.values())):
                last = max(i for i, t in enumerate(line) if t[0] == 'tab')
                line = [t for i, t in enumerate(line) if t[0] != 'tab' or i == last]
                self.right_tab(p, q)
            for kind, rpr, text in line:
                q.appendChild(self.run(rpr, text) if kind == 'text' else self.hyperlink(rpr, *text) if kind == 'link' else self.run(rpr, what='w:' + kind))
            if target:
                target.parentNode.replaceChild(q, target)
            else:
                out = q
        bad = [k for k, v in fill.items() if v and k >= count]
        if bad:
            sys.exit(f'style.yaml template: {what} uses piece {bad[0]} of block {n}, which has pieces 0 to {count - 1}')
        return out

    def fill_runs(self, spec, runs, what):
        """Copy a block and put [(text, bold)] into one piece. Earlier pieces (a typed bullet, say) are kept; later ones are dropped."""
        n, piece = (spec['block'], spec.get('piece', 0)) if isinstance(spec, dict) else (spec, 0)
        src, count = self.block(n, what), 0
        out = src.cloneNode(True) if src.tagName == 'w:tbl' else None
        targets, done = self.paragraphs(out) if out else [None], False
        for p, target in zip(self.paragraphs(src), targets):
            q = self.empty_copy(p)
            for kind, rpr, text in self.pieces(p):
                if done:
                    break
                if kind != 'text':
                    q.appendChild(self.run(rpr, what='w:' + kind))
                    continue
                if count == piece:
                    mark = BULLET.match(text)
                    if mark and not kid(kid(p, 'w:pPr'), 'w:numPr'):
                        q.appendChild(self.run(rpr, mark[0]))
                    for t, bold in runs:
                        q.appendChild(self.run(rpr, t, bold))
                    done = True
                else:
                    q.appendChild(self.run(rpr, text))
                count += 1
            if target:
                target.parentNode.replaceChild(q, target)
            else:
                out = q
        if not done:
            sys.exit(f'style.yaml template: {what} uses piece {piece} of block {n}, which has {count} pieces')
        return out

    def save(self, blocks, dest):
        while self.body.firstChild:
            self.body.removeChild(self.body.firstChild)
        if blocks and blocks[-1].tagName == 'w:tbl' or not blocks:
            blocks.append(self.el('w:p'))  # Word needs a paragraph after a final table
        for b in blocks + ([self.sect] if self.sect else []):
            self.body.appendChild(b)
        self.files[self.main] = self.dom.toxml(encoding='UTF-8')
        if self.links:
            self.save_links()
        with zipfile.ZipFile(dest, 'w', zipfile.ZIP_DEFLATED) as z:
            for name in sorted(self.files, key=lambda n: n != '[Content_Types].xml'):
                z.writestr(name, self.files[name])


def title_case(s):
    """'MACHINE LEARNING AND AI PROJECTS' -> 'Machine Learning and AI Projects'"""
    return ' '.join(w if w in ('AI', 'ML', 'IT', 'UX', 'UI') else w.lower() if i and w in ('AND', 'OF', 'IN', 'THE', 'FOR') else w.capitalize()
                    for i, w in enumerate(s.split(' ')))


def fill_pattern(pattern, fields, what):
    """'{role}, {location}' -> 'Intern, Paris'. Text next to an empty field is left out, so no stray commas. Returns (text, has a field)."""
    parts = re.split(r'\{(\w+)\}', str(pattern))  # literal, field, literal, field, ..., literal
    for f in parts[1::2]:
        if f not in fields:
            sys.exit(f'style.yaml template: {what} uses unknown field {{{f}}}; use {", ".join(fields)}')
    if len(parts) == 1:
        return parts[0], False
    out = ''
    for lit, f in zip(parts[0::2], parts[1::2]):
        if fields[f]:
            out += (lit if out or lit is parts[0] else '') + fields[f]
    return out + (parts[-1] if out and fields[parts[-2]] else ''), bool(out)


def build(path, cfg, blocks, name, dest):
    """Fill the template with layout blocks from sot.py."""
    t = Template(path)
    for k in ('header', 'entry_lines', 'bullet'):
        if cfg.get(k) in (None, []):
            sys.exit(f'style.yaml template: {k} is not set. Run: python3 tools/word_template.py inspect {path}')
    head = cfg.get('head')
    out = []
    if head:
        t.block(head[1], 'head')
        out = [b.cloneNode(True) for b in t.blocks[head[0]:head[1] + 1]]
        text = ''.join(x[2] for b in out for p in t.paragraphs(b) for x in t.tokens(p) if x[0] == 'text')
        if re.sub(r'\W', '', name).lower() not in re.sub(r'\W', '', text).lower():
            print(f'CHECK: "{name}" from profile.yaml is not in the template\'s name block ("{text[:60]}")')
    case = {'upper': str.upper, 'title': title_case, None: lambda s: s}.get(cfg.get('header_case'))
    if not case:
        sys.exit('style.yaml template: header_case must be upper, title or null')
    for i, b in enumerate(blocks):
        kind = b[0]
        if kind == 'header':
            n, piece = (cfg['header']['block'], cfg['header'].get('piece', 0)) if isinstance(cfg['header'], dict) else (cfg['header'], 0)
            out.append(t.fill_line(n, {piece: case(b[1])}, 'header'))
        elif kind == 'entry':
            for n, line in enumerate(cfg['entry_lines']):
                what = f'entry_lines[{n}]'
                got = {int(k): fill_pattern(v, b[1], what) for k, v in line['pieces'].items()}
                if any(has for _, has in got.values()):  # skip a line whose fields are all empty
                    links = {int(k): b[1].get('link') for k, v in line['pieces'].items() if '{heading}' in str(v)}
                    out.append(t.fill_line(line['block'], {k: text for k, (text, _) in got.items()}, what, links))
        elif kind in ('bullet', 'label', 'para'):
            spec = {'bullet': None, 'label': cfg.get('label_line'), 'para': cfg.get('detail_line')}[kind]
            out.append(t.fill_runs(cfg['bullet'] if spec is None else spec, b[1], kind))
        elif kind == 'blank':
            last = i + 1 == len(blocks) or blocks[i + 1][0] == 'header'
            gap = cfg.get('gap_after_section' if last else 'gap_after_entry')
            if gap is not None and i + 1 < len(blocks):
                out.append(t.empty_copy(t.block(gap, 'gap')))
    t.save(out, dest)


def inspect(path):
    t = Template(path)
    halves = lambda s: f'{int(float(s)) / 2:g}pt' if s else ''
    size, mar = kid(t.sect, 'w:pgSz'), kid(t.sect, 'w:pgMar')
    inch = lambda e, a: f'{int(float(e.getAttribute(a) or 0)) / 1440:.2f}' if e else '?'
    print(f'page {inch(size, "w:w")} x {inch(size, "w:h")} in; margins ' + ', '.join(f'{s} {inch(mar, "w:" + s)}' for s in ('top', 'right', 'bottom', 'left')))
    for name, data in t.files.items():
        if re.search(r'word/(header|footer)\d*\.xml$', name):
            text = ''.join(x.firstChild.data for x in minidom.parseString(data).getElementsByTagName('w:t') if x.firstChild).strip()
            if text:
                print(f'{name}: {text[:100]!r} (kept as it is)')
    for n, b in enumerate(t.blocks):
        rows = kids(b, 'w:tr')
        info = [f'TABLE {len(rows)}x{max(len(kids(r, "w:tc")) for r in rows)}'] if rows else []
        ppr = kid(b, 'w:pPr')
        if not rows:
            info += [x for x in (val(ppr, 'w:pStyle'), val(ppr, 'w:jc'), 'list' if kid(ppr, 'w:numPr') else '', 'line' if kid(ppr, 'w:pBdr') else '') if x and x not in ('left', 'both')]
        if any(b.getElementsByTagName(x) for x in ('w:txbxContent', 'w:drawing', 'w:pict')):
            info.append('TEXT BOX OR PICTURE: not readable here')
        count, bits = 0, []
        for c, p in enumerate(t.paragraphs(b)):
            if c:
                bits.append('||')
            for kind, rpr, text in t.pieces(p):
                if kind != 'text':
                    bits.append(f'<{kind}>')
                    continue
                look = [w for w, k in (('bold', 'w:b'), ('italic', 'w:i')) if kid(rpr, k) and val(rpr, k) not in ('0', 'false')] + [halves(val(rpr, 'w:sz'))]
                look = ' '.join(x for x in look if x)
                bits.append(f'{count}:{text if len(text) < 60 else text[:57] + "..."!r}' + (f' ({look})' if look else ''))
                count += 1
        print(f'[{n}] ' + (f'<{", ".join(info)}> ' if info else '') + (' '.join(bits) or '(empty)'))
    if kids(kid(t.sect, 'w:cols')) or (val(t.sect, 'w:cols', 'w:num') or '1') != '1':
        print('NOTE: this page has more than one column')


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) != 3 or sys.argv[1] != 'inspect':
        sys.exit(__doc__)
    inspect(pathlib.Path(sys.argv[2]).expanduser())
