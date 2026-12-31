"""Last steps of frame.py for classes other than IEEEtran: theorems and proofs of the class, and tables that are still too wide."""
import re

from frame_body import FLOAT
from tex_source import balanced

LLNCS = 'theorem lemma corollary definition proposition example exercise note problem question remark solution property conjecture case claim'.split()
NEW_THEOREM = re.compile(r'\\newtheorem\s*\{(\w+)\}\s*(?:\[(\w+)\])?\s*\{([^{}]*)\}\s*(?:\[(\w+)\])?')
PROOF = ('\\newcommand{\\IEEEproofname}{Proof}\n\\newenvironment{IEEEproof}[1][\\IEEEproofname]{\\par\\pushQED{\\qed}\\normalfont\\topsep6pt\\relax'
         '\\trivlist\\item[\\hskip\\labelsep\\itshape #1.]\\ignorespaces}{\\popQED\\endtrivlist}\n')
LETTERS = {'tiny': 5, 'scriptsize': 7, 'footnotesize': 8, 'small': 9, 'normalsize': 10}
READABLE = 6  # points; smaller letters in a table send it to a page of its own, turned
TALL = 1.5  # height of the text area divided by its width


def class_theorems(pre: str) -> tuple[str, str]:
    """llncs has the usual theorems: the paper's own lines for them go. Returns (preamble, class option for the way they are counted)."""
    option = ''

    def one(m: re.Match) -> str:
        nonlocal option
        if m[1] not in LLNCS or m[3].lower() != m[1]:
            return m[0]
        option = 'envcountsame' if m[2] else option or ('envcountsect' if m[4] == 'section' else '')
        return ''
    return NEW_THEOREM.sub(one, pre), option


def ieee_proofs(pre: str) -> tuple[str, bool]:
    """A proof environment that the paper built from the one of IEEEtran stands on amsthm instead."""
    if 'IEEEproof' not in pre:
        return pre, False
    return PROOF + re.sub(r'\\newenvironment(\*?\s*\{proof\})', r'\\renewenvironment\1', pre), True


def appendix_letters(body: str) -> str:
    """'Appendix~\\ref{x}' and '\\S\\ref{x}' need a number without the word."""
    if not re.search(r'(?:Appendix|Appendices|App\.|\\S|§)[\s~{}]*\\ref\s*\{', body):
        return body
    return re.sub(r'\\appendix(?![A-Za-z])', lambda m: m[0] + '\n\\renewcommand{\\thesection}{\\Alph{section}}', body, count=1)


def without_natbib_code(pre: str) -> str:
    """Code of the old style that changes the inside of natbib."""
    pattern = re.compile(r'\\(?:def|let|(?:re)?newcommand)\s*\{?\\NAT@[A-Za-z@]+\}?\s*(=?\s*\\[A-Za-z@]+)?')
    while m := pattern.search(pre):
        end = m.end()
        if not m[1]:
            start = pre.find('{', end)
            end = balanced(pre, start) if start >= 0 else end
        pre = pre[:m.start()] + pre[end:]
    return pre


def fit_tables(text: str, wide: dict[int, float], width: float) -> str:
    """Every table that is still too wide: fitted to the line while its letters stay readable, else turned on a page of its own."""
    count = iter(range(10 ** 6))

    def one(m: re.Match) -> str:
        n, inner = next(count), m[3]
        tables = list(re.finditer(r'\\begin\s*\{tabular\}.*?\\end\s*\{tabular\}', inner, re.S))
        if n not in wide or m[1] != 'table' or len(tables) != 1 or '\\begin{tabular}' in tables[0][0][10:] or 'resizebox' in inner:
            return m[0]
        a, b = tables[0].span()
        size = next((LETTERS[x] for x in reversed(re.findall(r'\\(tiny|scriptsize|footnotesize|small|normalsize)(?![A-Za-z])', inner[:a]))), 10)
        natural = width + wide[n]
        fitted = inner[:a] + '\\resizebox{\\linewidth}{!}{' + inner[a:b] + '}' + inner[b:]
        if size * width / natural >= READABLE:
            return f'\\begin{{table}}{fitted}\\end{{table}}'
        inner = re.sub(r'^\s*\[[^\]]*\]', '', fitted if natural > TALL * width else inner)
        return f'\\begin{{sidewaystable}}{inner}\\end{{sidewaystable}}'
    return FLOAT.sub(one, text)
