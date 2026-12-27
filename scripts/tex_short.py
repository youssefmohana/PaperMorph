"""Short forms such as \\etal and \\eg that a style file beside the paper defines: they print text, so they must not get lost."""
import re
from pathlib import Path

from common import inside, read_text
from tex_source import balanced

DEFINED = re.compile(r'\\(?:def\s*|(?:re)?newcommand\*?\s*\{?|providecommand\*?\s*\{?|DeclareRobustCommand\*?\s*\{?)\\([A-Za-z]+)\}?\s*(?=\{)')
PLAIN = re.compile(r'(?:[A-Za-z.,\s~]|\\(?:emph|textit|textrm|it|em|xspace|onedot|@onedot|@)(?![A-Za-z])|\\ |[{}])+')
POINT = re.compile(r'\\@?onedot(?![A-Za-z])')


def short_forms(source, folder, top):
    """{name: LaTeX it prints} for commands without arguments that hold nothing but a few letters; the last definition wins."""
    out = {}
    names = [n.strip() for x in re.findall(r'\\(?:usepackage|documentclass|RequirePackage)\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}', source) for n in x.split(',')]
    files = [p for n in names for p in (Path(folder) / f'{n}.cls', Path(folder) / f'{n}.sty') if p.is_file() and inside(top, p)]
    for text in [*(re.sub(r'(?<!\\)%.*', '', read_text(p)) for p in files), source]:
        for m in DEFINED.finditer(text):
            body = text[m.end() + 1:balanced(text, m.end()) - 1]
            if len(body) < 60 and PLAIN.fullmatch(body) and re.search(r'\\(?:xspace|@?onedot)', body):
                out[m[1]] = body
            else:
                out.pop(m[1], None)
    return out


def expand_short_forms(source, folder, top):
    """\\etal~\\cite{x} becomes \\emph{et al.}~\\cite{x}: the point is not doubled, and the space behind the command stays."""
    forms = short_forms(source, folder, top)
    if not forms:
        return source

    def words(m):
        after = m.string[m.end():m.end() + 1]
        body = POINT.sub('' if after == '.' and not m[2] else '.', forms[m[1]]).replace(r'\xspace', '')
        space = ' ' if m[2] and after not in tuple('.,;:!?)\'/') else ''
        return body + space
    head, found, body = source.partition(r'\begin{document}')
    use = re.compile(r'\\(%s)(?![A-Za-z@])(?:\{\})?((?:[ \t]*\n(?![ \t]*\n)[ \t]*|[ \t]+)?)' % '|'.join(sorted(forms, key=len, reverse=True)))
    return head + found + use.sub(words, body) if found else use.sub(words, source)
