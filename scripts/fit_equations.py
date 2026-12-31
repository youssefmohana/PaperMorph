"""Break displayed equations that are wider than the column. No sign of the maths changes: only line breaks and alignment are added.

usage: python fit_equations.py RESULT/main.tex [--engine pdflatex|xelatex|lualatex] [--dry]

LaTeX itself measures every piece with the class and fonts of the result. A line is broken before a relation (=, <, ...) or a condition (\\quad ...),
then before + and -, and only if nothing else fits, inside brackets. Equations that fit are left alone, so a second run changes nothing.
Run it once the main file builds, then run morph.py check: it proves that the maths is still the same."""
import argparse
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from common import read_text

DISPLAY = re.compile(r'\\begin\{(equation|align)(\*?)\}(.*?)\\end\{\1\2\}|\\\[(.*?)\\\]', re.S)
OTHER = re.compile(r'\\begin\{(?:gather|multline|eqnarray|alignat|flalign)\*?\}')
VERBATIM = re.compile(r'\\begin\{(verbatim|Verbatim|BVerbatim|LVerbatim|alltt|minted|lstlisting)\*?\}.*?\\end\{\1\*?\}', re.S)
TOKEN = re.compile(r'\\[A-Za-z]+|\\.|~{2,}|.', re.S)
TAIL = re.compile(r'\s*(?:\\tag\*?\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}|\\label\{[^}]*\}|\\(?:notag|nonumber)(?![A-Za-z]))', re.S)
RELATIONS = {'=', '<', '>', r'\leq', r'\geq', r'\le', r'\ge', r'\approx', r'\sim', r'\simeq', r'\cong', r'\equiv', r'\propto', r'\neq', r'\ne', r'\ll', r'\gg', r'\coloneqq',
             r'\to', r'\rightarrow', r'\Rightarrow', r'\implies', r'\iff', r'\Leftrightarrow', r'\subset', r'\subseteq', r'\leqslant', r'\geqslant', r'\triangleq'}
SUMS = {'+', '-', r'\pm', r'\mp', r'\cup', r'\cap', r'\wedge', r'\vee', r'\oplus'}
PRODUCTS = {r'\cdot', r'\times', r'\otimes', r'\circ', r'\odot'}
GAP = re.compile(r'(?:\\q?quad(?![A-Za-z])|\\enspace(?![A-Za-z])|~~+)[\s~]*')  # space between two formulas, or before a condition
OPEN, CLOSE = {'(', '[', r'\{', r'\lVert', r'\lvert', r'\langle', r'\lfloor', r'\lceil'}, {')', ']', r'\}', r'\rVert', r'\rvert', r'\rangle', r'\rfloor', r'\rceil'}
SIGNLESS = RELATIONS | SUMS | PRODUCTS | OPEN | {',', ':', '&', '~', r'\,', r'\;', r'\:', r'\!', r'\ '}  # a minus after one of these belongs to the next number
BESIDE, RELATION, SUM, WEAK, NESTED = 5, 4, 3, 2, 1  # strength of a break: between two formulas, before = or +, inside one bracket, inside several
TOLERATED = 2      # points a line may stand out; render.py reports more than this
QUAD = 10          # points; LaTeX tells the true value, see measure()
ENOUGH = 0.4       # a line should be filled at least this far before a strong break is preferred to a later weak one


# ---------------------------------------------------------------- reading a formula
def tokens(tex):
    """[(token, start, group depth, bracket depth, inside | |)]; group depth counts { }, \\left \\right and environments, which must stay whole."""
    out, group, brackets, bars, i = [], 0, 0, False, 0
    while i < len(tex):
        env = re.match(r'\\(begin|end)\s*\{[^}]*\}', tex[i:])
        token = env[0] if env else TOKEN.match(tex, i)[0]
        if env and env[1] == 'end' or token in ('}', r'\right'):
            group -= 1
        elif token in CLOSE and not group:
            brackets = max(0, brackets - 1)
        out.append((token, i, group, brackets, bars))
        if env and env[1] == 'begin' or token in ('{', r'\left'):
            group += 1
        elif token in OPEN and not group:
            brackets += 1
        elif token in ('|', r'\|') and not group:
            bars = not bars
        i += len(token)
    return out


def split_top(tex, sign):
    """Split at & or \\\\ outside of every group. The option of \\\\[2pt] is kept out of the next row."""
    parts, start = [], 0
    for token, i, group, _, _ in tokens(tex):
        if token == sign and group == 0:
            parts.append(tex[start:i])
            option = re.match(r'\*?(?:\[[\d.]+\w+\])?', tex[i + len(token):])[0] if sign == r'\\' else ''
            start = i + len(token) + len(option)
    return [*parts, tex[start:]]


def breaks(tex):
    """[(position, strength)] of the places where a new line may begin."""
    out, last, after_delimiter = [], None, False
    for token, i, group, brackets, bars in tokens(tex):
        if token.isspace():
            continue
        gap = GAP.match(tex, i)
        if group == 0 and last is not None and not after_delimiter:
            strength = 0
            if gap and not GAP.match(last) and re.match(r'[^.,;\s\\]|\\(?![ ,;:!])', tex[gap.end():]):
                strength = BESIDE
            elif token in RELATIONS and last not in RELATIONS | {':', r'\not'} or token == ':' and tex[i + 1:i + 2] == '=':
                strength = RELATION
            elif token in SUMS and last not in SIGNLESS and not GAP.match(last):
                strength = SUM
            elif token in PRODUCTS and last not in SIGNLESS or last == ',' and not gap and token not in ('~', r'\,', r'\ '):
                strength = WEAK
            if strength:
                inside = brackets + bars
                out.append((i, strength if not inside else WEAK if inside == 1 else NESTED))
        after_delimiter = token in (r'\left', r'\right', '^', '_')
        last = token
    return out


def pieces(tex, weakest):
    """[(text, strength of the break before it)]"""
    cuts = [(0, 0)] + [(i, s) for i, s in breaks(tex) if s >= weakest and tex[:i].strip()]
    ends = [i for i, _ in cuts[1:]] + [len(tex)]
    return [(tex[i:end].strip(), s) for (i, s), end in zip(cuts, ends)]


def read_display(m):
    """{rows: [(left, right, tail)], env, star, tail} of a display, or None when its form is not known."""
    env, star, body = m[1] or 'equation', m[2] if m[1] else '*', m[3] if m[1] else m[4]
    if re.search(r'(?<!\\)%|\\intertext|\\shortintertext', body):
        return None
    tail = ''
    if env == 'equation':
        tail, body = ''.join(x[0] for x in TAIL.finditer(body)), TAIL.sub('', body).strip()
        inner = re.fullmatch(r'\\begin\{(aligned|split)\}(.*)\\end\{\1\}', body, re.S)
        if inner and r'\begin{%s}' % inner[1] not in inner[2]:
            body = inner[2]
    rows, pairs_side_by_side = [], 1
    for row in split_top(body, r'\\'):
        row_tail = ''.join(x[0].strip() for x in TAIL.finditer(row))
        cells = split_top(TAIL.sub('', row).strip(), '&')
        if len(cells) > 2:  # several formulas side by side
            pairs_side_by_side = max(pairs_side_by_side, (len(cells) + 1) // 2)
            pairs = [p for p in (cells[k:k + 2] for k in range(0, len(cells), 2)) if ''.join(p).strip()] or [['', '']]
            cells = [pairs[0][0], r' \quad '.join([*pairs[0][1:], *(' '.join(p) for p in pairs[1:])])]
        if len(cells) == 1:  # no alignment mark: the first relation takes its place
            at = next((i for i, s in breaks(cells[0]) if s == RELATION), 0)
            cells = [cells[0][:at], cells[0][at:]]
        rows.append((cells[0].strip(), cells[1].strip(), row_tail))
    rows = [r for r in rows if any(r)]
    return {'rows': rows, 'env': env, 'star': star, 'tail': tail.strip(), 'pairs': pairs_side_by_side} if rows else None


# ---------------------------------------------------------------- measuring
def wanted(display):
    """Every piece whose width a layout can ask for."""
    out = set()
    for left, right, _ in display['rows']:
        for weakest in (NESTED, WEAK, SUM):
            out |= {t for part in (left, right, f'{left} {right}'.strip()) for t, _ in pieces(part, weakest)}
        out |= {left, right}
    return out - {''}


def measure(texts, main, engine):
    """({text: width in points}, column width, quad) as the class and fonts of the main file give them."""
    head, _, body = read_text(main).partition(r'\begin{document}')
    texts = sorted(texts)
    lines = [r'\setbox0\hbox{$\displaystyle{}%s$}\typeout{FIT %d \the\wd0}' % (t, k) for k, t in enumerate(texts)]
    start = ['\\begin{document}', *(['\\twocolumn'] if r'\twocolumn[' in body else []), r'\typeout{FIT column \the\columnwidth}\setbox0\hbox{\quad}\typeout{FIT quad \the\wd0}']
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'probe.tex'
        path.write_text(head + '\n'.join([*start, *lines, '\\end{document}', '']), encoding='utf-8')
        done = subprocess.run([engine, '-interaction=nonstopmode', '-no-shell-escape', '-no-pdf' if engine == 'xelatex' else '-draftmode', f'-output-directory={tmp}', str(path)],
                              cwd=main.parent, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=240)
    found = {k: float(w) for k, w in re.findall(r'FIT (\w+) ([\d.]+)pt', done.stdout)}
    if 'column' not in found:
        raise SystemExit(f'LaTeX could not start with the preamble of {main}: build the paper first (render.py shows the errors)')
    return {t: found[str(k)] for k, t in enumerate(texts) if str(k) in found}, found['column'], found.get('quad', QUAD)


# ---------------------------------------------------------------- layouts
def fill(parts, widths, first, later):
    """Put pieces on lines: [[(text, strength)]]. A line ends at the strongest break that leaves it filled well enough."""
    lines, start = [], 0
    while start < len(parts):
        room, used, end = later if lines else first, 0, start
        while end < len(parts) and (end == start or used + widths[parts[end][0]] <= room):
            used += widths[parts[end][0]]
            end += 1
        if end < len(parts):
            size, good = 0, []
            for k in range(start + 1, end + 1):
                size += widths[parts[k - 1][0]]
                if size >= ENOUGH * room or k == end:
                    good.append(k)
            best = max(parts[k][1] for k in good)
            end = max(k for k in good if parts[k][1] == best)
        lines.append(parts[start:end])
        start = end
    return lines


def lay_out(display, widths, room, quad, weakest, hang):
    """(width, [(left, [(indent, text)], tail)]). hang: the left sides are no column of their own, and all lines begin at the left."""
    left_room = 0 if hang else max(widths.get(left, 0) for left, _, _ in display['rows'])
    out, width = [], 0
    for left, right, tail in display['rows']:
        text = f'{left} {right}'.strip() if hang else right
        first = 1 if hang and not left else 0  # a step without left side stands under the relation before it
        parts = pieces(text, weakest) if text else []
        lines = fill(parts, widths, room - left_room - first * quad, room - left_room - (2 if hang else 1) * quad)
        row = []
        for k, line in enumerate(lines):
            relation = line[0][1] == RELATION
            indent = first if k == 0 else (0 if relation else 1) + hang
            width = max(width, left_room + indent * quad + sum(widths[t] for t, _ in line))
            text = ' '.join(t for t, _ in line)
            row.append((indent, GAP.sub('', text, count=1) if k and GAP.match(text) else text))  # the new line stands for the gap
        out.append(('' if hang else left, row or [(0, '')], tail))
    return width, out


def write_display(display, rows):
    env, star, lines = display['env'], display['star'], []
    for left, parts, tail in rows:
        for k, (indent, text) in enumerate(parts):
            sign = '{}' if k and re.match(r'[-+]|\\(?:pm|mp|cdot|times)(?![A-Za-z])', text) else ''  # keeps the space of a sign between two terms
            end = (' ' + tail if tail else '') if k == len(parts) - 1 else r' \notag' if env == 'align' and not star else ''
            lines.append(f"{left if k == 0 else ''} &{chr(92) + 'quad ' if indent else ''}{chr(92) + 'quad ' if indent > 1 else ''}{sign}{text}{end}".strip())
    body = ' \\\\\n    '.join(lines)
    if env == 'align':
        return '\\begin{align%s}\n    %s\n\\end{align%s}' % (star, body, star)
    tail = '\n  ' + display['tail'] if display['tail'] else ''
    body = re.sub(r'\\\\\s*(?=\})', '', body)  # \sum_{a\\}: nothing in an equation, but an error inside aligned
    return '\\begin{equation%s}\n  \\begin{aligned}\n    %s\n  \\end{aligned}%s\n\\end{equation%s}' % (star, body, tail, star)


def fit(display, widths, column, quad):
    """(new LaTeX or None when nothing is to do, width before, width after)"""
    rows = display['rows']
    before = max(widths.get(left, 0) for left, _, _ in rows) + max(widths.get(right, 0) for _, right, _ in rows) + (display['pairs'] - 1) * quad
    if before <= column + TOLERATED:
        return None, before, before
    number = 0 if display['star'] else 3 * quad  # room for the number, if possible
    tried = []
    for weakest, hang in ((SUM, False), (SUM, True), (WEAK, False), (WEAK, True), (NESTED, False), (NESTED, True)):
        for room in sorted({column - number, column}):
            width, laid = lay_out(display, widths, room, quad, weakest, hang)
            if width <= room:
                return write_display(display, laid), before, width
            tried.append((width, len(tried), laid))
    width, _, laid = min(tried)
    return (write_display(display, laid), before, width) if width < before - quad else (None, before, before)



def signs(tex):
    """The formula without its layout: what must be the same before and after."""
    tex = re.sub(r'\\\\\*?(?:\[[\d.]+\w+\])?|\\(?:begin|end)\{(?:equation|align|aligned|split)\*?\}|\\\[|\\\]|\\(?:q?quad|enspace|notag|nonumber)(?![A-Za-z])', ' ', tex)
    return re.sub(r'\{\}|[\s&~]', '', tex)


# ---------------------------------------------------------------- files
def files_of(main):
    """The main file and everything it inputs."""
    seen, todo = [], [main]
    while todo:
        path = todo.pop(0)
        if path in seen or not path.is_file():
            continue
        seen.append(path)
        for name in re.findall(r'(?m)^[^%\n]*?\\(?:input|include|subfile)\s*\{([^}]+)\}', read_text(path)):
            target = main.parent / name.strip()
            todo.append(target if target.suffix == '.tex' else target.with_name(target.name + '.tex'))
    return seen


def fit_files(main, engine='pdflatex', dry=False):
    """Fit all displays of a paper; return the lines that say what was done."""
    texts = {p: read_text(p) for p in files_of(main)}
    shown = {p: VERBATIM.sub(lambda v: ' ' * len(v[0]), s) for p, s in texts.items()}
    found = {p: [(m, read_display(m)) for m in DISPLAY.finditer(s)] for p, s in shown.items()}
    place = lambda p, m: f'{p.name} line {texts[p].count(chr(10), 0, m.start()) + 1}'
    say = [f'NOT READ: {place(p, m)}: look at it by hand' for p in texts for m in [*(m for m, d in found[p] if not d), *OTHER.finditer(shown[p])]]
    parts = {t for displays in found.values() for _, d in displays if d for t in wanted(d)}
    if not parts:
        return [*say, 'no equation to measure']
    widths, column, quad = measure(parts, main, engine)
    broken = 0
    for path, displays in found.items():
        new, end = [], 0
        for m, display in displays:
            if not display:
                continue
            if not wanted(display) <= set(widths):
                say.append(f'NOT MEASURED: {place(path, m)}: look at it by hand')
                continue
            tex, before, after = fit(display, widths, column, quad)
            if tex and signs(tex) != signs(m[0]):
                say.append(f'LEFT ALONE: {place(path, m)}: a sign would have changed, break it by hand')
                continue
            if after > column + TOLERATED:
                say.append(f'STILL TOO WIDE: {place(path, m)}: {after:.0f}pt, break it by hand')
            if tex:
                broken += 1
                say.append(f'broken: {place(path, m)}: {before:.0f}pt -> {after:.0f}pt')
                new += [texts[path][end:m.start()], tex]
                end = m.end()
        if new and not dry:
            path.write_text(''.join(new) + texts[path][end:], encoding='utf-8', newline='\n')
    return [*say, f'{broken} equation(s) broken to fit the column of {column:.0f}pt']


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('main')
    ap.add_argument('--engine', default='pdflatex', choices=['pdflatex', 'xelatex', 'lualatex'])
    ap.add_argument('--dry', action='store_true', help='only say what would be broken')
    a = ap.parse_args()
    if not shutil.which(a.engine):
        raise SystemExit(f'{a.engine} is not installed, so equations cannot be measured: break wide ones by hand')
    path = Path(a.main).resolve()
    if not path.is_file():
        raise SystemExit(f'{path} does not exist')
    print(*fit_files(path, a.engine, a.dry), sep='\n')


if __name__ == '__main__':
    main()
