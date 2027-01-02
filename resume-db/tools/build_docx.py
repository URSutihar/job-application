#!/usr/bin/env python3
"""Render a resume profile to a Word file.

  python3 tools/build_docx.py <profile> <output.docx> [--db folder]
  e.g. python3 tools/build_docx.py master ../Master_Resume.docx

A cover letter works the same way, from a text file (an empty line starts a new paragraph):
  python3 tools/build_docx.py --letter <letter.md> <output.docx>

The content comes from the database. The look comes from style.yaml: the owner's own Word resume if template.file is set
(see word_template.py), otherwise a plain built-in layout.
"""
import pathlib, re, sys, zipfile
from xml.sax.saxutils import escape, quoteattr

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import sot, word_template  # noqa: E402

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
R = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
PAGES = {'letter': (12240, 15840), 'a4': (11906, 16838)}  # twips
XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'


def run(text, bold=False, pt=None):
    size = f'<w:sz w:val="{round(pt * 2)}"/><w:szCs w:val="{round(pt * 2)}"/>' if pt else ''
    return f'<w:r><w:rPr>{"<w:b/><w:bCs/>" if bold else ""}{size}</w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def para(content='', ppr=''):
    return f'<w:p><w:pPr>{ppr}</w:pPr>{content}</w:p>'


def letter_blocks(db, path):
    """Plain text -> paragraphs under the same name and contact lines as the resume. Single line breaks start a new line (address, sign-off)."""
    text = pathlib.Path(path).expanduser().read_text(encoding='utf-8')
    out = []
    for p in re.split(r'\n\s*\n', text.strip()):
        out += [('para', [(line.strip(), False)]) for line in p.splitlines()] + [('blank',)]
    sot.guard(db, out)
    return out[:-1]


def build(db, blocks, dest):
    st = db['style']
    dest = pathlib.Path(dest).expanduser().resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    tpl = st.get('template') or {}
    if tpl.get('file'):
        file = sot.expand(tpl['file'])
        if file.resolve() == dest:
            sys.exit('the output would overwrite the template; choose another name')
        word_template.build(file, tpl, blocks, db['profile']['name'], dest)
        return print(f'wrote {dest}')
    if st['page'] not in PAGES:
        sys.exit(f'style.yaml: page must be one of {", ".join(PAGES)}')
    width, height = PAGES[st['page']]
    m = {k: round(v * 1440) for k, v in st['margins_in'].items()}
    right = width - m['left'] - m['right']
    rule = '<w:pBdr><w:bottom w:val="single" w:sz="12" w:space="1" w:color="auto"/></w:pBdr>'
    bullet = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>'
    runs = lambda rs: ''.join(run(t, b) for t, b in rs)

    links, contact = [], []
    for text, url in sot.contact_items(db):
        if url:
            links.append(url)
            contact.append(f'<w:hyperlink r:id="link{len(links)}">{run(text)}</w:hyperlink>')
        else:
            contact.append(run(text))
    body = [para(run(db['profile']['name'], True, st['name_pt']), '<w:jc w:val="center"/>'),
            para(run('  |  ').join(contact), '<w:jc w:val="center"/>'), para()]
    for b in blocks:
        kind = b[0]
        if kind == 'header':
            body.append(para(run(b[1], True), '<w:keepNext/>' + rule))
        elif kind == 'entry':
            title = run(b[1]['heading'], True)
            if b[1].get('link'):
                links.append(b[1]['link'])
                title = f'<w:hyperlink r:id="link{len(links)}">{title}</w:hyperlink>'
            body.append(para(title + '<w:r><w:tab/></w:r>' + run(b[1]['dates'], True), f'<w:keepNext/><w:tabs><w:tab w:val="right" w:pos="{right}"/></w:tabs>'))
            if b[1]['role']:
                body.append(para(run(b[1]['role'], True), '<w:keepNext/>'))
        elif kind == 'para':
            body.append(para(runs(b[1])))
        elif kind in ('bullet', 'label'):
            body.append(para(runs(b[1]), bullet))
        else:
            body.append(para())
    sect = (f'<w:sectPr><w:pgSz w:w="{width}" w:h="{height}"/><w:pgMar w:top="{m["top"]}" w:right="{m["right"]}" w:bottom="{m["bottom"]}" '
            f'w:left="{m["left"]}" w:header="360" w:footer="360" w:gutter="0"/></w:sectPr>')
    font, sz = quoteattr(st['font']), round(st['body_pt'] * 2)
    parts = {
        '[Content_Types].xml': XML + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
            + ''.join(f'<Override PartName="/{p}" ContentType="application/vnd.openxmlformats-{t}+xml"/>' for p, t in (
                ('word/document.xml', 'officedocument.wordprocessingml.document.main'), ('word/styles.xml', 'officedocument.wordprocessingml.styles'),
                ('word/numbering.xml', 'officedocument.wordprocessingml.numbering'), ('docProps/core.xml', 'package.core-properties'))) + '</Types>',
        '_rels/.rels': XML + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'<Relationship Id="rId1" Type="{REL}/officeDocument" Target="word/document.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>',
        'docProps/core.xml': XML + '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            f'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>{escape(db["profile"]["name"])} - Resume</dc:title>'
            f'<dc:creator>{escape(db["profile"]["name"])}</dc:creator></cp:coreProperties>',
        'word/_rels/document.xml.rels': XML + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'<Relationship Id="rId1" Type="{REL}/styles" Target="styles.xml"/><Relationship Id="rId2" Type="{REL}/numbering" Target="numbering.xml"/>'
            + ''.join(f'<Relationship Id="link{i}" Type="{REL}/hyperlink" Target={quoteattr(u)} TargetMode="External"/>' for i, u in enumerate(links, 1)) + '</Relationships>',
        'word/styles.xml': XML + f'<w:styles {W}><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii={font} w:hAnsi={font} w:cs={font} w:eastAsia={font}/>'
            f'<w:sz w:val="{sz}"/><w:szCs w:val="{sz}"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
            '</w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>',
        'word/numbering.xml': XML + f'<w:numbering {W}><w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="singleLevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/>'
            '<w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="360" w:hanging="260"/></w:pPr></w:lvl></w:abstractNum>'
            '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>',
        'word/document.xml': XML + f'<w:document {W} {R}><w:body>{"".join(body)}{sect}</w:body></w:document>',
    }
    with zipfile.ZipFile(dest, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)
    print(f'wrote {dest}')


if __name__ == '__main__':
    sot.utf8_output()
    args = sot.parse_args(sys.argv[1:])
    letter = '--letter' in args
    args = [a for a in args if a != '--letter']
    if len(args) != 2 or not args[1].endswith('.docx'):
        sys.exit(__doc__)
    db = sot.checked(sot.load_all())
    build(db, letter_blocks(db, args[0]) if letter else sot.layout(db, args[0]), args[1])
    if not letter and sot.unapproved(db, args[0]):
        print('no approved bullet yet for: ' + ', '.join(sot.unapproved(db, args[0])))
