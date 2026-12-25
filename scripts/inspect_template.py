"""Find out what a template asks for. Accepts a web link, .zip, folder, .cls/.tex, .docx/.dotx or .pdf.

usage: python inspect_template.py TEMPLATE -o WORK/template        read a link, archive or file
       python inspect_template.py FILE_URL -o WORK/template --download    fetch one file the user agreed to download
A web page is only read: its text goes to page.txt and its template files are LISTED, not fetched.
Writes report.md (read it) and, for a PDF or Word template, spec.json (page size, margins, columns, fonts)."""
import argparse
import html
import re
import tarfile
import urllib.parse
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

from common import read_text, save_json

FILES = ('.zip', '.cls', '.sty', '.bst', '.docx', '.dotx', '.doc', '.dot', '.dotm', '.tex', '.pdf', '.bbx', '.gz', '.tgz')
MAX_BYTES, MAX_FILES = 200_000_000, 3000
OURS = '<!-- written by inspect_template.py -->'
AGENT = {'User-Agent': 'Mozilla/5.0 (compatible; papermorph)'}


# ---------------------------------------------------------------- web
def fetch(url):
    if urllib.parse.urlparse(url).scheme not in ('http', 'https'):
        raise SystemExit('only http(s) links are read')
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as r:
        data = r.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise SystemExit('file is larger than 200 MB')
        return data, r.headers.get_content_type(), r.geturl(), r.headers.get_filename()


def without_parts(page):
    """The page without scripts, styles, menus and footers; an element that never ends is cut once, not searched again and again."""
    low, out, pos, endless = page.lower(), [], 0, set()
    for m in re.finditer(r'<(script|style|nav|footer)\b', low):
        if m.start() < pos:
            continue
        out.append(page[pos:m.start()])
        end = low.find(f'</{m[1]}', m.end()) if m[1] not in endless else -1
        endless |= {m[1]} if end < 0 else set()
        pos = end if end > 0 else m.end()
    return ''.join(out) + page[pos:]


def read_page(url, out):
    data, kind, final, _ = fetch(url)
    if 'html' not in kind:
        raise SystemExit(f'this link is a file ({kind}, {len(data) // 1024} KB): ask the user, then run again with --download')
    page = data.decode('utf-8', 'replace')
    links = []
    for piece in re.split(r'(?i)<a\s', page)[1:]:
        tag, _, rest = piece.partition('>')
        target = re.search(r'(?i)\bhref\s*=\s*["\']([^"\']+)', tag[:4000])
        if target:
            shown = re.split(r'(?i)</a', rest[:3000], maxsplit=1)[0]
            links.append((urllib.parse.urljoin(final, html.unescape(target[1])), re.sub(r'<[^<>]*>|\s+', ' ', shown).strip()[:300]))
    wanted = [(u, t) for u, t in dict(links).items() if urllib.parse.urlparse(u).path.lower().endswith(FILES) or re.search(r'template|overleaf|latex|author.?kit|style.?file|download|/view/', u + ' ' + t, re.I)]
    text = html.unescape(re.sub(r'[ \t]+', ' ', re.sub(r'<[^<>]*>', ' ', re.sub(r'(?i)<(br|/p|/li|/h\d|/tr|/div)[^<>]*>', '\n', without_parts(page)))))
    text = re.sub(r'\n\s*\n+', '\n', text).strip()
    (out / 'page.txt').write_text(text, encoding='utf-8')
    lines = [f'# Template page {final}', '', f'Page text: page.txt ({len(text)} characters). Read all of it: the rules are there.', '', '## Possible template files (not downloaded; ask the user first)', ''] + [f'- {t or "(no text)"}: {u}' for u, t in wanted]
    if len(text) < 400:
        lines.append('\nThe page has almost no text: it probably needs a browser. Open it with a browser tool, or ask the user for the file.')
    return lines


def download(url, out):
    data, kind, final, name = fetch(url)
    name = re.sub(r'[^\w.\- ]', '_', Path(name or urllib.parse.unquote(urllib.parse.urlparse(final).path)).name) or 'template'
    if 'html' in kind and not name.endswith('.html'):
        raise SystemExit('the link gave a web page, not a file (sign-in or consent page?). Ask the user to download it.')
    folder = out / 'download'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)
    print('downloaded', folder / name, len(data), 'bytes')
    return folder / name


# ---------------------------------------------------------------- archives and LaTeX
def unzip(path, out):
    folder = out / 'files'
    if folder.exists():
        raise SystemExit(f'{folder} exists already: use a new output folder')
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        if len(infos) > MAX_FILES or sum(i.file_size for i in infos) > MAX_BYTES * 3:
            raise SystemExit('archive is too large')
        for i in infos:
            target = (folder / i.filename).resolve()
            if not target.is_relative_to(folder.resolve()):
                raise SystemExit(f'unsafe path in archive: {i.filename}')
        z.extractall(folder)
    return folder


def untar(path, out):
    folder = out / 'files'
    if folder.exists():
        raise SystemExit(f'{folder} exists already: use a new output folder')
    with tarfile.open(path) as t:
        count = size = 0
        for m in t:  # read step by step, so a bomb is noticed before it is unpacked
            count, size = count + 1, size + m.size
            if count > MAX_FILES or size > MAX_BYTES * 3:
                raise SystemExit('archive is too large')
        t.extractall(folder, filter='data')
    return folder


RULE = re.compile(r"\b(must(?: not)?|should(?: not)?|shall|do not|don't|not allowed|not permitted|required|never|always|mandatory|please (?:do|use|include|provide)|at most|no more than|page limit|maximum)\b", re.I)


def plain_file(path):
    text = read_text(path)
    if path.suffix.lower() == '.rtf':
        text = re.sub(r"\\'([0-9a-f]{2})", lambda m: bytes.fromhex(m[1]).decode('cp1252', 'replace'), re.sub(r'\{\\\*?\\?(?:fonttbl|colortbl|stylesheet|info|expandedcolortbl)[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', '', text))
        text = re.sub(r'\\(?:par|line)\b ?|\\\n', '\n', text)
        text = re.sub(r'\\[a-z]+-?\d* ?|[{}]', '', text)
    return text


def rules_in(text, name):
    found = [re.sub(r'\s+', ' ', s).strip() for s in re.split(r'(?<=[.!?])\s+(?=[A-Z])|\n', text)]
    return list(dict.fromkeys(f'- [{name}] {s}' for s in found if 25 < len(s) < 420 and RULE.search(s)))


def rule_sentences(files):
    """Sentences of the template that sound like rules, with their file: a first draft for rules.md."""
    out = []
    for p in files:
        if p.suffix.lower() not in ('.tex', '.txt', '.md', '.rtf') and p.name.lower() != 'readme':
            continue
        text = re.sub(r'(?m)^[ \t]*%+[ \t]?', '', plain_file(p))
        text = re.sub(r'\\(?:begin|end)\{[^}]*\}(?:\[[^\]]*\])?|\\[A-Za-z]+\*?(?:\[[^\]]*\])?|[{}]', ' ', text)
        for s in re.split(r'(?<=[.!?])\s+(?=[A-Z])|\n\s*\n', text):
            s = re.sub(r'\s+', ' ', s).strip()
            if 25 < len(s) < 420 and RULE.search(s):
                out.append(f'- [{p.name}] {s}')
    return list(dict.fromkeys(out))


def main_tex(files):
    found = [p for p in files if p.suffix.lower() == '.tex' and '\\documentclass' in read_text(p)]
    return sorted(found, key=lambda p: (not re.search(r'sample|main|template|example|manuscript|paper', p.name, re.I), len(p.parts), p.name))


def tex_report(path):
    text = read_text(path)
    code = re.sub(r'(?<!\\)%.*', '', text)
    pre, _, body = code.partition(r'\begin{document}')
    comments = [c.strip(' %') for c in re.findall(r'(?m)^\s*%+(.*)', text) if len(c.strip(' %-=*')) > 25]
    commands = Counter(re.findall(r'\\([A-Za-z]+)\*?(?=[\[{])', body))
    lines = [f'## Example file {path.name}', '', 'Preamble (copy this, do not invent one):', '```latex', re.sub(r'\n\s*\n+', '\n', pre).strip()[:5000], '```',
             'Environments used: ' + ', '.join(f'{k}' for k in Counter(re.findall(r'\\begin\{([^}]*)\}', body))), 'Commands used: ' + ', '.join(k for k, _ in commands.most_common(70))]
    front = body[:body.find('\\section')] if '\\section' in body else body[:3000]
    tail = body[-1800:]
    return lines + ['', 'Front matter example:', '```latex', re.sub(r'\n\s*\n+', '\n', front).strip()[:3500], '```', '', 'End of the example:', '```latex', re.sub(r'\n\s*\n+', '\n', tail).strip(), '```', '', 'Instructions in comments:'] + ['- ' + c for c in dict.fromkeys(comments)][:60]


def class_report(path):
    text = read_text(path)
    grab = lambda p: sorted(set(re.findall(p, text)))
    return [f'## {path.name}', '', 'Options: ' + ', '.join(grab(r'\\Declare(?:Void|String|Bool)?Option\*?[X]?\{([\w-]+)\}')), 'Loads: ' + ', '.join(grab(r'\\(?:RequirePackage|LoadClass)(?:WithOptions)?(?:\[[^\]]*\])?\{([^}]*)\}')),
            'Author commands: ' + ', '.join(c for c in grab(r'\\(?:new|provide|renew)command\*?\{?\\([A-Za-z]{4,})\}?') if '@' not in c)[:1500]]


def folder_report(folder):
    files = [p for p in Path(folder).rglob('*') if p.is_file() and '__MACOSX' not in p.parts and not p.name.startswith('._')]
    lines = ['## Files', ''] + [f'- {p.relative_to(folder)} ({p.stat().st_size // 1024 + 1} KB)' for p in files[:150]] + ['']
    for p in [f for f in files if f.suffix.lower() == '.cls'][:3]:
        lines += class_report(p) + ['']
    for p in main_tex(files)[:2]:
        lines += tex_report(p) + ['']
    others = [p for p in files if p.suffix.lower() in ('.docx', '.dotx')]
    readmes = [p for p in files if re.match(r'read.?me|instruct|guide|howto', p.name, re.I) and p.suffix.lower() in ('', '.txt', '.md', '.rtf')]
    for p in readmes[:4]:
        lines += [f'## {p.name}', '', re.sub(r'\n\s*\n+', '\n', plain_file(p)).strip()[:6000], '']
    lines += ['## Sentences that sound like rules (first draft for rules.md, check each)', ''] + rule_sentences(main_tex(files)[:3] + readmes)[:120] + ['']
    lines += [f'Word template inside: {p} - run this script on it too.' for p in others]
    return lines


# ---------------------------------------------------------------- Word
def word_report(path, out):
    import tempfile
    from docx_setup import guess_styles, open_template
    from docx.oxml.ns import qn
    with tempfile.TemporaryDirectory() as tmp:
        doc = open_template(path, tmp)
    sections = []
    for s in doc.sections:
        cols = s._sectPr.find(qn('w:cols'))
        sections.append({'page_mm': [round(s.page_width.mm, 1), round(s.page_height.mm, 1)], 'margins_mm': {k: round(getattr(s, k + '_margin').mm, 1) for k in ('left', 'right', 'top', 'bottom')},
                         'columns': int((cols.get(qn('w:num')) if cols is not None else None) or 1)})
    used = {}
    for p in doc.paragraphs:
        used.setdefault(p.style.name, []).append(p.text.strip())
    save_json(out / 'spec.json', {'kind': 'docx', 'sections': sections, 'styles': guess_styles(doc)})
    lines = [f'## Word template {Path(path).name}', '', 'Sections: ' + '; '.join(f"{s['columns']} column(s), page {s['page_mm']} mm, margins {s['margins_mm']}" for s in sections), '', '### Styles used by its sample text', '']
    lines += [f'- **{n}** x{len(t)}: {next((x for x in t if x), "")[:110]}' for n, t in used.items()]
    lines += ['', '### Guessed style map (correct it in a styles.json for write_docx.py)', ''] + [f'- {k}: {v}' for k, v in guess_styles(doc).items()]
    return lines + ['', '### Full sample text (the rules are often written here)', ''] + [p.text for p in doc.paragraphs if p.text.strip()][:250] + ['', '## Sentences that sound like rules (first draft for rules.md, check each)', ''] + rules_in('\n'.join(p.text for p in doc.paragraphs), Path(path).name)


# ---------------------------------------------------------------- PDF
def text_lines(page):
    """Lines of one page: text, main font, size, left and right edge, top."""
    lines = []
    for w in page.extract_words(extra_attrs=['fontname', 'size'], use_text_flow=False, keep_blank_chars=False, x_tolerance=1.5):
        last = next((l for l in reversed(lines[-60:]) if abs(l['bottom'] - w['bottom']) < 3 and 0 <= w['x0'] - l['x1'] < 9), None)
        if last:
            last.update(text=last['text'] + ' ' + w['text'], x1=w['x1'], bottom=max(last['bottom'], w['bottom']))
            last['fonts'][(w['fontname'], round(w['size'], 1))] += len(w['text'])
        else:
            lines.append({'text': w['text'], 'x0': w['x0'], 'x1': w['x1'], 'top': w['top'], 'bottom': w['bottom'], 'fonts': Counter({(w['fontname'], round(w['size'], 1)): len(w['text'])})})
    out = []
    for l in lines:
        joined = re.sub(r'\b([A-Z]) (?=[A-Z]{2,})', r'\1', l['text'])  # small capitals are printed as 'R EFERENCES'
        capitals = joined != l['text'] and len(l['fonts']) > 1
        font = max(l['fonts'], key=lambda f: f[1]) if capitals else l['fonts'].most_common(1)[0][0]
        out.append({**l, 'text': joined, 'font': font, 'capitals': capitals})
    return out


def look(line, width):
    name, size = line['font']
    bare = re.sub(r'^[A-Z]{6}\+', '', name)
    known = {'Times': 'Times New Roman', 'Nimbus': 'Times New Roman', 'TeXGyreTermes': 'Times New Roman', 'Arial': 'Arial', 'Helvet': 'Arial', 'Calibri': 'Calibri', 'Cambria': 'Cambria', 'Palatino': 'Palatino Linotype', 'Garamond': 'Garamond', 'CMR': 'Cambria', 'CMB': 'Cambria', 'SFR': 'Cambria', 'LM': 'Cambria', 'Libertine': 'Cambria'}
    at, half = (line['x0'] + line['x1']) / 2, (line['x1'] - line['x0']) / 2
    middle = abs(at - width / 2) < 6 and line['x0'] > width * 0.15 or any(abs(at - c) < 5 and half < room * 0.8 for c, room in line.get('middles', ()))
    return {'font': next((v for k, v in known.items() if k.lower() in bare.lower()), re.split('[-,]', bare)[0]), 'font_in_pdf': bare, 'size': size, 'bold': bool(re.search('bold|black|heavy|semib|cmb|medi', bare, re.I)),
            'italic': bool(re.search('ital|obli|cmti', bare, re.I)), 'sans': bool(re.search('sans|arial|helvet|calibri|cmss', bare, re.I)), **({'align': 'center'} if middle else {}), **({'small_caps': True} if line.get('capitals') else {}), 'sample': line['text'][:80]}


def pdf_spec(path):
    try:
        import pdfplumber
    except ImportError:
        raise SystemExit('reading a PDF template needs: pip install pdfplumber (ask the user first), or look at the pages and write spec.json by hand')
    with pdfplumber.open(path) as pdf:
        pages = [(p.width, p.height, text_lines(p)) for p in pdf.pages[:14]]
    width, height = pages[0][0], pages[0][1]
    everything = [l for _, _, ls in pages for l in ls]
    if not everything:
        raise SystemExit('this PDF has no text layer (a scan): look at the page images and write spec.json by hand')
    fonts = Counter()
    for l in everything:
        fonts.update(l['fonts'])
    main = fonts.most_common(1)[0][0]
    body = [l for l in everything if l['font'] == main and len(l['text']) > 25]
    lefts = Counter(round(l['x0'] / 3) * 3 for l in body)
    common = [x for x, n in lefts.items() if n >= max(3, 0.12 * len(body))]
    left = min(common, default=min(l['x0'] for l in body))
    second = [x for x in common if x > width * 0.45]
    two = bool(second) and sum(l['x1'] - l['x0'] < width * 0.5 for l in body) > 0.7 * len(body)
    ends = sorted(l['x1'] for l in body)
    right = ends[int(len(ends) * 0.9)]
    first_col = sorted(l['x1'] for l in body if l['x0'] < width * 0.4)
    col_end = first_col[int(len(first_col) * 0.9)] if two and first_col else right
    inner = [l for _, _, ls in pages[1:] or pages for l in ls if l['font'] == main]
    gaps = Counter(round(b['top'] - a['top'], 1) for a, b in zip(body, body[1:]) if 0 < b['top'] - a['top'] < 2.2 * main[1] and abs(a['x0'] - b['x0']) < 20)
    mm = lambda v: round(v * 25.4 / 72, 1)
    base = look(body[0], width)
    spec = {'kind': 'pdf', 'page_mm': [mm(width), mm(height)], 'columns': 2 if two else 1, 'column_gap_mm': mm(min(second) - col_end) if two else 0,
            'margins_mm': {'left': mm(left), 'right': mm(width - right), 'top': mm(min(l['top'] for l in inner)), 'bottom': mm(height - max(l['bottom'] for l in inner))},
            'body': {**base, 'align': 'justify' if sum(abs(x - right) < 2 or abs(x - col_end) < 2 for x in ends) > 0.5 * len(ends) else 'left', 'leading': gaps.most_common(1)[0][0] if gaps else None}}
    if two:
        half = (col_end - left) / 2
        for l in everything:
            l['middles'] = ((left + half, half), (min(second) + half, half))
    spec.update(headings(pages, everything, main, width))
    spec['body'].pop('small_caps', None)
    spec.update(front_words(pages[0][2], width, two))
    return spec


def front_words(first, width, two):
    """How the abstract and the keywords begin, their type, and whether the abstract stands in a column."""
    out = {}
    for role, words in (('abstract', r'abstract|summary'), ('keywords', r'key\s?words(?: and phrases)?|index terms')):
        k = next((i for i, l in enumerate(first) if re.match(rf'(?:{words})\s*(?:[-—–:.]|$)', re.sub(r'\b([A-Z]) (?=[a-z]{{2}})', r'\1', l['text']), re.I)), None)
        if k is None:
            continue
        label = re.match(rf'(?:{words})\s*[-—–:.]*', first[k]['text'], re.I)[0]
        text = first[min(k + 1, len(first) - 1)]
        out[f'{role}_label'] = re.sub(r'\s+(?=[-—–:.])', '', label)
        out[role] = {key: v for key, v in look(text, width).items() if key in ('font', 'size', 'bold', 'italic')}
        if role == 'abstract':
            out['abstract_place'] = 'column' if two and text['x1'] - text['x0'] < width * 0.5 else 'page'
    return out


def headings(pages, everything, main, width):
    first = [l for l in pages[0][2] if l['top'] < pages[0][1] * 0.5 and len(l['text']) > 6]
    out = {'title': look(max(first, key=lambda l: l['font'][1]), width)} if first else {}
    special = lambda l: (l['font'] != main or l['capitals']) and len(l['text']) < 110
    at = next((i for i, l in enumerate(everything) if re.match(r'(?i)(?:[\dIVX]+\.?\s+)?(references|bibliography)\s*$', l['text'])), None)
    before = everything[:at + 1] if at is not None else everything
    patterns = {'h1': r'^(?:(?:\d+|[IVX]+)\.?\s+[A-Z]|(?:Introduction|INTRODUCTION|Methods|Results|Discussion|Conclusions?|References|REFERENCES)\b)', 'h2': r'^(?:\d+\.\d+\.?|[A-H]\.)\s+\S', 'h3': r'^(?:\d+\.\d+\.\d+\.?|\d+\))\s+\S'}
    for role, pattern in patterns.items():
        hits = [l for l in before if special(l) and re.match(pattern, l['text'])]
        if hits:
            style = Counter(l['font'] for l in hits).most_common(1)[0][0]
            out[role] = look(next(l for l in hits if l['font'] == style), width)
    caps = {k: [l for l in everything if re.match(p, l['text'])] for k, p in (('caption', r'(?i)(fig(ure|\.)?|table)\s*(\d+|[IVX]+)\s*[.:|]'),)}
    if caps['caption']:
        out['caption'] = look(caps['caption'][0], width)
    if at is not None:
        out['reference'] = look(everything[min(at + 1, len(everything) - 1)], width)
        out['reference_samples'] = [l['text'] for l in everything[at + 1:at + 13]]
    out['caption_samples'] = [l['text'][:120] for l in caps['caption'][:8]]
    out['citation_samples'] = list(dict.fromkeys(m for l in everything for m in re.findall(r'\[\d+(?:[,–-]\s*\d+)*\]|\([A-Z][^()]{2,40},? \d{4}[a-z]?\)', l['text'])))[:8]
    return out


def pdf_report(path, out):
    spec = pdf_spec(path)
    save_json(out / 'spec.json', spec)
    show = lambda v: f"{v['font']} {v['size']} pt{' bold' if v.get('bold') else ''}{' italic' if v.get('italic') else ''}{' ' + v['align'] if v.get('align') else ''} (e.g. \"{v['sample']}\")"
    lines = [f'## PDF template {Path(path).name}', '', 'Measured, so check it against the page images (render.py) before use.', '', f"- page {spec['page_mm']} mm, margins {spec['margins_mm']}, {spec['columns']} column(s), gap {spec['column_gap_mm']} mm, line distance {spec['body']['leading']} pt"]
    lines += [f'- {k}: {show(spec[k])}' for k in ('title', 'h1', 'h2', 'h3', 'body', 'caption', 'reference') if k in spec]
    return lines + [f"- {k}: {spec[k]}" for k in ('abstract_label', 'abstract_place', 'keywords_label') if k in spec] + ['', 'Captions: ' + ' / '.join(spec['caption_samples']), 'Citations: ' + ' '.join(spec['citation_samples']), 'References:', *['  ' + s for s in spec.get('reference_samples', [])]]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('template')
    ap.add_argument('-o', '--out', required=True)
    ap.add_argument('--download', action='store_true', help='fetch the file behind the link; only after the user agreed')
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if (out / 'spec.json').exists() or (out / 'report.md').exists() and not read_text(out / 'report.md').startswith(OURS):
        raise SystemExit(f'{out} holds a report.md or spec.json already; choose a new folder, so that nothing is overwritten')
    link = re.match(r'https?://', a.template)
    if link and not a.download:
        lines = read_page(a.template, out)
    else:
        path = download(a.template, out) if link else Path(a.template)
        if not path.exists():
            raise SystemExit(f'not found: {path}')
        kind = path.suffix.lower()
        if kind == '.zip':
            path = unzip(path, out)
        elif kind in ('.gz', '.tgz'):
            path = untar(path, out)
        lines = folder_report(path) if path.is_dir() else pdf_report(path, out) if kind == '.pdf' else word_report(path, out) if kind in ('.docx', '.dotx', '.dotm', '.docm') else class_report(path) if kind in ('.cls', '.sty') else tex_report(path) if kind == '.tex' else None
        if lines is None:
            raise SystemExit(f'cannot read {kind}: give a link, .zip, .cls, .tex, .docx, .dotx or .pdf (old .doc/.dot: save as .docx first)')
    (out / 'report.md').write_text('\n'.join([OURS, *lines]), encoding='utf-8')
    print('\n'.join(lines)[:6000])
    print(f'\nfull report: {out / "report.md"}')


if __name__ == '__main__':
    main()
