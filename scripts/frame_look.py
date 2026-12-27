"""Habits of the old source that look wrong in a new template: forced breaks, headings without numbers, theorem styles. No word changes."""
import re

from fit_equations import split_top
from tex_source import balanced

UNNUMBERED = re.compile(r'(?i)\s*(?:acknowledge?ments?|references|bibliography|funding|author contributions?|contributions?|credit|conflicts?|competing|declaration|data (?:and code )?availab|code availab|availability|additional information|ethic|supplement|disclosure|impact statement|broader impact|disclaimer|notes?\b|nomenclature|orcid)')
HEADING = re.compile(r'\\((?:sub){0,2}section)(\*?)\s*(?:\[[^\]]*\]\s*)?(?=\{)')
KEEPS_BREAKS = ('tabular', 'array', 'align', 'gather', 'equation', 'eqnarray', 'matrix', 'cases', 'split', 'multline', 'figure', 'table', 'center', 'verse', 'flush', 'tikz', 'algorithm', 'verbatim', 'lstlisting', 'tabbing', 'minipage', 'longtable', 'displaymath', 'title', 'author')
FLOAT_ROOM = '\\setcounter{topnumber}{3}\\setcounter{dbltopnumber}{3}\\setcounter{totalnumber}{4}\\renewcommand{\\topfraction}{0.9}\\renewcommand{\\dbltopfraction}{0.9}\\renewcommand{\\textfraction}{0.07}\\renewcommand{\\floatpagefraction}{0.85}\\renewcommand{\\dblfloatpagefraction}{0.85}'


def without_forced_breaks(body):
    r"""A \\ at the end of a paragraph leaves a gap; outside of tables, formulas and floats it goes."""
    out, pos, depth = [], 0, 0
    for m in re.finditer(r'\\(begin|end)\s*\{([^}]*)\}|\\\\(?:\[[^\]\n]*\])?(?=[ \t]*\n[ \t]*\n|\s*\\(?:sub)*section|\s*\\begin\s*\{(?:figure|table))', body):
        if m[1]:
            if any(k in m[2] for k in KEEPS_BREAKS):
                depth = max(0, depth + (1 if m[1] == 'begin' else -1))
        elif not depth:
            out.append(body[pos:m.start()])
            pos = m.end()
    return ''.join(out) + body[pos:]


def headings(body):
    """Numbers as the template prints them: a paper without any numbered section gets them, and the closing notes never have one."""
    heads = [(m, body[m.end() + 1:balanced(body, m.end()) - 1]) for m in HEADING.finditer(body)]
    main = [(m, t) for m, t in heads if m[1] == 'section' and not UNNUMBERED.match(t)]
    number = len(main) >= 3 and all(m[2] for m, _ in main)
    out, pos, closing = [], 0, False
    for m, title in heads:
        closing = bool(UNNUMBERED.match(title)) if m[1] == 'section' else closing
        star = '*' if m[1] == 'section' and closing else '' if number and not closing else m[2]
        out += [body[pos:m.start(2)], star]
        pos = m.end(2)
    return ''.join(out) + body[pos:]


def class_theorems(pre, body):
    """The class prints theorems and proofs in its own style when amsthm is not there; it stays only when the paper needs it."""
    if re.search(r'\\(?:newtheorem\*|newtheoremstyle|swapnumbers|declaretheorem|qedhere|qedsymbol|newtheoremstyle)|thmtools|ntheorem|cleveref|\\begin\s*\{proof\}\s*\[', pre + body):
        return pre, False
    pre = re.sub(r'\\theoremstyle\s*\{[^}]*\}', '', pre)
    pre = re.sub(r'(\\usepackage(?:\[[^\]]*\])?\{)([^}]*)\}', lambda m: '' if not (stay := [n for n in m[2].split(',') if n.strip() != 'amsthm']) else m[1] + ','.join(stay) + '}', pre)
    return pre, True


def plain_displays(body):
    r"""eqnarray and $$ as align and \\[ \\]: better spaces, and the tool that breaks wide formulas can read them."""
    def one(m):
        rows = []
        for row in split_top(m[2], '\\\\'):
            tight = re.sub(r'\\lefteqn\s*(?=\{)', r'\\lefteqn', row)
            if (at := tight.find('\\lefteqn')) >= 0:
                end = balanced(tight, at + 8)
                rows.append(tight[:at] + tight[at + 9:end - 1] + tight[end:].lstrip().removeprefix('&').removeprefix('&'))
                continue
            cells = split_top(row, '&')
            if len(cells) > 3:
                return m[0]
            rows.append(cells[0] + '&' + ' '.join(cells[1:]) if len(cells) > 1 else row)
        return f'\\begin{{align{m[1]}}}' + '\\\\'.join(rows) + f'\\end{{align{m[1]}}}'
    body = re.sub(r'\\begin\s*\{eqnarray(\*?)\}(.*?)\\end\s*\{eqnarray\1\}', one, body, flags=re.S)
    return re.sub(r'(?<!\\)\$\$((?:[^$]|\\\$)+?)(?<!\\)\$\$', lambda m: '\\[' + m[1] + '\\]', body)


def ruled_tables(body):
    """The ruledtabular of REVTeX with the rules of booktabs, over the whole width."""
    def one(m):
        inner = m[1]
        t = re.search(r'\\begin\s*\{tabular(\*?)\}\s*(?:\[\w\])?\s*(?=\{)', inner)
        if not t:
            return inner
        start = re.compile(r'\s*').match(inner, balanced(inner, t.end())).end() if t[1] else t.end()
        end = balanced(inner, start)
        spec = inner[start + 1:end - 1]
        rows, _, tail = inner[end:].partition(f'\\end{{tabular{t[1]}}}')
        rows = re.sub(r'\\(?:hline|colrule)(?![A-Za-z])', r'\\midrule', rows).strip()
        rows = rows if re.search(r'\\\\(?:\[[^\]]*\])?$', rows) else rows + r'\\'
        return inner[:t.start()] + '\\begin{tabular*}{\\linewidth}{@{\\extracolsep{\\fill}}' + spec + '}\n\\toprule\n' + rows + '\n\\bottomrule\n\\end{tabular*}' + tail
    return re.sub(r'\\begin\s*\{ruledtabular\}(.*?)\\end\s*\{ruledtabular\}', one, body, flags=re.S)


CITE_MARKS = re.compile(r'\\(?:re)?newcommand\*?\s*\{?\\cite(?:punct|dash|left|right|mid|form)\}?\s*(?:\[\d\])?\s*\{[^{}]*\}')  # the class sets [4], [5]
FLOATS_WAIT = 4000  # letters before the reference list in which a float may still wait for its page


def level_columns(body):
    """The columns of the last page end at the same height. Not when a float is near: \\balance can make a waiting float vanish."""
    at = max(body.rfind(x) for x in ('\\bibliographystyle{', '\\begin{thebibliography}'))
    if at < 0.6 * len(body) or re.search(r'\\begin\s*\{(?:figure|table|algorithm)', body[max(0, at - FLOATS_WAIT):]):
        return body
    return body[:at] + '\\balance\n' + body[at:]
