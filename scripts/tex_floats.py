"""Two or more captions in one figure or table environment: LaTeX counts them as separate figures, so each becomes one of its own."""
import re

from tex_source import balanced

OWN_PARTS = re.compile(r'\\begin\s*\{(?:subfigure|subtable)\*?\}|\\(?:subfloat|subfigure|subcaptionbox|subcaption)\b')
CAPTION = re.compile(r'\\caption\s*(?:\[[^\]]*\]\s*)?(?=\{)')
CONTENT = {'figure': re.compile(r'\\includegraphics\*?\s*(?:\[[^\]]*\])?\s*\{[^}]*\}'), 'table': re.compile(r'\\begin\s*\{(tabular\*?|tabularx|tabulary|tblr)\}.*?\\end\s*\{\1\}', re.S)}
BOX = re.compile(r'\\(?:begin\s*\{minipage\}\s*(?:\[[^\]]*\]\s*){0,3}\{[^{}]*\}|end\s*\{minipage\}|hfill\b)')
LABEL = re.compile(r'\s*(?:\\vspace\*?\s*\{[^{}]*\}\s*)?\\label\s*\{[^}]*\}')


def separate(kind, body):
    """[body], or the body cut into one piece for each caption when pictures or tables and captions take turns."""
    if len(CAPTION.findall(body)) < 2 or OWN_PARTS.search(body):
        return [body]
    body = BOX.sub(' ', body)
    captions = [(m.start(), balanced(body, m.end())) for m in CAPTION.finditer(body)]
    captions = [(a, LABEL.match(body, b).end() if LABEL.match(body, b) else b) for a, b in captions]
    contents = [(m.start(), m.end()) for m in CONTENT[kind].finditer(body)]
    if not contents:
        return [body]
    above = captions[0][0] < contents[0][0]
    cuts = [0, *(a for a, _ in captions[1:])] if above else [0, *(b for _, b in captions[:-1])]
    pieces = [body[a:b] for a, b in zip(cuts, [*cuts[1:], len(body)])]
    return pieces if all(CONTENT[kind].search(p) for p in pieces) else [body]
