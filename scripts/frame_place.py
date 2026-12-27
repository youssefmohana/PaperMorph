"""Where the floats land: a wide float that prints long after its first mention, or among the references, is moved forward in the source. Order and numbers stay."""
import re

from frame_body import FLOAT

LABEL = re.compile(r'\\label\s*\{([^}]*)\}')
REFERENCE = r'\\(?:ref|autoref|cref|Cref|eqref|subref|hyperref\s*\[)\s*\{?(?:[^}\]]*,)?\s*%s\s*[,}\]]'
LISTS = re.compile(r'\\bibliography\s*\{|\\begin\s*\{thebibliography\}|\\bibliographystyle')
AHEAD, FAR = 3200, 2


def marked(text):
    """The source with marks in the log: the page of every float and of the first mention of it. Returns (text, count)."""
    spots, count = [], 0
    for n, m in enumerate(FLOAT.finditer(text)):
        label = LABEL.search(m[3])
        spots.append((m.end() - len(f'\\end{{{m[1]}{m[2]}}}'), f'\\write-1{{PMAT<{n}><\\thepage>}}'))
        first = mention(text, m, label[1] if label else None)
        if first is not None:
            spots.append((first, f'\\write-1{{PMSAID<{n}><\\thepage>}}'))
        count += 1
    if last := LISTS.search(text):
        spots.append((last.start(), '\\write-1{PMLIST<0><\\thepage>}'))
    for at, mark in sorted(spots, reverse=True):
        text = text[:at] + mark + text[at:]
    return text, count


def mention(text, float_match, label):
    """Start of the paragraph that names the float first, outside of floats; None when nothing does."""
    if not label:
        return None
    inside = [(m.start(), m.end()) for m in FLOAT.finditer(text)]
    body = text.find('\\begin{document}')
    for m in re.compile(REFERENCE % re.escape(label)).finditer(text, max(body, 0)):
        if not any(a <= m.start() < b for a, b in inside):
            return paragraph_start(text, m.start())
    return None


def paragraph_start(text, at):
    """Behind the last empty line before `at` that does not stand in an environment."""
    for m in reversed(list(re.finditer(r'\n[ \t]*\n', text[:at]))):
        before = text[text.find('\\begin{document}') + 16:m.end()]
        opened = [e for e in re.findall(r'\\begin\s*\{([^}]*)\}', before)]
        closed = [e for e in re.findall(r'\\end\s*\{([^}]*)\}', before)]
        if sorted(opened) == sorted(closed):
            return m.end()
    return None


def pages_of(log):
    found = {kind: {int(n): int(p) for n, p in re.findall(kind + r'<(\d+)><(\d+)>', log.replace('\n', ''))} for kind in ('PMAT', 'PMSAID', 'PMLIST')}
    return found['PMAT'], found['PMSAID'], found['PMLIST'].get(0)


def late(log):
    """Numbers of the floats that print two pages or more behind their mention, or among the references."""
    at, said, last = pages_of(log)
    return [n for n, page in at.items() if n in said and (page - said[n] >= FAR or last and page > last and page > said[n])]


def pull(text, number):
    """The source with one float moved forward: to its first mention, or a part of a page before it. None when it cannot go."""
    floats = list(FLOAT.finditer(text))
    m = floats[number]
    label = LABEL.search(m[3])
    goal = mention(text, m, label[1] if label else None)
    if goal is None:
        return None
    if m.start() - goal < 400:
        goal = paragraph_start(text, max(goal, m.start()) - AHEAD) if m.start() > AHEAD else None
    kind = 'table' if 'table' in m[1] else 'figure'
    fence = max((f.end() for f in floats[:number] if kind in f[1]), default=0)
    fence = max(fence, text.find('\\begin{document}') + 16, (text.rfind('\\end{abstract}', 0, m.start()) + 14), text.rfind('\\end{IEEEkeywords}', 0, m.start()) + 18)
    first_section = re.search(r'\\section', text)
    fence = max(fence, first_section.end() if first_section else 0)
    if goal is not None and goal < fence:
        goal = next((x.end() for x in re.finditer(r'\n[ \t]*\n', text[fence:m.start()])), None)
        goal = fence + goal if goal is not None else None
    if goal is None or goal >= m.start() or m.start() - goal < 100:
        return None
    rest = text[goal:m.start()] + text[m.end():]
    return text[:goal] + m[0] + '\n\n' + rest
