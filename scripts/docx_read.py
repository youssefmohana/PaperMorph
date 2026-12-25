"""Read a Word paper (.docx/.dotx) into the shared paper structure."""
import io
import re
import zipfile
from collections import Counter
from pathlib import Path

from lxml import etree

from common import A, M, MC, R, W, drop_prefix, merge_runs, plain, strip_inl, text_run, unique_labels
from mathconv import omml_to_latex

CAPTION = re.compile(r'^\s*(Fig(?:ure|\.)?|Table|TABLE|FIGURE|FIG\.?)\s*\.?\s*([A-Z]?\d+|[IVXLC]+)\s*(?:[.:\u2013\u2014|-]\s*|\s{2,}|$)')
BULLET = re.compile(r'^\s*[•●▪◦‣·–-]\s*[\t ]\s*|^\s*[•●▪◦‣]\s*')
def unbox(inl):
    """Text boxes that cannot become a block of their own: their text stays in the line."""
    return [x for r in inl for x in ([{'t': 'br'}, *unbox(r['inl'])] if r['t'] == 'box' else [r])]


HEAD_NUM = re.compile(r'^\s*(\d+(?:\.\d+)*[.)]?|[A-Z](?:\.\d+)+[.)]?|[IVX]{2,}[.)]?|[A-Z][.)]|(?:Appendix|APPENDIX) [A-Z][.:]?)\s+(?=\S)')
ROLES = [('title', r'^(paper ?)?title$|article ?title|papertitle|^Titre'), ('subtitle', r'subtitle'), ('author', r'author|affiliation|address|e-?mail|correspond'),
         ('abstract', r'abstract|résumé'), ('keywords', r'key ?words|index ?terms|keywords'), ('tabletitle', r'table ?(title|head|caption)'), ('tablenote', r'table ?(note|foot)'),
         ('caption', r'caption|figure ?(title|legend)'), ('reference', r'^references?$|bibliograph|reference ?(item|list|text)|bibitem'), ('code', r'code|listing|verbatim|preformatted'), ('quote', r'quot')]
REF_HEAD = re.compile(r'^\s*(?:[\dIVX]+\.?\s+)?(references|bibliography|literature cited|works cited|references and notes)\s*:?\s*$', re.I)


class DocxReader:
    def __init__(self, path, media_dir):
        self.zip = zipfile.ZipFile(io.BytesIO(Path(path).read_bytes()))  # in memory, so the author's file is never locked
        self.media = Path(media_dir)
        self.names = set(self.zip.namelist())
        self.doc = self.xml('word/document.xml')
        self.rels = self.relations('word/_rels/document.xml.rels')
        self.styles = self.read_styles()
        self.numbering = self.read_numbering()
        self.notes = {k: self.read_notes(k) for k in ('footnote', 'endnote')}
        self.report, self.counts, self.csl = [], Counter(), {}

    # ---- package parts
    def xml(self, name):
        parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)
        return etree.fromstring(self.zip.read(name), parser) if name in self.names else None

    def relations(self, name):
        root = self.xml(name)
        return {} if root is None else {r.get('Id'): r.get('Target') for r in root}

    def read_styles(self):
        root = self.xml('word/styles.xml')
        out = {}
        for s in root.iter(W + 'style') if root is not None else []:
            name, base, lvl = s.find(W + 'name'), s.find(W + 'basedOn'), s.find(f'{W}pPr/{W}outlineLvl')
            out[s.get(W + 'styleId')] = {'name': name.get(W + 'val') if name is not None else '', 'base': base.get(W + 'val') if base is not None else None,
                                         'level': int(lvl.get(W + 'val')) if lvl is not None else None, 'numPr': s.find(f'{W}pPr/{W}numPr'), 'rPr': s.find(W + 'rPr')}
        return out

    def chain(self, sid):
        seen = set()
        while sid in self.styles and sid not in seen:
            seen.add(sid)
            yield self.styles[sid]
            sid = self.styles[sid]['base']

    def read_numbering(self):
        root = self.xml('word/numbering.xml')
        if root is None:
            return {}
        fmt = {}
        for a in root.findall(W + 'abstractNum'):
            fmt[a.get(W + 'abstractNumId')] = {l.get(W + 'ilvl'): (l.find(W + 'numFmt').get(W + 'val') if l.find(W + 'numFmt') is not None else 'decimal') for l in a.findall(W + 'lvl')}
        return {n.get(W + 'numId'): fmt.get(n.find(W + 'abstractNumId').get(W + 'val'), {}) for n in root.findall(W + 'num')}

    def read_notes(self, kind):
        root = self.xml(f'word/{kind}s.xml')
        return {} if root is None else {n.get(W + 'id'): n for n in root if n.get(W + 'type') is None}

    # ---- paragraph properties
    def style_name(self, p):
        s = p.find(f'{W}pPr/{W}pStyle')
        sid = s.get(W + 'val') if s is not None else None
        return (self.styles.get(sid, {}).get('name') or sid or 'Normal'), sid

    def role(self, p):
        name, sid = self.style_name(p)
        for style in [name] + [s['name'] for s in self.chain(sid)]:
            for role, pattern in ROLES:
                if re.search(pattern, style, re.I):
                    return role
        return None

    def heading_level(self, p):
        name, sid = self.style_name(p)
        own = p.find(f'{W}pPr/{W}outlineLvl')
        if own is not None and int(own.get(W + 'val')) < 9:
            return int(own.get(W + 'val')) + 1
        for s in self.chain(sid):
            m = re.match(r'heading\s*(\d)', s['name'], re.I)
            if m:
                return int(m[1])
            if s['level'] is not None and s['level'] < 9:
                return s['level'] + 1
        return None

    def list_kind(self, p):
        num = p.find(f'{W}pPr/{W}numPr')
        if num is None:
            num = next((s['numPr'] for s in self.chain(self.style_name(p)[1]) if s['numPr'] is not None), None)
        if num is None or num.find(W + 'numId') is None:
            return None
        nid, lvl = num.find(W + 'numId').get(W + 'val'), num.find(W + 'ilvl')
        if nid == '0':
            return None
        self.num_id = nid
        fmt = self.numbering.get(nid, {}).get(lvl.get(W + 'val') if lvl is not None else '0', 'decimal')
        return 'bullet' if fmt in ('bullet', 'none') else 'number'

    def list_level(self, p):
        lvl = p.find(f'{W}pPr/{W}numPr/{W}ilvl')
        styled = re.search(r'(\d)$', self.style_name(p)[0] or '')
        return int(lvl.get(W + 'val')) if lvl is not None else int(styled[1]) - 1 if styled else 0

    @property
    def text_width(self):
        """Width of the text (of one column) in EMU, from the last section."""
        sect = next(iter(self.doc.findall(f'{W}body/{W}sectPr')), None)
        size, edge, cols = (sect.find(W + t) if sect is not None else None for t in ('pgSz', 'pgMar', 'cols'))
        if size is None or edge is None:
            return 5_760_000
        n = int(cols.get(W + 'num') or 1) if cols is not None else 1
        full = int(size.get(W + 'w')) - int(float(edge.get(W + 'left'))) - int(float(edge.get(W + 'right')))
        return max(1, (full - (n - 1) * 360) // n) * 635

    # ---- inline content
    def flags(self, r):
        pr = r.find(W + 'rPr')
        if pr is None:
            return {}
        style = pr.find(W + 'rStyle')
        looks = [pr] + [s['rPr'] for s in self.chain(style.get(W + 'val')) if s['rPr'] is not None] if style is not None else [pr]
        get = lambda tag: next((x for look in looks if (x := look.find(W + tag)) is not None), None)  # set on the run, or by its character style
        on = lambda tag: get(tag) is not None and get(tag).get(W + 'val') not in ('0', 'false', 'none')
        vert, font = get('vertAlign'), get('rFonts')
        face = (font.get(W + 'ascii') or '') if font is not None else ''
        rstyle = pr.find(W + 'rStyle')
        rstyle = self.styles.get(rstyle.get(W + 'val'), {}).get('name', '') if rstyle is not None else ''
        va = vert.get(W + 'val') if vert is not None else ''
        return {'b': on('b') or rstyle == 'Strong', 'i': on('i') or rstyle == 'Emphasis', 'u': on('u') and rstyle != 'Hyperlink', 'sc': on('smallCaps'), 'sup': va == 'superscript',
                'sub': va == 'subscript', 'strike': on('strike') or on('dstrike'), 'hidden': on('vanish'), 'mono': bool(re.search('courier|consol|mono', face, re.I))}

    def picture(self, node):
        rid = node.get(R + 'embed') or node.get(R + 'id') or node.get(R + 'link')
        target = self.rels.get(rid, '')
        name = 'word/' + target.lstrip('/').removeprefix('word/')
        if name not in self.names:
            self.report.append(f'picture {rid} is linked, not embedded ({target}): ask the author for the file')
            return None
        out = self.media / Path(name).name
        self.media.mkdir(parents=True, exist_ok=True)
        out.write_bytes(self.zip.read(name))
        return out.name

    def run_content(self, r, out):
        flags = self.flags(r)
        words = ''.join(t.text or '' for t in r.iter(W + 't')).strip()
        if flags.pop('hidden', False):
            if words:
                self.report.append(f'hidden text left out: "{words[:60]}"')
            return
        if flags.get('strike') and words:
            self.report.append(f'struck-through text kept as such: "{words[:60]}"')
        for c in r:
            tag = c.tag
            if tag == MC + 'AlternateContent':
                choice = c.find(MC + 'Choice')
                self.drawing(choice if choice is not None else c, out)
            elif tag == W + 't':
                out.append(text_run(c.text or '', **flags))
            elif tag == W + 'tab':
                out.append(text_run('\t', **flags))
            elif tag == W + 'noBreakHyphen':
                out.append(text_run('-', **flags))
            elif tag == W + 'sym':
                self.report.append(f"symbol-font character {c.get(W + 'font')} {c.get(W + 'char')} written as [SYM]: replace it by hand")
                out.append(text_run('[SYM]', **flags))
            elif tag in (W + 'br', W + 'cr') and c.get(W + 'type') not in ('page', 'column'):
                out.append({'t': 'br'})
            elif tag in (W + 'drawing', W + 'pict', W + 'object'):
                self.drawing(c, out)
            elif tag in (W + 'footnoteReference', W + 'endnoteReference'):
                note = self.notes['footnote' if 'footnote' in tag else 'endnote'].get(c.get(W + 'id'))
                if note is not None:
                    self.counts['footnotes'] += 1
                    parts = [strip_inl(self.inlines(p)) for p in note.iter(W + 'p')]
                    out.append({'t': 'footnote', 'inl': unbox([x for q in parts for x in q])})

    def drawing(self, node, out):
        pics = [n for n in node.iter() if n.tag == A + 'blip' or str(n.tag).endswith('}imagedata')]
        for n in pics:
            name = self.picture(n)
            if name:
                size = next((x for x in node.iter() if str(x.tag).endswith('}extent')), None)
                out.append({'t': 'image', 'src': name, **({'scale': round(min(int(size.get('cx')) / self.text_width, 1), 2)} if size is not None and len(pics) == 1 else {})})
        boxes = [p for b in node.iter(W + 'txbxContent') for p in b.iter(W + 'p')]
        for p in boxes:
            inl = strip_inl(self.inlines(p))
            if inl:
                out.append({'t': 'box', 'inl': inl, 'p': p})
        if any(str(n.tag).endswith('}OLEObject') for n in node.iter()):
            self.report.append('embedded object (often a MathType equation) kept only as its preview picture: retype it as an equation')
        elif not pics and not boxes:
            kind = 'chart' if any(str(n.tag).endswith('/chart}chart') for n in node.iter()) else 'drawing or shape'
            self.report.append(f'{kind} without an embedded picture: export it from Word as an image and add it by hand')

    def field_code(self, code):
        m = re.search(r'CSL_CITATION\s*(\{.*\})', code, re.S)
        if m:
            import json
            try:
                for item in json.loads(m[1]).get('citationItems', []):
                    data = item.get('itemData') or {}
                    self.csl[str(data.get('id') or item.get('id'))] = data
            except ValueError:
                self.report.append('a reference-manager citation field could not be read')

    def inlines(self, el):
        """Inline content of a paragraph; inside a field only the shown result is text."""
        out, stack, code = [], [], []

        def visit(node):
            for c in node:
                tag = c.tag
                if tag in (W + 'del', W + 'moveFrom', W + 'pPr', W + 'commentRangeStart'):
                    self.counts['tracked deletions'] += tag in (W + 'del', W + 'moveFrom')
                elif tag in (M + 'oMath', M + 'oMathPara'):
                    for m in ([c] if tag == M + 'oMath' else c.findall(M + 'oMath')):
                        out.append({'t': 'math', 'latex': omml_to_latex(m).strip(), 'display': tag == M + 'oMathPara'})
                elif tag == W + 'hyperlink':
                    start = len(out)
                    visit(c)
                    url = self.rels.get(c.get(R + 'id'))
                    if url:
                        inner = [dict(x) for x in out[start:] if x['t'] != 'box']
                        out[start:] = [{'t': 'link', 'url': url, 'inl': merge_runs(inner)}] + [x for x in out[start:] if x['t'] == 'box']
                elif tag == W + 'r':
                    fld, instr = c.find(W + 'fldChar'), c.findall(W + 'instrText')
                    code.extend(t.text or '' for t in instr)
                    if fld is not None:
                        kind = fld.get(W + 'fldCharType')
                        if kind == 'begin':
                            stack.append('code')
                            code.clear()
                        elif kind == 'separate' and stack:
                            stack[-1] = 'result'
                            self.field_code(''.join(code))
                        elif kind == 'end' and stack:
                            stack.pop()
                    elif not instr and 'code' not in stack:
                        self.run_content(c, out)
                elif isinstance(tag, str):
                    self.counts['tracked insertions'] += tag == W + 'ins'
                    visit(c)
        visit(el)
        return merge_runs(out)

    # ---- blocks
    def body_items(self, node):
        for c in node:
            if c.tag in (W + 'p', W + 'tbl'):
                yield c
            elif c.tag in (W + 'sdt', W + 'sdtContent', W + 'ins', W + 'customXml', W + 'smartTag'):
                yield from self.body_items(c)

    def cell(self, tc):
        parts = []
        for p in (p for p in tc.iter(W + 'p') if not any(a.tag in (W + 'txbxContent', MC + 'Fallback') for a in p.iterancestors())):
            inl = strip_inl(unbox(self.inlines(p)))
            if inl:
                parts += ([{'t': 'br'}] if parts else []) + inl
        span, merge = tc.find(f'{W}tcPr/{W}gridSpan'), tc.find(f'{W}tcPr/{W}vMerge')
        cell = {'inl': parts}
        if span is not None and int(span.get(W + 'val')) > 1:
            cell['colspan'] = int(span.get(W + 'val'))
            side = next((j.get(W + 'val') for j in tc.iter(W + 'jc')), '')
            cell['align'] = {'center': 'c', 'right': 'r', 'end': 'r'}.get(side, 'l')
        if merge is not None:
            cell['vmerge'] = 'start' if merge.get(W + 'val') == 'restart' else 'continue'
        return cell

    @staticmethod
    def skipped(tr, side):
        """Columns that a row leaves out at its start or end, as empty cells."""
        n = tr.find(f'{W}trPr/{W}{side}')
        return [{'inl': []} for _ in range(min(int(n.get(W + 'val')), 60) if n is not None else 0)]

    def table(self, tbl):
        rows = [self.skipped(tr, 'gridBefore') + [self.cell(tc) for tc in tr.iter(W + 'tc') if next(tc.iterancestors(W + 'tr')) is tr] + self.skipped(tr, 'gridAfter') for tr in tbl.iter(W + 'tr') if next(tr.iterancestors(W + 'tbl')) is tbl]
        if any(True for tc in tbl.iter(W + 'tc') for _ in tc.iter(W + 'tbl')):
            self.report.append('nested table flattened: check it')
        cells = [c for r in rows for c in r]
        images = [x for c in cells for x in c['inl'] if x['t'] == 'image']
        maths = [x for c in cells for x in c['inl'] if x['t'] == 'math']
        words = ''.join(plain([x]) for c in cells for x in c['inl'] if x['t'] not in ('math', 'image')).strip()
        if len(rows) == 1 and maths and not images and re.fullmatch(r'(?:\(?[A-Z]?\.?\d+(?:\.\d+)*[a-z]?\)?)?', words):
            return {'type': 'equation', 'latex': ' '.join(m['latex'] for m in maths), 'num': words.strip('()') or None}
        if images and not words:
            return {'type': 'figure', 'images': [x['src'] for x in images], 'caption': None, 'num': None}
        grid = [int(g.get(W + 'w') or 0) for g in tbl.findall(f'{W}tblGrid/{W}gridCol')]
        heads = sum(tr.find(f'{W}trPr/{W}tblHeader') is not None for tr in tbl.findall(W + 'tr')) or 1
        heads = max(heads, heading_rows(rows))
        out = {'type': 'table', 'rows': rows, 'widths': [round(g / (sum(grid) or 1), 3) for g in grid], 'header_rows': heads, 'caption': None, 'note': None, 'num': None}
        return {**out, 'type': 'figure', 'images': []} if images and len(words) < 40 * len(images) else out  # pictures with labels in a grid

    def paragraph(self, p):
        """Yield one or more blocks for a Word paragraph."""
        inl = self.inlines(p)
        boxes = [x for x in inl if x['t'] == 'box']
        images, scales = [x['src'] for x in inl if x['t'] == 'image'], [x.get('scale') for x in inl if x['t'] == 'image']
        inl = strip_inl([x for x in inl if x['t'] not in ('box', 'image')])
        if images:
            yield {'type': 'figure', 'images': images, 'scales': scales, 'caption': None, 'num': None}
        text = plain(inl).strip()
        if text:
            yield self.classify(p, inl, text)
        for b in boxes:
            yield self.classify(b['p'], b['inl'], plain(b['inl']))

    def classify(self, p, inl, text):
        level, role, style = self.heading_level(p), self.role(p), self.style_name(p)[0]
        base = {'style': style}
        maths = [x for x in inl if x['t'] == 'math']
        rest = ''.join(x['s'] for x in inl if x['t'] == 'text').strip()
        if maths and re.fullmatch(r'(\(?[A-Z]?\d*(\.\d+)*[a-z]?\)?)?', rest) and (any(m['display'] for m in maths) or rest):
            for x in inl:
                if x['t'] == 'footnote':
                    self.report.append(f"footnote on an equation could not be kept there, place it by hand: {plain(x['inl'])}")
            return {'type': 'equation', 'latex': ' '.join(m['latex'] for m in maths), 'num': rest.strip('()') or None}
        if level and len(text) < 300 and role not in ('title', 'caption', 'tabletitle'):
            m = HEAD_NUM.match(plain(inl[:1]))
            return {**base, 'type': 'heading', 'level': level, 'num': m[1].rstrip('.):') if m else None, 'inl': drop_prefix(inl, m.end()) if m else inl}
        kind, bullet = self.list_kind(p), BULLET.match(plain(inl[:1]))
        if role is None and (kind or (bullet and '•●▪◦‣'.find(text[0]) >= 0)):
            return {**base, 'type': 'item', 'level': self.list_level(p), 'ordered': kind == 'number', 'numid': self.num_id if kind else None, 'inl': drop_prefix(inl, bullet.end()) if bullet else inl}
        return {**base, 'type': 'para', 'role': role, 'inl': inl}

    def read(self):
        blocks = []
        for el in self.body_items(self.doc.find(W + 'body')):
            blocks += [self.table(el)] if el.tag == W + 'tbl' else list(self.paragraph(el))
        for key, n in self.counts.items():
            if n and key != 'footnotes':
                self.report.append(f'{n} {key}: read as if all changes were accepted; ask the author to confirm')
        if 'word/comments.xml' in self.names:
            self.report.append('the file has Word comments; they are not converted')
        return blocks


# ---------------------------------------------------------------- structure
def heading_rows(rows):
    """A heading goes on in the next row while it has cells that span columns, or cells merged downwards."""
    k = 1
    while k < min(len(rows) - 1, 4) and any(c.get('colspan', 1) > 1 for c in rows[k - 1]) and (any(c.get('vmerge') == 'continue' for c in rows[k]) or not plain(rows[k][0]['inl']).strip()):
        k += 1
    return k


def group_items(blocks):
    """Items become lists. A numbered list whose Word numbering went on after a paragraph keeps its first number."""
    out, seen = [], {}
    for b in blocks:
        if b['type'] != 'item':
            out.append(b)
            continue
        item = {k: b[k] for k in ('inl', 'level', 'ordered')}
        if out and out[-1]['type'] == 'list' and (item['level'] or out[-1]['ordered'] == b['ordered']):
            out[-1] = {**out[-1], 'items': out[-1]['items'] + [item]}
        else:
            start = seen.get(b.get('numid'), 0) + 1 if b['ordered'] and not item['level'] and b.get('numid') else 1
            out.append({'type': 'list', 'ordered': b['ordered'], 'items': [{**item, 'level': 0}], **({'start': start} if start > 1 else {})})
        if not item['level'] and b['ordered']:
            seen[b.get('numid')] = seen.get(b.get('numid'), 0) + 1
    return out


def caption_of(b):
    """(kind, number, inline text) when the paragraph is a caption, else None."""
    if b['type'] != 'para':
        return None
    text = plain(b['inl'])
    m = CAPTION.match(text)
    if b.get('role') not in ('caption', 'tabletitle') and not (m and len(text) < 700 and b.get('role') in (None, 'tablenote')):
        return None
    if not m:
        return ('table' if b.get('role') == 'tabletitle' else None, None, b['inl'])
    return ('table' if m[1].lower().startswith('t') else 'figure', m[2], drop_prefix(b['inl'], m.end()))


def attach_captions(blocks, report):
    """Give each figure/table the caption paragraph beside it. A caption number on its own line joins the line after it."""
    used, out = set(), [dict(b) for b in blocks]
    caps = {i: caption_of(b) for i, b in enumerate(out)}
    for i, cap in list(caps.items()):
        if cap and cap[1] and not cap[2] and i + 1 < len(out) and out[i + 1]['type'] == 'para':
            nxt = caps.get(i + 1)
            if nxt is None or nxt[1] is None:
                caps[i], caps[i + 1] = (cap[0], cap[1], out[i + 1]['inl']), None
                used.add(i + 1)
    for kind, order in (('table', (-1, -2, 1)), ('figure', (1, -1, 2))):
        for i, b in enumerate(out):
            if b['type'] != kind:
                continue
            for step in order:
                j = i + step
                while j in used:
                    j += 1 if step > 0 else -1
                cap = caps.get(j)
                if cap and cap[0] in (kind, None) and j not in used:
                    out[i] = {**b, 'num': cap[1], 'caption': cap[2]}
                    used.add(j)
                    break
            else:
                report.append(f'{kind} near block {i} has no caption')
    for i, b in enumerate(out):
        nxt = out[i + 1] if i + 1 < len(out) else None
        if b['type'] == 'table' and nxt and i + 1 not in used and nxt['type'] == 'para' and (nxt.get('role') == 'tablenote' or re.match(r'\s*(?:(Notes?|Source|Legend|Abbreviations)\s*[.:]|[†‡§*¹²³]|[a-c]\)\s)', plain(nxt['inl']))):
            out[i] = {**out[i], 'note': nxt['inl']}
            used.add(i + 1)
    for i, cap in caps.items():
        if cap and i not in used and cap[1]:
            report.append(f"caption without a matching {cap[0]}: {plain(out[i]['inl'])[:70]}")
    return [b for i, b in enumerate(out) if i not in used]


KNOWN_HEAD = re.compile(r'(abstract|introduction|background|related work|methods?|methodology|materials and methods|results|results and discussion|discussion|conclusions?|references|acknowledge?ments?)$', re.I)


def looks_like_heading(b):
    """The number match (or True) of a line that stands out as a heading does, else None."""
    text = plain(b.get('inl')).strip() if b['type'] == 'para' and not b.get('role') else ''
    if not text or len(text) >= 100 or text[-1] in '.;,:' or any(r['t'] not in ('text', 'br') for r in b['inl']):
        return None
    m = HEAD_NUM.match(text)
    runs = [r for r in b['inl'] if r.get('s', '').strip()]
    stands_out = all(r.get('b') for r in runs) or all(r.get('i') for r in runs) or all(r.get('sc') for r in runs) or text.isupper()
    return (m or True) if KNOWN_HEAD.match(text[m.end():] if m else text) or m and stands_out else None


def guess_headings(blocks, report):
    """For papers typed without heading styles, or with only a few: numbered lines that stand out, and well-known names."""
    styled = sum(b['type'] == 'heading' for b in blocks)
    found = {i: hit for i, b in enumerate(blocks) if (hit := looks_like_heading(b))}
    if styled >= max(len(found), 1):
        report += [f'looks like a heading, but has no heading style in Word; it was read as text: {plain(blocks[i]["inl"]).strip()}' for i in found]
        return blocks
    roman = any(m is not True and re.match('[IVX]{2,}', m[1]) for m in found.values())
    out = []
    for i, b in enumerate(blocks):
        m = found.get(i)
        if not m:
            out.append(b)
            continue
        num = m[1].rstrip('.):') if m is not True else None
        level = num.count('.') + 1 if num else 1
        level = 2 if roman and num and re.fullmatch('[A-Z]', num) and not (num in 'IVX' and expected_roman(num, out)) else level
        out.append({'type': 'heading', 'level': level, 'num': num, 'inl': drop_prefix(b['inl'], m.end()) if m is not True else b['inl']})
        report.append(f'guessed heading of level {level} (no heading style in Word): {plain(b["inl"]).strip()}')
    return out


def expected_roman(num, before):
    """Is a single I, V or X the next section number, and not the letter of a subsection?"""
    last = [b['num'] for b in before if b['type'] == 'heading' and b['level'] == 1 and b.get('num')]
    return {'I': None, 'V': 'IV', 'X': 'IX'}[num] == (last[-1] if last else None)


AFTER_REFS = re.compile(r'\s*(appendix|appendices|annex|acknowledge?ments?|supplementary|author contributions?|funding|data availability|conflicts? of interest|declaration|about the authors?|biograph)', re.I)
REF_LIKE = re.compile(r'\b(?:1[89]|20)\d\d[a-z]?\b|n\.d\.|doi|https?://|arxiv|\bet al\b|\bvol\.|\bpp?\.', re.I)


def split_references(blocks, report):
    """Separate the reference list from the body."""
    start = next((i for i, b in enumerate(blocks) if b['type'] in ('heading', 'para') and REF_HEAD.match(plain(b.get('inl')))), None)
    styled = [i for i, b in enumerate(blocks) if b.get('role') == 'reference']
    if start is None and not styled:
        return blocks, []
    first = start if start is not None else styled[0]
    refs, rest = [], blocks[:first]
    for b in blocks[first:]:
        if not refs and REF_HEAD.match(plain(b.get('inl'))):
            continue
        text = plain(b.get('inl'))
        ended = b['type'] not in ('para', 'list', 'code') or (styled and b.get('role') != 'reference') or bool(AFTER_REFS.match(text))
        if not ended and len(rest) == first and b['type'] == 'para' and not REF_LIKE.search(text):
            report.append(f'taken as a reference, but it does not look like one: "{text[:70]}"')
        if ended or len(rest) > first:
            rest = rest + [{**b, 'after_refs': True} if len(rest) == first and refs else b]
        elif b['type'] == 'list':
            refs += [it['inl'] for it in b['items']]
        else:
            refs.append(b['inl'])
    out = []
    for i, inl in enumerate(refs, 1):
        m = re.match(r'\s*(?:\[(\d+)\]|(\d+)[.)])\s*', plain(inl))
        out.append({'n': int(m[1] or m[2]) if m else i, 'inl': drop_prefix(inl, m.end()) if m else inl})
    return rest, out


def split_front(blocks):
    """Everything before the first real heading (title, authors, abstract, keywords)."""
    i = next((k for k, b in enumerate(blocks) if b['type'] == 'heading' and not re.match(r'\s*(abstract|keywords?|index terms|summary)\s*:?\s*$', plain(b['inl']), re.I)), 0)
    front = [dict(b) for b in blocks[:i]]
    section = None
    for k, b in enumerate(front):
        text = plain(b.get('inl')).strip()
        head = re.match(r'(abstract|summary|key ?words(?: and phrases)?|index terms)\b\s*(?:[:.\u2014\u2013-]+\s*|$)', text, re.I)
        if head:
            section = 'keywords' if re.match('key|index', head[1], re.I) else 'abstract'
            b['inl'] = drop_prefix(b['inl'], head.end())
            b['label_text'] = head[0].strip()
        if b['type'] in ('para', 'heading') and (head or not b.get('role')):
            b['role'] = section or ('title' if k == 0 else 'author')
            b['type'] = 'para'
    return [b for b in front if b.get('inl') or b['type'] != 'para'], blocks[i:]


def single_romans(blocks):
    """'I Introduction' without a point holds a number only when a heading 'II ...' follows the same habit."""
    heads = [b for b in blocks if b['type'] == 'heading']
    if not any(b.get('num') in ('II', 'III') for b in heads):
        return blocks
    one = lambda b: re.match(r'([IVX])\s+(?=\S)', plain(b['inl'][:1])) if b['type'] == 'heading' and not b.get('num') else None
    return [{**b, 'num': m[1], 'inl': drop_prefix(b['inl'], m.end())} if (m := one(b)) else b for b in blocks]


def mark_appendix(blocks):
    first = next((i for i, b in enumerate(blocks) if b['type'] == 'heading' and b['level'] == 1 and re.match(r'Appendix [A-Z]$', b.get('num') or '', re.I)), None)
    return [{**b, 'appendix': True} if i == first else b for i, b in enumerate(blocks)]


def read_docx(path, media_dir):
    reader = DocxReader(path, media_dir)
    blocks = group_items(reader.read())
    blocks = guess_headings(blocks, reader.report)
    blocks, refs = split_references(blocks, reader.report)
    blocks = attach_captions(blocks, reader.report)
    front, body = split_front(blocks)
    body = mark_appendix(single_romans(body))
    unique_labels(body)
    refs_at = next((i for i, b in enumerate(body) if b.get('after_refs')), None)
    return {'source': str(path), 'kind': 'docx', 'front': front, 'blocks': body, 'refs': refs, 'refs_at': refs_at, 'csl': list(reader.csl.values()), 'report': sorted(set(reader.report))}
