"""Which cells of each table hold something, and where links point: facts the comparison of words cannot see."""
import re
import urllib.parse

from common import M, R, W
from tex_source import balanced


def is_layout(tbl):
    """A table that only holds an equation and its number, or that only puts pictures side by side."""
    rows = tbl.findall(W + 'tr')
    if len(rows) == 1 and tbl.find('.//' + M + 'oMath') is not None:
        return True
    pictures = rows and any(str(n.tag).endswith(('}blip', '}imagedata')) for n in rows[0].iter())
    return bool(pictures) and not ''.join(t.text or '' for t in rows[0].iter(W + 't', M + 't')).strip()


def docx_shapes(doc):
    """[[(filled columns of a row), ...] for each table]; empty rows are left out. Tables that only arrange an equation or pictures are no tables."""
    out = []
    for tbl in doc.iter(W + 'tbl'):
        rows = tbl.findall(W + 'tr')
        if is_layout(tbl):
            continue
        shape = []
        for tr in rows:
            before = tr.find(f'{W}trPr/{W}gridBefore')
            col, filled = int(before.get(W + 'val')) if before is not None else 0, []
            for tc in (t for t in tr.iter(W + 'tc') if next(t.iterancestors(W + 'tr')) is tr):
                if ''.join(t.text or '' for t in tc.iter(W + 't', M + 't')).strip() or any(str(n.tag).endswith(('}blip', '}imagedata', '}sym')) for n in tc.iter()):
                    filled.append(col + 1)
                span = tc.find(f'{W}tcPr/{W}gridSpan')
                col += int(span.get(W + 'val')) if span is not None else 1
            shape.append(tuple(filled))
        out.append([r for r in shape if r])
    return out


TABULAR = re.compile(r'\\(begin|end)\s*\{(tabular\*?|longtable|tabularx|tabulary)\}')


def tex_tables(body):
    """The source of every table that does not stand inside another one, without its column definition."""
    depth, start, out = 0, 0, []
    for m in TABULAR.finditer(body):
        if m[1] == 'begin':
            if not depth:
                start = m.end()
                for _ in range(1 if m[2] in ('tabular', 'longtable') else 2):
                    start = re.compile(r'\s*(?:\[[^\]]*\])?\s*').match(body, start).end()
                    start = balanced(body, start)
            depth += 1
        elif depth:
            depth -= 1
            if not depth:
                out.append(body[start:m.start()])
    return [t for t in out if not only_pictures(re.split(r'\\\\', t)[0])]


def only_pictures(row):
    """The first row of a grid that puts pictures side by side."""
    rest = re.sub(r'\\includegraphics\*?\s*(?:\[[^\]]*\])?\s*\{[^}]*\}', '', row)
    return rest != row and not re.sub(r'[\s&{}%]|\\(?:centering|hline|toprule|quad|hfill)\b', '', rest)


def split_table(s):
    """Rows of cells, cut at & and \\\\ that do not stand inside braces or another environment."""
    rows, row, cell, depth, i = [], [], '', 0, 0
    step = re.compile(r'\\(begin|end)\s*\{[^}]*\}|\\\\(?:\s*\*)?(?:\s*\[[^\]]*\])?|\\.|.', re.S)
    while i < len(s):
        m = step.match(s, i)
        i = m.end()
        if m[1]:
            depth += 1 if m[1] == 'begin' else -1
        elif m[0] in '{}':
            depth += 1 if m[0] == '{' else -1
        if not depth and m[0].startswith('\\\\'):
            rows, row, cell = rows + [row + [cell]], [], ''
        elif not depth and m[0] == '&':
            row, cell = row + [cell], ''
        else:
            cell += m[0]
    return rows + [row + [cell]]


def tex_shapes(body, words):
    """The same for LaTeX; words(source) gives the printed characters of a cell."""
    out = []
    for table in tex_tables(body):
        table = re.sub(r'\\endfirsthead.*?\\endhead', '', table, flags=re.S)
        while m := re.search(r'\\(?:caption|label)\*?\s*(?:\[[^\]]*\])?\s*(?=\{)', table):
            table = table[:m.start()] + table[balanced(table, m.end()):]
        rows = split_table(table)
        shape = [[] for _ in rows]
        for r, row in enumerate(rows):
            col = 0
            for cell in row:
                span, up = re.search(r'\\multicolumn\s*\{(\d+)\}', cell), re.search(r'\\multirow(?:\[\w\])?\s*\{-(\d+)\}', cell)
                if words(cell).strip() or '\\includegraphics' in cell:
                    shape[max(0, r - int(up[1]) + 1) if up else r].append(col + 1)
                col += int(span[1]) if span else 1
        out.append([tuple(sorted(r)) for r in shape if r])
    return out


def docx_links(root, rels):
    """Where the links of a Word part point to."""
    out = [rels.get(h.get(R + 'id')) for h in root.iter(W + 'hyperlink')]
    codes = ''.join(t.text or '' for t in root.iter(W + 'instrText'))
    return [x for x in out if x] + re.findall(r'HYPERLINK\s+"([^"]+)"', codes)


def same_link(url):
    """A link without the parts that may be written in two ways."""
    url = urllib.parse.unquote(re.sub(r'\\([%#&_~])', r'\1', url)).strip().lower()
    return re.sub(r'\s+', '', re.sub(r'^(?:https?://)?(?:dx\.)?doi\.org/|^https?://(?:www\.)?|^mailto:', '', url)).rstrip('/')


def compare_shapes(old, new):
    """Lines that tell where a value stands in another column."""
    out = []
    for k, (a, b) in enumerate(zip(old, new), 1):
        if len(a) != len(b):
            out.append(f'TABLE {k}: {len(a)} rows with content -> {len(b)}')
            continue
        out += [f'TABLE {k} row {r}: filled columns {list(x)} -> {list(y)}' for r, (x, y) in enumerate(zip(a, b), 1) if x != y]
    return out


def lost_links(old, new):
    """Targets of the original that the result neither links to nor prints."""
    there = {same_link(x) for x in new.links}
    printed = re.sub(r'\s+', '', ' '.join([*new.blocks, *(r.text + ' ' + r.optional + ' ' + ' '.join(r.fields.values()) for r in new.refs.values())])).lower()
    return [x for x in dict.fromkeys(old.links) if same_link(x) and same_link(x) not in there and same_link(x) not in printed]
