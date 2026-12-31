"""Turn a .docx or a LaTeX project into plain blocks of text for the two checkers.

On purpose this does not use the readers that the conversion uses, so a mistake there cannot hide itself here.
flatten(path) returns Paper: blocks (Block, a str with .kind and .lead), refs {id: Ref}, cites [id], mentions [(kind, number or label)], counts."""
import re
import unicodedata
from collections import Counter
import zipfile
from pathlib import Path

try:
    from lxml import etree
except ImportError:  # only Word files need it: LaTeX to LaTeX runs with plain Python
    etree = None

from bbl import ITEM, bib_file, bib_names, as_cited, label_names, only_cited, with_compiled_list
from common import A, INPUTENC, M, MC, R, W, inside, note, read_text
from flat_base import AFTER_REFS, CAPTION, CITE, END, EQ_LINK, KIND, LINK, LINK_END, LITERAL, MARK, MATH, MATH_ENVS, PRE, REFS_HEAD, REF_LIKE, ROW, STRUCK, SUB, SUP, UNLITERAL, VERBATIM, Block, Paper, Ref, Typed, fold, kind_of, number_with_letter, numbers  # noqa: F401  (some are used by the checkers through this module)
from mathconv import ACCENTS, BIGOPS, FONTS, FUNCS, IGNORED, MATRICES, SPACES, SYMBOLS
from shapes import docx_links, docx_shapes, is_layout, tex_shapes, tex_tables
from tex_read import ACCENT, DING, DROP_ARGS, KEEP_LAST, LETTERS, PASS, STYLES, SWITCHES
from tex_short import expand_short_forms
from tex_source import DROP0, balanced, expand_macros, expand_units, read_macros, without_definitions, without_lengths

# ---------------------------------------------------------------- Word side
def docx_math(el):
    """Visible characters of an equation, including those Word stores as properties."""
    out = ''
    for c in el:
        if not isinstance(c.tag, str) or c.tag.endswith('Pr'):
            continue
        name = c.tag.split('}')[1]

        def val(path, default):
            found = c.find(path)
            return found.get(M + 'val', '') if found is not None else default

        def part(tag):
            found = c.find(M + tag)
            return docx_math(found) if found is not None else ''
        if name == 't':
            out += re.sub(r'&', '', c.text or '')
        elif name == 'nary':
            out += val(f'{M}naryPr/{M}chr', '∫') + docx_math(c)
        elif name == 'd':
            out += val(f'{M}dPr/{M}begChr', '(') + val(f'{M}dPr/{M}sepChr', '|').join(docx_math(e) for e in c.findall(M + 'e')) + val(f'{M}dPr/{M}endChr', ')')
        elif name == 'f':
            out += part('num') + '/' + part('den')
        elif name == 'rad':
            out += '√' + part('deg') + part('e')
        elif name == 'acc':
            out += part('e') + ACCENT_FORM.get(val(f'{M}accPr/{M}chr', '\u0302'), '\u0302')
        elif name in ('sub', 'lim') and not (name == 'lim' and el.tag == M + 'limUpp'):
            inner = docx_math(c)
            out += SUB + inner if inner else ''
        elif name in ('sup', 'lim'):
            inner = docx_math(c)
            out += SUP + inner if inner else ''
        else:
            out += docx_math(c)
    return out


ACCENT_FORM = {**{v: v for v in ACCENTS.values()}, '\u0305': '\u0304', '¯': '\u0304', '^': '\u0302', '~': '\u0303', '→': '\u20d7', '˙': '\u0307'}


class DocxText:
    def __init__(self, z):
        self.names, self.looks, self.hidden, self.equation_marks = {}, {}, 0, set()
        if 'word/styles.xml' in z.namelist():
            for s in self.parse(z, 'word/styles.xml').iter(W + 'style'):
                name = s.find(W + 'name')
                self.names[s.get(W + 'styleId')] = (name.get(W + 'val') if name is not None else '', s.find(f'{W}pPr/{W}outlineLvl') is not None)
                base = s.find(W + 'basedOn')
                self.looks[s.get(W + 'styleId')] = (base.get(W + 'val') if base is not None else None, s.find(W + 'rPr'))

    @staticmethod
    def parse(z, name):
        return etree.fromstring(z.read(name), etree.XMLParser(resolve_entities=False, no_network=True))

    def look(self, r, name):
        """A property of a run, set on the run itself or by its character style."""
        own = r.find(W + 'rPr')
        found = own.find(W + name) if own is not None else None
        style = own.find(W + 'rStyle') if own is not None else None
        sid, seen = style.get(W + 'val') if style is not None else None, set()
        while found is None and sid in self.looks and sid not in seen:
            seen.add(sid)
            sid, pr = self.looks[sid]
            found = pr.find(W + name) if pr is not None else None
        return found

    def is_on(self, r, name):
        found = self.look(r, name)
        return found is not None and found.get(W + 'val') not in ('0', 'false', 'none')

    def kind(self, p, text):
        if any(a.tag == W + 'tc' for a in p.iterancestors()):
            return 'cell'
        ref = p.find(f'{W}pPr/{W}pStyle')
        name, outline = self.names.get(ref.get(W + 'val'), ('', False)) if ref is not None else ('', False)
        if re.search(r'caption|legend', name, re.I) or CAPTION.match(text) and len(text) < 600 and not re.match(r'\S+\s+\S+\s+(?:shows?|lists?|gives?|presents?)\b', text):
            return 'caption:tab' if re.match(r'\s*table', text, re.I) else 'caption:fig' if re.match(r'\s*fig', text, re.I) else 'caption'
        if re.search(r'^title|^paper ?title', name, re.I):
            return 'title'
        if re.search(r'refer|bibliog', name, re.I) and not re.search('head', name, re.I):
            return 'reference'
        short = len(text) < 120 and not text.rstrip().endswith(('.', ';', ','))
        if (outline or re.search(r'head|section', name, re.I)) and len(text) < 300:
            level = re.search(r'(\d)\s*$', name)
            return 'heading' + (':' + level[1] if level else '')
        return 'heading?' if short and re.match(r'(?:\d+(?:\.\d+)*|[IVX]+|[A-Z](?:\.\d+)+|[A-H])[.)]?\s+[A-Z]', text) else 'par'

    def text(self, p):
        """(text, leading bold or italic text) of a paragraph, with field codes, deletions and text boxes left out."""
        out, stack, lead, leading, raised, target = '', [], '', True, '', ''

        def visit(node, fmt):
            nonlocal out, lead, leading, raised, target
            for c in node:
                if not isinstance(c.tag, str) or c.tag in (W + 'del', W + 'moveFrom', W + 'txbxContent', MC + 'Fallback', W + 'pPr', W + 'rPr'):
                    continue
                if c.tag == W + 'r':
                    if self.is_on(c, 'vanish'):
                        self.hidden += bool(''.join(t.text or '' for t in c.iter(W + 't')).strip())
                        continue
                    vert = self.look(c, 'vertAlign')
                    raise_by = {'superscript': SUP, 'subscript': SUB}.get(vert.get(W + 'val'), '') if vert is not None else ''
                    visit(c, (raise_by + (STRUCK if self.is_on(c, 'strike') or self.is_on(c, 'dstrike') else ''), self.is_on(c, 'b') or self.is_on(c, 'i')))
                    continue
                new = ''
                if c.tag == W + 'instrText':
                    code = re.match(r'\s*REF\s+(\S+)', c.text or '')
                    target = code[1] if code else target
                elif c.tag == M + 'oMath':
                    new = MATH + docx_math(c) + END
                elif c.tag == W + 'fldChar':
                    kind = c.get(W + 'fldCharType')
                    if kind == 'begin':
                        stack.append('code')
                    elif stack:
                        stack.pop()
                        stack.extend(['shown'] if kind == 'separate' else [])
                elif c.tag == W + 't' and 'code' not in stack:
                    new = (EQ_LINK if 'shown' in stack and target in self.equation_marks else '') + (c.text or '')
                    target = ''
                elif c.tag in (W + 'tab', W + 'br', W + 'cr'):
                    new = ' '
                elif c.tag == W + 'noBreakHyphen':
                    new = '-'
                elif c.tag == W + 'sym':
                    new = '[SYM]'
                else:
                    visit(c, fmt)
                if new:
                    if new.strip():
                        leading = leading and fmt[1]
                        lead += new if leading else ''
                        out += fmt[0] if fmt[0] != raised else ''
                        raised = fmt[0]
                    out += new
        visit(p, ('', False))
        return out.strip(), lead


def word_tag(p, row, text):
    """True for '(by symmetry)' in the last cell beside an equation: words in the place of its number."""
    cells = row.findall(W + 'tc')
    return len(cells) == 3 and p in cells[2] and re.fullmatch(r'\(.{1,80}\)', text) is not None and not ''.join(cells[0].itertext()).strip()


def flatten_docx(path, superscript):
    with zipfile.ZipFile(path) as z:
        reader, names = DocxText(z), z.namelist()
        parts = [n for n in ('word/document.xml', 'word/footnotes.xml', 'word/endnotes.xml') if n in names]
        roots, links = [reader.parse(z, n) for n in parts], []
        for n, root in zip(parts, roots):
            rels = n.replace('word/', 'word/_rels/') + '.rels'
            links += docx_links(root, {r.get('Id'): r.get('Target') for r in reader.parse(z, rels) if r.get('TargetMode') == 'External'} if rels in names else {})
    body, notes, equations, numbered = [], [], 0, 0
    for mark in roots[0].iter(W + 'bookmarkStart'):
        if any(re.search(r'SEQ\s+(?:Figure|Table)\b', x.text or '') for x in mark.getparent().iter(W + 'instrText')):
            continue  # a caption may hold a formula too
        near = next((a for a in mark.iterancestors() if a.tag == W + 'tr'), None)
        near = mark.getparent() if near is None else near
        if near.find('.//' + M + 'oMath') is not None and len(near.findall(W + 'tc')) <= 3 and re.search(r'SEQ|\(\d', ''.join(x.text or '' for x in near.iter(W + 'instrText', W + 't'))):
            reader.equation_marks.add(mark.get(W + 'name'))
    used = {n.get(W + 'id') for n in roots[0].iter(W + 'footnoteReference')}, {n.get(W + 'id') for n in roots[0].iter(W + 'endnoteReference')}
    for root in roots:
        for p in root.iter(W + 'p'):
            holder = next((a for a in p.iterancestors() if a.tag in (W + 'footnote', W + 'endnote')), None)
            if holder is not None and holder.get(W + 'id') not in used[holder.tag == W + 'endnote']:
                continue  # a note without a mark in the text is not printed
            if any(a.tag == MC + 'Fallback' for a in p.iterancestors()):
                continue
            text, lead = reader.text(p)
            maths = MATH in text
            outside = re.sub(MATH + '.*?' + END, '', text, flags=re.S).strip()
            row = next((a for a in p.iterancestors() if a.tag == W + 'tr'), None)
            number = r'\(?[A-Z]?\.?\d+(?:\.\d+)?[a-z]?\)'
            if maths and re.fullmatch(number, outside):
                numbered += 1
                text = text[:text.rfind(outside)].strip()  # the number typed beside a display equation
            elif row is not None and (not maths and re.fullmatch(number, text) or word_tag(p, row, text)) and row.find('.//' + M + 'oMath') is not None and len(row.findall(W + 'tc')) <= 3:
                numbered += 1
                continue
            if text and root is roots[0]:
                display = maths and (not outside or re.fullmatch(number, outside)) and (row is None or len(row.getparent().findall(W + 'tr')) == 1)
                equations += bool(display)
                body.append(Block(text, 'math' if display else reader.kind(p, text), lead))
            elif text:
                notes.append(Block(text, 'note'))
    start = next((i for i in range(len(body) - 1, -1, -1) if REFS_HEAD.match(body[i]) and body[i].kind != 'cell'), None)
    refs, rest = {}, []
    if start is not None:
        tail = body[start + 1:]
        end = next((i for i, b in enumerate(tail) if b.kind in ('cell', 'caption', 'math') and not REF_LIKE.search(b) or b.kind == 'heading' and not re.search(r'(?:19|20)\d\d|doi|http', b) or AFTER_REFS.match(b)), len(tail))
        for b in tail[:end]:
            m = re.match(r'\s*(?:\[(\d+)\]|(\d+)[.)])\s*(.*)', b, re.S)
            if b.kind == 'reference' or REF_LIKE.search(b):
                refs[int(m[1] or m[2]) if m else len(refs) + 1] = Ref(re.sub(f'[{SUP}{SUB}{MATH}{END}]', '', m[3] if m else b))
            else:
                rest.append(b)  # not a reference: keep it in the comparison
        body, rest = body[:start], rest + tail[end:]
    with zipfile.ZipFile(path) as z:
        targets = {r.get('Id'): r.get('Target') for r in DocxText.parse(z, 'word/_rels/document.xml.rels')} if 'word/_rels/document.xml.rels' in z.namelist() else {}
        crc = {i.filename.removeprefix('word/'): i.CRC for i in z.infolist()}
    images = {crc.get(targets.get(b.get(R + 'embed')), b.get(R + 'embed')) for b in roots[0].iter(A + 'blip')}
    paper = Paper(refs, links=links, numbered=numbered, images=images, shapes=docx_shapes(roots[0]))
    if reader.hidden:
        note('hidden text in the Word file was left out of the comparison')
    find = Typed(paper, superscript)
    for b in body + rest + notes:
        paper.blocks.append(Block(find(CAPTION.sub('', b) if b.kind == 'caption' else re.sub(r'^(?:Appendix|APPENDIX) ([A-Z])[.:]?\s+(?=\S)', r'\1. ', b) if b.kind == 'heading' or b.isupper() else b), f'{b.kind}:{b.what}' + '?' * (not b.sure), b.lead))
    doc = roots[0]
    tables = [t for t in doc.iter(W + 'tbl') if not is_layout(t)]
    paper.counts = {'pictures': sum(1 for _ in doc.iter(A + 'blip')), 'tables': len(tables), 'display equations': equations, 'footnotes': 0, 'title notes': 0}
    in_title = True
    for p in doc.iter(W + 'p'):
        text = reader.text(p)[0]
        in_title = in_title and not (reader.kind(p, text).startswith('heading') and len(paper.blocks) > 1 or re.match(r'\s*(?:abstract|summary)\b', text, re.I))
        paper.counts['title notes' if in_title and any(b.kind == 'heading' for b in body) else 'footnotes'] += sum(1 for t in ('footnoteReference', 'endnoteReference') for _ in p.iter(W + t))
    return paper


# ---------------------------------------------------------------- LaTeX side
def literal(s):
    return ''.join(LITERAL.get(c, c) for c in s)


def clean_source(s):
    """Remove comments; keep % inside \\url, and turn verbatim text into literal characters."""
    out, i = [], 0
    verb = re.compile(r'\\begin\{(' + VERBATIM + r')\*?\}(.*?)\\end\{\1\*?\}', re.S)
    skip = re.compile(r'\\begin\{comment\}.*?\\end\{comment\}|\\iffalse\b.*?\\fi\b', re.S)
    inline = re.compile(r'\\(?:verb|lstinline)\*?([^A-Za-z\s{*])(.*?)\1')
    url = re.compile(r'\\(url|href|path|nolinkurl)\s*\{([^{}\n]*)\}')
    while i < len(s):
        if s[i] == '\\':
            m = verb.match(s, i)
            if m:
                out.append('\n\n' + literal(re.sub(r'^\s*(?:\[[^\]\n]*\]|\{\w+\})', '', m[2]).strip('\n')) + '\n\n')
            elif m := inline.match(s, i):
                out.append(literal(m[2]))
            elif m := url.match(s, i):
                out.append((LINK if m[1] == 'href' else '') + literal(re.sub(r'\\(.)', r'\1', m[2])) + (LINK_END if m[1] == 'href' else ''))
            elif m := skip.match(s, i):
                pass
            i, found = (m.end(), True) if m else (i + 2, False)
            if not found:
                out.append(s[i - 2:i])
        elif s[i] == '%':
            line = s.find('\n', i)
            i = len(s) if line < 0 else line + 1
            blank = re.compile(r'[ \t]*').match(s, i).end()
            i = blank if s[blank:blank + 1] != '\n' else i
            out.append('\n' if s[blank:blank + 1] == '\n' else '')
        else:
            out.append(s[i])
            i += 1
    return ''.join(out)


def load_source(path, top, folder=None, depth=0, encoding=None):
    folder = folder or path.parent
    raw = read_text(path, encoding)
    declared = re.search(r'\\usepackage\[([\w-]+)\]\{inputenc\}', raw)
    encoding = declared[1] if declared and declared[1] in INPUTENC else encoding

    def include(m):
        name = m[1].strip()
        for p in (folder / name, folder / (name + '.tex'), path.parent / name, path.parent / (name + '.tex')):
            if p.is_file() and depth < 9 and inside(top, p):
                return load_source(p, top, folder, depth + 1, encoding)
        note(f'\\input file not found: {name}')
        return ''
    return re.sub(r'\\(?:input|include|subfile)\s*\{([^}]+)\}', include, clean_source(raw))


OPTIONAL = 'abstract keywords file archiveprefix primaryclass eprintclass eprinttype langid urldate issn isbn month keyword language bibsource biburl timestamp'.split()
MONTHS = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()


def bib_refs(text):
    """{key: Ref} from a .bib file, read by counting braces."""
    out, strings = {}, {}
    for m in re.finditer(r'@(\w+)\s*\{', text):
        kind, body = m[1].lower(), text[m.end():balanced(text, m.end() - 1) - 1]
        if kind in ('comment', 'preamble'):
            continue
        parts, depth, quoted, last = [], 0, False, 0
        for i, c in enumerate(body):
            depth += (c == '{') - (c == '}')
            quoted ^= c == '"' and not depth and body[i - 1:i] != '\\'
            if c == ',' and not depth and not quoted:
                parts.append(body[last:i])
                last = i + 1
        parts.append(body[last:])
        fields = {}
        for p in parts:
            name, eq, value = p.partition('=')
            if eq:
                value = ''.join(strings.get(v.strip().lower(), v.strip()) if v.strip()[:1] not in ('{', '"') else v.strip()[1:-1] for v in re.split(r'\s#\s', value))
                fields[name.strip().lower()] = re.sub(r'\s+', ' ', value)
        if kind == 'string':
            strings.update(fields)
            continue
        names = [n.strip() for n in re.split(r'\s+and\s+', fields.get('author') or fields.get('editor', '')) if n.strip()]
        date = re.match(r'(\d{4})-(\d\d)-(\d\d)', fields.get('urldate', ''))
        sort = {'phdthesis': ' PhD thesis dissertation', 'mastersthesis': ' Master’s thesis', 'techreport': ' Tech. Rep. Technical report'}.get(kind, '')  # words the style adds by itself
        optional = ' '.join(fields.get(k, '') for k in OPTIONAL) + sort + (f' Accessed {MONTHS[int(date[2]) - 1]} {int(date[3])} {date[1]}' if date and 0 < int(date[2]) < 13 else '')
        fields = {k: literal(v.replace('\\', '')) if k in ('url', 'doi', 'eprint', 'howpublished') and not re.search(r'\\(?:url|em|emph|it|text\w+|bf|doi|href)(?![A-Za-z])', v) else v for k, v in fields.items()}
        people = lambda k: [n.strip() for n in re.split(r'\s+and\s+', fields[k]) if n.strip()]
        value = lambda k: ' '.join(map(short_name, people(k))) if k in ('author', 'editor') else fields[k]
        out[parts[0].strip()] = Ref(tex_plain(' '.join(value(k) for k in fields if k not in OPTIONAL)), tex_plain(optional), [tex_plain(family(n)) for n in names if n != 'others'], {k: tex_plain(v) for k, v in fields.items()})
    return out


def family(name):
    if name.startswith('{') and balanced(name, 0) == len(name):  # not {\O}stby
        return name.strip('{}')
    if ',' in name:
        return name.split(',')[0]
    parts = name.split()
    return ' '.join(parts[next((i for i, w in enumerate(parts) if w[0].islower()), len(parts) - 1):])


def short_name(name):
    """Given names become initials, because reference styles print them either way."""
    if name.startswith('{') and balanced(name, 0) == len(name) or name == 'others':
        return name if name != 'others' else ''
    junior = re.search(r',\s*((?:Jr|Sr|I{2,3}|IV)\b\.?)', name)
    name = name.replace(junior[0], '', 1) if junior else name
    last = family(name) + (' ' + junior[1] if junior else '')
    first = name.partition(',')[2] if ',' in name else name[:len(name) - len(family(name))]
    return last + ' ' + ' '.join(w[0] + '.' for w in re.findall(r'[^\W\d_]+', tex_plain(first)))


def tex_plain(s):
    return re.sub(f'[{SUP}{SUB}{MATH}{END}]', '', finish(commands(s))).strip()


BRACED = r'\{(?:[^{}]|\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\})*\}'
DROPPED = re.compile(r'\\(?:Description|settopmatter|newcolumntype\s*' + BRACED + r'(?:\s*\[\d\])?|definecolor\s*' + BRACED + r'\s*' + BRACED + r'|colorlet\s*' + BRACED + r'|(?:counter|number)within\*?\s*' + BRACED + r'|label|bibliographystyle|bibliography|cmidrule(?:\([^)]*\))?|pagestyle|thispagestyle|graphicspath|color|rowcolor|cellcolor|cline|orcid|fontsize\s*' + BRACED + r'|includegraphics|vspace|hspace|addcontentsline\s*' + BRACED + r'\s*' + BRACED + r'|captionsetup|nocite|markboth\s*' + BRACED + r')\*?\s*(?:\[[^\]]*\])?\s*' + BRACED + r'|\\(?:setlength|addtolength|renewcommand|setcounter|addtocounter)\*?\s*(?:\\\w+|' + BRACED + r')\s*(?:' + BRACED + r'|\\\w+)')
SKIP_ARGS = re.compile(r'\\textcolor\s*' + BRACED + r'|\\multirow(?:\[\w\])?\s*' + BRACED + r'(?:\[[^\]]*\])?\s*' + BRACED + r'|\\multicolumn\s*' + BRACED + r'\s*' + BRACED + r'|\\(?:resizebox\*?\s*' + BRACED + r'|scalebox)\s*' + BRACED + r'|\\(?:foreignlanguage|parbox(?:\[\w\])?|colorbox|raisebox|rotatebox)\s*' + BRACED)
SPACING = set('quad qquad newline linebreak hfill hspace vspace smallskip medskip bigskip par tab enspace space'.split())


PLAIN_MATHS = {*FONTS, *IGNORED, *SPACES, *ACCENTS} | set('left right middle text textrm textit textbf textnormal textsc mbox operatorname mathop mathbin mathrel mathord mathopen mathclose mathnormal mathchoice underbrace overbrace underline overline substack boxed ensuremath hbox lrm big Big bigg Bigg bigl bigr Bigl Bigr biggl biggr Biggl Biggr allowdisplaybreaks intertext shortintertext color textcolor phantom hphantom vphantom mathstrut strut dfrac tfrac frac sqrt binom label tag nonumber notag cr hline noalign protect displaylimits rm bf it cal sf tt'.split())
PLAIN_TEXT = {*STYLES, *SWITCHES, *PASS, *DROP0, *DROP_ARGS, *KEEP_LAST} | set('footnotemark item begin end author title email maketitle hskip vskip newblock bibitem and IEEEauthorblockN IEEEauthorblockA IEEEauthorrefmark inst institute keywords abstract authorrunning titlerunning'.split())


def commands(s, maths=False, unknown=None):
    """Replace LaTeX commands by the characters they print."""
    s = re.sub(r'\\(makecell|shortstack|thead)\*?\s*\[[^\]]*\]', r'\\\1', s)
    s = re.sub(r'\\\\(?:\s*\*)?(?:\s*\[[^\]]*\])?', ' ', SKIP_ARGS.sub('', DROPPED.sub('', s)))
    s = re.sub(r'\\begin\s*\{(?:minipage|adjustbox|spacing|subfigure|multicols|wrapfigure)\*?\}(?:\s*\[[^\]]*\])*\s*' + BRACED + r'(?:\s*' + BRACED + ')?', ' ', s)
    for env, (beg, end) in MATRICES.items():
        s = s.replace(r'\begin{%s}' % env, literal(beg or '')).replace(r'\end{%s}' % env, literal(end or ''))
    s = re.sub(r'\\begin\{d?cases\}', LITERAL['{'], s)
    s = re.sub(r'\\(?:begin|end)\s*\{[^}]*\}(?:\s*\[[^\]]*\])?', ' ', s)
    if maths:
        for _ in range(4):
            s = re.sub(r'\\(?:overset|stackrel)\s*(' + BRACED + r')\s*(' + BRACED + ')', r'{\2}^\1', s)
            s = re.sub(r'\\underset\s*(' + BRACED + r')\s*(' + BRACED + ')', r'{\2}_\1', s)
            s = re.sub(r'\\[dtc]?frac\s*(' + BRACED + r'|\w)\s*(' + BRACED + r'|\w)', r'{\1/\2}', s)
            s = re.sub(r'\\binom\s*(' + BRACED + r'|\w)\s*(' + BRACED + r'|\w)', r'(\1/\2)', s)
            s = re.sub(r'\\sqrt\s*(?:\[([^\]]*)\])?\s*(' + BRACED + r'|\w|\\\w+)', r'√\1\2', s)
            s = re.sub(r'\\(' + '|'.join(ACCENTS) + r'|overline)(?![A-Za-z])\s*(' + BRACED + r'|\w|\\[A-Za-z]+)', lambda m: '{%s}%s' % (m[2], ACCENTS.get(m[1], '\u0304')), s)
        unit = r'(?:' + BRACED + r"|\\[A-Za-z]+|[^\\{}\s^_])"
        s = re.sub(r'\^\s*(' + unit + r')\s*_\s*(' + unit + ')', r'_\2^\1', s)
    s = re.sub(r'''\\([`'^"~=.])\s*(?:\{\s*(\\?[A-Za-z])\s*\}|(\\?[A-Za-z]))|\\([uvHckrdb])(?:\s*\{\s*(\\?[A-Za-z])\s*\}|\s+([A-Za-z]))''', lambda m: unicodedata.normalize('NFC', (m[2] or m[3] or m[5] or m[6]).lstrip('\\') + ACCENT[m[1] or m[4]]), s)
    s = re.sub(r'\\ding\s*\{(\d+)\}', lambda m: DING.get(m[1], ''), s)
    s = re.sub(r'\\hyperref\s*\[[^\]]*\]', '', s)
    s = re.sub(r'\\enquote\s*(' + BRACED + ')', r'“\1”', s)
    s = re.sub(r'\\(?:left|right|middle|big|Big|bigg|Bigg)[lrm]?\s*\.', '', s)
    s = re.sub(r'\\([%&#_${}])', lambda m: LITERAL[m[1]], s)
    s = re.sub(r'\\([,;: ]|\n)', ' ', s)
    s = re.sub(r'\\[!/@()\[\]-]', '', s)
    s = re.sub(r'\\\|', '|', s)

    def word(m):
        name = m[1].rstrip('*')
        if name == 'textsuperscript':
            return SUP
        if name == 'textsubscript':
            return SUB
        if name in ('sout', 'st'):
            return STRUCK
        found = LETTERS.get(name) if not maths else None
        star = literal('*') if maths and m[1].endswith('*') and not name.startswith('operatorname') else ''  # \gamma*x is a product
        found = found or SYMBOLS.get(name) or BIGOPS.get(name) or LETTERS.get(name)
        if found or name in SPACING or name in FUNCS and maths:
            return literal(found) + star if found else name if name in FUNCS and maths else ' '
        if maths and name not in PLAIN_MATHS:
            return literal('\\') + name  # a sign this script does not know must still differ from another one
        if unknown is not None and name not in PLAIN_TEXT:
            unknown[name] += 1
        return ''
    s = re.sub(r'\\([A-Za-z@]+\*?)(?:\{\}|[ \t]*\n?[ \t]*)', word, s)
    s = s.replace('~', ' ').replace('---', '—').replace('--', '–').replace('``', '“').replace("''", '”').replace('`', '‘')
    return re.sub(r'[{}$&]', '', s.replace('^', SUP).replace('_', SUB))


def finish(s):
    return re.sub('[%s-%s]' % (chr(0xe200), chr(0xe200 + len(LITERAL))), lambda m: UNLITERAL.get(m[0], ''), s)


CITES = re.compile(r'(\(\s*)?\\([a-zA-Z]*[cC]ite[a-zA-Z]*)\*?\s*(?:\[([^\]]*)\]\s*)?(?:\[([^\]]*)\]\s*)?\{([^}]*)\}(?(1)(\s*\))?)')
REFS = re.compile(r'(?:(?<![A-Za-z\\])((?i:' + KIND + r')))?(?:[\s~]|\\[,;:! ])*(?P<pair>\((?=\\ref\*?\s*\{[^}]*\}\)))?\\(?P<how>ref|eqref|autoref|[cC]ref|vref|subref)\*?\s*\{(?P<label>[^}]*)\}(?(pair)\))(?P<letter>[a-h](?![A-Za-z]))?')  # (\ref{x}) is the same as \eqref{x}


class TexText:
    def __init__(self, paper, kinds, superscript):
        self.paper, self.kinds, self.typed, self.vault = paper, kinds, Typed(paper, superscript), []

    def store(self, tex):
        """Formulas wait here while the text is cut at paragraphs and cells."""
        self.vault.append(re.sub(r'(?<!\\)&|\\\\(?:\s*\[[^\]]*\])?', '', tex))
        return f'{MATH}{len(self.vault) - 1}{END}'

    def cite(self, m):
        name = m[2].lower()
        keys = [k.strip() for k in m[5].split(',') if k.strip()]
        if name == 'nocite':
            self.paper.nocite |= set(keys)
            return ''
        pre, post = (m[3], m[4]) if m[4] is not None else ('', m[3])
        names = ', '.join(self.names(k) for k in keys)
        if name.startswith('citeauthor'):
            return (m[1] or '') + names + (m[6] or '')
        mark = self.typed.cite([k for k in keys if k in self.paper.refs])
        textual = name in ('citet', 'textcite', 'citealt', 'shortcitea')
        lost = [k for k in keys if k not in self.paper.refs]
        text = (names if textual else '') + (pre + ' ' if pre else '') + (mark if not lost else '[?]' + mark) + (self.typed.note(finish(commands(post)).strip()) if post else '')
        if pre and not m[1] and name in ('citep', 'parencite', 'autocite') and not re.fullmatch(PRE + r'[\s~]*', pre, re.I):
            return f'({text})'  # these commands print the brackets themselves: (KS relation; [4])
        return text if name.startswith('citeyear') and m[1] and m[6] else (m[1] or '') + text + (m[6] or '')

    def names(self, key):
        if key in self.paper.refs and self.paper.refs[key].cited_as:
            return literal(self.paper.refs[key].cited_as)
        n = self.paper.refs[key].names if key in self.paper.refs else []
        if re.search(r'\bothers$', self.paper.refs[key].fields.get('author', '') if n else ''):
            return literal(f'{n[0]} et al.')
        return literal(n[0] if len(n) == 1 else f'{n[0]} and {n[1]}' if len(n) == 2 else f'{n[0]} et al.' if n else '')

    def ref(self, m):
        labels = [x.strip() for x in m['label'].split(',')]
        kind = kind_of(m[1]) if m[1] else self.kinds.get(labels[0], '?')
        self.paper.mentions += [(kind, l + (LETTER + m['letter'] if m['letter'] else '')) for l in labels]
        lead = re.match(r'(?:[\s~]|\\[,;:! ])*', m[0])[0] if not m[1] else ''
        return lead + MARK[kind if m[1] or m['how'] in ('autoref', 'cref', 'Cref', 'vref') else '?']

    def __call__(self, s):
        maths = []

        def keep(m):
            maths.append(MATH + commands(self.vault[int(m[1])], True) + END)
            return f'\ue110{len(maths) - 1}\ue111'
        s = CITES.sub(self.cite, s)
        s = re.sub(r'\\ref\*?\s*\{[^}]*\}\s*(?=\(?\\subref\b)', '', s)  # Figure \ref{fig:a}\subref{fig:b} is one mention: 1b
        s = REFS.sub(self.ref, s)
        s = re.sub(r'(' + '|'.join(MARK.values()) + r')(?:(?:\s|~)*(?:,|and|to|--?|\\&)*(?:\s|~)*' + MARK['?'] + ')+', r'\1', s)
        s = re.sub(r'\\pageref\*?\s*\{[^}]*\}', '0', s)
        s = re.sub(MATH + r'(\d+)' + END, keep, s)
        s = re.sub(r'[ \t\n]+', ' ', finish(commands(s, unknown=self.paper.unknown)))
        s = re.sub('\ue110(\\d+)\ue111', lambda m: finish(maths[int(m[1])]), s)
        return self.typed(s).strip()


LETTER = '\ue135'  # between a label and the letter typed behind it: \ref{fig:a}b
THEOREMS = ('theorem', 'lemma', 'corollary', 'proposition', 'definition', 'remark', 'example', 'conjecture')


def print_theorems(body, src):
    """\\begin{lemma}[Bound] as the words LaTeX prints: Lemma 2 (Bound)."""
    known = {k: (k.capitalize(), k, '') for k in THEOREMS}
    for star, env, like, words, inside_of in re.findall(r'\\newtheorem(\*?)\s*\{(\w+)\}\s*(?:\[(\w+)\])?\s*\{([^}]*)\}\s*(?:\[(\w+)\])?', src):
        known[env] = (words, '' if star else known[like][1] if like in known else env, inside_of or (known[like][2] if like in known else ''))
    if re.search(r'\\documentclass\s*\[[^\]]*envcountsame', src):  # llncs: all statements share one counter
        known.update({k: (known[k][0], 'theorem', known[k][2]) for k in THEOREMS if f'{{{k}}}' not in ''.join(re.findall(r'\\newtheorem\*?\s*\{\w+\}', src)) and k != 'proof'})
    count, names = Counter(), {}

    def opening(m):
        words, counter, inside_of = known[m[1]]
        number = ''
        if counter and not m[2]:
            before = body[:m.start()]
            section = len(re.findall(r'\\section\s*[\[{]', before))
            place = chr(64 + len(re.findall(r'\\section\s*[\[{]', before.split('\\appendix')[-1]))) if '\\appendix' in before else str(section)
            place = place + '.' if inside_of else ''
            count[counter, place] += 1
            number = f' {place}{count[counter, place]}'
            names.update({m[4]: (words, number.strip())} if m[4] else {})
        return r'\textbf{%s%s%s.} ' % (words, number, f' ({m[3]})' if m[3] else '')
    known['proof'] = known.get('proof', ('Proof', '', ''))
    out = re.sub(r'\\begin\s*\{(' + '|'.join(known) + r')(\*?)\}\s*(?:\[((?:[^\[\]{}]|' + BRACED + r')*)\])?\s*(?:\\label\s*\{([^}]*)\})?\s*', opening, body)
    out = re.sub(r'\\end\s*\{(?:' + '|'.join(known) + r')\*?\}', '\n\n', out)
    word = lambda how, k: {'cref': names[k][0].lower() + ' ', 'Cref': names[k][0] + ' ', 'autoref': names[k][0] + ' '}.get(how, '') + names[k][1]
    return re.sub(r'\\(ref|autoref|[cC]ref)\*?\s*\{([^}]*)\}', lambda m: word(m[1], m[2]) if m[2] in names else m[0], out)


def label_kinds(body):
    kinds, stack, last = {}, [], 'sec'
    for m in re.finditer(r'\\(begin|end)\s*\{(\w+)\*?\}|\\(?:(?:sub)*section|paragraph|chapter|appendix)\b|\\label\s*\{([^}]*)\}', body):
        if m[3] is not None:
            kinds[m[3]] = next((k for k in reversed(stack) if k), last)
        elif m[1] == 'begin':
            stack.append('alg' if 'algorithm' in m[2] else 'fig' if 'figure' in m[2] else 'tab' if 'table' in m[2] else 'eq' if re.fullmatch(MATH_ENVS + '|subequations', m[2]) else None)
        elif m[1] and stack:
            stack.pop()
    return kinds


AND_KEY = '\ue143'
OFF = '\ue10f'  # a line whose number was switched off


def maths_block(m, store, numbers):
    """A display equation becomes one block for each line, without its labels."""
    if m[1] is not None:
        body = re.sub(r'\\(?:nonumber|notag)\b', OFF, m[2]) if m[1] else ''
        body = re.sub(r'\\label\s*\{[^}]*\}|\\tag\*?\s*' + BRACED, '', re.sub(r'^\s*\{\d+\}', '', body) if m[1] == 'alignat' else body)
    else:
        body = m[3] if m[3] is not None else m[4]
    several = m[1] in ('align', 'gather', 'eqnarray', 'alignat', 'flalign')
    without = m[1] in (None, 'displaymath', 'math') or m[0][:m[0].find('}')].endswith('*')
    rows, depth, last = [], 0, 0
    for r in re.finditer(r'\\(begin|end)\{|\\\\(?:\s*\[[^\]]*\])?', body):
        depth += {'begin': 1, 'end': -1}.get(r[1], 0)
        if not r[1] and not depth:
            rows.append(body[last:r.start()])
            last = r.end()
    rows = [x for x in rows + [body[last:]] if x.strip()]
    if without and m[1]:
        numbers += [len(re.findall(r'\\tag\*?\s*\{', m[2]))]
    if not without:
        numbers += [sum(OFF not in x for x in rows) if several else int(OFF not in m[2])]
    return '\n\n' + '\n\n'.join(ROW + store(x.replace(OFF, '')) for x in rows) + '\n\n'


SPLIT = re.compile(r'\n[ \t]*\n|\\par\b|\\item\b(?:\s*\[([^\]]*)\])?|\\(begin|end)\s*\{([^}]*)\}|(?<!\\)&|\\\\(?:\s*\*)?(?:\s*\[[^\]]*\])?|\\(?:tabularnewline|and|And|AND)\b')
FLOATING = re.compile(r'\\begin\s*\{(figure|table|sidewaystable|sidewaysfigure)(\*?)\}.*?\\end\s*\{\1\2\}', re.S)
HEADS = re.compile(r'\\(abstract|part|chapter|section|subsection|subsubsection|paragraph|subparagraph|title|subtitle|author|affiliation|affil|address|institute|email|keywords|caption|captionof\s*\{\w+\}|subcaption)\*?\s*(?:\[[^\]]*\]\s*)?(?=\{)')
NOTES = re.compile(r'\\(?:footnote|footnotetext|authornote|thanks|tablefootnote)\s*(?:\[[^\]]*\]\s*)?(?=\{)')


def floats_behind(body):
    """Figures and tables in their order behind the running text: where they stand in the source is layout."""
    found = []
    text = FLOATING.sub(lambda m: found.append(m[0]) or '\n\n', body)
    return text + '\n\n' + '\n\n'.join(sorted(found, key=lambda x: 'table' in x[:20]))  # the two kinds are counted apart


def flatten_tex(path, superscript, top=None, aux=None, apart=False):
    path = Path(path).resolve()
    top = Path(top).resolve() if top else path.parent
    src = re.sub(r'\\IEEEauthorrefmark\b', r'\\textsuperscript', with_compiled_list(without_lengths(expand_units(expand_short_forms(load_source(path, top), path.parent, top), [])), path, top))
    macros = read_macros(src)
    pre, found, body = src.partition(r'\begin{document}')
    pre, body = (pre, body.split(r'\end{document}')[0]) if found else ('', src)
    front = ''.join(pre[m.start():balanced(pre, m.end())] + '\n\n' for m in HEADS.finditer(pre) if m[1] not in ('section', 'caption'))
    body = re.sub(r'\\(?:re)?(?:newcommand|providecommand)\*?\s*(?:\\\w+|\{\\\w+\})\s*(?:\[\d\])?\s*(?:\[[^\]]*\])?\s*' + BRACED + r'|\\authornotemark(?:\[[^\]]*\])?', '', front + body)
    body = re.sub(r'\\ccsdesc\s*(?:\[\d*\])?', '', expand_macros(without_definitions(body), macros))
    if re.search(r'\\begin\{(tikzpicture|pgfpicture)\}', body):
        note('drawings made in LaTeX (tikz) are not compared: look at them')
        body = re.sub(r'\\begin\{(tikzpicture|pgfpicture)\}.*?\\end\{\1\}', ' ', body, flags=re.S)
    body = re.sub(r'\\begin\{CCSXML\}.*?\\end\{CCSXML\}', ' ', print_theorems(body, src), flags=re.S)  # not printed
    body = floats_behind(body) if apart else body
    refs = {}
    for n in bib_names(src):
        p = bib_file(path.parent, n)
        if p.is_file() and inside(top, p):
            refs.update(as_cited(bib_refs(only_cited(read_text(p), src)), src))
        else:
            note(f'bibliography file not found: {n}')
    for m in re.finditer(ITEM.pattern + r'(.*?)(?=\\bibitem|\\end\{thebib)', body, re.S):
        refs[m[2].strip()] = Ref(re.sub(r'\s+', ' ', tex_plain(m[3])), **dict(zip(('names', 'cited_as'), label_names(tex_plain(m[1] or '')))))
    body = re.sub(r'\\begin\{thebibliography\}.*?\\end\{thebibliography\}', '\n\n', body, flags=re.S)
    refs = {k.replace('&', AND_KEY): r for k, r in refs.items()}  # keys such as 2007A&A...469 must not end a table cell
    body = CITES.sub(lambda m: m[0].replace(m[5], m[5].replace('&', AND_KEY)), body)
    counts = {'pictures': len(re.findall(r'\\includegraphics', body)), 'tables': len(tex_tables(body)), 'display equations': 0, 'footnotes': len(re.findall(r'\\(?:footnote|footnotetext|tablefootnote)\s*[\[{]', body)), 'title notes': len(re.findall(r'\\(?:thanks|authornote)\s*[\[{]', body))}
    links = [finish(x) for x in re.findall(LINK + '(.*?)' + LINK_END, body, re.S)]
    body = re.sub(LINK + '.*?' + LINK_END, '', body, flags=re.S)
    paper = Paper(refs, linked=True, links=links, nocite={k.strip() for m in re.finditer(r'\\nocite\s*\{([^}]*)\}', body) for k in m[1].split(',')})
    text, numbers = TexText(paper, label_kinds(body), superscript), []
    body = re.sub(r'\\(?:makecell|shortstack|thead)\*?\s*(?:\[[^\]]*\]\s*)?(' + BRACED + ')', lambda m: re.sub(r'\\\\(?:\s*\[[^\]]*\])?', r'\\newline ', m[1]), body)  # lines of one cell
    body = re.sub(r'\\(?:subfloat|subfigure)\s*\[((?:[^\[\]{}]|' + BRACED + r')*)\]\s*(?=\{)', lambda m: r'\subcaption{%s} ' % m[1], body)
    body = re.sub(r'\\subcaptionbox\s*(' + BRACED + ')', r'\\subcaption\1 ', body)
    body = re.sub(r'\\begin\s*\{(' + MATH_ENVS + r')\*?\}(.*?)\\end\s*\{\1\*?\}|(?<!(?<!\\)\\)\\\[(.*?)\\\]|(?<!(?<!\\)\\)\$\$(.*?)(?<!(?<!\\)\\)\$\$', lambda m: maths_block(m, text.store, numbers), body, flags=re.S)
    paper.numbered, paper.images = sum(numbers), {Path(n).stem for n in re.findall(r'\\includegraphics\*?\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}', body)}
    body = re.sub(r'(?<!(?<!\\)\\)\$((?:[^$\\]|\\.)+)\$|(?<!(?<!\\)\\)\\\((.*?)\\\)', lambda m: text.store(m[1] or m[2]), body, flags=re.S)
    while m := re.search(r'\\ensuremath\s*(?=\{)', body):  # in the text; those inside a formula are stored already
        end = balanced(body, m.end())
        body = body[:m.start()] + text.store(body[m.end() + 1:end - 1]) + body[end:]
    notes = []
    while m := NOTES.search(body):
        end = balanced(body, m.end())
        notes.append(body[m.end() + 1:end - 1])
        body = body[:m.start()] + body[end:]
    paper.shapes = tex_shapes(body, lambda c: re.sub('[%s%s{}]' % (MATH, END), '', finish(commands(re.sub(r'\\cite\w*', '', c)))))
    paper.blocks = [b for kind, piece in pieces(body) + [('note', n) for n in notes] if (b := tex_block(kind, piece, text))]
    paper.counts['display equations'] = sum(b.kind == 'math' for b in paper.blocks)
    paper.counts = {**counts, **paper.counts}
    paper.mentions = numbered(paper, aux or path.with_suffix('.aux'))
    return paper


LEVELS = {'part': 0, 'chapter': 1, 'section': 2, 'subsection': 3, 'subsubsection': 4}


def pieces(body):
    """Cut the source into (kind, text) at paragraphs, cells, headings and captions."""
    out, pos, start, cell, abstract, what = [], 0, 0, 0, False, ''

    def push(end):
        out.append(('cell' if cell else 'abstract' if abstract else 'par', body[start:end]))
    while True:
        a, b = SPLIT.search(body, pos), HEADS.search(body, pos)
        m = min((x for x in (a, b) if x), key=lambda x: x.start(), default=None)
        if not m:
            push(len(body))
            return out
        push(m.start())
        if m is b:
            end = balanced(body, m.end())
            name = m[1].split('{')[0].strip()
            inner = body[m.end() + 1:end - 1]
            if name in ('paragraph', 'subparagraph'):
                body = body[:m.start()] + '\n\n' + r'\textbf{' + inner + '} ' + body[end:]
                pos = start = m.start() + 2
                pos = balanced(body, start + 7)
                continue
            kind = f'caption:{what}' if 'caption' in name else name if name in ('title', 'abstract') else f'heading:{LEVELS.get(name, "")}' if name not in ('author', 'affiliation', 'affil', 'address', 'institute', 'email', 'keywords') else 'par'
            kind = 'par:keywords' if name == 'keywords' else kind
            out += [(kind, x) for x in (re.split(r'\\and\b|\\And\b|\\AND\b|\\\\', inner) if kind == 'par' else [inner])]
            pos = start = end
            continue
        pos = start = m.end()
        if m[2]:
            env = m[3].rstrip('*')
            abstract = m[2] == 'begin' if env == 'abstract' else abstract
            what = 'tab' if env in ('table', 'longtable', 'wraptable', 'sidewaystable') else 'fig' if env in ('figure', 'wrapfigure', 'sidewaysfigure') else what
            if env in ('tabular', 'tabularx', 'tabulary', 'longtable'):
                cell += 1 if m[2] == 'begin' else -1
                if m[2] == 'begin':
                    for _ in range(2 if env in ('tabularx', 'tabulary') or m[3] == 'tabular*' else 1):
                        pos = re.compile(r'\s*(?:\[[^\]]*\])?\s*').match(body, pos).end()
                        pos = balanced(body, pos)
                    start = pos
            elif m[2] == 'begin':
                pos = start = re.compile(r'(?:\s*\[[^\]\n]*\])?(?:\s*\{[^{}\n]*\}){0,2}' if env in ('wrapfigure', 'wraptable') else r'(?:\s*\[[^\]\n]*\])?(?:\s*\{[^{}\n]*\})?' if env in ('minipage', 'subfigure', 'multicols', 'adjustbox', 'figure', 'table') else r'\s*(?:\[(?:label|left|no|\w+=)[^\]]*\])?').match(body, pos).end()
                if env in ('acks', 'acknowledgments', 'acknowledgements'):
                    out.append(('heading', 'Acknowledgments'))
        elif m[1]:
            body = body[:pos] + r'\textbf{' + m[1] + '} ' + body[pos:]


def tex_block(kind, piece, text):
    if ROW in piece:
        kind, piece = 'math', piece.replace(ROW, '')
    lead = re.match(r'\s*(?:\\noindent\s*)?\\(?:textbf|textit|emph|textsc)\s*(?=\{)', piece)
    shown = text(piece)
    if not shown.strip(MATH + END + ' '):
        return None
    lead = finish(commands(re.sub(r'\$|' + MATH + r'\d+' + END, '', piece[lead.end():balanced(piece, lead.end())]))) if lead and kind == 'par' else ''
    return Block(shown, kind, lead)


def numbered(paper, aux):
    """Labels become the numbers LaTeX printed, when the paper has been compiled."""
    aux = Path(aux)
    if not aux.is_file():
        return paper.mentions
    texts = [read_text(p) for p in [aux] + [aux.parent / n for n in re.findall(r'\\@input\{([^}]*)\}', read_text(aux))] if p.is_file()]
    labels = {m[1]: re.sub(r'[{}\\]|relax', '', m[2]).strip() for t in texts for m in re.finditer(r'\\newlabel\{([^}]*)\}\{\{((?:[^{}]|\{[^{}]*\})*)\}', t)}
    paper.linked, paper.keys = False, list(paper.mentions)
    out = []
    for k, n in paper.mentions:
        label, _, letter = n.partition(LETTER)
        out.append((k, number_with_letter(labels[label]) + letter if labels.get(label) else n if re.fullmatch(r'[\d.]+[a-h]?', n) else '??'))
    return out


def flatten(path, superscript=False, top=None, aux=None, apart=False):
    path = Path(path)
    if path.suffix.lower() == '.tex':
        return flatten_tex(path, superscript, top, aux, apart)
    if path.suffix.lower() == '.docx':
        return flatten_docx(path, superscript)
    raise SystemExit(f'{path}: give a .docx or the main .tex file')
