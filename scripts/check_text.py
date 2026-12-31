"""Compare the words of the original paper with the converted paper, both ways and in order. Needs no other script's output.

usage: python check_text.py ORIGINAL RESULT [--with-refs] [--allow allow.txt] [--superscript-cites] [--root FOLDER]
Each side is a .docx or a main .tex. Compares every paragraph, cell, caption, heading and note: letters, capitals, punctuation,
numbers, superscripts, and the order. Leaves out only what a template changes: the form of citation marks, typed heading numbers,
the numbers after "Figure"/"Table"/"Section" (check_parts.py compares those), the mark after a run-in heading, quote and dash shapes.
Lines: CHANGED, MISSING, ADDED, MOVED. A "note:" line is information and does not fail the check.
allow.txt: one accepted difference per line, with the reason after " # ". Either a text that may be missing or extra,
or  old => new  for one replacement. It accepts only that difference, never the rest of the paragraph.
Exit code 0 only when nothing is changed, missing, added or moved."""
import argparse
import difflib
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from common import NOTES, read_text
from flatten import CITE, END, MARK, MATH, STRUCK, SUB, SUP, Block, flatten

SAME = {'“': '"', '”': '"', '„': '"', '’': "'", '‘': "'", '–': '-', '—': '-', '−': '-', '‑': '-', '‐': '-', '∗': '*', '⋯': '...', '•': '', '·': '⋅', '\u2061': '', '\u200b': '', '\xad': '', '\ufeff': '', '∣': '|', '‖': '|', 'ϵ': 'ε', 'ϕ': 'φ', 'μ': 'µ', '✔': '✓', '✘': '✗', '∅': '⌀', '⟨': '<', '⟩': '>', '∖': '\\', '⁄': '/'}
HARD, SOFT = '\ue120', '\ue121'  # block borders inside a joined stretch; SOFT beside an equation
HEAD_NUM = re.compile(r'^\s*(?:(?:\d+(?:\.\d+)*|[IVXLC]+|[A-H])[.)]\s+(?=\S)|(?:\d{1,2}(?:\.\d+)*|[A-Z](?:\.\d+)+|[IVX]{2,}|(?:Appendix|APPENDIX)\s+[A-Z][.:]?)\s+(?=[A-ZÀ-ÖØ-ÞĀ-Ž]))')
LIST_NUM = re.compile(r'^\s*(?:\(?(?:\d{1,2}|[a-z]|[ivx]+)[.)]|[•●▪◦–*-])\s+(?=\S)')
LABEL = re.compile(r'^\s*(?:abstract|key\s?words(?: and phrases)?|index terms)\s*(?:[-—–:.]+\s*|$)', re.I)
RAISED = str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ', '0123456789+-=()ni')
SHOW = {CITE: '[cite]', SUP: '^', SUB: '_', STRUCK: '[struck out]', HARD: ' | ', SOFT: ' ', **{v: f'[{k} no.]' for k, v in MARK.items()}}
MARKS = ''.join(MARK.values())
LONG_STRETCH = 3000  # tokens; above it an exact shortest comparison takes minutes


def norm(s):
    s = re.sub('[⁰¹²³⁴-⁾ⁿⁱ]+', lambda m: SUP + m[0].translate(RAISED), s).replace('º', '°')
    s = re.sub('[₀-₎]+', lambda m: SUB + unicodedata.normalize('NFKC', m[0]), s)
    s = re.sub(MATH + '(.*?)' + END, lambda m: re.sub(r'\s+', '', m[1]), s, flags=re.S)
    s = s.replace('′', "'").replace('″', "''")
    s = re.sub(SUP + "∘", '°', unicodedata.normalize('NFC', unicodedata.normalize('NFKC', s)))
    s = re.sub(r"['‘’]{2}", '"', s)
    for a, b in SAME.items():
        s = s.replace(a, b)
    s = re.sub(SUP + r"(?=[°'*†‡§¶\s\"]|$)", '', s)
    s = re.sub('-(?=-)', '', s)
    s = re.sub(CITE + r'(?:\s*(?:[,;-]|and)?\s*' + CITE + ')+', CITE, s)
    return re.sub(r'(?<![^\W_])\s+|\s+(?![^\W_])', '', re.sub(r'\s+', ' ', s)).strip()


class Line(str):
    """A normalised block; `lead` is where a run-in heading ends."""
    def __new__(cls, block):
        text = str(block)
        kind = getattr(block, 'kind', 'par')
        found = ''
        if kind in ('par', 'heading', 'title', 'abstract'):
            text = LABEL.sub('', text)
            text = re.sub('^' + MARK['sec'] + r'[.:]\s+', '', text) if kind == 'heading' else text  # a typed 'Appendix B: Data' reads like a reference
            short = kind in ('heading', 'title') or len(text) < 120 and text.rstrip()[-1:] not in '.;,:'
            m = short and HEAD_NUM.match(text) or LIST_NUM.match(text)
            found, text = (m[0].strip(), text[m.end():]) if m else ('', text)
        out = super().__new__(cls, norm(text))
        out.number, out.title = found, kind == 'heading' and getattr(block, 'sure', True)  # the typed number that was taken off
        out.what = getattr(block, 'what', '')
        lead = norm(LABEL.sub('', getattr(block, 'lead', ''))).rstrip('.:')
        out.kind, out.raw = kind, readable(str(block))
        out.bold = bool(lead) and lead == norm(LABEL.sub('', str(block))).rstrip('.:')  # all of it is bold or italic
        out.lead = len(lead) if lead and out.startswith(lead) and len(lead) < 200 else None
        return out


def readable(s):
    s = re.sub(f'[{MATH}{END}]', '', s)
    for a, b in SHOW.items():
        s = s.replace(a, b)
    return re.sub(r'\s+', ' ', s).strip()


TOKEN = re.compile(r'\d+(?:[.,]\d+)*|[^\W\d_]+|.', re.S)


def join(lines):
    """Tokens of several blocks in a row, with (token index -> block) and the places where a run-in heading ends."""
    tokens, owner, leads = [], [], set()
    for i, x in enumerate(lines):
        if i:
            tokens.append(SOFT if 'math' in (x.kind, lines[i - 1].kind) else HARD)
            owner.append(None)
        at = 0
        for t in TOKEN.findall(x):
            if x.lead is not None and at <= x.lead <= at + len(t):
                leads |= {len(tokens), len(tokens) + (at + len(t) == x.lead)}
            tokens.append(t)
            owner.append(i)
            at += len(t)
    return tokens, owner, leads


def flat(tokens):
    return norm(''.join(tokens).replace(HARD, ' ').replace(SOFT, '')).replace(' ', '\x00' if HARD in tokens and SOFT not in tokens else ' ')


def harmless(old, new, after_old, after_new, at_lead, names):
    """Differences that only the template makes. Returns None, '' or a note."""
    a, b = ''.join(old), ''.join(new)
    if at_lead and {a.strip(), b.strip()} <= {'', '.', ':'}:
        return ''
    if a.strip(HARD + SOFT + ' ') == b.strip(HARD + SOFT + ' ') and (HARD in a + b or SOFT in a + b):
        return ''
    if SOFT in a + b and re.sub(f'[ {SOFT}]', '', a) == re.sub(f'[ {SOFT}]', '', b):
        return ''
    if '' in (a.strip(HARD + ' '), b.strip(HARD + ' ')) and re.fullmatch(r'\s*\(?[a-h]\)\s*', (a + b).replace(HARD, ' ')):
        return f'the letter {readable(a + b)} of a part of a figure is printed on one side only'
    typed = r'\(?(?:\d+(?:\.\d+)*|[A-Z](?:\.\d+)*|[IVX]+)\)?'
    listed = typed + r'(?:(?:\s|,|and|to|–|-)*' + typed + ')*'  # '(7) and (8)'
    for x, y in ((a, b), (b, a)):
        if y and re.fullmatch(f'[{MARKS}]', y) and (re.fullmatch(typed if y != MARK['?'] else listed, x) or x and x in MARKS and MARK['?'] in (x, y)):
            return ''
    for x, after in ((b, after_new), (a, after_old)):
        x = x.strip()
        if not (a.strip() and b.strip()) and after == CITE and x in names:
            return f'a citation now {"prints" if x == b.strip() else "leaves out"} the names "{readable(x)}"'
    return None


def block_spans(owner):
    """{block: (its first token, its last token)}"""
    out = {}
    for t, k in enumerate(owner):
        if k is not None:
            out[k] = (out.get(k, (t,))[0], t)
    return out


def pair(A, B, names, allow, problems, extras, notes):
    """Compare two stretches of blocks that stand at the same place."""
    (ta, oa, la), (tb, ob, lb) = join(A), join(B)
    ops = difflib.SequenceMatcher(None, ta, tb, autojunk=len(ta) + len(tb) > LONG_STRETCH).get_opcodes()  # still every difference, but not always in the shortest form
    same = sum(o[2] - o[1] for o in ops if o[0] == 'equal')
    if A and B and same < 0.35 * min(len(ta), len(tb)):  # not the same text at all
        problems += [('MISSING', x.raw, []) for x in A if x not in allow]
        extras += [x.raw for x in B if x not in allow]
        return
    found, spans = {}, (block_spans(oa), block_spans(ob))
    for tag, a, b, c, d in ops:
        if tag == 'equal':
            continue
        old, new = ta[a:b], tb[c:d]
        why = harmless(old, new, (ta[b:] or [''])[0], (tb[d:] or [''])[0], a in la or c in lb, names)
        shown = readable(''.join(old)), readable(''.join(new))
        key = lambda t: norm(''.join(t).strip(HARD + SOFT))
        if why is not None:
            notes += [why] if why else []
            continue
        accepted = lambda t: not ''.join(t).strip(HARD + SOFT + ' ') or key(t) in allow
        if (key(old), key(new)) in allow or allow and accepted(old) and accepted(new):
            continue
        gone, came = ([k for k, (first, last) in span.items() if i <= first and last < j] for span, i, j in ((spans[0], a, b), (spans[1], c, d)))
        if gone and not key(new):
            problems += [('MISSING', A[k].raw, []) for k in gone if A[k] not in allow]
            continue
        if came and not key(old):
            extras += [B[k].raw for k in came if B[k] not in allow]
            continue
        near = next((oa[i] for i in (*range(a, len(oa)), *range(a - 1, -1, -1)) if oa[i] is not None), None)
        found.setdefault(near, []).append(shown)
    problems += [('CHANGED', A[k].raw if k is not None else '', diffs) for k, diffs in found.items()]


def without_letters(side, other):
    """'A Proof' is the first appendix when the other side has a heading 'Proof', whose letter is not typed there."""
    heads = {x for x in other if x.title}
    bare = lambda x: x.title and x not in heads and re.match(r'[A-Z] (?=\S)', x) and x[2:] in heads
    return [Line(Block(x[2:], 'heading:' + x.what)) if bare(x) else x for x in side]


def number_changed(a, b):
    """Texts are equal without the number at their start: is the number itself lost or another one?"""
    x, y = a.number.strip('().'), b.number.strip('().')
    if a.title or b.title or x == y:
        return False
    return x.isdigit() and y.isdigit() or (a.number or b.number).isdigit() and not (x and y)


def caption_order(A, B):
    """Captions that changed places among the tables, or among the figures."""
    out = []
    for what in ('tab', 'fig'):
        a, b = ([x for x in side if x.kind == 'caption' and x.what == what] for side in (A, B))
        a, b = [x for x in a if x in b], [x for x in b if x in a]
        out += [('MOVED', x.raw, []) for o in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if o[0] != 'equal' for x in a[o[1]:o[2]]]
    return out


def level_changed(same):
    """All headings of one level have to land on one level."""
    out, to, back = [], {}, {}
    for x, y in same:
        if x.title and not y.title and y.kind != 'cell':
            out.append(('CHANGED', x.raw, [('heading', 'plain text')]))
        elif x.kind == 'heading' and not x.title and y.kind == 'par' and (x.bold or x.raw.isupper()):
            out.append(('CHANGED', x.raw, [('looks like a heading', 'plain text')]))
        if x.title and y.title and x.what and y.what and (to.setdefault(x.what, y.what) != y.what or back.setdefault(y.what, x.what) != x.what):
            out.append(('CHANGED', x.raw, [(f'heading level {x.what}', f'level {y.what}, unlike the other headings of this level')]))
    return out


def compare(source, result, allow=frozenset(), names=frozenset(), notes=None):
    """Return (problems, extras): (kind, original text, differences) and the texts that only the result has."""
    A, B = ([x for x in map(Line, side) if x] for side in (source, result))
    A, B = (without_letters(x, y) for x, y in ((A, B), (B, A)))
    keywords = {x for x in A + B if x.what == 'keywords' and x in A and x in B}  # before or after the abstract is the template's choice
    A, B = ([x for x in side if x not in keywords] for side in (A, B))
    problems, extras, notes = caption_order(A, B), [], notes if notes is not None else []
    every = difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes()
    same = [(A[o[1] + k], B[o[3] + k]) for o in every if o[0] == 'equal' for k in range(o[2] - o[1])]
    problems += [('CHANGED', x.raw, [(x.number, y.number)]) for x, y in same if number_changed(x, y)] + level_changed(same)
    ops = [o for o in every if o[0] != 'equal']
    left, right = {i for o in ops for i in range(o[1], o[2])}, {j for o in ops for j in range(o[3], o[4])}
    both = Counter(A[i] for i in left) & Counter(B[j] for j in right)
    for i in sorted(left):
        if both[A[i]] > 0:
            both[A[i]] -= 1
            j = min((j for j in right if B[j] == A[i]), key=lambda j: abs(j - i))
            left.discard(i), right.discard(j)
            if 'caption' in (A[i].kind, B[j].kind):  # above or below the figure is the template's choice
                continue
            problems.append(('MOVED', A[i].raw, []))
    for _, a, b, c, d in ops:
        pair([A[i] for i in range(a, b) if i in left], [B[j] for j in range(c, d) if j in right], names, allow, problems, extras, notes)
    return problems, extras


def title_end(blocks):
    """Where the abstract or the first section starts."""
    return next((i for i, b in enumerate(blocks[:60]) if i and (b.kind == 'abstract' or LABEL.match(b) or b.kind == 'heading' and b.sure)), None)


def is_prose(block: Block) -> bool:
    """A sentence, not an address: most of its words are written small, and it ends like one ("A thesis submitted for the degree of .." is a line of the title page)."""
    found = re.findall(r"[^\W\d_][^\W\d_'-]+", str(block))
    small = sum(w.islower() for w in found)
    return small >= 6 and small > .6 * len(found) and (len(found) > 25 or str(block).rstrip()[-1:] in tuple('.!?:'))


def before_prose(blocks: list[Block], end: int) -> int:
    """Without an abstract the first sentence ends the title block: from there on every word is compared in its order."""
    if any(b.kind == 'abstract' for b in blocks[:end + 1]):
        return end
    return next((i for i, b in enumerate(blocks[1:end], 1) if is_prose(b)), end)


def has_title_block(path: str) -> bool:
    """A chapter of a thesis or a part of a paper has none."""
    return Path(path).suffix.lower() != '.tex' or bool(re.search(r'\\(?:title|author|maketitle|begin\s*\{(?:frontmatter|titlepage|abstract)\})', read_text(Path(path))))


def title_block(old, new, allow):
    """Authors and affiliations are arranged differently in every template, so only their words are compared. Returns (rest of old, rest of new, lost, added)."""
    here = [str(Line(b)) for b in new[:40]]
    at = lambda x: next((k for k, y in enumerate(here) if k and x[:60] in y), None)  # a label such as 'Summary.' may stand before it
    start = next(((i, at(x)) for i, x in enumerate(map(Line, old[:40])) if i and len(x) > 60 and at(x)), (1, 1))  # the first long text that both have ends the title block
    ends = [min(k, title_end(s) or k) if k > 1 else title_end(s) or 1 for s, k in zip((old, new), start)]
    sure = [title_end(s) for s in (old, new)]
    if all(sure) and Line(old[sure[0]])[:60] == Line(new[sure[1]])[:60]:  # both go on with the same abstract: a long address does not end the block
        ends = sure
    ends = [before_prose(s, k) for s, k in zip((old, new), ends)]
    keywords = lambda x: getattr(x, 'what', '') == 'keywords'  # they may stand before or after the abstract
    (a, rest_a), (b, rest_b) = (([x for x in s[1:k] if not keywords(x)], s[:1] + [x for x in s[1:k] if keywords(x)] + s[k:]) for s, k in zip((old, new), ends))
    skip = {'and', 'corresponding', 'author', 'authors', 'e', 'mail', 'email'} | {w for x in allow if isinstance(x, str) for w in x.split()}
    found = lambda x: re.findall(r'[^\W\d_](?:[^\W\d_]|[\'-])*|\d{2,}', norm(re.sub(SUP + r'(?:[\d,*]+|[a-z]\b)', ' ', x)))
    words = lambda blocks: list(dict.fromkeys(w for x in blocks for w in found(x)))
    wa, wb = words(a), words(b)
    total = [Counter(w for x in side for w in found(x)) for side in (old, new)]  # a name may move to another place, but it must not get lost
    return rest_a, rest_b, [w for w in wa if w not in wb and w not in skip and total[1][w] < total[0][w]], [w for w in wb if w not in wa and w not in skip and w not in total[0]]


def as_marks(text):
    """[cite] and | as the report prints them."""
    for sign, shown in SHOW.items():
        text = text.replace(shown, sign) if shown.startswith('[') else text
    return re.sub(r'\s*\|\s*', HARD, text) if text.strip() != '|' else HARD


def shorten(text, limit=400):
    return text if len(text) <= limit else text[:limit] + ' [... cut]'


def as_printed(old, new):
    """A line of the report is accepted only as a whole, in the words it was printed with."""
    return ('printed', *(re.sub(r'\s+', ' ', x.replace("\\'", "'")).strip() for x in (old, new)))


def without_accepted(problems, allow):
    """Take the accepted differences out; a problem without any left is gone."""
    out = []
    for kind, raw, diffs in problems:
        left = [d for d in diffs if as_printed(*d) not in allow]
        out += [(kind, raw, left)] if left or not diffs else []
    return out


def read_allow(path):
    out = set()
    for line in Path(path).read_text(encoding='utf-8-sig').splitlines() if path else []:
        text = line.split(' # ')[0].strip()
        if '=>' in text:
            old, new = text.split('=>', 1)
            out |= {(norm(as_marks(old)), norm(as_marks(new))), as_printed(old, new)}
        elif text and not re.search(r'\w', text):
            raise SystemExit(f'{path}: the line "{text}" would accept every lost sign of this kind; write  old words => new words  instead')
        elif text:
            out |= {text} if text.startswith('\\') else {norm(text), Line(Block(text))}
    return out


def cited_names(*papers):
    """The ways in which citations may print names, so that '[4]' -> 'Smith et al. (2019)' is told as a note."""
    out = set()
    for r in (r for p in papers for r in p.refs.values() if r.names):
        n = r.names
        out |= {norm(r.cited_as)} if r.cited_as else set()
        out |= {norm(x) for x in ([n[0]] if len(n) == 1 else [f'{n[0]} and {n[1]}', f'{n[0]} & {n[1]}'] if len(n) == 2 and n[1] != 'others' else [f'{n[0]} et al.'])}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('original')
    ap.add_argument('result')
    ap.add_argument('--with-refs', action='store_true', help='also compare the reference list word for word (only useful when its style does not change)')
    ap.add_argument('--superscript-cites', action='store_true', help='one side cites with raised numbers')
    ap.add_argument('--allow')
    ap.add_argument('--root', help='LaTeX: folder that holds the whole project, when the main file uses ../')
    ap.add_argument('--max', type=int, default=60)
    a = ap.parse_args()
    apart = all(str(p).lower().endswith('.tex') for p in (a.original, a.result))  # the place of a figure among the paragraphs is layout
    old, new = (flatten(p, a.superscript_cites, a.root, None, apart) for p in (a.original, a.result))
    if not old.blocks or not new.blocks:
        raise SystemExit('one side has no text: wrong file?')
    source, result = ([*p.blocks, *(Block(r.text, 'cell') for r in p.refs.values() if a.with_refs)] for p in (old, new))
    allow, notes = read_allow(a.allow), ['authors and affiliations are compared by words only: check their order and marks by eye']
    source, result, lost, added = title_block(source, result, allow) if has_title_block(a.original) or has_title_block(a.result) else (source, result, [], [])
    problems, extras = compare(source, result, allow, cited_names(old, new), notes)
    if lost or added:
        problems.insert(0, ('CHANGED', 'title block (authors, affiliations)', [(' '.join(lost), ' '.join(added))]))
    problems = without_accepted(problems, allow)
    strange = sorted('\\' + k for k in {**old.unknown, **new.unknown} if old.unknown[k] != new.unknown[k] and '\\' + k not in allow)
    for n in dict.fromkeys(NOTES + notes):
        print('note:', n)
    for kind, raw, diffs in problems[:a.max]:
        print(f'{kind}: {raw[:150]}')
        for before, after in diffs[:8]:
            print(f'      original {shorten(before)!r} -> result {shorten(after)!r}')
    for e in extras[:a.max]:
        print(f'ADDED: {e[:160]}')
    hidden = max(0, len(problems) - a.max) + max(0, len(extras) - a.max)
    if hidden:
        print(f'... and {hidden} more (use --max)')
    if strange:
        print('NOT CHECKED: LaTeX commands this script does not know. Look at each place, then put the command in the --allow file:', ' '.join(strange))
    count = lambda k: sum(p[0] == k for p in problems)
    print(f'\nblocks compared {len(source)} | changed {count("CHANGED")} | missing {count("MISSING")} | moved {count("MOVED")} | added {len(extras)}')
    sys.exit(bool(problems or extras or strange))


if __name__ == '__main__':
    main()
