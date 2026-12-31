"""One whole thesis in a single Word file: split it at its main headings, or set it into a Word template.

thesis.py uses this file. No sentence is written or changed; what the author's title page says is kept line for line."""
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path

from common import read_text, load_json, plain
from thesis_parts import Chapter, argument, cited_entries, find_pictures, from_docx, leveled, plain_title
from write_latex import esc

HERE = Path(__file__).resolve().parent
KINDS = (('declaration', r'declaration|statement of (?:originality|authorship)|affidavit'), ('dedication', r'dedication'), ('acknowledgements', r'acknowledge?ments?|thanks'),
         ('abstract', r'abstract|summary'), ('abbreviations', r'(?:list of )?(?:abbreviations|acronyms)(?: and (?:symbols|acronyms))?'))
WORD = ('.docx', '.dotx')


@dataclass(frozen=True)
class Whole:
    title: str
    page: tuple[str, ...]  # the other lines of the title page, as LaTeX text
    front: dict[str, str]  # kind -> LaTeX text
    order: tuple[str, ...]  # the author's order: a kind, or the number of a chapter
    chapters: tuple[Chapter, ...]
    appendices: tuple[Chapter, ...]


def kind_of(title: str) -> str:
    return next((kind for kind, pattern in KINDS if re.fullmatch(pattern, title.strip(), re.I)), '')


def split(path: Path, work: Path, style: Path = Path('none')) -> Whole | None:
    """The parts of a thesis, or None when the file has fewer than two main headings: then it is one chapter."""
    read = from_docx(1, path, work, '', style)
    folder = work / 'word-01'
    names = load_json(folder / 'tex' / 'write_report.json')['sections']
    doc = load_json(folder / 'paper.json')
    texts = [read_text(folder / 'tex' / 'sections' / f'{n}.tex').strip() for n in names]
    heads = [argument(t, 'section') or argument(t, r'section\*') for t in texts]
    if sum(bool(h) and not kind_of(h) for h in heads) < 2:
        return None
    line = lambda b: esc(plain(b.get('inl') or [])).strip()
    front = {'abstract': '\n\n'.join(line(b) for b in doc['front'] if b.get('role') == 'abstract')}
    order = ['abstract'] if front['abstract'] else []
    main, extra, in_appendix = [], [], False
    for text, head in zip(texts, heads):
        in_appendix |= r'\appendix' in text
        text = re.sub(r'\\appendix(?![A-Za-z])\s*', '', text)
        body = re.sub(r'^\\section\*?', r'\\section', text)
        kind = kind_of(plain_title(head)) if not main else ''
        title, rest = leveled(body, '') if head else ('', body)
        rest = re.sub(r'^\s*\\label\{[^{}]*\}', '', rest).strip() + '\n' if kind else rest
        if kind and not front.get(kind):
            front[kind] = rest
            order.append(kind)
            continue
        number = len(main) + len(extra) + 1
        chapter = replace(read, number=number, title=title, body=rest.strip() + '\n', entries=cited_entries(read.entries, rest), pictures=find_pictures(rest, folder / 'tex'), notes=read.notes if number == 1 else (), headed=True)
        (extra if in_appendix else main).append(chapter)
        order.append(str(number))
    title = next((line(b) for b in doc['front'] if b.get('role') == 'title'), '')
    page = tuple(line(b) for b in doc['front'] if b.get('role') not in ('title', 'abstract') and line(b))
    return Whole(title, page, {k: v for k, v in front.items() if v}, tuple(order), tuple(main), tuple(extra))


def put_front(folder: Path, main_text: str, front: dict[str, str], title: str) -> tuple[str, dict[str, str], list[str]]:
    """The author's front texts in the place of the template's sample texts: (main text, {file: new text}, what is left by hand)."""
    pages, left = {}, []
    files = [p for p in folder.rglob('*.tex') if 'chapters' not in p.relative_to(folder).parts[:1]]
    for kind, text in front.items():
        pattern = next(p for k, p in KINDS if k == kind)
        done = False
        for name, source in [('', main_text), *((n, pages.get(n) or read_text(p)) for p in files for n in [p.relative_to(folder).as_posix()])]:
            new = in_place_of_sample(source, pattern, text, kind) if name != '' or kind == 'abstract' else None
            if new:
                done = True
                if name:
                    pages[name] = new
                else:
                    main_text = new
                break
        if not done:
            left.append(f'BY HAND: put the page "{kind}" into the template (its text: WORK/front/{kind}.tex)')
    if title and re.search(r'\\title\s*\{', main_text):
        at = re.search(r'\\title\s*\{', main_text)
        old = argument(main_text[at.start():], 'title')
        main_text = main_text[:at.end()] + title + main_text[at.end():].replace(old, '', 1)
    elif title:
        left.append('BY HAND: the title of the thesis: the template has no \\title{..}, look for its own command')
    return main_text, pages, left


def in_place_of_sample(source: str, pattern: str, text: str, kind: str) -> str | None:
    if kind == 'abstract' and (m := re.search(r'(\\begin\s*\{abstract\}).*?(\\end\s*\{abstract\})', source, re.S)):
        return source[:m.end(1)] + '\n' + text.strip() + '\n' + source[m.start(2):]
    m = re.search(r'\\(?:chapter|section)\*?\s*\{\s*(?:%s)\s*\}(?:\s*\\(?:addcontentsline|markboth|label|thispagestyle)(?:\s*\{[^{}]*\})+)*' % pattern, source, re.I)
    if not m or r'\documentclass' in source:
        return None
    following = re.search(r'\\(?:chapter|section|clearpage|cleardoublepage|newpage|part|input|include|end\s*\{document\})(?![A-Za-z])', source[m.end():])  # the next page of the same file stays
    return source[:m.end()] + '\n' + text.strip() + '\n' + (source[m.end() + following.start():] if following else '')


def into_word(thesis: Path, template: Path, work: Path, result: Path) -> int:
    """Word to Word: the styles, page and heads of the template, the words of the author."""
    out = result / f'{thesis.stem}.docx'
    steps = [('read_paper.py', thesis, '-o', work / 'paper.json'), ('write_docx.py', work / 'paper.json', '-o', out, '--template', template), ('check_text.py', thesis, out), ('check_parts.py', thesis, out), ('render.py', out, '-o', work / 'pages')]
    codes = {}
    for script, *more in steps:
        done = subprocess.run([sys.executable, str(HERE / script), *map(str, more)], capture_output=True, text=True, encoding='utf-8', errors='replace')
        codes[script] = done.returncode
        print(f'--- {script}', done.stdout.strip()[-1800:], *([done.stderr.strip()[-600:]] if done.returncode else []), sep='\n')
        if done.returncode and script in ('read_paper.py', 'write_docx.py'):
            return 1
    pdf = next(iter((work / 'pages').rglob(f'{out.stem}.pdf')), None)
    if pdf:
        shutil.copy(pdf, result / f'{thesis.stem}.pdf')
    marked = subprocess.run([sys.executable, str(HERE / 'thesis_review.py'), str(thesis), '-o', str(result / 'review'), *(['--pdf', str(result / f'{thesis.stem}.pdf')] if pdf else [])], capture_output=True, text=True, encoding='utf-8', errors='replace')
    print('--- needs an update (marks for the author, nothing was changed)', marked.stdout.strip() or marked.stderr.strip()[-600:], sep='\n')
    same = not codes['check_text.py'] and not codes['check_parts.py']
    print(f'\n{"DELIVERED" if same else "LOOK at the lines above before you deliver"}: {out}' + (f' and {result / thesis.stem}.pdf' if pdf else ' (no PDF: Word or LibreOffice is needed for it)'))
    return 0 if same else 1
