"""Write one small task file for each reviewer, so that no agent has to read the whole paper again.

usage: python packets.py PAPER.json RESULT PDF -o OUT [--check check-N.md] [--before OLD_PACKETS]

layout.md  measured page faults (letters on top of letters, text outside the margins, "??", empty pages) and trouble.png with their crops
format.md  the facts a template rule can ask for: pages, sections, abstract, captions, references
tables.md  every table with its page, both sides compared cell by cell
text.md    title block and sample passages of both sides, and the script lines that need a judgement
A finding here is a place to look at, not a verdict. The printed lines name the agents to call; morph.py check runs this by itself."""
import argparse
import re
import tempfile
from pathlib import Path
from statistics import median

from common import load_json, plain, printed, to_roman
from tex_read import read_tex

AGENTS = {'layout.md': 'Eagle Eye', 'format.md': 'Gatekeeper', 'tables.md': 'Detail Hunter', 'text.md': 'Word Guardian'}
OVERLAP = 0.05     # share of a letter that must be covered by another one; 49 pages of published papers gave no false hit
FAR_APART = 4      # letters nearer than this in the text may touch: accents, kerning
MIN_LETTERS = 2    # a single covered letter is mostly a sign put together from two
EMPTY = 0.35       # a page with less text than this share of the usual page
CELL = 12          # points; size of the search grid
MAX_CROPS, SAMPLES, FULL_SAMPLES = 12, 6, 2
JUDGE = re.compile(r'CHANGED|MISSING|ADDED|MOVED|NOT CHECKED|CITATION|COUNT|TABLE|LINK|REFERENCE|CROSS|      original|  \S.* # ')


def letters(s):
    return re.sub(r'[\W_]+', '', s).lower()


# ---------------------------------------------------------------- pages
def read_pages(pdf):
    """[{chars: [(letter, left, bottom, right, top)], size, pictures}] of every page."""
    import pypdfium2
    import pypdfium2.raw as raw
    doc, out = pypdfium2.PdfDocument(str(pdf)), []
    try:
        for page in doc:
            text = page.get_textpage()
            signs = ((chr(raw.FPDFText_GetUnicode(text, i)), i) for i in range(text.count_chars()))
            pictures = sum(1 for o in page.get_objects(max_depth=2) if o.type in (raw.FPDF_PAGEOBJ_IMAGE, raw.FPDF_PAGEOBJ_FORM))
            out.append({'chars': [(c, *text.get_charbox(i)) for c, i in signs if not c.isspace()], 'size': page.get_size(), 'pictures': pictures})
    finally:
        doc.close()
    return out


def covered(a, b):
    """True when a good part of the smaller letter lies under the other one."""
    shared = max(0, min(a[3], b[3]) - max(a[1], b[1])) * max(0, min(a[4], b[4]) - max(a[2], b[2]))
    return shared > OVERLAP * min((x[3] - x[1]) * (x[4] - x[2]) for x in (a, b))


def overlaps(chars):
    """Boxes where letters are printed on top of letters that stand elsewhere in the text."""
    grid, hits = {}, set()
    for i, c in enumerate(chars):
        if not c[0].isalnum() or c[3] - c[1] < 1 or c[4] - c[2] < 1:
            continue
        for cell in {(int(x // CELL), int(y // CELL)) for x in (c[1], c[3]) for y in (c[2], c[4])}:
            near = grid.setdefault(cell, [])
            hits |= {(min(c[1], o[1]), min(c[2], o[2]), max(c[3], o[3]), max(c[4], o[4])) for j, o in near if i - j >= FAR_APART and covered(c, o)}
            near.append((i, c))
    return join_boxes(hits)


def join_boxes(boxes, gap=14):
    """Near boxes become one place; places with too few letters are dropped."""
    places = []
    for box in sorted(boxes, key=lambda x: (-x[3], x[0])):
        touching = [p for p in places if box[0] < p[0][2] + gap and box[2] > p[0][0] - gap and box[1] < p[0][3] + gap and box[3] > p[0][1] - gap]
        together = [box, *(p[0] for p in touching)]
        places = [p for p in places if p not in touching]
        places.append(((min(b[0] for b in together), min(b[1] for b in together), max(b[2] for b in together), max(b[3] for b in together)), 1 + sum(p[1] for p in touching)))
    return [box for box, n in places if n >= MIN_LETTERS]


def page_faults(pages):
    """[(page number, what, box or None)]"""
    full = [[c for c in p['chars'] if c[0].isalnum()] for p in pages if len(p['chars']) > 200]
    left, right = median([min(c[1] for c in p) for p in full] or [0]), median([max(c[3] for c in p) for p in full] or [10 ** 6])
    usual, out = median(len(p['chars']) for p in pages), []
    for n, p in enumerate(pages, 1):
        out += [(n, 'letters on top of other letters', box) for box in overlaps(p['chars'])]
        outside = {c[1:] for c in p['chars'] if c[0].isalnum() and (c[3] > right + 4 or c[1] < left - 4)}
        out += [(n, 'text outside the usual margins', box) for box in join_boxes(outside, 40)]
        text = ''.join(c[0] for c in p['chars'])
        out += [(n, 'an unknown reference is printed as ' + m, None) for m in sorted(set(re.findall(r'\?\?|\[\?\]', text)))]
        if len(p['chars']) < EMPTY * usual and not p['pictures'] and n < len(pages):
            out.append((n, 'nearly empty page', None))
    return out


def page_of(block, texts):
    """Page that prints this figure or table: number and caption up to the first formula, else the first cells."""
    start, num = '', block.get('num') or ''
    for run in block.get('caption') or []:
        if run['t'] != 'text':
            break
        start += run['s']
    key, cells = letters(start)[:40], letters(''.join(printed(c['inl']) for r in (block.get('rows') or [])[-2:] for c in r))
    names = [letters(x) + key for x in (num, to_roman(int(num)))] if num.isdigit() and key else []
    wanted = [*names, *([key] if len(key) >= 8 else []), *([cells] if len(cells) >= 12 else [])]
    return next((n for want in wanted for n, text in enumerate(texts, 1) if want in text), None)


def crops(pdf, faults, path):
    """The faulty places side by side, with their numbers. None when there is nothing to show."""
    places = [(k, n, box) for k, (n, _, box) in enumerate(faults, 1) if box][:MAX_CROPS]
    if not places:
        return None
    import pypdfium2
    from PIL import Image, ImageDraw
    doc, parts, scale = pypdfium2.PdfDocument(str(pdf)), [], 1.5
    try:
        for k, n, (l, b, r, t) in places:
            image, (w, h) = doc[n - 1].render(scale=scale).to_pil().convert('RGB'), doc[n - 1].get_size()
            ImageDraw.Draw(image).rectangle([x * scale for x in (l - 2, h - t - 2, r + 2, h - b + 2)], outline='red', width=2)
            middle = min(max((l + r) / 2, 150), w - 150)
            part = image.crop([int(x * scale) for x in (middle - 150, max(0, h - t - 22), middle + 150, min(h, h - max(b, t - 90) + 22))])
            ImageDraw.Draw(part).text((4, 2), f'#{k} page {n}', fill='red')
            parts.append(part)
    finally:
        doc.close()
    rows = [parts[i:i + 3] for i in range(0, len(parts), 3)]
    sheet, y = Image.new('RGB', (3 * 456, sum(max(p.height for p in row) + 6 for row in rows)), 'gray'), 0
    for row in rows:
        for x, part in enumerate(row):
            sheet.paste(part, (x * 456, y))
        y += max(p.height for p in row) + 6
    sheet.save(path)
    return path


# ---------------------------------------------------------------- the four files
def layout(faults, images):
    lines = [f'#{k} page {n}: {what}' for k, (n, what, _) in enumerate(faults, 1)]
    return ['# Page faults that were measured', '', *(lines or ['none']), '', f'Look at: {images} (the first {MAX_CROPS} places)' if images else 'No crops.',
            'Not measured, look at the sheets: headings alone at the end of a page, tiny pictures, empty areas, wrong fonts, order of floats.']


def shape(table):
    return len(table['rows']), max((sum(c.get('colspan', 1) for c in r) for r in table['rows']), default=0)


def cell_differences(a, b):
    """Cells that differ in text, span or place. check_parts.py does the exact comparison; this shows where to look."""
    look = lambda t: [[(letters(printed(c['inl'])), c.get('colspan', 1), bool(c.get('vmerge'))) for c in r] for r in t['rows']]
    out = []
    for i, (x, y) in enumerate(zip(look(a), look(b)), 1):
        out += [f'row {i}: {len(x)} cells -> {len(y)}'] if len(x) != len(y) else [f'row {i} cell {k}: {u} -> {v}' for k, (u, v) in enumerate(zip(x, y), 1) if u != v]
    return out[:8]


def tables(old, new, texts, faults):
    before, after = ([b for b in side['blocks'] if b['type'] == 'table'] for side in (old, new))
    out = ['# Tables', '', f'original {len(before)}, result {len(after)}' + ('' if len(before) == len(after) else '  <- DIFFERENT NUMBER: compare by hand')]
    faulty, under, head = {n for n, _, _ in faults}, {}, 'the start'
    for b in new['blocks']:
        head = plain(b['inl'])[:60] if b['type'] == 'heading' else head
        under[id(b)] = head
    for k, (a, b) in enumerate(zip(before, after), 1):
        page, size, now, bad = page_of(b, texts), shape(a), shape(b), cell_differences(a, b)
        name = f"Table {a['num']}" if a.get('num') else f'table {k} without a number'
        out.append(f"- {name}, {f'page {page}' if page else f'under "{under[id(b)]}"'}: {size[0]} rows x {size[1]} columns" + (f' -> {now[0]} x {now[1]}' if size != now else '')
                   + (', all cells equal' if not bad and size == now else '') + (', its page has a fault, see layout.md' if page in faulty else ''))
        out += ['    ' + x for x in bad]
    return out


def format_facts(new, pages, texts):
    front = {}
    for b in new['front']:
        front.setdefault(b.get('role'), []).append(b.get('inl') or [])
    floats = [b for b in new['blocks'] if b['type'] in ('figure', 'table') and b.get('caption')]
    w, h = pages[0]['size']
    out = ['# Facts for the template rules', '', f'pages: {len(pages)}, {w / 72 * 25.4:.0f} x {h / 72 * 25.4:.0f} mm', f"references: {len(new['refs'])}",
           f"abstract: {sum(len(printed(x).split()) for x in front.get('abstract', []))} words", 'keywords: ' + ('; '.join(plain(x)[:200] for x in front.get('keywords', [])) or 'none'),
           'title: ' + ' '.join(map(plain, front.get('title', []))), '', 'headings:']
    out += [f"{'  ' * b['level']}{b.get('num') or '-'} {plain(b['inl'])}" for b in new['blocks'] if b['type'] == 'heading']
    return [*out, '', 'captions:', *(f"  {b['type']} {b.get('num')} (page {page_of(b, texts) or '?'}): {plain(b['caption'])[:60]}" for b in floats)]


def samples(old, new):
    """Passages of both sides, spread over the paper, for eyes that do not trust the scripts."""
    before, after = ([plain(b['inl']) for b in side['blocks'] if b['type'] == 'para' and len(plain(b['inl'])) > 150] for side in (old, new))
    step, out = max(1, len(before) // SAMPLES), []
    for n, p in enumerate(before[step // 2::step][:SAMPLES]):
        twin = next((q for q in after if letters(q)[:60] == letters(p)[:60]), None)
        if n >= FULL_SAMPLES and twin and p == twin:  # two in full show that the script tells the truth; the rest is not worth reading twice
            out.append(f'the same on both sides, letter for letter: {p[:70]} ...')
            continue
        out += ['ORIGINAL: ' + p[:500], 'RESULT:   ' + (twin[:500] if twin else 'not found by this script: look for it'), '']
    return out


def judged_lines(check):
    """Lines of the check report that a script cannot decide."""
    if not check:
        return ['no check report was given: run check_text.py and check_parts.py']
    return [x for x in Path(check).read_text(encoding='utf-8').split('## Text and parts')[-1].splitlines() if JUDGE.match(x)]


def text_facts(old, new, lines):
    title = lambda side: [f"  {b.get('role')}: {plain(b.get('inl') or [])[:400]}" for b in side['front'] if b.get('role') != 'abstract']
    return ['# Words', '', 'script lines to judge:', *(lines or ['none']), '', 'title block, ORIGINAL:', *title(old), 'title block, RESULT:', *title(new), '', 'samples:', *samples(old, new)]


def read_result(path):
    if path.suffix.lower() == '.tex':
        return read_tex(path)
    from docx_read import read_docx  # needs lxml, a .tex result does not
    with tempfile.TemporaryDirectory() as tmp:
        return read_docx(path, Path(tmp) / 'media')


def without_places(text):
    """Page numbers move with every build; they alone are no reason for a new review."""
    return re.sub(r'page \d+|pages: \d+|, its page has a fault, see layout.md', '', text)


def measure(paper, result, pdf, out):
    """The slow half: everything that needs only the built PDF. morph.py runs it while the other checks are still busy."""
    old, new, out = load_json(paper), read_result(Path(result)), Path(out)
    pages = read_pages(pdf)
    texts, faults = [letters(''.join(c[0] for c in p['chars'])) for p in pages], page_faults(pages)
    out.mkdir(parents=True, exist_ok=True)
    return old, new, {'layout.md': layout(faults, crops(pdf, faults, out / 'trouble.png')), 'format.md': format_facts(new, pages, texts), 'tables.md': tables(old, new, texts, faults)}


def write(measured, out, check=None, before=None):
    """Write the packets; return the lines that say which agents to call."""
    (old, new, parts), out, lines = measured, Path(out), judged_lines(check)
    parts = {**parts, 'text.md': text_facts(old, new, lines)}
    say = []
    for name, content in parts.items():
        text = '\n'.join(content) + '\n'
        (out / name).write_text(text, encoding='utf-8')
        last = Path(before) / name if before else None
        same = bool(last and last.is_file()) and without_places(last.read_text(encoding='utf-8')) == without_places(text)
        todo = 'CALL'
        if name == 'text.md' and not lines:
            todo = 'not needed, no line to judge (the Seal reads the samples)'
        elif same and name != 'layout.md':  # the look of a page can change without any of these facts
            todo = 'nothing changed: skip if it passed'
        say.append(f'{AGENTS[name]}: {todo} | {out / name} | about {len(text) // 4} tokens')
    return say


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('paper', 'result', 'pdf'):
        ap.add_argument(name)
    ap.add_argument('-o', '--out', required=True)
    ap.add_argument('--check')
    ap.add_argument('--before')
    a = ap.parse_args()
    print(*write(measure(a.paper, a.result, a.pdf, a.out), a.out, a.check, a.before), sep='\n')


if __name__ == '__main__':
    main()
