"""Tables that were squeezed or blown up to a width: give them readable letters instead. No cell changes."""
import re

from frame_body import columns_of
from tex_source import balanced

BOX = re.compile(r'\\resizebox\s*\{([^{}]*)\}\s*\{([^{}]*)\}\s*(?=\{)')
ADJUST = re.compile(r'\\begin\s*\{adjustbox\}\s*\{\s*(?:max\s+)?width\s*=\s*[\d.]*\s*\\(?:textwidth|linewidth|columnwidth|hsize)\s*(?:,\s*center\s*)?\}(.*?)\\end\s*\{adjustbox\}', re.S)
SMALL = '\\footnotesize\\setlength{\\tabcolsep}{3pt}'
FOOTNOTE, READABLE = 0.8, 0.87  # size of \footnotesize; the least reduction of such letters that still reads well
TEXT_PT, LETTER_PT, GAP_PT, LONG_CELL = 505, 4.3, 6, 13


def boxes(inner):
    """(start, end, content) of every \\resizebox around a table."""
    for m in BOX.finditer(inner):
        end = balanced(inner, m.end())
        if 'tabular' in inner[m.end():end]:
            yield m.start(), end, inner[m.end() + 1:end - 1].strip().removeprefix('%').removesuffix('%').strip()


def cells_of(rows):
    """Rows of cells at brace depth 0; None when the table holds another environment."""
    if re.search(r'\\begin\s*\{', rows):
        return None
    out, row, start, i = [], [], 0, 0
    while i < len(rows):
        if rows[i] == '{':
            i = balanced(rows, i)
            continue
        if rows.startswith('\\\\', i) or rows[i] == '&':
            row.append((start, i))
            i += 1 if rows[i] == '&' else 2
            start = i
            if rows[i - 1] != '&':
                out.append(row)
                row = []
            continue
        i += 2 if rows[i] == '\\' else 1
    return out


def length_of(cell):
    cell = re.sub(r'\\multicolumn\s*\{\d+\}\s*\{[^{}]*\}|\\(?:cmidrule|cline)\s*(?:\([^)]*\))?\s*\{[^}]*\}|\\[A-Za-z]+\*?|[{}$~]', ' ', cell)
    return [len(w) for w in cell.split()] or [0]


def wrapped(table):
    """The table with its long text columns broken over lines, so that it fits both columns at footnote size; None when it cannot be told."""
    m = re.match(r'\\begin\s*\{tabular\}\s*(?:\[\w\])?\s*(?=\{)', table)
    if not m or not table.rstrip().endswith('\\end{tabular}'):
        return None
    end = balanced(table, m.end())
    spec, rows = re.sub(r'\s|@\{\}', '', table[m.end() + 1:end - 1]), table[end:table.rindex('\\end{tabular}')]
    spec = re.sub(r'\*\{(\d+)\}\{([lcr|]*)\}', lambda x: x[2] * int(x[1]), spec)
    grid = cells_of(rows) if re.fullmatch(r'[lcr|]+', spec) else None
    kinds = spec.replace('|', '')
    if not grid:
        return None
    whole, word = [1] * len(kinds), [1] * len(kinds)
    for row in grid:
        at = 0
        for a, b in row:
            span = re.search(r'\\multicolumn\s*\{(\d+)\}', rows[a:b])
            n = int(span[1]) if span else 1
            if n == 1 and at < len(kinds):
                sizes = length_of(rows[a:b])
                whole[at], word[at] = max(whole[at], sum(sizes) + len(sizes) - 1), max(word[at], *sizes)
            at += n
    long = [n for n, w in enumerate(whole) if w > LONG_CELL and word[n] < w]
    room = TEXT_PT - GAP_PT * len(kinds) - sum(w * LETTER_PT for n, w in enumerate(whole) if n not in long)
    least = {n: word[n] * LETTER_PT + 4 for n in long}
    if not long or room < sum(least.values()):
        return None
    spare, wish = room - sum(least.values()), {n: whole[n] * LETTER_PT + 4 - least[n] for n in long}
    share = min(1, spare / max(1, sum(wish.values())))
    width = {n: least[n] + wish[n] * share for n in long}
    side = {'l': r'\raggedright', 'c': r'\centering', 'r': r'\raggedleft'}
    kinds_now, n = [], 0
    for c in spec:
        kinds_now.append(c if c == '|' or n not in width else '>{%s\\arraybackslash}p{%.0fpt}' % (side[c], width[n]))
        n += c != '|'
    out, pos = [], 0
    for row in grid:
        at = 0
        for a, b in row:
            span = re.search(r'\\multicolumn\s*\{(\d+)\}\s*\{([^{}]*)\}\s*(?=\{)', rows[a:b])
            if span and span[1] == '1' and at in width:
                close = balanced(rows, a + span.end())
                centre = r'\centering\arraybackslash ' if 'c' in span[2] else ''
                out += [rows[pos:a + span.start()], centre, rows[a + span.end() + 1:close - 1]]
                pos = close
            at += int(span[1]) if span else 1
    return table[:m.end()] + '{@{}' + ''.join(kinds_now) + '@{}}' + ''.join(out) + rows[pos:] + '\\end{tabular}'


def next_step(name, inner, sizes, columns, small_already):
    """(kind of the float, its content) with one better size, or None when nothing is left to do.
    sizes: (width it must have, natural width) of each box, in order; small_already: the class sets tables in small letters itself."""
    found = list(boxes(inner))
    if not found or len(found) != len(sizes):
        return None
    out, pos, done = [], 0, False
    for (start, end, table), (room, natural) in zip(found, sizes):
        gaps = 12 * columns_of(table)
        small = (natural - gaps) * (1 if small_already else FOOTNOTE) + gaps / 2
        if natural <= room:
            new = table
        elif small <= room:
            new = '{' + SMALL + table + '}'
        elif room / small >= READABLE:
            continue
        elif not name.endswith('*') and columns == 2:
            return name + '*', re.sub(r'\\resizebox\s*\{[^{}]*\}', lambda m: '\\resizebox{\\linewidth}', inner)
        elif broken := wrapped(table):
            new = '{' + SMALL + '\\renewcommand{\\arraystretch}{1.15}' + broken + '}'
        else:
            continue
        out += [inner[pos:start], new]
        pos, done = end, True
    return (name, ''.join(out) + inner[pos:]) if done else None


def tidy(inner):
    """In the middle of its column, no heading that sticks out to the left, one way to write a box that sets a width."""
    inner = ADJUST.sub(lambda m: '\\resizebox{\\linewidth}{!}{' + m[1].strip() + '}', inner)
    if len(list(boxes(inner))) == 1 and 'minipage' not in inner:
        inner = re.sub(r'\\resizebox\s*\{[\d.]*\s*\\(?:textwidth|linewidth|columnwidth|hsize)\}', lambda m: '\\resizebox{\\linewidth}', inner)
    inner = re.sub(r'\\vskip\s*-?\s*[\d.]+\s*(?:mm|cm|pt|em|ex|in)(?![A-Za-z])', '', inner)
    inner = re.sub(r'\\hskip\s*-\s*[\d.]+\s*(?:mm|cm|pt|em|ex|in)\s*', '', inner)
    if re.search(r'\\centering|\\begin\s*\{center\}|\\begin\s*\{(?:subfigure|subtable|minipage)', inner):
        return inner
    return '\\centering\n' + inner.lstrip('\n')
