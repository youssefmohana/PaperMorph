"""Show the author which sections of a thesis still need work. Only marks and questions: no text is written or changed.

usage: python thesis_review.py THESIS.docx|MAIN.tex -o FOLDER [--pdf RESULT.pdf] [--more FINDINGS.txt] [--year 2026]

FOLDER gets updates.md (what, where, why), for a Word file THESIS-review.docx (a copy with highlights and comments), and with --pdf
RESULT-review.pdf (a copy with highlights). The files given stay as they are.
--more: findings of the reviewer agents, one per block:
@@ MUST|SHOULD|LOOK | name of the section
quote: words that stand in that section, letter for letter (may be left out: then the heading is marked)
why: what is missing or out of date, as a question or a plain fact; never a sentence for the thesis
A quote that does not stand in the thesis is refused."""
import argparse
import datetime
import re
import subprocess
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import common  # noqa: F401  (sets the console to UTF-8)
from common import load_json, plain, read_text, walk_inlines
from refs import flat, link_document

HERE = Path(__file__).resolve().parent
LEVELS = {'MUST': (255, 150, 150), 'SHOULD': (255, 225, 90), 'LOOK': (150, 215, 255)}
MEANING = {'MUST': 'open or missing: the thesis is not complete without it', 'SHOULD': 'an examiner will ask about it', 'LOOK': 'maybe right as it is: look once'}
OPEN = re.compile(r'\b(?:TODO|FIXME|TBD|TBA|XX+|lorem ipsum)\b[^.\n]{0,80}|\?\?+|\[(?:\?|citation needed|cite|ref|insert[^\]]*|add[^\]]*|your [^\]]*)\]|<(?:insert|add|your)[^>]*>|Error! (?:Reference source|Bookmark) not (?:found|defined)\.?', re.I)
MENTION = re.compile(r'\b(Figure|Fig\.|Table|Equation|Eq\.)\s*\(?(\d+(?:[.-]\d+)*)\)?')
SHORT = re.compile(r'\b((?:[A-Za-z][\w-]*\s+){1,6})\(([A-Z][A-Za-z]*[A-Z]s?)\)')
ACRONYM = re.compile(r'\b[A-Z]{2,6}s?\b')
COMMON_ACRONYMS = {'PDF', 'USA', 'UK', 'EU', 'UN', 'IEEE', 'ACM', 'ISO', 'DOI', 'URL', 'HTTP', 'WWW', 'AM', 'PM', 'BC', 'AD', 'II', 'III', 'IV', 'VI', 'VII', 'VIII', 'IX', 'XI', 'OK', 'ID', 'MSC', 'BSC', 'PHD', 'DNA', 'CPU', 'GPU', 'USB', 'AI', 'TV', 'TODO', 'FIXME', 'TBD', 'TBA', 'GB', 'MB', 'KB', 'TB', 'RAM', 'NVIDIA', 'IBM', 'CUDA', 'SSD'}
WANTS_SOURCES = re.compile(r'literature|related work|state of the art|background|theory\b|theoretical', re.I)
SMALL_PARTS = re.compile(r'acknowl|dedic|declar|abbrev|abstract|summary|contents|list of|publication', re.I)
PARTS = (('abstract', r'abstract|summary'), ('introduction', r'introduction'), ('conclusion', r'conclusions?.*|.*conclusions?'), ('references', r'references|bibliography'))
FEW_WORDS, OLD_YEARS, MOST_COMMENTS = 60, 4, 400
WORKERS = 6


@dataclass(frozen=True)
class Finding:
    level: str
    section: str
    why: str
    quote: str = ''


@dataclass(frozen=True)
class Section:
    title: str
    level: int
    texts: tuple[str, ...]
    has_float: bool = False
    has_deeper: bool = False
    cites: int = 0

    @property
    def words(self) -> int:
        return sum(len(t.split()) for t in self.texts)


# ---------------------------------------------------------------- reading
def read(path: Path) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / 'paper.json'
        done = subprocess.run([sys.executable, str(HERE / 'read_paper.py'), str(path), '-o', str(out)], capture_output=True, text=True, encoding='utf-8', errors='replace')
        if done.returncode:
            raise SystemExit(f'{path.name} could not be read:\n{done.stderr.strip()[-600:]}')
        doc = load_json(out)
    return link_document(doc) if doc['kind'] == 'docx' else doc


def sections(doc: dict) -> list[Section]:
    out: list[Section] = []
    title, level, texts, floats, cites = 'before the first heading', 0, [], False, 0

    def close(next_level: int) -> None:
        if texts or floats or level:
            out.append(Section(title, level, tuple(texts), floats, next_level > level > 0, cites))
    for b in doc['blocks']:
        if b['type'] == 'heading':
            close(b['level'])
            title, level, texts, floats, cites = plain(b['inl']).strip(), b['level'], [], False, 0
            continue
        floats |= b['type'] in ('table', 'figure', 'equation', 'code', 'raw')
        for owner, key in walk_inlines([b]):
            texts.append(shown(owner[key], doc))
            cites += sum(r['t'] == 'cite' for r in flat(owner[key]))
    close(0)
    return out


def shown(inl: list, doc: dict) -> str:
    return re.sub(r'\s+', ' ', plain(inl)).strip()


# ---------------------------------------------------------------- what the script can prove
def open_places(parts: list[Section]) -> list[Finding]:
    return [Finding('MUST', s.title, 'an open place: the author has to fill it', m[0].strip()) for s in parts for t in s.texts for m in OPEN.finditer(t)]


def thin_sections(parts: list[Section]) -> list[Finding]:
    out = []
    last = max((i for i, s in enumerate(parts) if re.search('conclusion', s.title, re.I)), default=len(parts))
    appendix = {s.title for s in parts[last + 1:]}
    for s in parts:
        if not s.level:
            continue
        if not s.words and not s.has_float and not s.has_deeper:
            out.append(Finding('MUST', s.title, 'this heading has no text under it'))
        elif s.level == 1 and s.words < FEW_WORDS and not SMALL_PARTS.search(s.title) and s.title not in appendix and not s.has_deeper and not s.has_float:
            out.append(Finding('SHOULD', s.title, f'a main chapter with {s.words} words only: is it finished?'))
        if WANTS_SOURCES.search(s.title) and s.words > FEW_WORDS and not s.cites:
            out.append(Finding('SHOULD', s.title, 'no work is cited in this section'))
    double = [s.title for s in parts if s.level and s.has_deeper and not s.words and not s.has_float]
    return out + ([Finding('LOOK', 'the whole thesis', 'two headings follow each other without a sentence between them, which some universities do not accept: ' + '; '.join(double))] if double else [])


def missing_parts(doc: dict, parts: list[Section]) -> list[Finding]:
    there = [s.title for s in parts] + (['abstract'] if any(b.get('role') == 'abstract' for b in doc['front']) else []) + (['references'] if doc['refs'] else [])
    return [Finding('MUST' if name in ('abstract', 'references') else 'LOOK', 'the whole thesis', f'no part named "{name}" was found') for name, pattern in PARTS if not any(re.fullmatch(pattern, re.sub(r'^(?:chapter\s+)?\d*[.:]?\s*', '', t, flags=re.I).strip(), re.I) for t in there)]


def wrong_mentions(doc: dict, parts: list[Section]) -> list[Finding]:
    """Figure 7 in the text, but no such figure; and figures that no sentence mentions."""
    captions = {'figure': [], 'table': [], 'equation': []}
    for b in doc['blocks']:
        if b['type'] in captions:
            captions[b['type']].append(b)
    out = []
    linked = {r.get('label') or r.get('target') for o, k in walk_inlines(doc['blocks']) for r in flat(o[k]) if r['t'] == 'ref'} | {x for o, k in walk_inlines(doc['blocks']) for r in flat(o[k]) if r['t'] == 'ref' for x in r.get('labels', ())}
    for s in parts:
        for t in s.texts:
            for m in MENTION.finditer(t):
                kind = {'f': 'figure', 't': 'table', 'e': 'equation'}[m[1][0].lower()]
                numbers = {str(b.get('num')) for b in captions[kind]}
                if m[2] not in numbers and not any(n.endswith(m[2]) for n in numbers):
                    out.append(Finding('MUST', s.title, f'{m[1]} {m[2]} is mentioned, but the thesis has no such {kind}', m[0]))
    for kind in ('figure', 'table'):
        for b in captions[kind]:
            if b.get('num') and not {b.get('label'), *(b.get('labels') or ())} & linked and not re.search(rf'\b{kind[:3]}\w*\.?\s*{re.escape(str(b["num"]))}\b', ' '.join(t for s in parts for t in s.texts), re.I):
                out.append(Finding('SHOULD', 'the whole thesis', f'{kind} {b["num"]} is never mentioned in the text', plain(b.get('caption') or [])[:80]))
    return out


def references(doc: dict, year: int) -> list[Finding]:
    cited = {k for o, key in walk_inlines(doc['front'] + doc['blocks']) for r in flat(o[key]) if r['t'] == 'cite' for k in r['keys']}
    out, years = [], []
    for r in doc['refs']:
        text = r.get('raw') or plain(r.get('inl') or []) or ' '.join(str(v) for v in r.get('fields', {}).values())
        found = [int(y) for y in re.findall(r'\b(?:19|20)\d\d\b', text) if int(y) <= year + 1]
        years += [max(found)] if found else []
        if r['key'] not in cited:
            out.append(Finding('SHOULD', 'References', 'this work is in the list but never cited', text[:90]))
        if not found:
            out.append(Finding('SHOULD', 'References', 'no year was found in this reference', text[:90]))
    if years and year - max(years) >= OLD_YEARS:
        out.append(Finding('SHOULD', 'References', f'the newest work is from {max(years)}: is there newer work the thesis should know?'))
    return out


def defined_short_forms(path: Path) -> set[str]:
    """Short forms that a LaTeX package explains by itself at their first use (acronym, acro, glossaries)."""
    if path.suffix.lower() != '.tex':
        return set()
    text = ' '.join(read_text(p) for p in path.parent.rglob('*.tex'))
    return {m.rstrip('s') for m in re.findall(r'\\(?:acro|newacro|DeclareAcronym|newacronym(?:\[[^\]]*\])?\{[^{}]*\}|acrodef)\{([^{}]+)\}', text)}


def abbreviations(parts: list[Section], known: set[str] = frozenset()) -> list[Finding]:
    text = [(s, t) for s in parts for t in s.texts]
    meant: dict[str, int] = Counter()
    for _, t in text:
        for m in SHORT.finditer(t):
            letters = ''.join(w[0] for w in re.split(r'[\s-]+', m[1].strip()))
            meant[m[2].rstrip('s')] += letters.lower().endswith(m[2].rstrip('s')[-2:].lower()) or m[2][0].lower() in letters.lower()
    used = Counter(a.rstrip('s') for _, t in text for a in ACRONYM.findall(t))
    out = []
    for name, n in used.items():
        if name in meant or name in known or name in COMMON_ACRONYMS or n < 2:
            continue
        s = next(s for s, t in text if re.search(rf'\b{name}s?\b', t))
        out.append(Finding('LOOK', s.title, f'the abbreviation {name} is used {n} times and never explained', name))
    return out + [Finding('LOOK', 'the whole thesis', f'the abbreviation {k} is explained {n} times', k) for k, n in meant.items() if n > 1]


def own_marks(path: Path) -> list[Finding]:
    """What the author or the supervisor has marked in the Word file already."""
    import docx
    d = docx.Document(str(path))
    out, title = [], 'before the first heading'
    for p in d.paragraphs:
        if (p.style.name or '').lower().startswith('heading'):
            title = p.text.strip()
        marked = ''.join(r.text for r in p.runs if r.font.highlight_color is not None).strip()
        if marked:
            out.append(Finding('MUST', title, 'highlighted in the Word file already: is it settled?', marked[:120]))
    out += [Finding('MUST', 'comments in the Word file', f'an open comment: "{c.text.strip()[:160]}"') for c in getattr(d, 'comments', [])]
    body = d.element.body
    changes = sum(1 for tag in ('ins', 'del') for _ in body.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}' + tag))
    return out + ([Finding('MUST', 'the whole thesis', f'{changes} tracked changes are not accepted or refused yet')] if changes else [])


def from_agents(path: Path, parts: list[Section], everything: str) -> tuple[list[Finding], list[str]]:
    out, refused = [], []
    for block in re.split(r'(?m)^@@\s*', read_text(path).replace('\r\n', '\n'))[1:]:
        head, _, body = block.partition('\n')
        level, _, section = (x.strip() for x in head.partition('|'))
        quote, why = ((re.search(rf'(?m)^{n}:\s*(.*)$', body) or ['', ''])[1].strip() for n in ('quote', 'why'))
        known = next((s.title for s in parts if squeeze(s.title) == squeeze(section)), None)
        if level not in LEVELS or not why or not known or quote and squeeze(quote) not in everything:
            refused.append(f'REFUSED: {head.strip()} | {quote[:80] or "no quote"}: ' + ('unknown level' if level not in LEVELS else 'no reason given' if not why else 'no such section' if not known else 'these words do not stand in the thesis'))
            continue
        out.append(Finding(level, known, why, quote))
    return out, refused


def squeeze(s: str) -> str:
    return re.sub(r'[\W_]+', '', s).lower()


# ---------------------------------------------------------------- showing
def markdown(files: list[tuple[str, list[Finding], list[Section]]]) -> str:
    count = Counter(f.level for _, found, _ in files for f in found)
    clean = lambda s: s.replace('|', '/').replace('\n', ' ')
    lines = ['# What needs an update', '', ' | '.join(f'{k}: {count[k]}' for k in LEVELS), '', *(f'- **{k}** ({c}): {MEANING[k]}' for k, c in zip(LEVELS, ('red, pink in Word', 'yellow', 'blue'))), '',
             'PaperMorph only marks. The words are yours to write: nothing in the thesis was changed.']
    for name, found, parts in files:
        order = {s.title: i for i, s in enumerate(parts)}
        lines += ['', f'## {name}', '']
        if found:
            lines += ['| Section | Level | What | Where |', '|---|---|---|---|']
        for f in sorted(found, key=lambda f: (order.get(f.section, 10 ** 6), list(LEVELS).index(f.level))):
            lines.append(f'| {clean(f.section)} | {f.level} | {clean(f.why)} | {clean(f.quote)[:90] or ("the heading" if f.section in order or f.section == "References" else "")} |')
        good = [s.title for s in parts if s.level == 1 and not any(f.section == s.title for f in found)]
        lines += ['', 'Main sections without a mark: ' + (', '.join(good) or 'none')]
    return '\n'.join([*lines, ''])


def mark_word(path: Path, out: Path, found: list[Finding]) -> int:
    """Highlights and comments in a copy of the author's Word file. The text itself stays letter for letter."""
    import docx
    from docx.enum.text import WD_COLOR_INDEX
    colours = {'MUST': WD_COLOR_INDEX.PINK, 'SHOULD': WD_COLOR_INDEX.YELLOW, 'LOOK': WD_COLOR_INDEX.TURQUOISE}
    d = docx.Document(str(path))
    cells = [p for t in d.tables for row in t.rows for c in row.cells for p in c.paragraphs]
    every, before, done = [*d.paragraphs, *cells], [p.text for p in d.paragraphs], 0
    for f in found[:MOST_COMMENTS]:
        p = next((p for p in within(d.paragraphs, f.section) if f.quote and f.quote in p.text), None) or next((p for p in every if f.quote and squeeze(f.quote) in squeeze(p.text)), None) or next((p for p in d.paragraphs if squeeze(f.section) and squeeze(p.text).endswith(squeeze(f.section))), None)
        runs = marked_runs(p, f.quote) if p is not None else []
        for r in runs:
            r.font.highlight_color = colours[f.level]
        if runs and hasattr(d, 'add_comment'):
            d.add_comment(runs, text=f'{f.level}: {f.why}', author='PaperMorph', initials='PM')
        done += bool(runs)
    if [p.text for p in d.paragraphs] != before:
        raise SystemExit('The marked copy would change the text: it was not written')
    d.save(str(out))
    return done


def within(paragraphs: list, section: str) -> list:
    out, inside = [], False
    for p in paragraphs:
        if (p.style.name or '').lower().startswith('heading'):
            inside = squeeze(p.text).endswith(squeeze(section))
        if inside:
            out.append(p)
    return out


def marked_runs(p, quote: str) -> list:
    """The runs of the paragraph that hold the quote; a run is cut in two only when it has plain text."""
    at = p.text.find(quote) if quote else -1
    if at < 0:
        return [r for r in p.runs if r.text.strip()]
    end, pos, out = at + len(quote), 0, []
    for r in list(p.runs):
        start, stop = pos, pos + len(r.text)
        pos = stop
        if stop <= at or start >= end:
            continue
        a, b = max(at - start, 0), min(end - start, len(r.text))
        if (a or b < len(r.text)) and all(x.tag.endswith(('}rPr', '}t')) for x in r._r):
            r = cut(r, a, b)
        out.append(r)
    return out


def cut(run, a: int, b: int):
    """Three runs with the same look in the place of one; returns the middle one."""
    import copy
    from docx.text.run import Run
    text, middle = run.text, None
    pieces = [(text[:a], False), (text[a:b], True), (text[b:], False)]
    last = run._r
    for piece, wanted in pieces:
        if not piece:
            continue
        new = copy.deepcopy(run._r)
        last.addnext(new)
        last = new
        made = Run(new, run._parent)
        made.text = piece
        middle = made if wanted else middle
    run._r.getparent().remove(run._r)
    return middle


def mark_pdf(path: Path, out: Path, groups: list[tuple[list[Finding], str]]) -> int:
    """Highlight annotations in a copy of the PDF, with the reason as their note. A group: its findings, and the title of the chapter they belong to ('' = anywhere)."""
    import pypdfium2
    doc, done, start = pypdfium2.PdfDocument(str(path)), 0, 0
    texts = [doc[i].get_textpage() for i in range(len(doc))]
    starts = []
    for _, title in groups:
        start = next((i for i in range(start, len(texts)) if title and not is_contents(texts[i]) and squeeze(title) in squeeze(texts[i].get_text_range())[:len(squeeze(title)) + 60]), start)
        starts.append(start)
    for (found, title), first, last in zip(groups, starts, [*starts[1:], len(texts)]):
        for f in found[:MOST_COMMENTS]:
            for i in pages_of(texts, f, range(first, max(last, first + 1)) if title else range(len(texts))):
                boxes = boxes_of(texts[i], f.quote or f.section)
                if boxes:
                    annotate(doc[i], boxes, f)
                    done += 1
                    break
    doc.save(str(out))
    doc.close()
    return done


def annotate(page: Any, boxes: list[tuple[float, float, float, float]], f: Finding) -> None:
    import ctypes
    import pypdfium2.raw as raw
    note = raw.FPDFPage_CreateAnnot(page, raw.FPDF_ANNOT_HIGHLIGHT)
    raw.FPDFAnnot_SetColor(note, raw.FPDFANNOT_COLORTYPE_Color, *LEVELS[f.level], 255)
    for left, bottom, right, top in boxes:
        raw.FPDFAnnot_AppendAttachmentPoints(note, raw.FS_QUADPOINTSF(left, top, right, top, left, bottom, right, bottom))
    raw.FPDFAnnot_SetRect(note, raw.FS_RECTF(min(b[0] for b in boxes), max(b[3] for b in boxes), max(b[2] for b in boxes), min(b[1] for b in boxes)))
    words = ctypes.create_string_buffer(f'{f.level}: {f.why}'.encode('utf-16-le') + b'\0\0')
    raw.FPDFAnnot_SetStringValue(note, b'Contents', ctypes.cast(words, raw.FPDF_WIDESTRING))
    raw.FPDFPage_CloseAnnot(note)


def is_contents(text: Any) -> bool:
    page = text.get_text_range()
    return len(re.findall(r'(?m)(?:\.\s*){3,}\d+\s*$', page)) > 1 or bool(re.search(r'(?im)^\s*(?:table of )?contents\s*$', page))


def pages_of(texts: list, f: Finding, among: range) -> list[int]:
    """Pages to search. A heading is wanted where it stands on a line of its own, not in the contents or in a running head."""
    pages = [i for i in among if squeeze(f.quote or f.section) in squeeze(texts[i].get_text_range())]
    if f.quote:
        return pages
    alone = re.compile(r'(?:chapter\s+)?(?:[A-Z\d]+(?:\.\d+)*\.?\s+)?%s' % re.escape(f.section), re.I)
    return [i for i in pages if not is_contents(texts[i]) and any(alone.fullmatch(line.strip()) for line in texts[i].get_text_range().splitlines())]


def boxes_of(text, words: str) -> list[tuple[float, float, float, float]]:
    found = text.search(words, match_case=False).get_next() if words else None
    if not found:
        return []
    at, n = found
    return [text.get_rect(k) for k in range(text.count_rects(at, n))]


def look(path: Path, more: Path | None = None, part: bool = False, year: int = 0) -> tuple[list[Finding], list[Section], list[str]]:
    """Everything found in one file: (findings, its sections, what was refused of the findings of the agents)."""
    doc = read(path)
    parts = sections(doc)
    everything = squeeze(' '.join(plain(b.get('inl') or []) for b in doc['front']) + ' '.join(t for s in parts for t in s.texts) + ' '.join(r.get('raw') or '' for r in doc['refs']))
    found = [*open_places(parts), *thin_sections(parts), *([] if part else missing_parts(doc, parts)), *wrong_mentions(doc, parts), *references(doc, year or datetime.date.today().year),
             *abbreviations(parts, defined_short_forms(path)), *(own_marks(path) if path.suffix.lower() == '.docx' else [])]
    given, refused = from_agents(more, parts, everything) if more else ([], [])
    return list(dict.fromkeys([*found, *given])), parts, refused


def show(files: list[tuple[Path, str]], out: Path, pdf: Path | None = None, more: list[Path] = (), year: int = 0) -> str:
    """Look at every file (path, title of its chapter or '' for a whole thesis), write updates.md and the marked copies, and say what was found."""
    out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(WORKERS) as pool:
        seen = list(pool.map(lambda x: look(x[1][0], more[x[0]] if x[0] < len(more) else None, bool(x[1][1]), year), enumerate(files)))
    text = markdown([(title or path.name, found, parts) for (path, title), (found, parts, _) in zip(files, seen)])
    (out / 'updates.md').write_text(text, encoding='utf-8')
    said = [text, *(line for _, _, refused in seen for line in refused)]
    for n, ((path, title), (found, _, _)) in enumerate(zip(files, seen), 1):
        if path.suffix.lower() == '.docx':
            copy = out / (f'{n:02}-' * bool(title) + f'{path.stem}-review.docx')
            said.append(f'{mark_word(path, copy, found)} of {len(found)} marked in {copy}')
    if pdf:
        copy = out / f'{pdf.stem}-review.pdf'
        said.append(f'{mark_pdf(pdf, copy, [(found, title) for (_, title), (found, _, _) in zip(files, seen)])} of {sum(len(found) for found, _, _ in seen)} marked in {copy}')
    return '\n'.join(said)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('thesis')
    ap.add_argument('-o', '--out', required=True)
    ap.add_argument('--pdf')
    ap.add_argument('--more')
    ap.add_argument('--year', type=int, default=0)
    a = ap.parse_args()
    print(show([(Path(a.thesis).resolve(), '')], Path(a.out), Path(a.pdf) if a.pdf else None, [Path(a.more)] if a.more else [], a.year))


if __name__ == '__main__':
    main()
