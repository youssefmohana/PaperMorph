"""Round 4: hide small changes in a finished paper. Seeded, so both sides get the same ones.
hide(folder, seed, kinds) changes the .tex and .bib files of a copy and returns what was done: [{kind, file, line, old, new, around}]."""
import random
import re

APART = 400  # letters between two hidden changes
OPPOSITE = {}
for pair in ('increase decrease', 'increases decreases', 'increasing decreasing', 'higher lower', 'larger smaller', 'more less', 'greater smaller', 'first second', 'before after', 'maximum minimum', 'positive negative', 'high low', 'large small', 'above below', 'better worse', 'without with', 'strong weak', 'upper lower', 'always never', 'left right', 'faster slower', 'best worst', 'most least', 'long short'):
    a, b = pair.split()
    OPPOSITE.setdefault(a, b)
    OPPOSITE.setdefault(b, a)
QUIET = re.compile(r'(?<!\\)%[^\n]*|\\iffalse.*?\\fi|\\begin\{(comment|verbatim|Verbatim|lstlisting|minted|thebibliography|tikzpicture)\*?\}.*?\\end\{\1\*?\}'
                   r'|\\(?:label|includegraphics|usepackage|newcommand|renewcommand|url|href|vspace|hspace|setlength)\*?\s*(?:\[[^\]]*\])?\{[^{}]*\}', re.S)
TABLE = re.compile(r'\\begin\{(tabular\*?|tabularx|tabulary)\}.*?\\end\{\1\}', re.S)


def other(r, options, now):
    options = sorted(set(options) - {now})
    return r.choice(options) if options else None


def refs_like(s, key):
    head = re.match(r'[A-Za-z]*', key)[0]
    keys = re.findall(r'\\(?:ref|autoref|cref|Cref|eqref)\{([^{},]+)\}', s)
    return [k for k in keys if re.match(r'[A-Za-z]*', k)[0] == head]


KINDS = {  # name: (what is looked for, group 1 changes; what it becomes)
    'digit in the text': (r'(?<=[a-z,(] )(\d+\.\d+|\d{2,4})(?=[ ,.)%]|\\%| \$)', lambda r, m, s: m[1][:-1] + str((int(m[1][-1]) + r.randint(1, 8)) % 10)),
    'digit in a table': (r'(?<=[& ])(\d+\.\d+)(?= *(?:&|\\\\))', lambda r, m, s: m[1][:-1] + str((int(m[1][-1]) + r.randint(1, 8)) % 10)),
    'opposite word': (r'(?<=[a-z] )(' + '|'.join(OPPOSITE) + r')(?= [a-z])', lambda r, m, s: OPPOSITE[m[1]]),
    'word removed': (r'(?<=[a-z] )([a-z]{5,12} )(?=[a-z])', lambda r, m, s: ''),
    '"not" added': (r'(?<=[a-z] )(is|are|can|was|were)(?= [a-z])', lambda r, m, s: m[1] + ' not'),
    'sentence removed': (r'(?<=[a-z]\. )([A-Z][A-Za-z ,]{40,160}\. )(?=[A-Z])', lambda r, m, s: ''),
    'two words swapped': (r'(?<=[a-z] )([a-z]{4,10} [a-z]{4,10})(?= [a-z])', lambda r, m, s: ' '.join(reversed(m[1].split()))),
    'citation swapped': (r'\\cite[a-z]*\{([^{},]+)\}', lambda r, m, s: other(r, re.findall(r'\\cite[a-z]*\{([^{},]+)\}', s), m[1])),
    'sign in a formula': (r'(?<=[a-zA-Z0-9}] )([+-])(?= [a-zA-Z0-9\\])', lambda r, m, s: {'+': '-', '-': '+'}[m[1]]),
    'cross-reference swapped': (r'\\(?:ref|autoref|cref|Cref|eqref)\{([^{},]+)\}', lambda r, m, s: other(r, refs_like(s, m[1]), m[1])),
    'plural made singular': (r'(?<=[a-z] )([a-z]{5,12}[^sui\W]s)(?= [a-z])', lambda r, m, s: m[1][:-1]),
    'year of a reference': (None, None),
}


def body(name, s):
    """Copy of the text in which everything that is not printed as text is blank; the length stays."""
    s = QUIET.sub(lambda m: re.sub(r'[^\n]', '\0', m[0]), s)
    start = re.search(r'\\end\{abstract\}|\\maketitle(?!.*\\end\{abstract\})|\\section', s, re.S)  # behind the title block
    if r'\begin{document}' in s and start:
        s = re.sub(r'[^\n]', '\0', s[:start.start()]) + s[start.start():]
    return s


def change_year(r, texts, cited):
    found = []
    for name, s in texts.items():
        if name.endswith('.bib') and 'control' not in name.lower():
            for m in re.finditer(r'(?im)^\s*year\s*=\s*[{"]?(\d{4})', s):
                key = re.findall(r'@\w+\s*\{\s*([^,\s]+)\s*,', s[:m.start()])
                if key and key[-1] in cited:
                    found.append((name, m))
    if not found:
        return None
    name, m = r.choice(found)
    return name, m.start(1), m[1], str(int(m[1]) + r.choice((-2, -1, 1, 2)))


def hide_one(r, kind, texts, used):
    whole = '\n'.join(s for n, s in texts.items() if n.endswith('.tex'))
    if kind == 'year of a reference':
        return change_year(r, texts, {k.strip() for m in re.findall(r'\\cite[a-z]*\s*(?:\[[^\]]*\])*\{([^{}]+)\}', whole) for k in m.split(',')})
    places = []
    for name, s in texts.items():
        if name.endswith('.tex'):
            seen = body(name, s)
            tables = [m.span() for m in TABLE.finditer(seen)]
            for m in re.finditer(KINDS[kind][0], seen):
                in_table = any(a <= m.start() < b for a, b in tables)
                if in_table == (kind == 'digit in a table') and all(name != n or abs(m.start() - at) > APART for n, at in used):
                    places.append((name, m))
    r.shuffle(places)
    for name, m in places:
        new = KINDS[kind][1](r, m, body(name, whole))
        if new is not None and new != m[1]:
            return name, m.start(1), m[1], new
    return None


def hide(folder, seed, kinds):
    r, done, used = random.Random(seed), [], set()
    files = {p.relative_to(folder).as_posix(): p for p in sorted(folder.rglob('*')) if p.suffix in ('.tex', '.bib') and p.stat().st_size < 5e6}
    texts = {n: p.read_bytes().decode('utf-8', 'surrogateescape') for n, p in files.items()}
    for kind in kinds:
        spot = hide_one(r, kind, texts, used)
        if spot:
            name, at, old, new = spot
            s = texts[name]
            texts[name] = s[:at] + new + s[at + len(old):]
            line = s.count('\n', 0, at) + 1
            used.add((name, at))
            done.append({'kind': kind, 'file': name, 'line': line, 'old': old, 'new': new, 'around': s[max(0, at - 60):at] + '[[' + old + ']]' + s[at + len(old):at + len(old) + 60]})
    for n, p in files.items():
        p.write_bytes(texts[n].encode('utf-8', 'surrogateescape'))
    return done
