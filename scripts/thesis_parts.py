"""One chapter of a thesis: read a finished text (.tex or .docx) and make it fit beside the other chapters.

thesis.py uses this file. Nothing here writes a sentence: the words come from the author's files, only the code around them changes."""
import re
import shutil
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass, field, replace
from pathlib import Path

from bbl import CITED, as_cited, bib_file, bib_names, cited_keys, with_compiled_list
from common import inside, load_json, plain, read_text, slug
from frame import old_style
from frame_front import split_front
from frame_refs import as_typed, restyle
from frame_rules import PACKAGE, without_settings
from refs import link_document
from tex_source import balanced, expand_inputs
from write_latex import esc

HERE = Path(__file__).resolve().parent
LEVELS = ('chapter', 'section', 'subsection', 'subsubsection', 'paragraph', 'subparagraph')
HEAD = re.compile(r'\\(chapter|section|subsection|subsubsection|paragraph|subparagraph)(?![A-Za-z])(?=\s*[*\[{])')
LABEL = re.compile(r'\\label\s*\{([^{}]*)\}')
REFS = re.compile(r'(\\(?:ref|eqref|pageref|nameref|autoref|Autoref|cref|Cref|vref|subref|crefrange|Crefrange)\*?\s*\{)([^{}]*)(\})|(\\hyperref\s*\[)([^\]]*)(\])')
PICTURE = re.compile(r'(\\includegraphics\*?\s*(?:\[[^\]]*\])?\s*\{)([^{}]*)(\})')
LIST_PLACE = re.compile(r'\\(?:bibliography|bibliographystyle|addbibresource)\s*\{[^{}]*\}|\\printbibliography(?:\s*\[[^\]]*\])?')
SETTING = re.compile(r'\\(?:(?:re|provide)?newcommand|renewcommand|providecommand|DeclareMathOperator|(?:re)?newenvironment|newtheorem|definecolor|def|usetikzlibrary|newif|let|newcounter|newlength|lstset|lstdefinestyle|pgfplotsset|graphicspath|DeclarePairedDelimiter|newcolumntype|DeclareRobustCommand|theoremstyle)(?![A-Za-z])\*?')
NAMED = ('\\newtheorem', '\\definecolor', '\\newcolumntype')
LAYOUT_NAMES = {*LEVELS, 'maketitle', 'thefootnote', 'abstractname', 'figurename', 'tablename', 'refname', 'bibname', 'baselinestretch', 'headrulewidth', 'footrulewidth', 'thesection', 'thesubsection', 'thetable', 'thefigure', 'bibsection', 'bibfont', 'bibnumfmt', 'citenumfont'}
SUBFLOAT_FILE = 'pm-subfloat'  # an own small package, so that the reader of the checks sees the author's \subfloat
SUBFLOAT = r'\providecommand{\subfloat}{\@ifnextchar[\pmsubcap\pmsubnone}\def\pmsubcap[#1]#2{\subcaptionbox{#1}{#2}}\def\pmsubnone#1{#1}'
ABSTRACT_END = ' % end of the abstract'
PICTURES = ('.pdf', '.png', '.jpg', '.jpeg', '.eps')
OF_THE_PAGE = {'geometry', 'fancyhdr', 'setspace', 'titlesec', 'times', 'cite', 'natbib', 'biblatex', 'lineno', 'authblk', 'fullpage', 'balance', 'flushend', 'hyperref', 'cleveref', 'inputenc', 'babel', 'multicol', 'stfloats', 'cuted', 'titling', 'draftwatermark', 'epsfig'}
OF_THE_VENUE = re.compile(r'neurips|nips|icml|iclr|aaai|ijcai|acl$|emnlp|cvpr|eccv|iccv|jmlr|dmlr|arxiv|spconf|interspeech|IEEE', re.I)


@dataclass(frozen=True)
class Chapter:
    number: int
    source: Path
    title: str
    body: str
    packages: tuple[tuple[str, str], ...] = ()
    settings: dict[str, str] = field(default_factory=dict)  # name -> definition
    entries: dict[str, str] = field(default_factory=dict)  # cite key -> BibTeX entry
    pictures: dict[str, Path] = field(default_factory=dict)  # name in the result -> file
    notes: tuple[str, ...] = ()
    front: str = ''  # title block of the paper: it stays out of the thesis
    keywords: str = ''
    old_page: tuple[Path, ...] = ()  # class and style files of the old venue
    headed: bool = False  # its title was a heading of the text, not a \title
    own_styles: tuple[Path, ...] = ()  # small packages of the author: they come along

    @property
    def name(self) -> str:
        return f'{self.number:02d}-{slug(plain_title(self.title), 30) or "chapter"}'


def plain_title(title: str) -> str:
    return re.sub(r'\\[A-Za-z]+|[{}$\\]', ' ', title)


def argument(source: str, name: str) -> str:
    """The argument of \\name[..]{..}, or an empty text."""
    m = re.search(r'\\%s\s*(?:\[[^\]]*\])?\s*\{' % name, source)
    return source[m.end():balanced(source, m.end() - 1) - 1].strip() if m else ''


def raw_entries(text: str) -> dict[str, str]:
    """{key: entry as typed}, with the @string lines written out in front of the entries that need them."""
    marks = [m for m in re.finditer(r'(?m)^[ \t]*@(\w+)\s*[{(]\s*([^,\s={}]*)', text)]
    out: dict[str, str] = {}
    strings = {}
    for m, following in zip(marks, [*(x.start() for x in marks[1:]), len(text)]):
        whole = text[m.start():following]
        end = balanced(whole, whole.index('{')) if '{' in whole else len(whole)
        kind = m[1].lower()
        if kind == 'string':
            strings[m[2].lower()] = whole[:end].strip()
        elif kind not in ('comment', 'preamble', 'ieeetranbstctl'):
            out.setdefault(m[2], whole[:end].strip())
    used = lambda entry: [s for name, s in strings.items() if re.search(r'(?i)[=#]\s*%s\s*[,#}\n]' % re.escape(name), entry)]
    return {k: '\n'.join([*used(e), e]) for k, e in out.items()}


def settings_of(pre: str) -> dict[str, str]:
    """The author's own definitions, each whole, by name. Settings of the page stay behind: the template decides them."""
    out, at, look = {}, 0, ''
    while m := SETTING.search(pre, at):
        end = m.end()
        named = re.compile(r'\s*(?:\{\s*)?(\\?[A-Za-z@]+)').match(pre, end)
        while (more := re.compile(r'\s*(\{|\[|\\[A-Za-z@]+|#\d)').match(pre, end)):
            if more[1] in '{[':
                opening = more.end() - 1
                end = balanced(pre, opening) if more[1] == '{' else pre.index(']', opening) + 1
            elif end == m.end() or m[0].endswith('def') and more[1].startswith('#'):
                end = more.end()
            else:
                break
        text = pre[m.start():end].strip()
        at = end
        if m[0] == '\\theoremstyle':  # it belongs to the theorems behind it, wherever they go
            look = text + '\n'
            continue
        text = look + text if m[0] == '\\newtheorem' and look else text
        key = text if m[0] in ('\\usetikzlibrary', '\\lstset', '\\pgfplotsset') else (named[1] if named else text)
        out[key.lstrip('\\') if m[0] not in NAMED else f'{m[0]} {key}'] = text
    return out


def leveled(body: str, title: str) -> tuple[str, str]:
    """(title, body): the body starts below the chapter level. An empty title means the author has to name one."""
    heads = Counter(m[1] for m in HEAD.finditer(body))
    if heads['chapter']:
        m = next(x for x in HEAD.finditer(body) if x[1] == 'chapter')
        opening = body.index('{', m.end())
        return body[opening + 1:balanced(body, opening) - 1].strip(), body[:m.start()] + body[balanced(body, opening):]
    first = next(iter(HEAD.finditer(body)), None)
    if not title and first and first[1] == 'section' and heads['section'] == 1 and not body[:first.start()].strip():
        opening = body.index('{', first.end())
        name, rest = body[opening + 1:balanced(body, opening) - 1].strip(), body[balanced(body, opening):]
        return name, HEAD.sub(lambda m: '\\' + LEVELS[max(1, LEVELS.index(m[1]) - 1)], rest)
    return title, body


def from_tex(number: int, path: Path, style: Path, title: str) -> Chapter:
    notes: list[str] = []
    folder = path.parent
    source = with_compiled_list(expand_inputs(path, notes, top=folder), path, folder)
    old_page = [p for p in old_style(source, folder)[0]]
    pre, found, body = source.partition(r'\begin{document}')
    pre, body = (pre, body.split(r'\end{document}')[0]) if found else ('', source)
    texts = [read_text(p) for n in bib_names(source) if (p := bib_file(folder, n)).is_file() and inside(folder, p)]
    entries = raw_entries('\n'.join(texts))
    if made := restyle(body, style):
        body, bib, line = made
        entries = raw_entries(bib)
        notes.append(line)
    elif r'\begin{thebibliography}' in body:
        notes.append('the typed reference list could not be read safely: it stays as typed at the end of this chapter')
    parts = {'title': '', 'abstract': '', 'keywords': '', 'rest': ''}
    if found and re.search(r'\\(?:title|icmltitle|maketitle)(?![A-Za-z])', source):
        pre, body, parts = split_front(pre, body)
        if parts['rest'] or parts['keywords']:
            notes.append('left out: author block and keywords of the paper, because the thesis has its own title page')
    body = re.sub(r'\\(?:maketitle|tableofcontents|clearpage|cleardoublepage|newpage|pagebreak|balance|IEEEpeerreviewmaketitle|onecolumn|twocolumn)(?![A-Za-z])|\\(?:pagestyle|thispagestyle)\s*\{[^{}]*\}', '', LIST_PLACE.sub('', body))
    name, body = leveled(re.sub(r'\\begin\s*\{(figure|table)\*\}(.*?)\\end\s*\{\1\*\}', r'\\begin{\1}\2\\end{\1}', body, flags=re.S).strip(), title or parts['title'])
    if parts['abstract']:
        body = '\\section*{Abstract}\n' + parts['abstract'].strip() + ABSTRACT_END + '\n\n' + body
    settings = used_settings(settings_of(without_settings(pre, [])), body)
    packages = tuple((n.strip(), (m[1] or '').strip('[]')) for m in PACKAGE.finditer(pre) for n in m[2].split(',') if n.strip() and not (folder / f'{n.strip()}.sty') in old_page)
    keys, entries = cited_keys(body), as_cited(entries, body)
    kept = cited_entries(entries, body)
    lost = sorted(keys - {'*'} - entries.keys()) if r'\begin{thebibliography}' not in body else []
    notes += [f'cited but in no reference list: {", ".join(lost)}'] if lost else []
    return Chapter(number, path, name, body.strip() + '\n', packages, settings, kept, find_pictures(body, folder, pre), tuple(notes), parts['rest'], parts['keywords'], tuple(old_page), name != (title or parts['title']), tuple(own_packages(source, folder, old_page)))


def cited_entries(entries: dict[str, str], body: str) -> dict[str, str]:
    """The works a chapter cites, with the books that hold them (crossref)."""
    entries, keys = as_cited(entries, body), cited_keys(body)
    if '*' in keys:
        return entries
    books = {m[1].strip() for k in keys & entries.keys() if (m := re.search(r'(?i)crossref\s*=\s*[{"]([^{}"]*)', entries[k]))}
    return {k: e for k, e in entries.items() if k in keys | books}


def own_packages(source: str, folder: Path, old_page: list[Path]) -> list[Path]:
    return [p for p in old_style(source, folder)[1] if p not in old_page]


def used_settings(settings: dict[str, str], body: str) -> dict[str, str]:
    """Only what the chapter uses, straight or through another definition: the rest served the old class."""
    out: dict[str, str] = {}
    text, more = body, True
    while more:
        more = {n: t for n, t in settings.items() if n not in out and n not in LAYOUT_NAMES and is_used(n, text)}
        out.update(more)
        text = '\n'.join(more.values())
    return {n: t for n, t in settings.items() if n in out}


def is_used(name: str, text: str) -> bool:
    if name.startswith('\\'):  # \newtheorem x, \definecolor x, \lstset ...
        kind, _, word = name.partition(' ')
        return bool(re.search(r'(?<![A-Za-z])%s(?![A-Za-z])' % re.escape(word or '\x00'), text)) if word and kind in NAMED else True
    return bool(re.search(r'\\%s(?![A-Za-z@])|\{%s\}' % (re.escape(name), re.escape(name)), text))


def find_pictures(body: str, folder: Path, pre: str = '') -> dict[str, Path]:
    places = [folder, *(folder / p for p in re.findall(r'\{([^{}]+)\}', argument_of_path(pre + body)))]
    out = {}
    for m in PICTURE.finditer(body):
        name = m[2].strip().strip('"')
        for p in (place / (name + end) for place in places for end in ('', *PICTURES)):
            if p.is_file() and p.suffix.lower() in PICTURES:
                out[name] = p
                break
    return out


def argument_of_path(source: str) -> str:
    m = re.search(r'\\graphicspath\s*\{', source)
    return source[m.end():balanced(source, m.end() - 1) - 1] if m else ''


def typed_entries(refs: list[dict], style: Path) -> dict[str, str]:
    """The references of a Word file: in the new style where every word is proved to be printed, else exactly as typed."""
    if not refs:
        return {}
    clean = lambda raw: re.sub(r'"([^"]+)"', '“\\1”', re.sub(r'^\s*(?:\[\d+\]|\d+\.)\s*', '', raw))
    typed = {r['key']: esc(clean(r['raw'])) for r in refs}
    made = restyle('\\begin{thebibliography}{9}\n' + '\n'.join(f'\\bibitem{{{k}}} {v}' for k, v in typed.items()) + '\n\\end{thebibliography}', style)
    return raw_entries(made[1]) if made else raw_entries('\n'.join(as_typed(k, v) for k, v in typed.items()))


def from_docx(number: int, path: Path, work: Path, title: str, style: Path = Path('none')) -> Chapter:
    """Word: the reader and the writer of the skill do the work, this only puts their parts together."""
    folder = work / f'word-{number:02d}'
    for script, *more in (('read_paper.py', path, '-o', folder / 'paper.json'), ('write_latex.py', folder / 'paper.json', '-o', folder / 'tex', '--cite', 'natbib')):
        folder.mkdir(parents=True, exist_ok=True)
        done = subprocess.run([sys.executable, str(HERE / script), *map(str, more)], capture_output=True, text=True, encoding='utf-8', errors='replace')
        if done.returncode:
            raise SystemExit(f'{path.name} could not be read:\n{done.stderr.strip()[-600:]}')
    report = load_json(folder / 'tex' / 'write_report.json')
    files = [folder / 'tex' / 'sections' / f'{name}.tex' for name in report['sections']]
    if not files or not all(f.is_file() for f in files):
        raise SystemExit(f'{path.name}: no text was found in it, or a section is missing')
    parts = [read_text(f) for f in files]
    front = load_json(folder / 'paper.json')['front']
    own = next((plain(b.get('inl') or []) for b in front if b.get('role') == 'title'), '')
    name, body = leveled('\n\n'.join(parts).strip(), title or own)
    lost = [b.get('role') for b in front if b.get('role') not in ('title', None)]
    notes = [*report['report'], *([f'title block of the Word file, not in the chapter: {", ".join(sorted(set(lost)))}'] if lost else [])]
    packages = tuple((p.split(']')[-1], p[1:].split(']')[0] if p.startswith('[') else '') for p in report['packages'])
    setup = folder / 'tex' / 'paper-setup.tex'
    if setup.is_file():
        packages += tuple((n.strip(), (m[1] or '').strip('[]')) for m in PACKAGE.finditer(read_text(setup)) for n in m[2].split(','))
    doc = load_json(folder / 'paper.json')
    drafted = raw_entries(read_text(folder / 'tex' / 'references.bib')) if (folder / 'tex' / 'references.bib').is_file() else {}
    typed = [r for r in link_document(doc)['refs'] if r.get('raw')]
    entries = {**drafted, **(typed_entries(typed, style) if len(typed) == len(drafted) and not doc['csl'] else {})}  # entries of Zotero and the like are better than typed lines
    return Chapter(number, path, name, body.strip() + '\n', packages, settings_of(read_text(setup)) if setup.is_file() else {}, entries, find_pictures(body, folder / 'tex'), tuple(notes), headed=name != (title or own))


def same_entry(a: str, b: str) -> bool:
    flat = lambda s: re.sub(r'[\s{}",]+', '', s[s.find(',') + 1:]).lower()
    return flat(a) == flat(b)


def renamed(text: str, labels: dict[str, str], keys: dict[str, str], pictures: dict[str, str]) -> str:
    """Other names for labels, cite keys and picture files. A reader of the thesis sees none of them."""
    swap = lambda names, table: ','.join(table.get(n.strip(), n) for n in names.split(','))
    text = LABEL.sub(lambda m: f'\\label{{{labels.get(m[1].strip(), m[1])}}}', text)
    text = REFS.sub(lambda m: m[1] + swap(m[2], labels) + m[3] if m[1] else m[4] + swap(m[5], labels) + m[6], text)
    text = PICTURE.sub(lambda m: m[1] + pictures.get(m[2].strip().strip('"'), m[2]) + m[3], text)
    return CITED.sub(lambda m: m[0].replace(m[1], swap(m[1], keys)), text) if keys else text


def apart(chapters: list[Chapter]) -> tuple[list[Chapter], dict[str, str], list[str]]:
    """Chapters that do not disturb each other, one reference list for all of them, and notes."""
    labels = Counter(l.strip() for c in chapters for l in set(LABEL.findall(c.body)))
    common: dict[str, str] = {}
    typed: dict[str, str] = {}  # BibTeX sees no difference between Oar2015 and oar2015
    out, notes = [], []
    for c in chapters:
        new_labels = {l.strip(): f'ch{c.number}:{l.strip()}' for l in LABEL.findall(c.body) if labels[l.strip()] > 1}
        keys = {}
        for k, e in c.entries.items():
            there = typed.get(k.lower())
            if there and same_entry(common[there], e):
                if there != k:
                    keys[k] = there
                continue
            if there:
                keys[k] = f'{k}-ch{c.number}'
                e = re.sub(r'(@(?!string)\w+\s*[{(]\s*)' + re.escape(k), lambda m, new=keys[k]: m[1] + new, e, count=1, flags=re.I)
            common[keys.get(k, k)] = e
            typed[keys.get(k, k).lower()] = keys.get(k, k)
        files = {n: f'figures/ch{c.number:02d}/{i:02d}-{re.sub(r"[^A-Za-z0-9-]+", "-", p.stem)}{p.suffix.lower()}' for i, (n, p) in enumerate(c.pictures.items(), 1)}
        if new_labels or keys:
            notes.append(f'chapter {c.number}: {len(new_labels)} label(s) and {len(keys)} cite key(s) got a new inner name, because another chapter uses them too')
        out.append(replace(c, body=renamed(c.body, new_labels, keys, files), pictures={files[n]: p for n, p in c.pictures.items()}))
    return out, common, notes


def parts_of_figures(chapters: list[Chapter]) -> tuple[list[Chapter], list[str]]:
    """subfigure, subfig and subcaption do not live in one document: the newest one wins, and the call of the others stays."""
    names = {n for c in chapters for n, _ in c.packages} & {'subfigure', 'subfig', 'subcaption'}
    if len(names) < 2 and 'subfigure' not in names:
        return chapters, []
    winner = 'subcaption' if 'subcaption' in names else 'subfig'
    out = [replace(c, body=re.sub(r'\\subfigure(?=\s*[\[{])', lambda m: '\\subfloat', c.body) if any(n == 'subfigure' for n, _ in c.packages) else c.body,
                   packages=tuple((winner, '') if n in names else (n, o) for n, o in c.packages)) for c in chapters]
    if winner == 'subfig':
        return out, []
    return [replace(c, body=labels_to_captions(c.body)) for c in out], [f'\\usepackage{{{SUBFLOAT_FILE}}}']


def labels_to_captions(body: str) -> str:
    """\\subfloat[caption]{picture \\label{x}}: subcaption finds the label only inside the caption."""
    at = 0
    while m := re.compile(r'\\subfloat\s*\[').search(body, at):
        end = balanced(body, m.end() - 1, '[]')
        opening = re.compile(r'\s*\{').match(body, end)
        at = end
        if opening:
            close = balanced(body, opening.end() - 1)
            inner = body[opening.end():close - 1]
            labels = ''.join(x[0] for x in LABEL.finditer(inner))
            body = body[:end - 1] + labels + ']{' + LABEL.sub('', inner) + '}' + body[close:]
    return body


def one_preamble(chapters: list[Chapter], has: str) -> tuple[list[str], dict[int, list[str]], list[str]]:
    """(lines for the main file, lines for the start of single chapters, notes). `has`: packages and classes the template loads."""
    packages: dict[str, str] = {}
    notes: list[str] = []
    for c in chapters:
        for name, options in c.packages:
            name = 'amssymb' if name == 'latexsym' else name  # it uses up a letter family of LaTeX, and amssymb has its signs
            if name in OF_THE_PAGE or OF_THE_VENUE.search(name) or re.search(r'[{,\s]%s[},\s]' % re.escape(name), has):
                continue
            if name in packages and packages[name] != options and options:
                notes.append(f'package {name}: chapter {c.number} wants the options [{options}], taken: [{packages[name]}]')
            packages[name] = packages.get(name) or options
    first: dict[str, tuple[int, str]] = {}
    different: set[str] = set()
    for c in chapters:
        for name, text in c.settings.items():
            if name in first and re.sub(r'\s+', '', first[name][1]) != re.sub(r'\s+', '', text):
                different.add(name)
            first.setdefault(name, (c.number, text))
    local: dict[int, list[str]] = {}
    for c in chapters:
        for name in different & c.settings.keys():
            if re.match(r'(?:\\theoremstyle.*\n)?\\(?:newtheorem|definecolor|newcolumntype)', c.settings[name]):
                if first[name][0] != c.number:
                    notes.append(f'chapter {c.number} defines "{name}" in another way than chapter {first[name][0]}: the first one is used, look at it')
                continue
            text = re.sub(r'^\\(?:newcommand|providecommand|DeclareRobustCommand)', lambda m: '\\renewcommand', c.settings[name])
            local.setdefault(c.number, []).append(re.sub(r'^\\newenvironment', lambda m: '\\renewenvironment', text))
    shared = [text for _, text in first.values()]
    lines = [f'\\usepackage{f"[{o}]" if o else ""}{{{n}}}' for n, o in packages.items()]
    return lines + ['\\makeatletter', *(first_definition(t) for t in shared if not t.startswith('\\graphicspath')), '\\makeatother'], local, notes


def first_definition(text: str) -> str:
    """In the thesis nothing stands before it: \\renewcommand of a class command becomes a definition that always works."""
    m = re.match(r'\\(?:re)?newcommand(\*?)\s*\{?\s*(\\[A-Za-z@]+)\s*\}?', text)
    return f'\\providecommand{{{m[2]}}}{{}}\\renewcommand{m[1]}{{{m[2]}}}{text[m.end():]}' if m else text


def copy_pictures(chapters: list[Chapter], result: Path) -> None:
    for c in chapters:
        for p in c.own_styles:
            shutil.copy(p, result / p.name)
        for name, p in c.pictures.items():
            (result / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(p, result / name)
