"""A reference list without its .bib gets the style of the new template.

Every \\bibitem is taken apart by strict patterns into a .bib entry. Then the new style prints the entries, and each print is compared
with the author's own line: a word or number that is lost, new or counted differently sends that entry back to its typed form.
Nothing is looked up, completed or corrected here."""
import re
import shutil
import tempfile
from collections import Counter
from pathlib import Path
from typing import Optional

from bbl import ITEM, cited_keys
from frame_bib import CONTROL, control_entry
from render import run
from tex_source import balanced, strip_comments

LIST = re.compile(r'\\begin\s*\{thebibliography\}\s*(?:\{[^{}]*\})?(.*?)\\end\s*\{thebibliography\}', re.S)
LONGEST = 3000  # letters of one reference
ENOUGH = 0.8  # below this share the whole list stays as typed: a mixed list looks worse than an old one
FILE = 'references'
LABELS = set('in and vol volume no number pp page pages others et al ed edn edition'.split())  # words that a style adds or drops
SHORT = set('jan feb mar apr may jun jul aug sep sept oct nov dec'.split())
FONTS = ('em', 'it', 'sl', 'sc', 'bf', 'rm', 'tt', 'sf')
COMMAND = r'\\(?:[A-Za-z]+\*?|.)'
ACCENT = re.compile(r'\{\\[`\'^"~=.]\s*(?:\\?[A-Za-z]|\{\\?[A-Za-z]\})\}|\\[`\'^"~=.]\s*(?:\\?[A-Za-z](?![A-Za-z])|[A-Za-z]|\{\\?[A-Za-z]\})|\{\\[uvHcdbkrt]\s*(?:\s\\?[A-Za-z]|\{\\?[A-Za-z]\})\}|\\[uvHcdbkrt]\s*\{\\?[A-Za-z]\}|\{\\(?:o|O|l|L|ss|ae|AE|oe|OE|aa|AA|i|j|dj|DJ)\}|\\(?:o|O|l|L|ss|ae|AE|oe|OE|aa|AA)(?:\{\}|\s+|(?![A-Za-z]))')
UPPER, LOWER = 0xF000, 0xF400  # accents stand as one sign each while names are split
CAP = '[A-ZÀ-ÖØ-ÞĀ-Ž\uf000-\uf3ff]'
LETTER = '[A-Za-zÀ-ÖØ-öø-ɏ\uf000-\uf7ff]'
INITIALS = rf'(?:{CAP}{LETTER}?\.[\s-]*)+'
PART = "[A-Za-zÀ-ÖØ-öø-ɏ\uf000-\uf7ff'’`-]+"  # one class and one space between: long lists must not make the search explode
SURNAME = rf'{PART}(?: {PART}){{0,3}}'
GROUP = re.compile(r'(?i)\b(?:collaboration|team|group|consortium|organi[sz]ation|association|institute|committee|inc|ltd|openai|google|microsoft)\b')
EMPH = r'(?:\\(?:emph|textit|textsl)\s*\{(?P<%s>[^{}]+)\}|\{\s*\\(?:em|it|sl|itshape)\b\s*(?P<%sb>[^{}]+)\})'
MONTH = r'(?:(?P<month>(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?)\s+)?'
DASH = r'\s*(?:--?-?|–|—)\s*'
PAGES = rf'(?P<pages>[A-Za-z]?\d+(?:{DASH}[A-Za-z]?\d+)?)'
YEAR = r'(?P<year>(?:1[89]|20)\d\d)'
VOLUME = r'(?:vol\.\s*)?(?:\\textbf\s*\{\s*|\{\s*\\bf\s*)?(?P<volume>[A-Z]?\d+)\s*\}?'
JOURNAL = re.compile(EMPH % ('name', 'name') + rf'\s*,?\s*{VOLUME}\s*(?:\((?P<number>[\w/-]+)\)|,\s*no\.\s*(?P<numberb>[\w/-]+))?\s*(?:[:,]\s*(?:pp?\.\s*|pages\s*)?{PAGES})?\s*(?:,\s*{MONTH}{YEAR}|\({YEAR.replace("year", "yearb")}\))\.?')
LNCS = re.compile(rf'(?P<name>[A-Z][^\\{{}}$\d]*?)\s*{VOLUME}\s*(?:\((?P<number>[\w/-]+)\))?\s*,\s*{PAGES}\s*\({YEAR}\)\.?')
MEETING = re.compile(r'[Ii]n:?\s+' + EMPH % ('name', 'name') + rf'\s*,\s*(?:(?:pp?\.|pages?)\s*{PAGES}\s*[,.]\s*)?(?:(?P<publisher>[A-Z][^\\{{}}$\d,]*)\s*,\s*)?{MONTH}{YEAR}\.?')
BOOK = re.compile(rf'(?P<publisher>[A-Z][^\\{{}}$\d,]*)\s*,\s*{YEAR}\.?')
LINK = re.compile(r'(?:^|(?<=[.\s]))(?:(?:URL|DOI:?|doi:?)\s+)?\\(?:url|doi)\s*\{')
LAST_YEAR = re.compile(rf'^(?P<how>.*?)[\s,.]*(?:(?:^|,)\s*{MONTH}{YEAR}|\({YEAR.replace("year", "yearb")}\))\.?$', re.S)


def simple(text: str) -> str:
    """One line without the commands that print nothing."""
    text = re.sub(r'\\penalty\s*-?\d+\s*|\\natexlab\s*\{[^{}]*\}|\\(?:urlprefix|providecommand)(?![A-Za-z])|\\/', '', strip_comments(text))
    text = re.sub(r'\\BIBentry\w+\s*|\\hskip\s+[^\\]*?\\relax\s*', ' ', text)
    text = re.sub(r'(?<!\d)((?:19|20)\d\d)\{[a-z]\}', r'\1', text)  # 2023{a}: the letter belongs to the old labels
    text = re.sub(r'(?<=\d)\\,(?=\d{3}(?!\d))', '', text)  # 17\,981 is one number
    text = re.sub(r'\\mbox\s*\{([^{}\\]*)\}', r'\1', re.sub(r'\{\s*(and|\\&)\s*\}', r'\1', text))
    return re.sub(r'\s+', ' ', re.sub(r'(?<!\\)~|\\[ ,;]', ' ', text)).strip()


def hide_accents(text: str) -> tuple[str, dict[str, str]]:
    back: dict[str, str] = {}

    def one(m: re.Match) -> str:
        letter = re.sub(r'[^A-Za-z]', '', m[0])[-1:]
        sign = chr((UPPER if letter.isupper() else LOWER) + len(back))
        back[sign] = m[0] if m[0].startswith('{') else '{' + m[0].strip() + '}'
        return sign
    return ACCENT.sub(one, text), back


def words(text: str) -> Counter:
    return Counter(word_list(text))


def word_list(text: str, labels: bool = False) -> list[str]:
    """The words and numbers a reader sees, in order; a hidden command name is none."""
    text = re.sub(r'\\(?:url|href|doi|path)\s*(?=\{)|(?<=\\end)\{\w+\}', ' ', text)
    text = re.sub(COMMAND, lambda m: ' ' if m[0][1:2].isalpha() and (len(m[0]) > 3 or m[0][1:] in FONTS) else m[0], text)  # accents and \o stay as letters
    text = re.sub(r'(?<!\w)((?:19|20)\d\d)[a-z](?!\w)', r'\1', re.sub(r'(?<=\d),(?=\d{3}(?!\d))', '', text))  # 2021a: the letter belongs to the old labels
    text = re.sub(r"[{}\\\"'`^~=’“”$]|\.(?!\s*[a-z]?\d)", '', re.sub(r'(?<=\w)-\s+(?=\w)', '-', text))
    text = re.sub(r'(?<!\w)p{1,2}\.\s*(?=[A-Za-z]?\s?\d)', '', text)  # p. 12: a label, but P. Roe is a name
    return [w for w in re.findall(r'\w+', text.lower()) if labels or w not in LABELS]


def people(text: str) -> Optional[str]:
    """'K.~Arakawa, J. Roe and A. Poe' as BibTeX wants it, or None when one name is not certain."""
    text, back = hide_accents(re.sub(r'^\{\s*\\sc\b\s*(.*)\}$', r'\1', text.strip(' ,.')).replace(r'\&', '&'))
    text = re.sub(r'\{((?:[^{}\\])*)\}', r'\1', text).strip(' ,.')
    text += '.' if re.search(rf'(?<!{LETTER}){CAP}$', text) else ''
    text, more = re.subn(r',?\s*(?:and\s+)?(?:\\emph\s*\{\s*et al\.?\s*\}|\{\\(?:em|it)\s+et al\.?\s*\}|et al\.?|(?:and\s+)?others)$', '', text)
    if not text or re.search(r'[\\{}$\d:()]', text):
        return None
    text = re.sub(r'\s*;\s*(?:and\s+)?', ', ', text)  # Gao, W.; and Udell, M.
    parts = [x.strip() for x in re.split(r',?\s+(?:and|&)\s+|,\s*', text) if x.strip()]
    if len(parts) % 2 == 0 and all(re.fullmatch(INITIALS, x) for x in parts[1::2]):  # Last, F. M., Last, F.
        names = [f'{a}, {b}' if re.fullmatch(SURNAME, a) else None for a, b in zip(parts[::2], parts[1::2])]
    else:
        names = ['{' + parts[0] + '}'] if len(parts) == 1 and re.fullmatch(rf'{CAP}{PART}', parts[0]) else [person(x) for x in parts]
    if not names or None in names:
        return None
    joined = ' and '.join(names + (['others'] if more else []))
    return ''.join(back.get(c, c) for c in joined)


def person(name: str) -> Optional[str]:
    if GROUP.search(name):
        return '{' + name + '}'
    m = re.fullmatch(rf'({INITIALS})({SURNAME})', name)
    if m:
        return f'{m[2].strip()}, {m[1].strip()}'
    full = re.fullmatch(rf'{CAP}(?:{PART[:-1]}|\.)*(?: (?:{PART[:-1]}|\.)+){{1,4}}', name)
    if not full or not re.match(CAP, name.split()[-1]) or name.split()[-1] in ('Jr.', 'Sr.', 'II', 'III'):
        return None
    middle = [w for w in name.split()[1:-1] if re.match(CAP, w) and len(w.strip('.')) > 1]
    return '{' + name + '}' if middle else name  # Yazan Abu Farha: nobody can tell where the family name begins, so it is printed in full


def year_last(item: str) -> str:
    """'Authors. 2012. \\newblock Title.' and 'Authors (2021a). \\newblock Title.' with the year at the end, where the patterns look for it."""
    m = re.match(r'(.+?)[\s.,]+\(?((?:19|20)\d\d)[a-z]?\)?\s*\.?\s*(?=\\newblock)', item)
    if not m or r'\newblock' in m[1]:
        return item
    rest = item[m.end():].strip()
    tail = LINK.search(rest)
    main, note = (rest[:tail.start()], rest[tail.start():]) if tail else (rest, '')
    main = re.sub(r'[\s.]*(?:\\newblock\s*)*$', '', main)
    known = re.search(r'(?:,\s*(?:\w+\.?\s+)?|\()%s\)?$' % m[2], main)
    return f'{m[1]}. {main}' + ('' if known else (r'. \newblock ' if main.count(r'\newblock') < 2 else ', ') + m[2]) + '. ' + note


def pieces(item: str) -> Optional[tuple[str, str, str]]:
    """(authors, title, the rest), by the three usual ways to print a reference."""
    item = year_last(item)
    blocks = [b.strip() for b in re.split(r'\\newblock\b', item) if b.strip(' .')]
    quoted = re.fullmatch(r"(.+?),?\s*``(.+?)[,.]?''\s*,?\s*(.+)", item)
    if quoted:
        return quoted[1], quoted[2], re.sub(r'\s*\\newblock\b\s*', ' ', quoted[3])
    book = re.fullmatch(r'(.+?),\s*\{\\em\s+([^{}]+)\}\s*\.?', blocks[0]) if len(blocks) == 2 else None
    if book:  # Authors, {\em Title}. \newblock Publisher, 2005.
        return book[1], book[2], blocks[1]
    dated = re.fullmatch(r'(.+?),\s*((?:19|20)\d\d)\.?', blocks[1]) if len(blocks) > 1 and (len(blocks) == 2 or LINK.match(blocks[2])) else None
    if dated:  # Authors. \newblock Title, 2023. \newblock URL ...
        return blocks[0], dated[1], ' '.join([dated[2] + '.', *blocks[2:]])
    if len(blocks) >= 3:
        return blocks[0], blocks[1], ' '.join(blocks[2:])
    lncs = re.fullmatch(r'([^:$]+?):\s+(\{[^{}]+\}(?=\s*\()|[^{}]+?(?=\s\((?:19|20)\d\d\)\.)|.+?[^A-Z\s](?=\.\s+[A-Z\\]))\.?\s+(.+)', item)
    return (lncs[1], re.sub(r'^\{([^{}]*)\}$', r'\1', lncs[2]), lncs[3]) if lncs else None


def venue(rest: str) -> Optional[tuple[str, dict[str, str]]]:
    """Kind and fields of what stands behind the title. What fits no pattern is kept as typed in howpublished and note."""
    tail = LINK.search(rest)
    note = rest[tail.start():].strip(' .') if tail else ''
    main = (rest[:tail.start()] if tail else rest).strip()
    for kind, holder, pattern in (('article', 'journal', JOURNAL), ('inproceedings', 'booktitle', MEETING), ('article', 'journal', LNCS), ('book', '', BOOK)):
        if m := pattern.fullmatch(main):
            got = {k.removesuffix('b') if k in ('nameb', 'numberb', 'yearb') else k: v.strip() for k, v in m.groupdict().items() if v}
            if 'name' in got:
                got[holder] = got.pop('name').strip(' ,')
            if 'pages' in got:
                got['pages'] = re.sub(DASH, '--', got['pages'])
            return kind, {**got, **({'note': note} if note else {})}
    m = LAST_YEAR.match(main)
    if not main and not note:
        return None
    how = (m['how'] if m else main).strip(' ,.')
    got = {'howpublished': how, 'month': m['month'] or '' if m else '', 'year': (m['year'] or m['yearb']) if m else '', 'note': note}
    return 'misc', {k: v for k, v in got.items() if v}


def entry(item: str) -> Optional[tuple[str, dict[str, str]]]:
    parts = pieces(item) if len(item) < LONGEST else None
    authors = people(parts[0]) if parts else None
    found = venue(parts[2]) if authors else None
    if not found:
        return None
    title = re.sub(r'^(?:\\emph\s*|\\textit\s*)?\{\s*(?:\\(?:em|it)\b\s*)?([^{}]*)\}$', r'\1', parts[1].strip(' .,')).strip(' .,')
    fields = {'author': authors, 'title': '{' + title + '}', **found[1]}
    whole = all(balanced('{' + v + '}', 0) == len(v) + 2 for v in fields.values())
    return (found[0], fields) if title and whole else None


def written(key: str, kind: str, fields: dict[str, str]) -> str:
    return '@%s{%s,\n%s\n}\n' % (kind, key, ',\n'.join(f'  {k} = {{{v}}}' for k, v in fields.items()))


def as_typed(key: str, item: str) -> str:
    return written(key, 'misc', {'note': re.sub(r'\s*\\newblock\b\s*', ' ', item).strip().removesuffix('.')})


def printed(entries: dict[str, str], style: Path) -> dict[str, str]:
    """What the new style makes of the entries: key -> printed line."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        shutil.copy(style, folder)
        ieee = style.stem == 'IEEEtran'  # its settings as frame.py writes them: names, not dashes, for a repeated author
        (folder / f'{FILE}.bib').write_text((control_entry('\\url') if ieee else '') + '\n'.join(entries.values()), encoding='utf-8')
        (folder / 'x.aux').write_text('\\relax\n' + ''.join(f'\\citation{{{k}}}\n' for k in ([CONTROL] if ieee else []) + list(entries)) + f'\\bibstyle{{{style.stem}}}\n\\bibdata{{{FILE}}}\n', encoding='utf-8')
        run(['bibtex', 'x'], folder)
        made = folder / 'x.bbl'
        text = made.read_text(encoding='utf-8', errors='replace') if made.is_file() else ''
    found = list(ITEM.finditer(text))
    ends = [m.start() for m in found[1:]] + [text.find(r'\end{thebibliography}')]
    return {m[2].strip(): simple(text[m.end():e]).replace(r'\newblock', ' ') for m, e in zip(found, ends)}


def names_kept(line: str, fields: dict[str, str]) -> bool:
    """Titles stand in the line whole, also with their "no", "in" and "and", and start where the author starts them."""
    every = word_list(line.replace(r'\newblock', ' '), True)
    for name in ('title', 'booktitle', 'journal'):
        piece = word_list(fields.get(name, ''), True)
        if piece and not any(every[i:i + len(piece)] == piece for i in range(len(every) - len(piece) + 1)):
            return False
    return True


def same(item: str, fields: dict[str, str], line: str) -> bool:
    """Every word and number of the typed line is printed, as often as before, and nothing else."""
    typed, new = words(item.replace(r'\newblock', ' ')), words(line)
    if not names_kept(item, fields) or not names_kept(line, fields):
        return False
    given = Counter(w for n in fields['author'].split(' and ') for w in words(n.partition(',')[2] or ' '.join(n.split()[:-1])))
    lost, extra = typed - new, new - typed
    for w in list(lost):
        if w == fields.get('year') and new[w]:  # the old style printed the same year twice
            lost[w] = 0
        for _ in range(lost[w] if w in given else 0):
            first = next((x for x, n in extra.items() if n > 0 and len(x) == 1 and w.startswith(x)), None)
            if first:
                lost[w] -= 1
                extra[first] -= 1
        if lost[w] > 0 and w[:3] in SHORT and any(x[:3] == w[:3] for x in extra):  # January -> Jan.
            lost[w] -= 1
            extra = Counter({x: n for x, n in extra.items() if x[:3] != w[:3]})
    return not +lost and not +extra


def listed(source: str) -> dict[str, str]:
    """{key: typed reference} of the list in this source; empty when there is none or a key stands twice."""
    found = LIST.search(source)
    marks = list(ITEM.finditer(found[1])) if found else []
    ends = [m.start() for m in marks[1:]] + [len(found[1]) if found else 0]
    items = {m[2].strip(): simple(found[1][m.end():e]) for m, e in zip(marks, ends)}
    return items if len(items) == len(marks) else {}


def with_bib(source: str, items: dict[str, str]) -> str:
    """The source with \\bibliography in the place of the typed list; what nobody cites stays in the list."""
    found = LIST.search(source)
    unused = [k for k in items if k not in cited_keys(source)]
    return source[:found.start()] + (f'\\nocite{{{",".join(unused)}}}\n' if unused else '') + f'\\bibliography{{{FILE}}}' + source[found.end():]


def restyle(source: str, style: Path) -> Optional[tuple[str, str, str]]:
    """(source with \\bibliography in the place of the typed list, text of the .bib, a line for the report), or None: the list stays."""
    items = listed(source)
    if not items or not shutil.which('bibtex') or not style.is_file():
        return None
    parsed = {k: e for k, v in items.items() if (e := entry(v))}
    lines = printed({k: written(k, *e) for k, e in parsed.items()}, style) if len(parsed) >= ENOUGH * len(items) else {}
    good = {k for k, e in parsed.items() if k in lines and same(items[k], e[1], lines[k])}
    if len(good) < ENOUGH * len(items):
        return None
    bib = '\n'.join(written(k, *parsed[k]) if k in good else as_typed(k, v) for k, v in items.items())
    kept = [k for k in items if k not in good]
    say = f'the paper has no .bib: {len(good)} of {len(items)} references were set in the new style, each compared word by word with the author\'s line' + (f'; as typed: {", ".join(kept)}' if kept else '')
    return with_bib(source, items), bib, say
