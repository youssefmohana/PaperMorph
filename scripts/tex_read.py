"""Read a LaTeX paper (main .tex) into the shared paper structure."""
import re
import unicodedata
from pathlib import Path

from common import INPUTENC, NOTES, inside, merge_runs, plain, read_text, slug, strip_inl, text_run, unique_labels, walk_inlines, with_nested
from bbl import ITEM, bib_file, bib_names, as_cited, label_names, only_cited, with_compiled_list
from mathconv import SYMBOLS
from refs import flat, parse_bib
import tex_keep
from tex_floats import separate
from tex_short import expand_short_forms
from tex_source import DROP0, balanced, expand_inputs, expand_macros, expand_units, read_macros, without_definitions, without_lengths

ACCENT = {"'": '\u0301', '`': '\u0300', '^': '\u0302', '"': '\u0308', '~': '\u0303', '=': '\u0304', '.': '\u0307', 'u': '\u0306', 'v': '\u030c', 'H': '\u030b', 'c': '\u0327', 'k': '\u0328', 'r': '\u030a', 'd': '\u0323', 'b': '\u0331'}
LETTERS = {'ss': 'ß', 'ae': 'æ', 'AE': 'Æ', 'oe': 'œ', 'OE': 'Œ', 'o': 'ø', 'O': 'Ø', 'l': 'ł', 'L': 'Ł', 'aa': 'å', 'AA': 'Å', 'i': 'ı', 'j': 'ȷ', 'dh': 'ð', 'DH': 'Ð', 'th': 'þ', 'TH': 'Þ', 'dj': 'đ',
           'S': '§', 'P': '¶', 'dag': '†', 'ddag': '‡', 'copyright': '©', 'pounds': '£', 'ldots': '…', 'dots': '…', 'textellipsis': '…', 'textbackslash': '\\', 'textasciitilde': '~', 'textasciicircum': '^', 'textbar': '|', 'textless': '<',
           'textgreater': '>', 'textemdash': '—', 'textendash': '–', 'textbullet': '•', 'textregistered': '®', 'texttrademark': '™', 'textcopyright': '©', 'texteuro': '€', 'euro': '€', 'textdegree': '°', 'textquotedblleft': '“',
           'textquotedblright': '”', 'textquoteleft': '‘', 'textquoteright': '’', 'textunderscore': '_', 'LaTeX': 'LaTeX', 'TeX': 'TeX', 'BibTeX': 'BibTeX', 'quad': '\u2003', 'qquad': '\u2003', 'textperiodcentered': '·', 'textdollar': '$',
           'quotedblbase': '„', 'guillemotleft': '«', 'guillemotright': '»', 'slash': '/', 'textminus': '−', 'checkmark': '✓', 'textsection': '§', 'textdagger': '†', 'textdaggerdbl': '‡', 'newline': '\n', 'linebreak': '\n', 'cmark': '✓', 'xmark': '✗'}
DING = {'51': '✓', '52': '✔', '55': '✗', '56': '✘'}
STYLES = {'textbf': 'b', 'textit': 'i', 'emph': 'i', 'textsl': 'i', 'texttt': 'mono', 'textsc': 'sc', 'underline': 'u', 'textsuperscript': 'sup', 'textsubscript': 'sub', 'uline': 'u', 'sout': 'strike', 'st': 'strike'}
SWITCHES = {'bfseries': 'b', 'bf': 'b', 'itshape': 'i', 'it': 'i', 'em': 'i', 'ttfamily': 'mono', 'tt': 'mono', 'scshape': 'sc', 'sc': 'sc'}
PASS = {'textrm', 'textsf', 'textnormal', 'textup', 'textmd', 'mbox', 'text', 'centerline', 'uppercase', 'MakeUppercase', 'hbox', 'ensuremath', 'title', 'IEEEPARstart', 'thanks', 'enquote', 'RaggedRight', 'makecell', 'shortstack', 'revision', 'added', 'city', 'country', 'state', 'institution', 'department', 'streetaddress', 'postcode', 'orcid', 'orcidID', 'corresp', 'fnm', 'sur', 'orgname', 'orgdiv', 'orgaddress', 'postalcode', 'received', 'hfil'}
DROP_ARGS = {'counterwithin': 2, 'newcolumntype': 2,  'numberwithin': 2, 'vspace': 1, 'hspace': 1, 'setlength': 2, 'addtolength': 2, 'label': 1, 'cmidrule': 1, 'cline': 1, 'pagestyle': 1, 'thispagestyle': 1, 'bibliographystyle': 1, 'bibliography': 1, 'nocite': 1, 'index': 1, 'phantom': 1, 'hphantom': 1, 'vphantom': 1,
             'settopmatter': 1, 'setcounter': 2, 'addtocounter': 2, 'renewcommand': 2, 'newcommand': 2, 'usepackage': 1, 'markboth': 2, 'markright': 1, 'Description': 1, 'captionsetup': 1, 'color': 1, 'rowcolor': 1, 'cellcolor': 1, 'columncolor': 1, 'definecolor': 3, 'fontsize': 2, 'includepdf': 1,
             'enlargethispage': 1, 'IEEEtriggeratref': 1, 'IEEEtriggercmd': 1, 'hypersetup': 1, 'graphicspath': 1, 'DeclareGraphicsExtensions': 1, 'hyphenation': 1, 'balance': 0, 'rule': 2, 'theoremstyle': 1, 'newtheorem': 2, 'addcontentsline': 3, 'phantomsection': 0, 'arrayrulecolor': 1, 'refstepcounter': 1, 'cortext': 1, 'authornotemark': 0, 'char': 0, 'ContinuedFloat': 0, 'subcaption': 1}
KEEP_LAST = {'textcolor': 2, 'colorbox': 2, 'resizebox': 3, 'scalebox': 2, 'parbox': 2, 'raisebox': 2, 'rotatebox': 2, 'makebox': 1, 'fbox': 1, 'framebox': 1, 'adjustbox': 2, 'foreignlanguage': 2, 'fcolorbox': 3, 'texorpdfstring': 2, 'hl': 1, 'minipage': 1}
SUBS_HERE = '\ue1fe'
STANDARD_THEOREMS = ('theorem', 'lemma', 'corollary', 'proposition', 'definition', 'remark', 'example', 'conjecture')  # many classes define these
TAG = r'\\tag\*?\s*\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}'
REFS_HERE = '\ue1ff'  # stands where the reference list is printed
CITE_MODES = {'textual': ('citet', 'Citet', 'textcite', 'Textcite', 'shortciteA'), 'author': ('citeauthor', 'Citeauthor'), 'year': ('citeyear',), 'yearpar': ('citeyearpar',), 'alt': ('citealt',), 'alp': ('citealp', 'citenum')}
SWITCH_GROUP = re.compile(r'\{\s*(?:\\(?:tiny|scriptsize|footnotesize|small|normalsize|large|Large|centering|raggedright|raggedleft|sffamily|rmfamily|setlength\s*\{?\\\w+\}?\s*\{[^}]*\}|renewcommand\s*\{?\\\w+\}?\s*\{[^}]*\})\s*)+')
SECTIONS = {'part': 1, 'chapter': 1, 'section': 1, 'subsection': 2, 'subsubsection': 3, 'paragraph': 4, 'subparagraph': 5}
MATH_ENVS = {'equation', 'align', 'gather', 'multline', 'eqnarray', 'displaymath', 'alignat', 'flalign', 'math', 'dmath'}
FRONT = {'title': 'title', 'subtitle': 'subtitle', 'author': 'author', 'affiliation': 'author', 'affil': 'author', 'address': 'author', 'email': 'author', 'institute': 'author', 'keywords': 'keywords', 'abstract': 'abstract', 'IEEEauthorblockN': 'author', 'IEEEauthorblockA': 'author', 'date': None}
TOKEN = re.compile(r'\\[A-Za-z@]+\*?|\\\n|\\.|\$\$|[{}$&~\[\]]|\n[ \t]*\n\s*|``|\'\'|---?|[^\\{}$&~\[\]\n`\'-]+|.', re.S)


def one_mark(rows):
    """eqnarray sets its relation between two &: 'a &:=& b'. In aligned the second & would throw b into the next column."""
    return re.sub(r'(?<!\\)&\s*((?:[^&\\]|\\[A-Za-z]+|\\[,;:! ]){0,8}?)\s*(?<!\\)&', lambda m: '&' + m[1] + ' ', rows)


def simple_math(tex, flags):
    """$^\\circ$, m$^3$ and $\\times$ are ordinary characters in Word; as an equation they would stand in a gap."""
    if re.fullmatch(r'\{?\}?\^\s*\{?\s*\\circ\s*\}?', tex):
        return text_run('°', **flags)
    raised = re.fullmatch(r'(?:\{\})?([\^_])\s*(?:\{\s*(?:\\(?:text|mathrm)\{)?([\w+-]+)\}?\s*\}|(\w))', tex)
    if raised:
        return text_run((raised[2] or raised[3]).replace('-', '−'), **{**flags, 'sup' if raised[1] == '^' else 'sub': True})
    return {'t': 'math', 'latex': tex}


class TexReader:
    """Recursive reader: `blocks` for document-level text, `inlines` for running text."""

    def __init__(self, root, report):
        self.root, self.report, self.unknown, self.nocite = Path(root), report, set(), []

    # ---- running text
    def inlines(self, s, **flags):
        toks, out, i = TOKEN.findall(s), [], 0
        flags = dict(flags)

        def arg(i):
            while i < len(toks) and toks[i].isspace():
                i += 1
            if i >= len(toks) or toks[i] != '{':
                return (toks[i] if i < len(toks) else ''), i + 1
            depth, k = 1, i + 1
            while k < len(toks) and depth:
                depth += (toks[k] == '{') - (toks[k] == '}')
                k += 1
            return ''.join(toks[i + 1:k - 1]), k

        def opt(i):
            j = i
            while j < len(toks) and toks[j].isspace():
                j += 1
            if j < len(toks) and toks[j] == '[':
                k = next((k for k in range(j, len(toks)) if toks[k] == ']'), None)
                if k is not None:
                    return ''.join(toks[j + 1:k]), k + 1
            return None, i

        def put(text):
            out.append(text_run(text, **flags))

        while i < len(toks):
            t = toks[i]
            i += 1
            if t == '{':
                body, i = arg(i - 1)
                out += self.inlines(body, **flags)
            elif t in ('$', '$$'):
                k = next((k for k in range(i, len(toks)) if toks[k] == t), len(toks))
                out.append(simple_math(''.join(toks[i:k]).strip(), flags))
                i = k + 1
            elif t[0] == '\\' and len(t) > 1:
                i = self.command(t[1:], i, toks, arg, opt, put, out, flags)
            elif t == '}' or t == '&':
                continue
            else:
                put({'~': '\xa0', '``': '“', "''": '”', '--': '–', '---': '—', '`': '‘', "'": '’'}.get(t, re.sub(r'\s+', ' ', t)))
        return merge_runs(out)

    def command(self, name, i, toks, arg, opt, put, out, flags):
        star = name.rstrip('*')
        if name in ("'", '`', '^', '"', '~', '=', '.') or (name in ACCENT and i < len(toks) and not toks[i][:1].isspace() or name in ('c', 'v', 'u', 'H', 'k', 'r')):
            body, k = arg(i)
            body = body.lstrip()  # \v cards
            if toks[i:i + 1] != ['{'] and len(body) > 1 and body[0] != '\\':
                rest, body = body[1:], body[0]
            else:
                rest = ''
            letter = plain(self.inlines(body)).replace('ı', 'i').replace('ȷ', 'j') or ' '
            put(unicodedata.normalize('NFC', letter[0] + ACCENT[name] + letter[1:]) + rest)
            return k
        if name == '(':
            k = next((k for k in range(i, len(toks)) if toks[k] == '\\)'), len(toks))
            out.append({'t': 'math', 'latex': ''.join(toks[i:k]).strip()})
            return k + 1
        if not name[0].isalpha():
            if name in ('\\', '\\*'):
                out.append({'t': 'br'})
                if toks[i:i + 1] and toks[i].lstrip().startswith('*'):  # \\* is one command
                    toks[i] = toks[i].lstrip()[1:]
                return opt(i)[1]
            put({' ': ' ', '\n': ' ', ',': '\u2009', ';': ' ', ':': ' ', '!': '', '-': '', '/': '', '@': ''}.get(name, name))
            return i
        if star in LETTERS:
            put(LETTERS[star])
            if i < len(toks) and toks[i] == '{' and toks[i + 1:i + 2] == ['}']:
                return i + 2
            if i < len(toks) and toks[i][:1].isspace() and '\n\n' not in toks[i]:
                toks[i] = toks[i].lstrip()
                return i if toks[i] else i + 1
            return i
        if name == 'ding':
            body, i = arg(i)
            put(DING.get(body, '•'))
            return i
        if star == 'ensuremath':
            body, i = arg(i)
            out.append(simple_math(body.strip(), flags))
            return i
        if star in ('ccsdesc', 'hyperref'):  # the number of a concept and the target of a link are not printed
            return opt(i)[1]
        if star in STYLES:
            body, i = arg(i)
            out += self.inlines(body, **{**flags, STYLES[star]: not flags.get('i') if star == 'emph' else True})
            return i
        if star in SWITCHES:
            flags[SWITCHES[star]] = True
            if i < len(toks) and '\n\n' not in toks[i]:
                toks[i] = toks[i].lstrip()  # H{\sc i} has no space
                return i if toks[i] else i + 1
            return i
        if star != 'nocite' and re.fullmatch(r'(?:[Cc]ite|[a-z]*cite)(?:p|t|alp|alt|author|year|yearpar|text)?|parencite|Parencite|textcite|Textcite|autocite|Autocite|footcite|fullcite|citenum|onlinecite|shortcite(?:A|N)?', star):
            pre, i = opt(i)
            post, i = opt(i)
            body, i = arg(i)
            pre, post = (pre, post) if post is not None else ('', pre or '')
            mode = next((m for m, names in CITE_MODES.items() if star in names), 'paren')
            keys = [k.strip() for k in body.split(',') if k.strip()]
            out.append({'t': 'cite', 'keys': keys, 'mode': mode, 'cmd': star, 'raw': '', 'pre': plain(self.inlines(pre or '')), 'post': plain(self.inlines(post or ''))})
            return i
        if star in ('ref', 'eqref', 'autoref', 'cref', 'Cref', 'pageref', 'nameref', 'subref', 'vref'):
            body, i = arg(i)
            for n, label in enumerate(body.split(',')):
                if n:
                    put(', ')
                out.append({'t': 'ref', 'label': label.strip(), 'mode': star, 'raw': ''})
            return i
        if star == 'nocite':
            self.nocite += [k.strip() for k in arg(i)[0].split(',') if k.strip()]
            return arg(i)[1]
        if star in ('footnote', 'footnotetext', 'thanks', 'tablefootnote', 'authornote'):
            i = opt(i)[1]
            body, i = arg(i)
            out.append({'t': 'footnote', 'inl': strip_inl(self.inlines(body))})
            return i
        if star == 'url' or star == 'path':
            body, i = arg(i)
            out.append({'t': 'link', 'url': body.replace('\\', ''), 'inl': [text_run(body.replace('\\', ''))]})
            return i
        if star == 'href':
            url, i = arg(i)
            body, i = arg(i)
            out.append({'t': 'link', 'url': url.replace('\\', ''), 'inl': self.inlines(body, **flags)})
            return i
        if star in ('multicolumn', 'multirow'):
            _, i = arg(i)
            _, i = arg(opt(i)[1])
            body, i = arg(opt(i)[1])
            out += self.inlines(body, **flags)
            return i
        if star in KEEP_LAST:
            for k in range(KEEP_LAST[star]):
                body, i = arg(opt(i)[1])
            out += self.inlines(body, **flags)
            return i
        if star in PASS:
            i = opt(i)[1]
            body, i = arg(i) if i < len(toks) and toks[i] == '{' else ('', i)
            inner = self.inlines(body, **flags)
            out += [text_run('“', **flags), *inner, text_run('”', **flags)] if star == 'enquote' else inner
            return i
        if star in ('begin', 'end'):
            return arg(i)[1]
        if star in DROP_ARGS:
            if star in ('cmidrule', 'cline') and i < len(toks) and toks[i].startswith('('):
                i = next((k for k in range(i, len(toks)) if toks[k] == '{'), i)
            for _ in range(DROP_ARGS[star]):
                i = arg(opt(i)[1])[1]
            return opt(i)[1] if star in ('cmidrule', 'authornotemark') else i
        if star in DROP0:
            return i
        if star in SYMBOLS:
            put(SYMBOLS[star])
            return i
        self.unknown.add('\\' + star)
        if i < len(toks) and toks[i] == '{':
            body, i = arg(i)
            out += self.inlines(body, **flags)
        return i

    # ---- document level
    def blocks(self, s):
        out, pos = [], 0
        event = re.compile(r'\\begin\s*\{([A-Za-z]+\*?)\}|\\(part|chapter|section|subsection|subsubsection|paragraph|subparagraph)(\*?)\s*(?=[\[{])|(?<!(?<!\\)\\)\\\[|\$\$|\\(title|subtitle|author|affiliation|affil|address|institute|email|keywords|abstract|date)\s*(?=[\[{])|\\bibliography\b|\\printbibliography\b|\n[ \t]*\n|\\par\b')
        text_start = 0

        def flush(end):
            inl = strip_inl(self.inlines(s[text_start:end]))
            if plain(inl).strip() or any(r['t'] not in ('text', 'br') for r in inl):
                out.append({'type': 'para', 'role': None, 'inl': inl})
        while True:
            m = event.search(s, pos)
            before = s[text_start:m.start() if m else len(s)]
            is_open = before.count('{') - before.count(r'\{') > before.count('}') - before.count(r'\}')
            if not m:
                if is_open:
                    self.report.append(f'braces do not match near "{before.strip()[:60]}": check that part')
                flush(len(s))
                return out
            group = SWITCH_GROUP.search(before) if is_open else None
            if group:  # {\small ...}: the size is the template's business, the content is not
                s = s[:text_start + group.start()] + ' ' * (group.end() - group.start()) + s[text_start + group.end():]
                pos = text_start
                continue
            is_break = m[0].startswith(('\n', '\\par')) and not m[2]
            if is_open:
                if not is_break:
                    self.report.append(f'{m[0].strip()[:40]} inside braces was read as running text: check it')
                pos = m.end()
                continue
            flush(m.start())
            if is_break:
                pos = text_start = m.end()
                continue
            new, end = self.structure(s, m)
            out += new
            pos = text_start = end

    def structure(self, s, m):
        if m[1]:
            env, start = m[1], m.end()
            depth, k = 1, start
            for e in re.compile(r'\\(begin|end)\s*\{%s\}' % re.escape(env)).finditer(s, start):
                depth += 1 if e[1] == 'begin' else -1
                if not depth:
                    return self.environment(env, s[start:e.start()]), e.end()
            self.report.append(f'environment {env} never ends')
            return self.environment(env, s[start:]), len(s)
        if m[0] in (r'\[', '$$'):
            end = s.find(r'\]' if m[0] == r'\[' else '$$', m.end())
            if end < 0:
                self.report.append(f'{m[0]} without its end near "{s[m.end():m.end() + 50].strip()}": the sign was dropped, its text kept')
                return [], m.end()
            return [{'type': 'equation', 'latex': s[m.end():end].strip(), 'num': None}], end + 2
        if not (m[2] or m[4]):
            i = m.end()
            return [], balanced(s, i) if s[i:i + 1] == '{' else i
        i, mark = m.end(), []
        if s[i] == '[':
            mark = self.place_mark(s[i + 1:balanced(s, i, '[]') - 1])
            i = re.compile(r'\s*').match(s, balanced(s, i, '[]')).end()
        end = balanced(s, i) if s[i:i + 1] == '{' else i
        body = s[i + 1:end - 1]
        if m[4]:
            role = FRONT.get(m[4])
            parts = author_lines(body) if role == 'author' else [body]
            inls = [strip_inl(self.inlines(p)) for p in parts]
            if m[4] in ('affiliation', 'affil', 'address', 'institute'):
                inls = [strip_inl([{**r, 's': re.sub(r'\s{2,}', ', ', r['s'].strip())} if r['t'] == 'text' else r for r in x]) for x in inls]
            if mark and inls and plain(inls[-1]).strip():  # which author works where
                inls[-1] = inls[-1] + mark if m[4] == 'author' else mark + inls[-1]
            return [{'type': 'para', 'role': role, 'inl': x} for x in inls if role and plain(x).strip()], end
        label = re.compile(r'\s*\\label\{([^}]*)\}').match(s, end)
        inl = strip_inl(self.inlines(body))
        inner = re.search(r'\\label\{([^}]*)\}', body)
        name = label[1] if label else inner[1] if inner else None
        level = SECTIONS[m[2]] + (1 if self.has_chapters and m[2] != 'chapter' else 0)
        return [{'type': 'heading', 'level': level, 'num': None, 'inl': inl, 'label': name, 'starred': bool(m[3])}], label.end() if label else end

    places = {}  # {label of an address: the mark printed for it}

    def place_mark(self, option):
        labels = [x.strip() for x in option.split(',')]
        found = [self.places[x] for x in labels if x in self.places]
        return [text_run(','.join(found), sup=True)] if len(self.places) > 1 and found and len(found) == len([x for x in labels if x]) else []

    has_chapters = False
    nocite = ()

    def environment(self, env, body):
        base = env.rstrip('*')
        if base in ('figure', 'wrapfigure', 'sidewaysfigure', 'teaserfigure', 'SCfigure'):
            return [tex_keep.keep_figure(self, env, part, self.figure(part)) for part in separate('figure', body)]
        if base in ('table', 'sidewaystable', 'wraptable', 'longtable', 'tabular', 'tabularx', 'tabulary', 'threeparttable', 'supertabular', 'tblr'):
            if base in ('longtable', 'tabular', 'tabularx', 'tabulary'):
                return self.table('\\begin{%s}%s\\end{%s}' % (env, body, env))
            body = re.sub(r'^(?:\s*\[[^\]]*\])?\s*\{[^{}]*\}(?:\s*\[[^\]]*\])?\s*\{[^{}]*\}', '', body) if base == 'wraptable' else body
            return [b for part in separate('table', body) for b in self.table(part)]
        if base in ('itemize', 'enumerate', 'description', 'compactitem', 'compactenum', 'IEEEitemize', 'IEEEenumerate'):
            return self.list(base, body)
        if base in MATH_ENVS:
            return self.equation(env, body)
        if base in ('verbatim', 'lstlisting', 'minted', 'Verbatim', 'alltt'):
            return [{'type': 'code', 'text': re.sub(r'^\s*(?:\[[^\]]*\]|\{\w+\})', '', body).strip('\n')}]
        if base in tex_keep.ALGORITHMS + tex_keep.DRAWINGS:
            return [tex_keep.keep(self, env, body)]
        if base in ('picture', 'pspicture'):
            self.report.append(f'{env} environment cannot be converted as text: render it from the PDF as an image, or rebuild it by hand')
            return [{'type': 'code', 'text': body.strip('\n')}]
        if base == 'thebibliography':
            self.bibitems = body
            return []
        if base in ('abstract', 'keywords', 'IEEEkeywords', 'keyword', 'CCSXML', 'IEEEbiography', 'IEEEbiographynophoto'):
            role = {'abstract': 'abstract', 'CCSXML': None}.get(base, 'keywords' if 'key' in base else 'para')
            return [{**b, 'role': role} if b['type'] == 'para' else b for b in self.blocks(body.replace(r'\sep', ', '))] if role else []
        if base in ('acks', 'acknowledgments', 'acknowledgements', 'ack'):
            return [{'type': 'heading', 'level': 1, 'num': None, 'inl': [text_run('Acknowledgments')], 'label': 'sec:acks', 'starred': True}, *self.blocks(body)]
        if base in ('quote', 'quotation', 'displayquote'):
            return [{**b, 'role': 'quote'} if b['type'] == 'para' else b for b in self.blocks(body)]
        if base in self.theorems:
            title = re.match(r'\s*\[([^\]]*)\]', body)
            body = body[title.end():] if title else body
            inner = self.blocks(re.sub(r'^\s*\\label\{[^}]*\}', '', body))
            named, counter, within = self.theorems[base]
            label = re.match(r'\s*\\label\{([^}]*)\}', body)
            lead = [text_run(named + ' (', b=True), *self.inlines(title[1], b=True), text_run('). ', b=True)] if title else [text_run(named + '. ', b=True)]
            first = {**inner[0], 'inl': lead + inner[0]['inl']} if inner and inner[0]['type'] == 'para' else {'type': 'para', 'role': None, 'inl': lead}
            if counter and not env.endswith('*'):
                self.report.append(f'{named}: its name and number were written as fixed text; in a LaTeX result put the {env} environment of the template around it')
                first['theorem'] = {'named': named, 'counter': counter, 'within': within, 'label': label[1] if label else None}
            return [first, *(inner[1:] if first.get('inl') != lead else inner)]
        if base not in ('document', 'center', 'flushleft', 'flushright', 'minipage', 'multicols', 'frontmatter', 'spacing', 'small', 'footnotesize', 'subequations', 'sloppypar', 'appendices', 'landscape', 'titlepage', 'group'):
            self.report.append(f'unknown environment {env}: its text was kept')
        body = re.sub(r'^\s*(\[[^\]]*\])*\s*\{[^{}]*\}', '', body) if base in ('minipage', 'multicols', 'spacing') else body
        return self.blocks(body)

    theorems = {}
    bibitems = None

    def equation_rows(self, body, only_tags=False):
        """align, gather and eqnarray number every line: one block per number, with the lines without number joined to the next."""
        rows, part, depth, i = [], '', 0, 0
        for piece in re.split(r'(\\\\(?:\s*\[[^\]]*\])?|\\begin\{\w+\*?\}|\\end\{\w+\*?\})', body):
            depth += piece.startswith(r'\begin') - piece.startswith(r'\end')
            if piece.startswith('\\\\') and not depth:
                rows.append(part)
                part = ''
            else:
                part += piece
        rows = [r for r in rows + [part] if r.strip()]
        out, held = [], []
        self.groups += 1
        for r in rows:
            held.append(r)
            silent = lambda x: bool(re.search(r'\\(?:nonumber|notag)\b', x)) or only_tags and not re.search(TAG, x)
            if not silent(r) or r is rows[-1]:
                raw = '\\\\ '.join(held)
                numbered = not silent(held[-1])
                labels, tag = re.findall(r'\\label\{([^}]*)\}', raw), re.search(TAG, raw)
                bare = [re.sub(r'\s*' + TAG + r'|\s*\\label\{[^}]*\}|\\(?:nonumber|notag)\b', '', x).strip() for x in held]
                clean = '\\\\ '.join(bare)
                one = re.sub(r'(?<!\\)&', '', clean) if len(held) == 1 and r'\begin' not in clean else r'\begin{aligned}%s\end{aligned}' % clean
                out.append({'type': 'equation', 'latex': one, 'row': '\\notag \\\\ '.join(bare), 'group': self.groups, 'num': None, 'tag': tag[1] if tag else None, 'numbered': numbered, 'label': labels[0] if labels else None, 'labels': labels})
                held = []
        return out

    groups = 0

    def equation(self, env, body):
        tagged = env.endswith('*') and re.search(TAG, body)
        if (env in ('align', 'gather', 'eqnarray', 'flalign') or tagged and env in ('align*', 'gather*', 'flalign*')) and r'\\' in body:
            return self.equation_rows(one_mark(body) if env == 'eqnarray' else body, only_tags=bool(tagged))
        labels, tag = re.findall(r'\\label\{([^}]*)\}', body), re.search(TAG, body)
        tex = re.sub(r'\s*\\label\{[^}]*\}|\s*' + TAG, '', body).strip()
        base = env.rstrip('*')
        if base in ('align', 'alignat', 'flalign', 'eqnarray', 'gather', 'multline') and (r'\\' in tex or '&' in tex):
            tex = re.sub(r'^\{\d+\}', '', tex) if base == 'alignat' else tex
            tex = re.sub(r'\\(nonumber|notag)\b', '', tex)
            tex = r'\begin{aligned}%s\end{aligned}' % (one_mark(tex) if base == 'eqnarray' else tex)
        numbered = not env.endswith('*') and base not in ('displaymath', 'math')
        return [{'type': 'equation', 'latex': tex, 'num': None, 'tag': tag[1] if tag else None, 'numbered': numbered or bool(tag), 'label': labels[0] if labels else None, 'labels': labels}]

    counted = 0

    def list(self, base, body):
        options = re.match(r'\s*\[([^\]]*)\]', body)
        first = re.search(r'start\s*=\s*(\d+)', options[1]) if options else re.match(r'\s*\\setcounter\{enumi\}\{(\d+)\}', body)
        begin = int(first[1]) + (not options) if first else self.counted + 1 if options and 'resume' in options[1] else 1
        body = re.sub(r'^\s*\[[^\]]*\]', '', body)
        items, depth, start, extra = [], 0, None, []
        for m in re.finditer(r'\\(begin|end)\s*\{(?:itemize|enumerate|description|compactitem|compactenum)\}|\\item(?![A-Za-z])', body):
            if m[1]:
                depth += 1 if m[1] == 'begin' else -1
            elif depth == 0:
                if start is not None:
                    items.append(body[start:m.start()])
                start = m.end()
        items += [body[start:]] if start is not None else []
        out = []
        for it in items:
            head = re.match(r'\s*\[([^\]]*)\]', it)
            it = it[head.end():] if head else it
            inner = self.blocks(it)
            lead = self.inlines(head[1] + ' ', b=True) if head and base == 'description' else self.inlines(head[1] + ' ') if head else []
            own = {'level': 0, 'ordered': 'enum' in base}
            first = {'inl': lead, **own}
            out.append(first)
            for b in inner:
                if b['type'] == 'para' and out[-1] is first:
                    first['inl'] = first['inl'] + ([{'t': 'br'}] if len(first['inl']) > len(lead) else []) + b['inl']
                elif b['type'] == 'para':
                    out.append({'inl': b['inl'], **own, 'cont': True})
                elif b['type'] == 'list':
                    out += [{**i, 'level': i.get('level', 0) + 1} for i in b['items']]
                elif b['type'] in ('equation', 'code'):  # stays in its place inside the item
                    out.append({'inl': [], **own, 'cont': True, 'block': b})
                else:
                    self.report.append(f"{b['type']} inside a list item was moved after the list: check its place")
                    extra.append(b)
            first['inl'] = strip_inl(first['inl'])
        if 'enum' in base:
            self.counted = begin - 1 + len(items)
        return [{'type': 'list', 'ordered': 'enum' in base, 'items': out, **({'start': begin} if begin > 1 and 'enum' in base else {})}, *extra]

    @staticmethod
    def take(body, name):
        """Remove \\name[..]{..} from body; return (argument or None, rest)."""
        m = re.search(r'\\%s\*?\s*(?=[\[{])' % name, body)
        if not m:
            return None, body
        i = m.end()
        if body[i] == '[':
            i = re.compile(r'\s*').match(body, balanced(body, i, '[]')).end()
        end = balanced(body, i)
        return body[i + 1:end - 1], body[:m.start()] + body[end:]

    def caption_parts(self, body):
        sizes = []
        for name, inner, a, b in reversed(environments('subfigure|subtable', body)):  # its caption and label belong to the part
            sizes.insert(0, len(re.findall(r'\\includegraphics', inner)))
            label = re.search(r'\\label\{[^}]*\}', inner)
            inner = re.sub(r'\\label\{[^}]*\}', '', re.sub(r'^(?:\s*\[[^\]]*\])*\s*\{[^{}]*\}', '', inner))
            cap = re.search(r'\\(?:sub)?caption\*?\s*(?:\[[^\]]*\]\s*)?(?=\{)', inner)
            if cap:
                inner = inner[:cap.start()] + r'\subcaption' + inner[cap.end():]
            elif label:
                inner += r'\subcaption{}'
            body = body[:a] + re.sub(r'\\subcaption(?=\{)', lambda m: m[0], inner, count=1) + (label[0] if label else '') + body[b:]
        body, subs = self.sub_captions(body)
        labels = re.findall(r'\\label\{([^}]*)\}', body)
        caption, rest = self.take(re.sub(r'\\label\{[^}]*\}', '', body), 'caption')
        while True:
            more, rest = self.take(rest, 'caption')
            if more is None:
                break
            subs.append({'text': caption, 'label': None})
            caption = more
        sizes = sizes if len(sizes) == len(subs) else [1] * len(subs)
        self.subs = [{'inl': strip_inl(self.inlines(x['text'] or '')), 'label': x['label'], 'pictures': n} for x, n in zip(subs, sizes)]
        if subs:
            rest += '\n' + SUBS_HERE + ' '.join(f'({chr(97 + k)}) {x["text"] or ""}' for k, x in enumerate(subs))
        return strip_inl(self.inlines(caption)) if caption is not None else None, (labels[-1] if labels else None), labels, rest

    subs = ()

    @staticmethod
    def sub_captions(body):
        """Take \\subfloat[text]{..}, \\subfigure[text]{..}, \\subcaptionbox{text}{..} and \\subcaption{text} out, each with its label."""
        subs = []
        while m := re.search(r'\\(subfloat|subfigure|subcaptionbox|subcaption)\b\*?\s*(?=[\[{])', body):
            i, text = m.end(), ''
            if m[1] in ('subfloat', 'subfigure'):
                if body[i] == '[':
                    end = balanced(body, i, '[]')
                    text, i = body[i + 1:end - 1], re.compile(r'\s*').match(body, end).end()
            else:
                end = balanced(body, i)
                text, i = body[i + 1:end - 1], end
            end = balanced(body, i) if m[1] != 'subcaption' and body[i:i + 1] == '{' else i
            inner = body[i + 1:end - 1] if end > i else ''
            near = re.search(r'\\label\{([^}]*)\}', text + inner) or (re.compile(r'\s*\\label\{([^}]*)\}').match(body, end))
            subs.append({'text': re.sub(r'\\label\{[^}]*\}', '', text), 'label': near[1] if near else None})
            body = body[:m.start()] + ' ' + inner + ' ' + body[end:]
        return body, subs

    def left_text(self, s):
        """Words of a float that are neither caption nor picture nor table."""
        s = re.sub(r'\\begin\{(tikzpicture|pgfpicture|picture|forest)\}.*?\\end\{\1\}', ' ', s, flags=re.S)
        s = re.sub(r'\\begin\s*\{(?:subfigure|minipage|subtable|wrapfigure)\*?\}(?:\s*\[[^\]]*\])*(?:\s*\{[^{}]*\})?|\\(?:begin|end)\s*\{[^}]*\}(?:\[[^\]]*\])?|\\item\b|\\includegraphics\*?\s*(?:\[[^\]]*\])?\s*\{[^}]*\}', ' ', s)
        inl = strip_inl([r for r in self.inlines(s) if r['t'] != 'br'])
        return inl if re.search(r'\w', plain(inl)) else None

    def figure(self, body):
        caption, label, labels, rest = self.caption_parts(re.sub(r'^\s*(\[[^\]]*\]|\{[^{}]*\})*', '', body))
        subs, own = self.subs, self.left_text(rest.split(SUBS_HERE)[0])
        text = self.left_text(rest.replace(SUBS_HERE, ''))
        label = next((l for l in reversed(labels) if l not in [s['label'] for s in subs]), None)
        found = list(re.finditer(r'\\includegraphics\*?\s*(?:\[([^\]]*)\])?\s*\{([^}]*)\}', rest))
        images = [self.image(m[2].strip()) for m in found]
        width = lambda options: re.search(r'width\s*=\s*([\d.]*)\s*\\(?:line|text|column)width', options or '')
        scales = [min(float(w[1] or 1), 1) if (w := width(m[1])) else None for m, i in zip(found, images) if i]
        if not images:
            self.report.append(f'figure "{plain(caption)[:50]}" is drawn in LaTeX (no image file): crop it from the compiled PDF')
        return {'type': 'figure', 'images': [i for i in images if i], 'scales': scales, 'caption': caption, 'note': text, **({'subs': subs, 'rest': own} if subs else {}), 'label': label, 'labels': labels, 'num': None, 'continued': r'\ContinuedFloat' in body}

    top = None  # folder that holds the whole project
    graphic_dirs = ('', 'figures/', 'figs/', 'images/', 'img/', 'fig/')

    def image(self, name):
        for d in self.graphic_dirs:
            for ext in ('', '.png', '.jpg', '.jpeg', '.pdf', '.eps', '.svg'):
                p = self.root / d / (name + ext)
                if p.is_file() and inside(self.top or self.root, p):
                    return str(p.resolve())
        self.report.append(f'image not found: {name}')
        return None

    def table(self, body):
        caption, label, labels, rest = self.caption_parts(re.sub(r'^\s*\[[^\]]*\]', '', body))
        tabs = environments(r'tabular\*?|tabularx|tabulary|longtable|supertabular|tblr', rest)
        if not tabs:
            self.report.append(f'table "{plain(caption)[:50]}" holds no tabular: check it')
            images = re.search(r'\\includegraphics', rest)
            return [{**self.figure(body), 'type': 'figure'}] if images else self.blocks(rest)
        out = []
        for t in tabs:
            inner, i = t[1], 0
            skip = 2 if t[0] in ('tabular*', 'tabularx', 'tabulary') else 1
            for _ in range(skip):
                start = i = re.compile(r'\s*(\[[^\]]*\])?\s*').match(inner, i).end()
                i = balanced(inner, i)
            out.append({'type': 'table', 'rows': self.rows(inner[i:]), 'header_rows': self.header_rows(inner[i:]), 'caption': None, 'note': None, 'label': None, 'num': None, 'widths': None, 'align': column_kinds(inner[start + 1:i - 1])})
        between = [rest[a:b] for a, b in zip([0] + [t[3] for t in tabs], [t[2] for t in tabs])]
        head = self.left_text(' '.join(between))
        rest = rest.replace(SUBS_HERE, '')
        notes = self.left_text(rest[tabs[-1][3]:]) or []
        if head:
            self.report.append(f'text above a table was put in its note: "{plain(head)[:60]}"')
            notes = head + ([text_run(' ')] if notes else []) + notes
        out[0].update(caption=caption, label=label, labels=labels, continued=r'\ContinuedFloat' in body)
        out[-1]['note'] = notes if plain(notes).strip() else None
        if len(tabs) > 1:
            self.report.append(f'table "{plain(caption)[:50]}" holds {len(tabs)} tabulars: written one after another')
        return out

    @staticmethod
    def header_rows(s):
        head = re.split(r'\\midrule|\\endfirsthead|\\endhead', s, maxsplit=1)
        if len(head) == 1:
            head = re.split(r'\\hline', re.sub(r'^\s*(\\hline\s*)+', '', s), maxsplit=1)
        return max(1, len(re.findall(r'\\\\', head[0]))) if len(head) > 1 and len(head[0]) < len(s) / 2 + 200 else 1

    def rows(self, s):
        s = re.sub(r'\\endfirsthead.*?\\endhead', '', s, flags=re.S)
        for name, inner, a, b in reversed(environments(r'tabular\*?', s)):  # a small table inside a cell, mostly to break a heading in two lines
            text = inner[balanced(inner, re.match(r'\s*(?:\[[^\]]*\])?\s*', inner).end()):]
            if re.search(r'(?<!\\)&', text):
                self.report.append('a table with columns stands inside a table cell; it was written as lines of text: check it')
            s = s[:a] + '{' + re.sub(r'\\\\(?:\s*\[[^\]]*\])?', r'\\newline ', re.sub(r'(?<!\\)&', ' ', text)) + '}' + s[b:]
        rows, row, cell, depth, i = [], [], '', 0, 0
        while i < len(s):
            c = s[i]
            if c == '\\' and s[i:i + 2] == r'\\' and depth == 0:
                rows.append(row + [cell])
                row, cell = [], ''
                i = re.compile(r'\\\\(?:\s*\*)?(?:\s*\[[^\]]*\])?').match(s, i).end()
                continue
            env = re.compile(r'\\(begin|end)\{\w+\*?\}').match(s, i) if c == '\\' else None
            if c == '\\':
                step = env.end() - i if env else 2
                depth += 0 if not env else 1 if env[1] == 'begin' else -1
                cell += s[i:i + step]
                i += step
                continue
            depth += (c == '{') - (c == '}')
            if c == '&' and depth == 0:
                row, cell = row + [cell], ''
            else:
                cell += c
            i += 1
        rows += [row + [cell]] if row or cell.strip() else []
        parsed = [[self.cell(c) for c in r] for r in rows]
        return self.mark_merges([r for r in parsed if any(plain(c['inl']).strip() or c['inl'] or c.get('colspan') for c in r)])

    def cell(self, s):
        out = {}
        m = re.search(r'\\multicolumn\s*\{(\d+)\}\s*\{([^{}]*)', s)
        if m and int(m[1]) > 1:
            out['colspan'] = int(m[1])
            out['align'] = next((c for c in m[2] if c in 'lcr'), 'l')
        r = re.search(r'\\multirow(?:\[\w\])?\s*\{(\d+)\}', s)
        if r:
            out['rows'] = int(r[1])
        return {**out, 'inl': strip_inl(self.inlines(s))}

    @staticmethod
    def mark_merges(rows):
        for r, row in enumerate(rows):
            col = 0
            for c in row:
                n = c.pop('rows', 0)
                if n > 1:
                    c['vmerge'] = 'start'
                    for below in rows[r + 1:r + n]:
                        k = 0
                        for d in below:
                            if k == col and not plain(d['inl']).strip():
                                d['vmerge'] = 'continue'
                            k += d.get('colspan', 1)
                col += c.get('colspan', 1)
        return rows


def place_marks(source):
    """\\affil[1]{..} prints 1; the labels of elsarticle, \\address[inst1]{..}, print a, b, c."""
    labels = list(dict.fromkeys(x.strip() for x in re.findall(r'\\(?:affil|affiliation|address)\s*\[([^\]=]+)\]\s*\{', source) if x.strip()))
    return {x: x if re.fullmatch(r'\d{1,2}|[a-z*]', x) else chr(97 + i) for i, x in enumerate(labels[:26])}


def author_lines(body):
    """The author block, one piece for each name or address; the blocks of IEEEtran are opened first."""
    for m in iter(lambda: re.search(r'\\(IEEEauthorblock[NA]|IEEEauthorrefmark|inst)\s*(?=\{)', body), None):
        end = balanced(body, m.end())
        inner = body[m.end() + 1:end - 1]
        body = body[:m.start()] + (f'\\\\ {inner}\\\\ ' if 'block' in m[1] else r'\textsuperscript{%s}' % inner) + body[end:]
    out, last, depth = [], 0, 0
    for m in re.finditer(r'\\(?:and|And|AND)\b|\\\\(?:\s*\[[^\]]*\])?|\\.|[{}]', body):
        depth += (m[0] == '{') - (m[0] == '}')
        if not depth and re.match(r'\\(?:\\|and|And|AND)', m[0]):
            out.append(body[last:m.start()])
            last = m.end()
    return out + [body[last:]]


def environments(names, s):
    """(name, content, start, end) of every environment that does not stand inside another one of these."""
    out, stack = [], []
    for m in re.finditer(r'\\(begin|end)\{(%s)\}' % names, s):
        if m[1] == 'begin':
            stack.append(m)
        elif stack:
            first = stack.pop()
            if not stack:
                out.append((first[2], s[first.end():m.start()], first.start(), m.end()))
    return out


def column_kinds(spec):
    """'l' 'c' or 'r' for each column of a tabular."""
    spec = re.sub(r'\*\{(\d+)\}\{([^{}]*)\}', lambda m: m[2] * min(int(m[1]), 60), spec)
    spec = re.sub(r'[@!<>]\s*\{(?:[^{}]|\{[^{}]*\})*\}|\s|\|', '', re.sub(r'>\{[^{}]*\\centering[^{}]*\}\s*[pmbX]', 'c', spec))
    return [{'c': 'c', 'r': 'r', 'S': 'r'}.get(k, 'l') for k in re.sub(r'\{[^{}]*\}', '', spec) if k.isalpha()]


# ---------------------------------------------------------------- whole document
def heading_number(before):
    """Number of the section a block stands in."""
    return next((b['num'].split('.')[0] for b in reversed(before) if b['type'] == 'heading' and b.get('num')), '')


def number_labels(blocks, appendix_at=None):
    """Numbers as LaTeX would print them, for \\ref. Returns {label: number}."""
    out, sec, count, proved, algorithms = {}, [0] * 6, {'figure': 0, 'table': 0, 'equation': 0}, {}, 0
    appendix_at = None if appendix_at is None else len(with_nested(blocks[:appendix_at]))
    blocks = with_nested(blocks)
    for i, b in enumerate(blocks):
        if b.get('algorithm'):
            algorithms += 1
            out[b['label']] = str(algorithms)
        if b['type'] == 'heading' and not b.get('starred') and b['level'] <= 3:
            if appendix_at is not None and i == appendix_at:
                sec = [0] * 6
            k = b['level'] - 1
            sec[k] += 1
            sec[k + 1:] = [0] * (5 - k)
            first = chr(64 + sec[0]) if appendix_at is not None and i >= appendix_at and sec[0] else str(sec[0])
            b['num'] = '.'.join([first] + [str(n) for n in sec[1:k + 1]])
            out[b['label']] = b['num']
        elif b.get('theorem'):
            t = b['theorem']
            place = heading_number(blocks[:i]) if t['within'] else ''
            proved[t['counter'], place] = proved.get((t['counter'], place), 0) + 1
            t['num'] = (place + '.' if place else '') + str(proved[t['counter'], place])
            b['inl'] = [{**b['inl'][0], 's': f"{t['named']} {t['num']}" + b['inl'][0]['s'][len(t['named']):]}, *b['inl'][1:]]
            out[t['label']] = t['num']
        elif b['type'] in count and (b.get('caption') is not None if b['type'] != 'equation' else b.get('numbered')):
            count[b['type']] += not (b.get('continued') or b.get('tag'))
            b['num'] = b.get('tag') or str(count[b['type']])
            b['label'] = b.get('label') or f"{b['type']}:{b['num'] if re.fullmatch(r'[\w.-]+', b['num']) else slug(b['num'])}"
            for label in [b['label'], *(b.get('labels') or [])]:
                out[label] = b['num']
            for k, sub in enumerate(b.get('subs') or []):
                if sub['label']:
                    out[sub['label']] = b['num'] + chr(97 + k)
    return out


def bibliography(reader, source, cited):
    """References in the order they should be listed, from .bib files or a typed thebibliography."""
    if reader.bibitems:
        out = []
        for k, (label, key, body) in enumerate(zip(*[iter(ITEM.split(reader.bibitems)[1:])] * 3), 1):
            _, who, year = label_names(plain(reader.inlines(label or '')).replace('\xa0', ' '))
            entry = {'n': k, 'key': key.strip(), 'type': 'misc', 'fields': {}, 'inl': strip_inl(reader.inlines(re.sub(r'\\newblock\b', ' ', body)))}
            out.append({**entry, 'cited_as': [who, year]} if who else entry)
        reader.report += [f'cited key missing from the bibliography: {k}' for k in cited if k not in {r['key'] for r in out}]
        return out
    entries = {}
    for n in bib_names(source):
        path = bib_file(reader.root, n)
        if path.is_file() and inside(reader.top or reader.root, path):
            entries.update(as_cited(parse_bib(only_cited(read_text(path), source)), source))
        else:
            reader.report.append(f'bibliography file not found: {n}')
    if re.search(r'\\nocite\{\*\}', source):
        cited = cited + [k for k in entries if k not in cited]
    reader.report += [f'cited key missing from the bibliography: {k}' for k in cited if k not in entries]
    return [{'n': i, 'key': k, 'type': entries[k]['type'], 'fields': entries[k]['fields'], 'source': 'bib'} for i, k in enumerate((k for k in cited if k in entries), 1)]


def read_tex(path, top=None):
    report = []
    source = with_compiled_list(without_lengths(expand_units(expand_short_forms(expand_inputs(path, report, top=top), Path(path).parent, top or Path(path).parent), report)), path, top or Path(path).parent)
    source = re.sub(r'\\begin\s*\{adjustbox\}\s*\{[^{}]*\}|\\end\s*\{adjustbox\}|\\adjustbox\s*\{[^{}]*\}', '', source)
    macros = read_macros(source)
    reader = TexReader(Path(path).parent, report)
    reader.top = top
    reader.theorems = {**{k: (k.capitalize(), k, None) for k in STANDARD_THEOREMS}, 'proof': ('Proof', None, None)}
    for star, name, shared, named, within in re.findall(r'\\newtheorem(\*?)\s*\{(\w+)\}\s*(?:\[(\w+)\])?\s*\{([^}]*)\}\s*(?:\[(\w+)\])?', source):
        same = reader.theorems.get(shared, (None, name, None))
        reader.theorems[name] = (named, None if star else same[1], within or same[2])
    dirs = re.search(r'\\graphicspath\{((?:\{[^}]*\})+)\}', source)
    reader.graphic_dirs = tuple(re.findall(r'\{([^}]*)\}', dirs[1])) + reader.graphic_dirs if dirs else reader.graphic_dirs
    pre, found, rest = source.partition(r'\begin{document}')
    if not found:
        report.append('no \\begin{document} in this file: everything was read as text; is it the main file?')
        pre, rest = '', source
    body = without_definitions(rest.split(r'\end{document}')[0])
    reader.places = place_marks(source)
    reader.subref = '(%s)' if re.search(r'\\usepackage(?:\[[^\]]*\])?\{[^}]*\bsubfig\b', pre) else '%s'
    reader.has_chapters = bool(re.search(r'\\chapter\b', body))
    pre += ''.join('\\abstract{%s}' % t for t in re.findall(r'\\begin\{abstract\}(.*?)\\end\{abstract\}', pre, re.S))  # some classes want it before \begin{document}
    front_pre = [b for b in reader.blocks(expand_macros(''.join(m[0] + pre[m.end():balanced(pre, pre.index('{', m.end() - 1))] + '\n\n' for m in re.finditer(r'\\(?:title|subtitle|author|affiliation|affil|address|institute|email|keywords|abstract)\s*(?=[\[{])', pre)), macros)) if b.get('role')]
    body = re.sub(r'\\(?:bibliography\s*\{[^}]*\}|printbibliography\b(?:\[[^\]]*\])?|begin\{thebibliography\})', lambda m: '\n\n' + REFS_HERE + '\n\n' + m[0], body, count=1)
    main, mark, appendix = (re.split(r'(\\appendix\b|\\appendices\b|\\begin\{appendices\}(?:\[[^\]]*\])?)', expand_macros(body, macros), maxsplit=1) + ['', ''])[:3]
    appendix = appendix.replace(r'\end{appendices}', '')
    blocks = reader.blocks(main)
    tail = reader.blocks(appendix) if mark else []
    first_tail = next((b for b in tail if b['type'] == 'heading'), None)
    if first_tail:
        first_tail['appendix'] = True
    blocks += tail
    unique_labels(blocks)
    blocks = attach_author_notes(blocks)
    front = front_pre + [b for b in blocks if b.get('role') in ('title', 'subtitle', 'author', 'abstract', 'keywords')]
    blocks = [b for b in blocks if b.get('role') not in ('title', 'subtitle', 'author', 'abstract', 'keywords')]
    refs_at = next((i for i, b in enumerate(blocks) if b['type'] == 'para' and plain(b['inl']).strip() == REFS_HERE), None)
    blocks = [b for i, b in enumerate(blocks) if i != refs_at]
    appendix_at = next((i for i, b in enumerate(blocks) if b is first_tail), None)
    numbers = number_labels(blocks, appendix_at)
    resolve_refs(front + blocks, blocks, numbers, report, getattr(reader, 'subref', '%s'))
    cited = list(dict.fromkeys(k for o, key in walk_inlines(front + blocks) for r in flat(o[key]) if r['t'] == 'cite' for k in r['keys']))
    refs = bibliography(reader, source, list(dict.fromkeys(cited + [k for k in reader.nocite if k != '*'])))
    if reader.unknown:
        report.append('LaTeX commands not understood (their text was kept): ' + ' '.join(sorted(reader.unknown)))
    drawn = [b for b in with_nested(blocks) if b.get('tex')]
    kept = tex_keep.setup(pre, drawn) if drawn else []
    return {'source': str(path), 'kind': 'tex', 'setup': kept, 'front': front, 'blocks': blocks, 'refs': refs, 'refs_at': refs_at, 'report': list(dict.fromkeys(report + NOTES))}


def attach_author_notes(blocks):
    """Notes typed between the author commands (\\authornote) belong to the author line before them."""
    out = []
    for b in blocks:
        lone = b['type'] == 'para' and b.get('role') is None and b['inl'] and all(r['t'] == 'footnote' for r in b['inl'])
        if lone and out and out[-1].get('role') == 'author':
            out[-1] = {**out[-1], 'inl': out[-1]['inl'] + b['inl']}
        else:
            out.append(b)
    return out


def resolve_refs(everything, blocks, numbers, report, subref='%s'):
    blocks = with_nested(blocks)
    titles = {b['label']: plain(b['inl']) for b in blocks if b['type'] == 'heading' and b.get('label')}
    kinds = {l: b['type'] for b in blocks for l in [b.get('label'), *(b.get('labels') or []), *(s['label'] for s in b.get('subs') or [])] if l}
    proved = {b['theorem']['label']: b['theorem']['named'] for b in blocks if b.get('theorem', {}).get('label')}
    word = {'heading': 'Section', 'figure': 'Figure', 'table': 'Table', 'equation': 'Equation', 'code': 'Algorithm'}
    printed = lambda kind, mode: word[kind].lower() if mode == 'cref' or mode == 'autoref' and kind == 'heading' else word[kind]  # \autoref prints 'section 2' but 'Figure 2'
    for o, key in walk_inlines(everything):
        for r in flat(o[key]):
            if r['t'] != 'ref':
                continue
            num, mode, kind = numbers.get(r['label']), r.get('mode', 'ref'), kinds.get(r['label'])
            if r['label'] in proved:  # fixed text, because the theorem is fixed text too
                named, link = proved[r['label']], r.copy()
                r.clear()
                r.update(text_run({'cref': named.lower() + ' ', 'Cref': named + ' ', 'autoref': named + ' '}.get(link.get('mode'), '') + num))
                continue
            if num is None:
                report.append(f"reference to unknown label {r['label']}")
            if mode == 'subref' and num and num[-1:].isalpha():
                num = subref % num[-1]
            r['num'] = num or '??'
            r['kind'] = kind or 'heading'
            r['raw'] = f'({num})' if mode == 'eqref' else f"{printed(r['kind'], mode)} {num}" if mode in ('autoref', 'cref', 'Cref') else titles.get(r['label'], r['num']) if mode == 'nameref' else r['num']
            if mode in ('pageref', 'vref'):
                report.append(f"\\{mode}{{{r['label']}}}: the page number is not known here, the number of the target was written; fix it by hand")
