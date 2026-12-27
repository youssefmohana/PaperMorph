"""Shared helpers for the paper converter.

The paper is held in one JSON structure ("paper.json") between reading and writing:
  {"source", "front": [block], "blocks": [block], "refs": [{"n","key","raw","fields"}], "report": [str]}
Blocks:  heading{level,num,inl,label} para{role,inl} list{ordered,items[{inl,level,ordered}]} table{rows,caption,note,label,num}
         figure{images,caption,note,label,num, rows when pictures and labels stand in a grid} equation{latex,num,label} code{text}
Inline:  text{s,b,i,sup,sub,mono,sc,u,strike} math{latex} cite{keys,mode,raw} ref{label,kind,raw} footnote{inl} link{url,inl} image{src} br
"""
import codecs
import json
import re
import sys
import unicodedata
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):  # Windows consoles otherwise stop at the first ✓ or Greek letter
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8', errors='replace')

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
M = '{http://schemas.openxmlformats.org/officeDocument/2006/math}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
MC = '{http://schemas.openxmlformats.org/markup-compatibility/2006}'
XML_SPACE = '{http://www.w3.org/XML/1998/namespace}space'

FLAGS = ('b', 'i', 'sup', 'sub', 'mono', 'sc', 'u', 'strike')
ROMAN = [(100, 'C'), (90, 'XC'), (50, 'L'), (40, 'XL'), (10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IV'), (1, 'I')]


def save_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')


def load_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


NOTES = []  # things found while reading files; read_tex and the checkers show them
INPUTENC = {'latin1': 'cp1252', 'ansinew': 'cp1252', 'cp1252': 'cp1252', 'latin2': 'iso8859-2', 'cp1250': 'cp1250', 'latin5': 'iso8859-9', 'latin9': 'iso8859-15', 'cp1251': 'cp1251', 'koi8-r': 'koi8-r', 'applemac': 'mac-roman'}
codecs.register_error('single_byte', lambda e: (e.object[e.start:e.start + 1].decode('cp1252', 'replace'), e.start + 1))


def note(text):
    if text not in NOTES:
        NOTES.append(text)


def read_text(path, encoding=None):
    """Read a text file: UTF-8, else the encoding the LaTeX file declares, else Windows Western. A fallback is always noted."""
    data = Path(path).read_bytes()
    try:
        return data.decode('utf-8-sig').replace('\r\n', '\n')
    except UnicodeDecodeError:
        pass
    declared = re.search(rb'\\usepackage\[([\w-]+)\]\{inputenc\}', data)
    name = INPUTENC.get(declared[1].decode() if declared else encoding or '')
    if name:
        return data.decode(name, 'replace').replace('\r\n', '\n')
    mostly_utf8 = len(data.decode('utf-8', 'ignore').encode()) > len(data) - 0.3 * sum(b > 127 for b in data)
    note(f'{Path(path).name}: not valid UTF-8 and no encoding declared; read as ' + ('UTF-8 with single wrong bytes taken as Windows characters' if mostly_utf8 else 'Windows Western (cp1252)') + ': check accents and quotes')
    return data.decode(*(('utf-8', 'single_byte') if mostly_utf8 else ('cp1252', 'replace'))).replace('\r\n', '\n')


def inside(root, path):
    """The resolved path when it lies in the project folder, else None: a paper must not pull in other files of the computer."""
    full = Path(path).resolve()
    if full.is_relative_to(Path(root).resolve()):
        return full
    note(f'{path} lies outside the project folder and was not read; if it belongs to the paper, give --root with the folder that holds everything')
    return None


def to_roman(n):
    out = ''
    for value, sign in ROMAN:
        while n >= value:
            out, n = out + sign, n - value
    return out


def from_roman(s):
    """Return the number for a canonical roman numeral, else None."""
    n = next((k for k in range(1, 200) if to_roman(k) == s.upper()), None)
    return n


def number_of(s):
    """'3' -> 3, 'IV' -> 4, anything else -> None."""
    return int(s) if s.isdigit() else from_roman(s)


def ascii_fold(s):
    table = str.maketrans({'ð': 'd', 'Þ': 'Th', 'þ': 'th', 'ı': 'i', 'ß': 'ss', 'ø': 'o', 'Ø': 'O', 'ł': 'l', 'Ł': 'L',
                           'æ': 'ae', 'Æ': 'Ae', 'œ': 'oe', 'đ': 'd'})
    return unicodedata.normalize('NFKD', s.translate(table)).encode('ascii', 'ignore').decode()


def slug(s, limit=50):
    words = re.sub(r'[^a-z0-9]+', '-', ascii_fold(s).lower()).strip('-')
    return (words if len(words) <= limit else words[:limit + 1].rsplit('-', 1)[0]) or 'x'


def unique_labels(blocks, prefix='sec:'):
    """Give every heading without a label its own one, never reusing an author's label."""
    used = {x for b in blocks for x in [b.get('label'), *(b.get('labels') or [])] if x}
    for b in blocks:
        if b['type'] == 'heading' and not b.get('label'):
            base = name = prefix + slug(plain(b['inl']))
            k = 1
            while name in used:
                k += 1
                name = f'{base}-{k}'
            b['label'] = name
            used.add(name)


def text_run(s, **flags):
    return {'t': 'text', 's': s, **{k: True for k, v in flags.items() if v}}


def same_format(a, b):
    return a['t'] == b['t'] == 'text' and all(a.get(k) == b.get(k) for k in FLAGS)


def merge_runs(inl):
    """Join neighbouring text runs that share the same formatting (returns a new list)."""
    out = []
    for run in inl:
        if run['t'] == 'text' and not run['s']:
            continue
        if out and same_format(out[-1], run):
            out[-1] = {**out[-1], 's': out[-1]['s'] + run['s']}
        else:
            out.append(dict(run))
    return out


def strip_inl(inl):
    """Trim white space at both ends of an inline list."""
    out = merge_runs(inl)
    blank = lambda r: r['t'] == 'br' or (r['t'] == 'text' and not r['s'].strip())
    while out and blank(out[0]):
        out = out[1:]
    while out and blank(out[-1]):
        out = out[:-1]
    if out and out[0]['t'] == 'text':
        out[0] = {**out[0], 's': out[0]['s'].lstrip()}
    if out and out[-1]['t'] == 'text':
        out[-1] = {**out[-1], 's': out[-1]['s'].rstrip()}
    return merge_runs(out)


def drop_prefix(inl, n):
    """Remove the first n characters of text from an inline list."""
    out = []
    for run in inl:
        if n and run['t'] == 'text':
            cut = min(n, len(run['s']))
            n -= cut
            run = {**run, 's': run['s'][cut:]}
        out.append(run)
    return strip_inl(out)


def printed(inl):
    """Text about as long as it is on paper: '\\pm_{0.4}' is one sign and three figures. For measuring only."""
    return ''.join(re.sub(r'[{}^_]', '', re.sub(r'\\[A-Za-z]+', 'x', r['latex'])) if r['t'] == 'math' else plain([r]) for r in inl)


def plain(inl):
    """Plain text of an inline list."""
    parts = []
    for run in inl or []:
        kind = run['t']
        if kind == 'text':
            parts.append(run['s'])
        elif kind == 'math':
            parts.append(run['latex'])
        elif kind in ('cite', 'ref'):
            parts.append(run.get('raw') or '')
        elif kind == 'link':
            parts.append(plain(run['inl']))
        elif kind == 'br':
            parts.append('\n')
    return ''.join(parts)


def with_nested(blocks):
    """All blocks in reading order, also equations and algorithms that stand inside a list item."""
    return [x for b in blocks for x in (b, *(i['block'] for i in b.get('items') or [] if i.get('block')))]


def walk_inlines(blocks):
    """Yield (owner, key) for every inline list so callers can replace it."""
    for b in blocks:
        for key in ('inl', 'caption', 'note'):
            if b.get(key):
                yield b, key
        if b['type'] == 'list':
            for item in b['items']:
                yield item, 'inl'
                yield from walk_inlines([item['block']] if item.get('block') else [])
        if b.get('rows'):
            for row in b['rows']:
                for cell in row:
                    yield cell, 'inl'
