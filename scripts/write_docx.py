"""Write paper.json as Word, using the styles of a template .docx/.dotx or the measurements of a template PDF.

usage: python write_docx.py paper.json -o OUT.docx (--template T.docx | --spec template_spec.json)
       [--styles styles.json] [--refs numeric|author-year] [--ref-text refs.json] [--numbers arabic|ieee] [--cite-form joined|separate]
       [--ref-order cited|listed] [--list-styles] [--list-refs]

styles.json maps roles to style names of the template, e.g. {"title": "papertitle", "h1": "Heading 1", "body": "Body Text"}.
Roles: title subtitle author abstract keywords h1..h5 body bullet number quote code caption_figure caption_table table_text table_head table_note reference reference_head equation
refs.json maps citation keys to the exact reference text to print, for journal styles the built-in two do not cover;
*words between stars* become italic. --list-refs shows the keys.
References that were typed in the paper are printed as typed; only entries from a .bib file are set in one of the two built-in styles."""
import hashlib
import argparse
import copy
import itertools
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import quoteattr

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Emu, Mm, Pt

from common import XML_SPACE, ascii_fold, load_json, plain, text_run, to_roman, walk_inlines
from docx_tables import TableWriter
from docx_setup import document_from_spec, guess_styles, new_numbering, open_template, sample_labels
from mathconv import latex_to_omml
from refs import cite_text, flat, format_reference, link_document
from tex_read import TexReader


def pdf_picture(path, out):
    """First page of a PDF figure at 300 dpi; pypdfium2 needs no program start for every picture. False when it is not installed."""
    try:
        import pypdfium2
    except ImportError:
        return False
    doc = pypdfium2.PdfDocument(str(path))
    try:
        doc[0].render(scale=300 / 72).to_pil().save(out, dpi=(300, 300))
    finally:
        doc.close()
    return True


class DocxWriter(TableWriter):
    def __init__(self, paper, doc, styles, refs_style, numbers, ref_text, workdir, chosen=(), cite_form='joined', labels=None):
        self.paper, self.doc, self.styles, self.refs_style, self.numbers = paper, doc, styles, refs_style, numbers
        self.run_in, self.chosen, self.counted = [], chosen, {}
        self.ref_text, self.workdir, self.report, self.bookmark, self.notes = ref_text or {}, Path(workdir), [], 0, []
        self.by_key = {r['key']: r for r in paper['refs']}
        self.kinds = {l: b for b in paper['blocks'] for l in [b.get('label'), *(b.get('labels') or [])] if l}
        self.kinds |= {s['label']: {**b, 'num': b['num'] + chr(97 + k)} for b in paper['blocks'] for k, s in enumerate(b.get('subs') or []) if s.get('label') and b.get('num')}
        self.reader = TexReader('.', [])
        self.cite_form, self.labels, self.front_notes = cite_form, labels or {}, []
        self.body = doc.element.body
        self.auto_numbered = {k: self.has_numbering(styles.get(k)) for k in ('h1', 'h2', 'h3', 'h4', 'h5', 'reference', 'caption_figure', 'caption_table', 'bullet', 'number')}

    def has_numbering(self, name):
        style = self.doc.styles[name] if name else None
        while style is not None:
            ppr = style.element.pPr
            if ppr is not None and ppr.numPr is not None:
                return ppr.numPr.numId is None or ppr.numPr.numId.val != 0
            style = style.base_style
        return False

    def clean(self, tex):
        return plain(self.reader.inlines(tex)).replace('\n', ' ')

    # ---- page set-up
    def clear_body(self):
        """Remove the template's sample text but keep its page set-up: first section for the front matter, widest column count for the body."""
        sects = [copy.deepcopy(s) for s in self.body.iter(qn('w:sectPr'))]
        cols = lambda s: int((s.find(qn('w:cols')).get(qn('w:num')) if s.find(qn('w:cols')) is not None else None) or 1)
        main = max(sects, key=cols) if sects else None
        for el in list(self.body):
            self.body.remove(el)
        self.front_sect = sects[0] if sects and cols(main) > cols(sects[0]) else None
        self.columns = cols(main) if main is not None else 1
        if main is not None:
            if self.front_sect is not None:
                self.set_type(main, 'continuous')
                for ref in self.front_sect.findall(qn('w:headerReference')) + self.front_sect.findall(qn('w:footerReference')):
                    if not any(r.tag == ref.tag and r.get(qn('w:type')) == ref.get(qn('w:type')) for r in main):
                        main.insert(0, copy.deepcopy(ref))
            self.body.append(main)

    @staticmethod
    def set_type(sect, value):
        node = sect.find(qn('w:type'))
        if node is None:
            node = OxmlElement('w:type')
            heads = len(sect.findall(qn('w:headerReference')) + sect.findall(qn('w:footerReference')) + sect.findall(qn('w:footnotePr')) + sect.findall(qn('w:endnotePr')))
            sect.insert(heads, node)
        node.set(qn('w:val'), value)

    now_wide = False

    def spans_columns(self, b):
        """A table that cannot be read in one column goes across the page; set "wide" on a block in paper.json to decide yourself."""
        if 'wide' in b or b['type'] != 'table':
            return bool(b.get('wide'))
        ncols = max((sum(c.get('colspan', 1) for c in r) for r in b['rows']), default=1)
        return sum(self.smallest_widths(b, ncols)) > 0.95 * self.text_width()

    def section_break(self, columns):
        """End the running section here with the given number of columns; the next one continues on the same page."""
        sect = copy.deepcopy(self.body.sectPr)
        for ref in sect.findall(qn('w:headerReference')) + sect.findall(qn('w:footerReference')) + sect.findall(qn('w:titlePg')):
            sect.remove(ref)
        self.set_type(sect, 'continuous')
        sect.find(qn('w:cols')).set(qn('w:num'), str(columns))
        p = self.doc.add_paragraph()
        p.paragraph_format.space_before = p.paragraph_format.space_after = 0
        p.paragraph_format.line_spacing = Pt(1)
        p._p.get_or_add_pPr().append(sect)

    def text_width(self):
        sec = self.doc.sections[-1]
        full = sec.page_width - sec.left_margin - sec.right_margin
        if self.now_wide:
            return int(full)
        cols = sec._sectPr.find(qn('w:cols'))
        gap = int((cols.get(qn('w:space')) if cols is not None else None) or 720) * 635
        return int((full - gap * (self.columns - 1)) / self.columns)

    # ---- inline
    def paragraph(self, role, inl=(), container=None):
        p = (container or self.doc).add_paragraph()
        name = self.styles.get(role) or (self.styles.get('body') if role not in ('table_text', 'table_head') else None)
        if name:
            p.style = self.doc.styles[name]
        self.add_inline(p, inl)
        return p

    def add_text(self, p, s, run=None):
        run = run or {}
        r = p.add_run(s)
        r.bold, r.italic = run.get('b') or None, run.get('i') or None
        r.underline, r.font.small_caps, r.font.strike = run.get('u') or None, run.get('sc') or None, run.get('strike') or None
        if run.get('sup'):  # setting the other one to None would take this one away again
            r.font.superscript = True
        elif run.get('sub'):
            r.font.subscript = True
        if run.get('mono'):
            r.font.name = 'Courier New'
        return r

    def add_inline(self, p, inl):
        for r in self.name_and_number(inl or []):
            kind = r['t']
            if kind == 'text':
                self.add_text(p, r['s'], r)
            elif kind == 'math':
                p._p.append(self.math(r['latex']))
            elif kind == 'cite':
                self.add_text(p, self.cite(r))
            elif kind == 'ref':
                self.add_ref(p, r)
            elif kind == 'link':
                self.add_link(p, r)
            elif kind == 'br':
                p.add_run().add_break()
            elif kind == 'image':
                self.cell_picture(p, r['src'])
            elif kind == 'footnote' and self.front_notes is not None and self.front_sect is not None:
                self.front_notes.append(r['inl'])  # Word moves the whole text to page 2 when a footnote stands above a change of columns
            elif kind == 'footnote':
                self.notes.append(r['inl'])
                self.add_note(p, len(self.notes))

    def name_and_number(self, inl):
        """'\\citeauthor{x} (\\citeyear{x})' has to become 'Smith et al. [4]' when citations are numbers."""
        out = list(inl)
        for k in range(len(out) - 3 if self.refs_style == 'numeric' else 0):
            a, gap, b, tail = out[k:k + 4]
            if a['t'] == b['t'] == 'cite' and a['mode'] == 'author' and b['mode'] == 'year' and a['keys'] == b['keys'] and gap.get('s', '').strip() == '(' and tail.get('s', '').startswith(')'):
                out[k:k + 4] = [{**b, 'mode': 'textual'}, {**tail, 's': tail['s'][1:]}, {'t': 'text', 's': ''}, {'t': 'text', 's': ''}]
        return out

    cell_width = None

    def cell_picture(self, p, name):
        path = self.picture(name)
        if not path:
            self.add_text(p, f'[MISSING IMAGE {Path(name).name}]')
            return
        pic = p.add_run().add_picture(str(path))
        limit = int((self.cell_width or self.text_width()) * 0.92)
        if pic.width > limit:
            pic.height, pic.width = int(pic.height * limit / pic.width), limit

    def math(self, tex, display=False):
        unknown = []
        el = latex_to_omml(tex, unknown, display)
        self.report += [f'equation command not converted: {u} in {tex[:60]}' for u in unknown]
        return el

    def cite(self, r):
        known = [self.by_key[k] for k in r['keys'] if k in self.by_key]
        if len(known) < len(r['keys']):
            self.report.append(f"citation without a reference: {r['keys']}")
        if not known:
            return '[?]'
        pre, post, mode = r.get('pre') or '', r.get('post') or '', {'alt': 'textual'}.get(r.get('mode', 'paren'), r.get('mode', 'paren'))
        pairs = [cite_text(e, self.clean) for e in known]
        if self.refs_style == 'numeric':
            nums = sorted(e['n'] for e in known)
            label = '[' + (pre + ' ' if pre else '') + ', '.join(self.ranges(nums)) + (', ' + post if post else '') + ']'
            if self.cite_form == 'separate':  # [1], [3]–[5] as IEEE prints it
                label = label if pre or post else ', '.join('–'.join(f'[{n}]' for n in part.split('–')) for part in self.ranges(nums))
            names = ', '.join(w for w, _ in pairs)
            return f'{names} {label}' if mode == 'textual' else names if mode == 'author' else label[1:-1] if mode == 'alp' and label.count('[') == 1 else label
        if mode == 'author':
            return ', '.join(w for w, _ in pairs)
        if mode in ('year', 'yearpar'):
            return ('%s' if mode == 'year' else '(%s)') % ', '.join(y for _, y in pairs)
        tail = ', ' + post if post else ''
        if mode == 'named':  # the names stand in the text already
            return f"({', '.join(y for _, y in pairs)}{tail})"
        if mode == 'textual':
            return ', '.join(f'{w} ({y}{tail})' for w, y in pairs)
        text = (pre + ' ' if pre else '') + '; '.join(f'{w}, {y}' for w, y in pairs) + tail
        return text if mode == 'alp' else f'({text})'

    @staticmethod
    def ranges(nums):
        groups = []
        for n in nums:
            if groups and n == groups[-1][-1] + 1:
                groups[-1].append(n)
            else:
                groups.append([n])
        return [x for g in groups for x in ([f'{g[0]}–{g[-1]}'] if len(g) > 2 else map(str, g))]

    def shown_number(self, label):
        """Number as this template prints it."""
        b = self.kinds.get(label)
        num = ((b or {}).get('num') or '').removeprefix('Appendix ')
        if not num:
            return None
        if self.numbers == 'ieee' and num[0].isdigit():
            parts = num.split('.')
            if b['type'] == 'table':
                return to_roman(int(num))
            if b['type'] == 'heading':
                return '-'.join([to_roman(int(parts[0]))] + ([chr(64 + int(parts[1]))] if len(parts) > 1 else []) + parts[2:3])
        return num

    def add_ref(self, p, r):
        num = self.shown_number(r['label'])
        if not num:
            self.report.append(f"cross-reference to unknown label {r['label']}")
        if r.get('mode') == 'subref' and r.get('raw') and num:
            self.jump(p, r['label'], r['raw'])
            return
        raw, old = r.get('raw') or '', ((self.kinds.get(r['label']) or {}).get('num') or '').removeprefix('Appendix ')
        shown = raw.replace(old, num) if old and num and old in raw else (f'({num or "??"})' if raw.startswith('(') else num or '??')
        lead, _, tail = shown.partition(num) if num else (shown, '', '')
        if lead:
            self.add_text(p, lead)
        if num and self.kinds[r['label']]['type'] == 'heading':
            self.jump(p, r['label'], num)
        elif num and num.isalnum() and num[:-1].isdigit() and num[-1:].isalpha():  # 1b: the number of the figure is live, the letter is text
            self.field(p, f'REF {self.mark_name(r["label"])} \\h', num[:-1])
            self.add_text(p, num[-1])
        elif num:
            self.field(p, f'REF {self.mark_name(r["label"])} \\h', num)
        if tail:
            self.add_text(p, tail)

    def jump(self, p, label, shown):
        """Section numbers may be automatic or written in another form than the heading, so link with fixed text."""
        node = OxmlElement('w:hyperlink')
        node.set(qn('w:anchor'), self.mark_name(label))
        node.append(self.add_text(p, shown)._r)
        p._p.append(node)

    def field(self, p, code, shown):
        for kind in ('begin', 'code', 'separate', 'text', 'end'):
            r = p.add_run(shown if kind == 'text' else '')
            if kind == 'code':
                node = OxmlElement('w:instrText')
                node.set(XML_SPACE, 'preserve')
                node.text = f' {code} '
                r._r.append(node)
            elif kind != 'text':
                node = OxmlElement('w:fldChar')
                node.set(qn('w:fldCharType'), kind)
                r._r.append(node)

    def counter(self, p, name, num, shown, fmt='ARABIC', again=False):
        """A number that Word counts itself. A number Word would count in another way (A1, 3a, a jump) is fixed, so an update of the fields cannot change it."""
        if not num.isdigit():
            self.add_text(p, shown)
            return
        due = self.counted.get(name, 0) + (not again)
        self.counted[name] = int(num)
        self.field(p, f"SEQ {name}{' \\c' if again else '' if int(num) == due else f' \\r {num}'} \\* {fmt}", shown)

    def mark_name(self, label):
        b = self.kinds.get(label) or {}
        name = b.get('label') or label
        short = re.sub(r'\W', '_', name)
        return '_Ref' + (short if len(short) <= 34 else short[:25] + '_' + hashlib.sha1(name.encode()).hexdigest()[:8])  # Word allows 40 characters

    def bookmarked(self, p, label, write):
        """Put a bookmark around whatever write() adds, so cross-references can point at it."""
        self.bookmark += 1
        for tag in ('w:bookmarkStart', 'w:bookmarkEnd'):
            node = OxmlElement(tag)
            node.set(qn('w:id'), str(self.bookmark))
            if tag.endswith('Start'):
                node.set(qn('w:name'), self.mark_name(label))
            p._p.append(node)
            if tag.endswith('Start'):
                write()

    def add_link(self, p, r):
        rid = self.doc.part.relate_to(r['url'], docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
        node = OxmlElement('w:hyperlink')
        node.set(qn('r:id'), rid)
        before = len(p._p)
        self.add_inline(p, r['inl'])
        for el in list(p._p)[before:]:
            node.append(el)
        p._p.append(node)

    def add_note(self, p, n):
        r = p.add_run()
        node = OxmlElement('w:footnoteReference')
        node.set(qn('w:id'), str(n + 1))
        r.font.superscript = True
        r._r.append(node)

    # ---- blocks
    def heading(self, b):
        role = f"h{min(b['level'], 5)}"
        b = {**b, 'num': b['num'] + '.'} if re.match(r'Appendix [A-Z]$', b.get('num') or '') else b
        if b['level'] > 3 and role not in self.chosen:
            self.run_in = [*({**r, 'b': True} for r in b['inl']), text_run(' ' if plain(b['inl']).rstrip()[-1:] in '.:?!' else '. ', b=True)]
            return
        p = self.paragraph(role if self.styles.get(role) else 'body')
        num = None if b.get('starred') else b['num'] if (b.get('num') or '').startswith('Appendix') else self.shown_number(b['label'])
        p.paragraph_format.keep_with_next = True
        numbered = self.auto_numbered.get(role)
        if num and not numbered:
            self.bookmarked(p, b['label'], lambda: self.add_text(p, num.rsplit('-', 1)[-1] if self.numbers == 'ieee' else num))
            self.add_text(p, '. ' if self.numbers == 'ieee' else ' ')
        if not self.styles.get(role):
            b = {**b, 'inl': [{**r, 'b': True} if r['t'] == 'text' else r for r in b['inl']]}
        before = len(p._p)
        self.add_inline(p, b['inl'])
        if num and numbered:
            self.add_heading_mark(p, b['label'], before)
        if numbered and b.get('starred'):
            self.no_number(p)

    def add_heading_mark(self, p, label, at):
        """Automatic heading numbers cannot be bookmarked, so the bookmark holds the heading and REF asks for its number."""
        self.bookmark += 1
        start, end = OxmlElement('w:bookmarkStart'), OxmlElement('w:bookmarkEnd')
        for node in (start, end):
            node.set(qn('w:id'), str(self.bookmark))
        start.set(qn('w:name'), self.mark_name(label))
        p._p.insert(at, start)
        p._p.append(end)

    @staticmethod
    def no_number(p):
        num = p._p.get_or_add_pPr().get_or_add_numPr()
        num.get_or_add_numId().val = 0

    def para(self, b):
        role = {'quote': 'quote', 'code': 'code', 'subtitle': 'subtitle', 'title': 'title', 'author': 'author', 'abstract': 'abstract', 'keywords': 'keywords'}.get(b.get('role'), 'body')
        lead, self.run_in = self.run_in, []
        self.paragraph(role, lead + b['inl'])

    def list(self, b):
        count, kinds, nums = {0: b['start'] - 1} if b.get('start') else {}, {0: True} if b.get('start') else {}, {}
        deep = any(x.get('level') for x in b['items'])
        for at, item in enumerate(b['items']):
            level, ordered = min(item.get('level', 0), 8), bool(item.get('ordered', b['ordered']))
            if item.get('block'):
                getattr(self, item['block']['type'])(item['block'])
                continue
            if item.get('cont'):  # the item goes on after a list inside it, without a new number
                self.paragraph('body', item['inl']).paragraph_format.left_indent = Mm(6 * (level + 1))
                continue
            count, kinds, nums = ({k: v for k, v in d.items() if k <= level} for d in (count, kinds, nums))
            count[level] = count.get(level, 0) + 1 if kinds.get(level, ordered) == ordered else 1
            kinds[level] = ordered
            role = 'number' if ordered else 'bullet'
            auto, deeper = self.auto_numbered.get(role), f'{self.styles.get(role)} {level + 1}'
            typed = (f"{count[level]}. " if not level else f"{chr(96 + (count[level] - 1) % 26 + 1)}) ") if ordered else '– ' if level else '• '
            if level and deeper not in [s.name for s in self.doc.styles]:
                p = self.paragraph(role if ordered and auto else 'body', ([] if ordered and auto else [text_run(typed)]) + item['inl'])
            else:
                p = self.paragraph(role, ([] if auto else [text_run(typed)]) + item['inl'])
                p.style = self.doc.styles[deeper] if level and not (ordered and auto) else p.style
            if at < len(b['items']) - 1 and deep:  # one list, though its levels have different styles
                p.paragraph_format.space_after = 0
            if at and deep:
                p.paragraph_format.space_before = 0
            if level:
                p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = Mm(6 * (level + 1)), Mm(-6)
            if ordered and auto:
                if level not in nums:
                    nums[level] = nums[level - 1] if kinds.get(level - 1) else new_numbering(self.doc, self.styles[role], b.get('start', 1) if not level else 1)
                num = p._p.get_or_add_pPr().get_or_add_numPr()
                num.get_or_add_ilvl().val, num.get_or_add_numId().val = level, nums[level]

    def code(self, b):
        p = self.paragraph('code')
        for k, line in enumerate(b['text'].split('\n')):
            if k:
                p.add_run().add_break()
            self.add_text(p, line, {} if self.styles.get('code') else {'mono': True})

    def equation(self, b):
        """Equation in the middle, number at the right, in a one-row table without borders."""
        if not b.get('num'):
            p = self.paragraph('equation' if self.styles.get('equation') else 'body')
            p.paragraph_format.first_line_indent = 0
            p._p.append(self.math(b['latex'], True))
            return
        t = self.doc.add_table(rows=1, cols=3)
        t.autofit = False
        width = self.text_width()
        words = b.get('tag') and not re.fullmatch(r'[\w.*\'-]{1,8}', b['tag'])  # \tag{by symmetry}
        for cell, share in zip(t.rows[0].cells, (0.02, 0.68, 0.3) if words else (0.1, 0.8, 0.1)):
            cell.width = Emu(int(width * share))
        t.rows[0].cells[1].paragraphs[0]._p.append(self.math(b['latex'], True))
        p = t.rows[0].cells[2].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        self.add_text(p, '(')
        self.bookmarked(p, b['label'], lambda: self.word_tag(p, b['tag']) if words else self.counter(p, 'Equation', b['num'], b['num']))
        self.add_text(p, ')')
        for c in t.rows[0].cells:
            c.paragraphs[0].paragraph_format.space_before = c.paragraphs[0].paragraph_format.space_after = Pt(4)
            c.vertical_alignment = docx.enum.table.WD_ALIGN_VERTICAL.CENTER

    def word_tag(self, p, tag):
        for k, piece in enumerate(re.split(r'(?<!\\)\$', tag)):
            if k % 2:
                p._p.append(self.math(piece))
            elif piece:
                self.add_text(p, piece)

    def caption(self, b, kind):
        role, word = f'caption_{kind}', {'figure': 'Fig.' if self.numbers == 'ieee' else 'Figure', 'table': 'TABLE' if self.numbers == 'ieee' else 'Table'}[kind]
        p = self.paragraph(role)
        if b.get('num') and not self.auto_numbered.get(role):
            self.add_text(p, word + '\xa0')
            fmt = 'ROMAN' if self.numbers == 'ieee' and kind == 'table' else 'ARABIC'
            again = b.get('continued')
            two_lines = self.numbers == 'ieee' and kind == 'table'
            self.bookmarked(p, b['label'] + ('-cont' if again else ''), lambda: self.counter(p, kind.capitalize(), b['num'], self.shown_number(b['label']), fmt, again))
            p.add_run().add_break() if two_lines else self.add_text(p, '. ')
            if two_lines:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                b = {**b, 'caption': [{**r, 'sc': True} if r['t'] == 'text' else r for r in b.get('caption') or []]}
        start = len(p._p)
        self.add_inline(p, b.get('caption') or [])
        if b.get('num') and self.auto_numbered.get(role):
            self.add_heading_mark(p, b['label'], start)
        p.paragraph_format.keep_with_next = kind == 'table' or None

    @staticmethod
    def part_rows(b):
        """Pictures with captions of their own as a grid: up to three pictures in a row, '(a) text' under each."""
        images = iter(b['images'])
        own = [[{'t': 'image', 'src': src} for src in itertools.islice(images, sub.get('pictures', 1))] for sub in b['subs']]
        cells = [({'inl': pictures}, {'inl': [text_run(f'({chr(97 + k)}) '), *sub['inl']]}) for k, (pictures, sub) in enumerate(zip(own, b['subs']))]
        width = 2 if len(cells) in (2, 4) else 3
        rows = [[c[k] for c in cells[i:i + width]] for i in range(0, len(cells), width) for k in (0, 1)]
        return {**b, 'rows': [r + [{'inl': []}] * (width - len(r)) for r in rows], 'align': ['c'] * width, 'header_rows': 0, 'note': b.get('rest'), 'widths': [1 / width] * width}

    def figure(self, b):
        b = self.part_rows(b) if b.get('subs') and len(b['subs']) > 1 and sum(sub.get('pictures', 1) for sub in b['subs']) == len(b['images']) else b
        if b.get('rows'):
            self.grid(b, rules=False)
            self.caption(b, 'figure') if b.get('caption') or b.get('num') else self.spacer()
            if b.get('note'):
                self.paragraph('table_note', b['note'])
            return
        p = self.paragraph('body')
        p.alignment, p.paragraph_format.first_line_indent = WD_ALIGN_PARAGRAPH.CENTER, 0
        p.paragraph_format.line_spacing, p.paragraph_format.keep_with_next = 1.0, True
        share = 1 if len(b['images']) == 1 else 0.96 / min(len(b['images']), 3)
        for name in b['images']:
            path = self.picture(name)
            if not path:
                self.add_text(p, f'[MISSING IMAGE {Path(name).name}]')
                continue
            pic = p.add_run().add_picture(str(path))
            scale = next((s for n, s in zip(b['images'], b.get('scales') or []) if n == name), None)
            limit = int(self.text_width() * share)
            if scale:  # keep the share of the text width that the picture had
                limit = min(limit, int(self.text_width() * scale))
            if pic.width > limit or scale:
                pic.height, pic.width = int(pic.height * limit / pic.width), limit
        if b.get('caption') or b.get('num'):
            self.caption(b, 'figure')
        if b.get('note'):
            self.paragraph('table_note', b['note'])

    def picture(self, name):
        path = Path(name) if Path(name).is_absolute() else Path(self.paper.get('media', '')) / name
        if not path.is_file():
            self.report.append(f'image not found: {name}')
            return None
        if path.suffix.lower() in ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tif', '.tiff'):
            return path
        out = Path(self.workdir) / f"{path.stem.replace('.', '-')}-{hashlib.md5(str(path).encode()).hexdigest()[:8]}.png"  # two folders may hold pictures of one name
        if out.is_file():
            return out
        if path.suffix.lower() == '.pdf' and pdf_picture(path, out):
            return out
        tool = shutil.which('pdftoppm')
        if path.suffix.lower() == '.pdf' and tool:
            subprocess.run([tool, '-r', '300', '-png', '-singlefile', str(path), str(out.with_suffix(''))], check=True, timeout=60)
            return out
        self.report.append(f'{path.name}: Word cannot show this format; convert it to PNG and run again')
        return None

    def table(self, b):
        self.caption(b, 'table') if b.get('caption') or b.get('num') else None
        self.grid(b)
        if b.get('note'):
            self.paragraph('table_note', b['note'])
        else:
            self.spacer()

    # ---- whole document
    def front(self):
        """Title block, with the words Abstract and Keywords written as the template writes them."""
        two_parts = self.front_sect is not None
        stay = self.labels.get('abstract_in_front', not two_parts)
        done = False
        for b in self.paper['front']:
            role, inl = b.get('role'), b.get('inl') or []
            if two_parts and not done and role in ('abstract', 'keywords') and not stay:
                self.end_front()
                done = True
            label = self.labels.get(role) if role in ('abstract', 'keywords') else None
            if role in ('abstract', 'keywords') and not re.match(r'\s*(abstract|summary|key\s?words|index terms)\b', plain(inl), re.I) and role not in self.labelled:
                self.labelled.add(role)
                word = {'abstract': 'Abstract', 'keywords': 'Keywords'}[role]
                if label and not label['own_line']:
                    inl = [text_run(label['text'] + ('' if label['text'].endswith(('—', '–')) else ' '), b=True), *inl]
                else:
                    p = self.paragraph(role, [text_run(label['text'] if label else word, b=not label)])
                    if label and label.get('style'):
                        p.style = self.doc.styles[label['style']]
            getattr(self, b['type'])({**b, 'inl': inl})
        if two_parts and not done:
            self.end_front()
        self.front_notes = None

    def end_front(self):
        notes, self.front_notes = self.front_notes, None
        for inl in notes:
            self.paragraph('author', inl)
            self.report.append(f'note on the title or authors stands as a line under the authors, because Word cannot keep a footnote there: "{plain(inl)[:60]}"')
        if self.doc.paragraphs and not self.labels.get('from_template'):
            self.doc.paragraphs[-1].paragraph_format.space_after = Pt(16)
        p = self.doc.add_paragraph()
        p._p.get_or_add_pPr().append(self.front_sect)

    def properties(self):
        """File properties: title and authors of the paper, not those of the template or of the program."""
        text = lambda role: '; '.join(plain([r for r in b.get('inl') or [] if r['t'] == 'text' and not r.get('sup')]).split('\n')[0].strip() for b in self.paper['front'] if b.get('role') == role)
        props = self.doc.core_properties
        props.title, props.author, props.comments, props.last_modified_by, props.keywords, props.subject = text('title')[:250], text('author')[:250] if len(text('author')) < 250 else '', '', '', '', ''

    def references(self):
        if not self.paper['refs']:
            return
        head = 'reference_head' if self.styles.get('reference_head') else 'h1'
        p = self.paragraph(head, [text_run('References')])
        p.paragraph_format.keep_with_next = True
        if self.auto_numbered.get(head):
            self.no_number(p)
        numeric = self.refs_style == 'numeric'
        entries = self.paper['refs'] if numeric else sorted(self.paper['refs'], key=lambda e: [ascii_fold(x).lower() for x in (cite_text(e, self.clean) if e['fields'] else [plain(e.get('inl'))])])
        for e in entries:
            if e['key'] in self.ref_text:
                inl = [text_run(x, i=k % 2 == 1) for k, x in enumerate(self.ref_text[e['key']].split('*')) if x]
            elif e.get('raw') or e.get('inl'):
                inl = e.get('inl') or [text_run(e['raw'])]
            else:
                held = []

                def keep(tex):
                    """Formulas and raised signs of a title wait as one character each."""
                    out = ''
                    for r in self.reader.inlines(tex):
                        if r['t'] == 'math' or r.get('sup') or r.get('sub'):
                            held.append(r)
                            out += chr(0xf000 + len(held) - 1)
                        else:
                            out += plain([r])
                    return out.replace('\n', ' ')
                made = format_reference(e, 'ieee' if numeric else 'author-year', keep)
                inl = [x for r in made for s in re.split('([\uf000-\uf0ff])', r['s']) if s for x in [held[ord(s) - 0xf000] if '\uf000' <= s <= '\uf0ff' else {**r, 's': s}]]
            lead = [text_run(f"[{e['n']}]\t")] if numeric and not self.auto_numbered.get('reference') else []
            p = self.paragraph('reference', lead + inl)
            if re.search(r'https?://|doi', plain(inl)) and not self.labels.get('from_template'):
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT  # long links tear justified lines apart

    def write(self):
        self.clear_body()
        self.labelled = set()
        self.properties()
        self.front()
        at = self.paper.get('refs_at')
        for k, b in enumerate(self.paper['blocks']):
            if k == at:
                self.references()
            if self.run_in and b['type'] != 'para':
                self.para({'inl': []})
            wide = self.columns > 1 and self.spans_columns(b)
            if wide:
                self.section_break(self.columns)
                self.now_wide = True
            getattr(self, b['type'])(b)
            if wide:
                self.section_break(1)
                self.now_wide = False
        if at is None or at >= len(self.paper['blocks']):
            self.references()


# ---------------------------------------------------------------- footnotes part
def add_footnotes(path, writer):
    """python-docx has no footnotes; add the part to the finished file."""
    if not writer.notes:
        return
    holder = docx.Document()
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    sub = DocxWriter(writer.paper, holder, {}, writer.refs_style, writer.numbers, {}, writer.workdir)
    sub.kinds = writer.kinds
    items = ['<w:footnote w:type="separator" w:id="0"><w:p><w:r><w:separator/></w:r></w:p></w:footnote>', '<w:footnote w:type="continuationSeparator" w:id="1"><w:p><w:r><w:continuationSeparator/></w:r></w:p></w:footnote>']
    for n, inl in enumerate(writer.notes, 1):
        p = holder.add_paragraph()
        sub.front_sect = None
        sub.add_inline(p, [r for r in inl if r['t'] != 'footnote'])
        for r in p._p.iter(qn('w:r')):
            docx.text.run.Run(r, p).font.size = Pt(8)
        inner = b''.join(docx.oxml.xmlchemy.etree.tostring(c) for c in p._p if c.tag != qn('w:pPr')).decode()
        items.append(f'<w:footnote w:id="{n + 1}"><w:p><w:pPr><w:spacing w:after="0"/></w:pPr><w:r><w:rPr><w:vertAlign w:val="superscript"/><w:sz w:val="16"/></w:rPr><w:footnoteRef/></w:r><w:r><w:t xml:space="preserve"> </w:t></w:r>{inner}</w:p></w:footnote>')
    xml = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:footnotes {ns}>' + ''.join(items) + '</w:footnotes>'
    tmp = Path(writer.workdir) / 'with-notes.docx'
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as dst:
        had = 'word/footnotes.xml' in src.namelist()
        for item in src.infolist():
            data = src.read(item)
            if item.filename in ('word/footnotes.xml', 'word/_rels/footnotes.xml.rels'):
                continue
            if item.filename == '[Content_Types].xml' and not had:
                data = data.replace(b'</Types>', b'<Override PartName="/word/footnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/></Types>')
            if item.filename == 'word/_rels/document.xml.rels' and not had:
                data = data.replace(b'</Relationships>', b'<Relationship Id="rIdNotes" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes" Target="footnotes.xml"/></Relationships>')
            dst.writestr(item.filename, data)
        dst.writestr('word/footnotes.xml', xml.encode('utf-8'))
        links = ''.join(f'<Relationship Id="{k}" Type="{r.reltype}" Target={quoteattr(r.target_ref)} TargetMode="External"/>' for k, r in holder.part.rels.items() if r.is_external)
        if links:
            dst.writestr('word/_rels/footnotes.xml.rels', f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{links}</Relationships>'.encode('utf-8'))
    shutil.move(str(tmp), str(path))


def by_citation(paper):
    """Number the references in the order in which the text cites them; those never cited come last."""
    first = {}
    for owner, key in walk_inlines(paper['front'] + paper['blocks']):
        for r in flat(owner[key]):
            for k in r['keys'] if r['t'] == 'cite' else ():
                first.setdefault(k, len(first))
    refs = sorted(paper['refs'], key=lambda r: first.get(r['key'], len(first)))
    moved = [r['key'] for r in refs] != [r['key'] for r in paper['refs']]
    return {**paper, 'refs': [{**r, 'n': n} for n, r in enumerate(refs, 1)], 'report': paper['report'] + (['the reference list was put in the order of citation (--ref-order listed keeps the order of the paper)'] if moved else [])}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('paper')
    ap.add_argument('-o', '--out', required=True)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument('--template')
    group.add_argument('--spec')
    ap.add_argument('--styles')
    ap.add_argument('--refs', choices=('numeric', 'author-year'), default='numeric')
    ap.add_argument('--ref-text')
    ap.add_argument('--numbers', choices=('arabic', 'ieee'), default='arabic')
    ap.add_argument('--cite-form', choices=('joined', 'separate'), help='[1, 3] or [1], [3]; the default is separate with --numbers ieee')
    ap.add_argument('--ref-order', choices=('cited', 'listed'), help='numbers in the order of citation, or as the list stands; the default keeps typed numbers and otherwise uses the order of citation')
    ap.add_argument('--list-refs', action='store_true', help='show the key and text of every reference and stop')
    ap.add_argument('--list-styles', action='store_true', help='show the guessed role-to-style map and stop')
    a = ap.parse_args()
    if Path(a.out).exists() and not (a.list_styles or a.list_refs):
        raise SystemExit(f'{a.out} exists; choose a new name so nothing is overwritten')
    paper = load_json(a.paper)
    paper = link_document(paper) if paper['kind'] == 'docx' else paper
    if a.list_refs:
        print(*(f"{r['key']}: [{r['n']}] {r.get('raw') or plain(r.get('inl')) or r['fields'].get('title', '')}" for r in paper['refs']), sep='\n')
        return
    if a.refs == 'numeric' and (a.ref_order == 'cited' or not a.ref_order and paper['kind'] == 'docx' and not paper.get('numeric')):
        paper = by_citation(paper)
    with tempfile.TemporaryDirectory() as work:
        spec = load_json(a.spec) if a.spec else {}
        doc = open_template(a.template, work) if a.template else document_from_spec(spec)
        labels = {'from_template': True, **sample_labels(doc)} if a.template else {'abstract_in_front': spec.get('abstract_place') == 'page', **{k: {'text': spec[f'{k}_label'], 'own_line': spec[f'{k}_label'][-1:].isalpha()} for k in ('abstract', 'keywords') if spec.get(f'{k}_label')}}
        styles = {**guess_styles(doc), **(load_json(a.styles) if a.styles else {})}
        missing = [f'{r}: {n}' for r, n in styles.items() if n and n not in [s.name for s in doc.styles]]
        if missing:
            raise SystemExit('these styles are not in the template: ' + ', '.join(missing))
        print('styles:', *(f'{k} -> {v}' for k, v in styles.items()), sep='\n  ')
        if a.list_styles:
            print('all paragraph styles in the template:', ', '.join(s.name for s in doc.styles if s.type == 1))
            return
        writer = DocxWriter(paper, doc, styles, a.refs, a.numbers, load_json(a.ref_text) if a.ref_text else None, work, load_json(a.styles) if a.styles else (), a.cite_form or ('separate' if a.numbers == 'ieee' else 'joined'), labels)
        writer.write()
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        doc.save(a.out)
        add_footnotes(a.out, writer)
    print('wrote', a.out)
    print('CHECK BY HAND:', *(list(dict.fromkeys(paper['report'] + writer.report)) or ['nothing reported']), sep='\n  ')


if __name__ == '__main__':
    main()
