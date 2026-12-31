"""Finished chapters (Word or LaTeX) into one thesis with a PDF, in the template of the university.

usage: python thesis.py start THESIS.docx -o WORK --result RESULT [--template FOLDER|TEMPLATE.dotx]
       python thesis.py start CHAPTER... -o WORK --result RESULT [--template FOLDER] [--fields FILE] [--front KIND=FILE ...]
                              [--appendix FILE ...] [--title N=TEXT ...]
       python thesis.py round WORK [--edits FILE ...] [--allow FILE] [--more FINDINGS ...]
THESIS.docx: one Word file with the whole thesis; it is split at its main headings. With a Word template the result is Word (and PDF).
CHAPTER: .tex or .docx, in the order of the thesis. Without --template a plain book of the class `report` is made.
--fields: lines "title: ...", "author: ...", "degree: ...", "department: ...", "university: ...", "supervisor: ...", "date: ..."
--front: abstract, acknowledgements, declaration, dedication, abbreviations. What is not given is marked on the page: the author writes it.
start: puts the chapters side by side without disturbing each other (labels, cite keys, macros, pictures), one reference list for all.
round: applies layout edits behind the guard (edits.py), compares every chapter with its own original, looks at the whole
       (order, open marks, facts.md for the inspector), builds the PDF and delivers it when no word differs;
       RESULT/review shows which sections need an update: updates.md and marked copies of the Word file and of the PDF.
No command writes a sentence of the thesis."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import common  # noqa: F401  (sets the console to UTF-8)
import edits
from common import load_json, read_text, save_json
from frame_refs import FILE
from frame import repair
from thesis_parts import SUBFLOAT, SUBFLOAT_FILE, ABSTRACT_END, HEAD, Chapter, apart, argument, cited_entries, copy_pictures, from_docx, from_tex, one_preamble, parts_of_figures, plain_title, raw_entries
from thesis_review import show
from thesis_whole import WORD, Whole, into_word, put_front, split

HERE = Path(__file__).resolve().parent
FRONT = {'declaration': 'Declaration', 'dedication': 'Dedication', 'acknowledgements': 'Acknowledgements', 'abstract': 'Abstract', 'abbreviations': 'List of Abbreviations'}
MUST_HAVE = ('declaration', 'abstract')  # an empty dedication needs no mark
FIELDS = ('title', 'author', 'degree', 'department', 'university', 'supervisor', 'date')
MARK = r'\providecommand{\missing}[1]{\fbox{\textbf{THE AUTHOR WRITES:} #1}}'
CALL = re.compile(r'\\(?:include|input|subfile)\s*\{([^{}]+)\}')
FRONT_NAME = re.compile(r'abstract|acknowl|declar|dedic|abbrev|title|cover|preface|resume|nomencl|glossar|acronym|symbols|approval|copyright|setup|preamble|packages|macros|settings', re.I)
END_OF_CHAPTERS = re.compile(r'\\(?:appendix|backmatter|bibliography|printbibliography|begin\s*\{appendices\}|end\s*\{document\})(?![A-Za-z])')
WORKERS = 6
CUT = 150  # check_text.py prints so many letters of a block
SKELETON = r"""\documentclass[12pt,a4paper,oneside]{report}
\usepackage[T1]{fontenc}
\IfFileExists{lmodern.sty}{\usepackage{lmodern}}{}
\usepackage[a4paper,left=35mm,right=25mm,top=25mm,bottom=25mm]{geometry}
\usepackage{setspace}
\usepackage[numbers]{natbib}
\usepackage{amsmath,amssymb,graphicx,booktabs}
\usepackage[skip=6pt]{caption}
\onehalfspacing
\begin{document}
\begin{titlepage}
\centering
{\large @university@\par}\vspace{2mm}{@department@\par}\vfill
{\LARGE\bfseries @title@\par}\vfill
{\large @author@\par}\vspace{12mm}{@degree@\par}\vfill
{@supervisor@\par}\vspace{8mm}{@date@\par}
\end{titlepage}
\pagenumbering{roman}
@front@
\tableofcontents
@lists@
\cleardoublepage\pagenumbering{arabic}
@chapters@
@bibliography@
@appendices@
\end{document}
"""


# ---------------------------------------------------------------- the main file
def inputs(names: list[str]) -> str:
    return '\n'.join(f'\\input{{chapters/{n}}}' for n in names)


def front_text(kind: str, given: dict[str, str]) -> str:
    if kind not in given and kind not in MUST_HAVE:
        return ''
    return f'\\chapter*{{{FRONT[kind]}}}\n' + given.get(kind, f'\\missing{{{FRONT[kind].lower()}}}') + '\n'


def plain_book(fields: dict[str, str], front: dict[str, str], chapters: list[str], appendices: list[str], bodies: str, cited: bool, page: tuple[str, ...] = ()) -> str:
    lists = [f'\\{c}' for e, c in (('figure', 'listoffigures'), ('table', 'listoftables')) if re.search(r'\\begin\s*\{%s\*?\}' % e, bodies)]
    text = SKELETON
    if page:  # the author has a title page: its lines stay as they are
        a, b = text.index(r'{\large @university@'), text.index(r'\end{titlepage}')
        text = text[:a] + '\\vspace*{20mm}{\\LARGE\\bfseries @title@\\par}\\vspace{25mm}\n' + '\n'.join(f'{{{line}\\par}}\\vspace{{8mm}}' for line in page) + '\n\\vfill\n' + text[b:]
    for f in FIELDS:
        text = text.replace(f'@{f}@', fields.get(f) or f'\\missing{{{f}}}')
    parts = {'front': '\n'.join(t for k in FRONT if (t := front_text(k, front))), 'lists': '\n'.join(lists), 'chapters': inputs(chapters),
             'bibliography': f'\\bibliographystyle{{unsrtnat}}\n\\bibliography{{{FILE}}}' if cited else '', 'appendices': '\\appendix\n' + inputs(appendices) if appendices else ''}
    for name, value in parts.items():
        text = text.replace(f'@{name}@', value)
    return text


def main_of(template: Path) -> Path:
    found = [p for p in sorted(template.rglob('*.tex')) if re.search(r'(?m)^[^%\n]*\\documentclass', read_text(p)) and r'\begin{document}' in read_text(p)]
    best = [p for p in found if CALL.search(read_text(p)) or r'\chapter' in read_text(p)] or found
    if not best:
        raise SystemExit(f'{template}: no main .tex file with \\documentclass and \\begin{{document}}')
    return sorted(best, key=lambda p: (len(p.relative_to(template).parts), p.stem.lower() not in ('main', 'thesis'), p.name))[0]


def is_sample_chapter(folder: Path, name: str) -> bool:
    p = folder / (name if name.endswith('.tex') else name + '.tex')
    return p.is_file() and not FRONT_NAME.search(p.stem) and bool(re.search(r'(?m)^[^%\n]*\\chapter\s*[\[{]', read_text(p)))


def into_template(text: str, folder: Path, chapters: list[str], appendices: list[str], cited: bool) -> tuple[str, list[str]]:
    """The main file of the template with the author's chapters in the place of the sample chapters."""
    head, start, body = text.partition(r'\begin{document}')
    say, spans = [], []
    for m in re.finditer(r'(?m)^[ \t]*\\(?:include|input|subfile)\s*\{([^{}]+)\}[^\n]*\n?', body):
        if is_sample_chapter(folder, m[1].strip()):
            spans.append((m.start(), m.end(), m[1]))
    inline = re.search(r'(?m)^[^%\n]*?\\chapter\s*[\[{]', body)
    if not spans and inline:
        end = END_OF_CHAPTERS.search(body, inline.end())
        spans = [(inline.start(), end.start(), 'the sample text of the main file')]
    if not spans:
        raise SystemExit('The template shows no sample chapter, so the place of the chapters is unknown: put one line \\chapter{SAMPLE} there and start again')
    border = body.find(r'\appendix')
    border = border if border >= 0 else len(body)
    place = next((a for a, _, _ in spans if a < border), min(border, spans[0][0]))
    for a, b, name in reversed(spans):
        say.append(f'sample text taken out: {name}')
        body = body[:a] + ('%%CHAPTERS%%\n' if a == place else '') + body[b:]
    if '%%CHAPTERS%%' not in body:
        body = body[:place] + '%%CHAPTERS%%\n' + body[place:]
    body = body.replace('%%CHAPTERS%%', inputs(chapters))
    if appendices:
        rest = '\n' + inputs(appendices) + '\n'
        ending = re.search(r'\\(?:appendix|begin\s*\{appendices\})(?![A-Za-z])[^\n]*', body)
        at = ending.end() if ending else body.rindex(r'\end{document}')
        body = body[:at] + ('' if ending else '\n\\appendix') + rest + body[at:]
    elif re.search(r'\\appendix(?![A-Za-z])', body):
        body = re.sub(r'\\appendix(?![A-Za-z])', '', body)
    text = head + start + body
    text = re.sub(r'(\\bibliography\s*\{)[^{}]*(\})', lambda m: m[1] + FILE + m[2], text)
    text = re.sub(r'(\\addbibresource\s*(?:\[[^\]]*\])?\s*\{)[^{}]*(\})', lambda m: m[1] + FILE + '.bib' + m[2], text)
    if cited and not re.search(r'\\(?:bibliography\s*\{|printbibliography)', text):
        at = text.rindex(r'\end{document}')
        text = text[:at] + f'\\bibliographystyle{{plainnat}}\n\\bibliography{{{FILE}}}\n' + text[at:]
    return text, say


def cite_support(everything: str, bodies: str) -> list[str]:
    """What the citations of the chapters need and the template does not load."""
    out = []
    if 'biblatex' in everything:
        out += [f'\\providecommand{{\\{a}}}{{\\{b}}}' for a, b in (('citep', 'parencite'), ('citet', 'textcite'), ('citealp', 'cite'), ('citealt', 'cite'))]
    elif 'natbib' not in everything and re.search(r'\\cite(?:p|t|al|author|year)', bodies):
        out.append(r'\usepackage[numbers]{natbib}')
    if not re.search(r'\{[^{}]*hyperref[^{}]*\}', everything):
        out.append(r'\usepackage[hidelinks]{hyperref}')
    if re.search(r'\\[cC]ref', bodies) and 'cleveref' not in everything:
        out.append(r'\usepackage{cleveref}')
    return out


# ---------------------------------------------------------------- start
def pairs(given: list[str], allowed: tuple[str, ...] = ()) -> dict[str, str]:
    out = {}
    for g in given:
        k, eq, v = g.partition('=')
        if not eq or allowed and k not in allowed:
            raise SystemExit(f'{g}: write it as NAME=VALUE' + (f', NAME is one of {", ".join(allowed)}' if allowed else ''))
        out[k] = v
    return out


def read_fields(path: str) -> dict[str, str]:
    lines = [line.partition(':') for line in read_text(Path(path)).splitlines() if ':' in line] if path else []
    return {k.strip().lower(): v.strip() for k, _, v in lines if v.strip()}


def read_all(args: argparse.Namespace, work: Path, style: Path) -> list[Chapter]:
    titles = pairs(args.title)
    files = [Path(p).resolve() for p in (*args.chapters, *args.appendix)]
    for p in files:
        if not p.is_file() or p.suffix.lower() not in ('.tex', '.docx'):
            raise SystemExit(f'{p}: give a .tex or .docx file. A PDF cannot be read safely: ask the author for its source')

    def one(job: tuple[int, Path]) -> Chapter:
        n, p = job
        return from_docx(n, p, work, titles.get(str(n), ''), style) if p.suffix.lower() == '.docx' else from_tex(n, p, style, titles.get(str(n), ''))
    with ThreadPoolExecutor(WORKERS) as pool:
        return list(pool.map(one, enumerate(files, 1)))


def write_chapter(c: Chapter, result: Path, local: list[str]) -> None:
    head = f'\\chapter{{{c.title or chr(92) + "missing{title of this chapter}"}}}\n'
    (result / 'chapters' / f'{c.name}.tex').write_text(('\n'.join(local) + '\n' if local else '') + head + c.body, encoding='utf-8', newline='\n')


def start(args: argparse.Namespace) -> int:
    work, result = Path(args.out).resolve(), Path(args.result).resolve()
    for p in (work, result):
        if p.exists() and any(p.iterdir()):
            raise SystemExit(f'{p} is not empty: choose a new folder')
        p.mkdir(parents=True, exist_ok=True)
    template = Path(args.template).resolve() if args.template else None
    if template and not template.exists():
        raise SystemExit(f'{template}: not found')
    if template and template.suffix.lower() in WORD:
        if len(args.chapters) != 1 or Path(args.chapters[0]).suffix.lower() != '.docx' or args.appendix or args.front:
            raise SystemExit('With a Word template give one Word file that holds the whole thesis')
        return into_word(Path(args.chapters[0]).resolve(), template, work, result)
    style = next((p for p in sorted(template.rglob('*.bst'))), Path('none')) if template else Path('none')
    style = style if style.is_file() else installed_style()
    whole = split(Path(args.chapters[0]).resolve(), work, style) if len(args.chapters) == 1 and args.chapters[0].lower().endswith('.docx') and not args.title else None
    if whole and args.appendix:
        raise SystemExit('This Word file holds a whole thesis: put the appendix into it')
    chapters, entries, notes = apart([*whole.chapters, *whole.appendices] if whole else read_all(args, work, style))
    chapters, figure_lines = parts_of_figures(chapters)
    if template:
        shutil.copytree(template, result, dirs_exist_ok=True)
    (result / 'chapters').mkdir(exist_ok=True)
    fields, front = read_fields(args.fields), {k: read_text(Path(v)).strip() for k, v in pairs(args.front, tuple(FRONT)).items()}
    if whole:
        fields, front = {'title': whole.title, **fields}, {**whole.front, **front}
    for k, v in front.items():
        (work / 'front').mkdir(exist_ok=True)
        (work / 'front' / f'{k}.tex').write_text(v, encoding='utf-8', newline='\n')
    bodies = '\n'.join(c.body for c in chapters)
    names, count = [c.name for c in chapters], len(whole.chapters) if whole else len(args.chapters)
    if template:
        main = result / main_of(template).relative_to(template)
        text, said = into_template(read_text(main), main.parent, names[:count], names[count:], bool(entries))
        text, pages, left = put_front(main.parent, text, front, fields.get('title', ''))
        for name, new in pages.items():
            (main.parent / name).write_text(new, encoding='utf-8', newline='\n')
        notes += said + left + [f'BY HAND: page of the template with sample text, only the author can give the words: {p}' for p in front_pages(text, main.parent) if (p.removesuffix('.tex') + '.tex') not in pages]
        notes += [f'BY HAND: put this into the title page of the template: {v}' for v in [*(whole.page if whole else ()), *(f'{k}: {v}' for k, v in fields.items() if k != 'title')]]
    else:
        main = result / 'main.tex'
        text = plain_book(fields, front, names[:count], names[count:], bodies, bool(entries), whole.page if whole and not args.fields else ())
    if main.parent != result:
        shutil.move(str(result / 'chapters'), main.parent / 'chapters')
    everything = text + ''.join(read_text(p) for p in main.parent.rglob('*') if p.suffix in ('.cls', '.sty') or p.suffix == '.tex' and FRONT_NAME.search(p.stem))
    lines, local, more = one_preamble(chapters, everything)
    lines = [MARK, *lines, *figure_lines, *cite_support(everything, bodies)]
    main.write_text(text.replace(r'\begin{document}', '\n'.join(lines) + '\n%% END OF PREAMBLE\n\\begin{document}', 1), encoding='utf-8', newline='\n')
    for c in chapters:
        write_chapter(c, main.parent, local.get(c.number, []))
    copy_pictures(chapters, main.parent)
    if figure_lines:
        (main.parent / f'{SUBFLOAT_FILE}.sty').write_text(f'\\ProvidesPackage{{{SUBFLOAT_FILE}}}\n{SUBFLOAT}\n', encoding='utf-8', newline='\n')
    (main.parent / f'{FILE}.bib').write_text('\n\n'.join(entries.values()) + '\n', encoding='utf-8', newline='\n')
    said: list[str] = []
    if shutil.which('pdflatex'):
        repair(main, list(dict.fromkeys(p for c in chapters for p in c.old_page)), said, 1)
    save_json(work / 'thesis.json', {'main': str(main), 'given': sorted(front), **({'whole': {'source': str(chapters[0].source), 'sha': digest(chapters[0].source), 'title': whole.title, 'page': whole.page, 'order': whole.order, 'appendix': [c.number for c in whole.appendices]}} if whole else {}), 'chapters': [{'number': c.number, 'file': c.name, 'title': plain_title(c.title).strip(), 'source': str(c.source), 'sha': digest(c.source), 'front': c.front, 'headed': c.headed, 'keywords': c.keywords} for c in chapters]})
    print('CHAPTERS:', *(f'  {c.number}. {plain_title(c.title).strip() or "NO TITLE: ask the author, then --title"}  <- {c.source.name}  ({len(c.entries)} references, {len(c.pictures)} pictures)' for c in chapters), sep='\n')
    print('\nNOTES:', *(f'- {n}' for n in [*notes, *more, *dict.fromkeys(said), *(f'chapter {c.number}: {n}' for c in chapters for n in c.notes)] or ['- none']), sep='\n')
    print(f'\nNEXT: python thesis.py round "{work}"')
    return 0


def installed_style() -> Path:
    found = shutil.which('kpsewhich') and subprocess.run(['kpsewhich', 'plainnat.bst'], capture_output=True, text=True).stdout.strip()
    return Path(found) if found else Path('none')


def front_pages(text: str, folder: Path) -> list[str]:
    return [m[1] for m in CALL.finditer(text) if FRONT_NAME.search(Path(m[1]).stem) and not re.search(r'setup|preamble|packages|macros|settings', m[1], re.I) and (folder / (m[1].removesuffix('.tex') + '.tex')).is_file()]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------- round
def tool(script: str, *more: object) -> str:
    done = subprocess.run([sys.executable, str(HERE / script), *map(str, more)], capture_output=True, text=True, encoding='utf-8', errors='replace')
    return f'{done.stdout}{done.stderr}\nexit code {done.returncode}'


def compared(job: dict, copy: Path, c: dict, allow: str) -> tuple[bool, str]:
    """One chapter of the result against the file of the author."""
    text = read_text(copy / Path(job['main']).name)
    chapter = read_text(copy / 'chapters' / f'{c["file"]}.tex')
    title = argument(chapter, 'chapter')
    alone = copy / f'only-{c["number"]:02d}.tex'
    own = cited_entries(raw_entries(read_text(copy / f'{FILE}.bib')), chapter)
    alone.with_suffix('.bib').write_text('\n'.join(own.values()), encoding='utf-8', newline='\n')
    listing = '' if r'\begin{thebibliography}' in chapter else f'\\bibliography{{{alone.stem}}}\n'
    body = re.sub(r'\\section\*\{Abstract\}\n(.*?)' + re.escape(ABSTRACT_END), lambda m: f'\\begin{{abstract}}\n{m[1]}\n\\end{{abstract}}', chapter.split(f'\\chapter{{{title}}}', 1)[1], count=1, flags=re.S)
    own_title = f'\\chapter{{{title}}}\n' if c['headed'] else f'\\title{{{title}}}\n{c["front"]}\n\\maketitle\n'
    alone.write_text(text.split(r'\begin{document}')[0] + '\\begin{document}\n' + chapter.split(r'\chapter{')[0] + own_title + body.replace(f'ch{c["number"]}:', '') + listing + '\\end{document}\n', encoding='utf-8', newline='\n')
    more = ['--allow', allow] if allow else []
    words, parts = tool('check_text.py', c['source'], alone, *more), tool('check_parts.py', c['source'], alone)
    words = without_title_block(words, c, title, chapter)
    good = words.endswith('exit code 0') and parts.endswith('exit code 0') and digest(Path(c['source'])) == c['sha']
    keep = [x for x in (words + '\n' + parts).splitlines() if x.strip() and not x.startswith(('note:', 'exit code'))]
    return good, '\n'.join(keep if not good else [x for x in keep if x.startswith(('blocks compared', 'references '))])


def compared_whole(job: dict, copy: Path, allow: str) -> tuple[bool, str]:
    """The whole thesis, in the order of the author, against the one Word file."""
    whole, work = job['whole'], copy.parent.parent
    text = read_text(copy / Path(job['main']).name)
    files = {str(c['number']): read_text(copy / 'chapters' / f'{c["file"]}.tex') for c in job['chapters']}
    parts = [f'\\title{{{whole["title"]}}}', *(f'\\author{{{x}}}' for x in whole['page']), '\\maketitle']
    for name in whole['order']:
        if name == 'abstract':
            parts.append('\\begin{abstract}\n' + read_text(work / 'front' / 'abstract.tex') + '\n\\end{abstract}')
        elif name in FRONT:
            parts.append(f'\\chapter*{{{FRONT[name]}}}\n' + read_text(work / 'front' / f'{name}.tex'))
        else:
            parts.append(('\\appendix\n' if whole['appendix'][:1] == [int(name)] else '') + files[name])
    alone = copy / 'only-whole.tex'
    alone.write_text(text.split(r'\begin{document}')[0] + '\\begin{document}\n' + '\n\n'.join(parts) + f'\n\\bibliography{{{FILE}}}\n\\end{{document}}\n', encoding='utf-8', newline='\n')
    more = ['--allow', allow] if allow else []
    words, places = tool('check_text.py', whole['source'], alone, *more), tool('check_parts.py', whole['source'], alone)
    lost = not_in_result(copy, {'title': whole['title'], **{f'title page line "{x}"': x for x in whole['page']}})
    good = words.endswith('exit code 0') and places.endswith('exit code 0') and digest(Path(whole['source'])) == whole['sha'] and not lost
    keep = [x for x in (words + '\n' + places).splitlines() if x.strip() and not x.startswith(('note:', 'exit code'))]
    return good, '\n'.join([*lost, *(keep if not good else [x for x in keep if x.startswith(('blocks compared', 'references '))])])


def not_in_result(copy: Path, wanted: dict[str, str]) -> list[str]:
    """Texts that belong on the front pages and stand on none, word by word and sign by sign."""
    def flat(s: str) -> str:
        s = re.sub(r'(?<=\d)[.,](?=\d)', 'DOT', re.sub(r'(?<!\\)%.*', '', s))
        return re.sub(r'[\W_]+', ' ', re.sub(r'\\[A-Za-z]+', ' ', s)).strip().lower()
    everything = f" {flat(' '.join(read_text(p) for p in sorted(copy.rglob('*.tex')) if not p.name.startswith('only-')))} "
    return [f'NOT IN THE RESULT YET: {k}' for k, v in wanted.items() if f' {flat(v)} ' not in everything]


def without_title_block(words: str, c: dict, title: str, chapter: str) -> str:
    """The report without the lines about authors and keywords of the paper: `start` has said that they stay out of the thesis."""
    flat = lambda s: re.sub(r'[\W_]+', '', re.sub(r'\\[A-Za-z]+', ' ', s)).lower()
    items = re.split(r'\n(?=[A-Z][A-Z ]+: |blocks compared|note: |exit code)', words)
    out = {flat(x) for source in (c['front'], c['keywords']) for x in [source, *re.split(r'\\\\|\\(?:and|sep|quad)(?![A-Za-z])|\n\s*\n|[{}]', source)]} - {''}  # whole parts only: "Control" inside the keywords is no excuse for a lost heading

    def about_title_block(item: str) -> bool:
        kind, _, said = item.partition(': ')
        if kind == 'NOT CHECKED':
            return not any(re.search(re.escape(name) + r'(?![A-Za-z@])', chapter) for name in re.findall(r'\\[A-Za-z@]+', said))  # it stood before the text
        if kind == 'MISSING':
            if said.strip() in ('[', ']') and r'\twocolumn[' in c['front']:  # the bracket of the old title block
                return True
            return bool(whole := re.sub('^(keywords|indexterms)', '', flat(said))) and any(whole == x or len(said) >= CUT and x.startswith(whole) for x in out)
        return kind == 'CHANGED' and said.startswith('title block') or kind == 'ADDED' and bool(flat(said)) and (flat(title) == flat(said) or len(said) >= CUT and flat(title).startswith(flat(said)))
    left = [i for i in items if not about_title_block(i)]
    if len(left) < len(items) and not any(re.match(r'(?:CHANGED|MISSING|ADDED|MOVED|NOT CHECKED): ', i) for i in left):
        left[-1] = 'exit code 0'
    return '\n'.join(left)


def whole_faults(job: dict, main: Path) -> list[str]:
    """Every chapter once, in the order of the author."""
    text = re.sub(r'(?<!\\)%.*', '', read_text(main))
    there = [Path(m[1]).name.removesuffix('.tex') for m in CALL.finditer(text) if Path(m[1]).name.removesuffix('.tex') in {c['file'] for c in job['chapters']}]
    want = [c['file'] for c in job['chapters']]
    return [] if there == want else [f'ORDER: the main file calls {there}, the author gave {want}']


def facts(job: dict, main: Path) -> list[str]:
    """What the inspector of the whole thesis needs, without reading it."""
    out, short, titles = ['# Facts for the thesis inspector', '', 'headings:'], {}, Counter()
    for c in job['chapters']:
        text = read_text(main.parent / 'chapters' / f'{c["file"]}.tex')
        out += [f'  {"  " * ("chapter", "section", "subsection").index(m[1])}{plain_title(argument(text[m.start():], m[1]))[:110].strip()}' for m in HEAD.finditer(text) if m[1] in ('chapter', 'section', 'subsection')]
        for m in re.finditer(r'((?:[A-Za-z][\w-]*\s+){1,6})\(([A-Z][A-Za-z]*[A-Z]s?)\)', text):
            words = m[1].split()[-len(m[2].rstrip('s')):]
            if ''.join(w[0] for w in words).lower() == m[2].rstrip('s').lower():
                short.setdefault(m[2], []).append((c['number'], ' '.join(words)))
    bib = read_text(main.parent / f'{FILE}.bib')
    for m in re.finditer(r'(?im)^\s*title\s*=\s*[{"]+(.*?)[}"]+\s*,?\s*$', bib):
        titles[re.sub(r'\W+', ' ', m[1]).strip().lower()] += 1
    out += ['', 'abbreviations introduced more than once (chapter, words):', *([f'  {k}: {v}' for k, v in short.items() if len(v) > 1] or ['  none'])]
    out += ['', 'works that stand twice in the reference list:', *([f'  {t[:120]}' for t, n in titles.items() if n > 1] or ['  none'])]
    marks = [f'  {p.relative_to(main.parent).as_posix()}: {m[1]}' for p in sorted(main.parent.rglob('*.tex')) for m in re.finditer(r'(?<!command\{)\\missing\{([^{}]*)\}', read_text(p))]
    return out + ['', 'the author still has to write:', *(marks or ['  nothing'])]


def review(job: dict, main: Path, more: list[str]) -> None:
    """Mark what needs an update, beside the result and never in it."""
    files = [(Path(job['whole']['source']), '')] if 'whole' in job else [(Path(c['source']), c['title']) for c in job['chapters']]
    said = show(files, main.parent / 'review', main.with_suffix('.pdf'), [Path(p) for p in more])
    print('\n=== NEEDS AN UPDATE (marks for the author, nothing was changed)', said[said.index('MUST: '):], sep='\n')


def round_(args: argparse.Namespace) -> int:
    work = Path(args.work).resolve()
    job = load_json(work / 'thesis.json')
    main = Path(job['main'])
    for path in args.edits:
        print(f'--- edits {path}')
        if edits.guarded(work, main, edits.parse(read_text(Path(path)))):
            print('STOPPED: write these edits again without the refused change')
            return 1
    n = next(i for i in range(1, 1000) if not (work / f'round-{i}').exists())
    folder = work / f'round-{n}'
    copy = folder / 'compare'
    shutil.copytree(main.parent, copy)
    with ThreadPoolExecutor(WORKERS) as pool:
        building = pool.submit(tool, 'render.py', main, '-o', folder / 'pages')
        single = [] if 'whole' in job else job['chapters']
        answers = list(pool.map(lambda c: compared(job, copy, c, args.allow), single)) or [compared_whole(job, copy, args.allow)]
        built = building.result()
    (folder / 'facts.md').write_text('\n'.join(facts(job, main)) + '\n', encoding='utf-8')
    wrong = whole_faults(job, main) + not_in_result(copy, {k: read_text(work / 'front' / f'{k}.tex') for k in job.get('given', ())})
    for c, (good, said) in zip(single or [{'number': 'ALL', 'title': 'the whole Word file'}], answers):
        print(f'\n=== CHAPTER {c["number"]} {"SAME TEXT" if good else "LOOK"}: {c["title"]}\n{said[:1800]}')
    print('\n=== WHOLE THESIS', *(wrong or ['every chapter stands once, in the order of the author']), built.replace('\nexit code 0', ''), sep='\n')
    print((folder / 'facts.md').read_text(encoding='utf-8').split('\nabbreviations')[1].join(['abbreviations', '']))
    pdf = next(iter(sorted((folder / 'pages').rglob(main.stem + '.pdf'))), None)
    faulty = 'HAS PROBLEMS' in built or not pdf
    if wrong or faulty or not all(good for good, _ in answers):
        print(f'NOT DELIVERED. Pages: {folder / "pages"}. Facts: {folder / "facts.md"}')
        return 1
    shutil.copy(pdf, main.with_suffix('.pdf'))
    review(job, main, args.more)
    print(f'DELIVERED {main.with_suffix(".pdf")}\nFacts for the inspector: {folder / "facts.md"}. Pages to look at: {folder / "pages"}')
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)
    a, b = sub.add_parser('start'), sub.add_parser('round')
    a.add_argument('chapters', nargs='+')
    a.add_argument('-o', '--out', required=True)
    a.add_argument('--result', required=True)
    a.add_argument('--template')
    a.add_argument('--fields', default='')
    for name in ('--front', '--appendix', '--title'):
        a.add_argument(name, action='append', default=[])
    b.add_argument('work')
    b.add_argument('--edits', action='append', default=[])
    b.add_argument('--allow', default='')
    b.add_argument('--more', action='append', default=[], help='findings of the reviewer agents (thesis_review.py), one file per source file, in their order')
    args = ap.parse_args()
    sys.exit(start(args) if args.command == 'start' else round_(args))


if __name__ == '__main__':
    main()
