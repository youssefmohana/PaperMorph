"""Check references, citations, cross-references and counts of the original paper against the result.

usage: python check_parts.py ORIGINAL RESULT [--aux FILE] [--superscript-cites] [--root FOLDER]
Each side is a .docx or a main .tex. --aux: the .aux file of the compiled result (render.py prints its place).
- references: every word and number of each original reference must be in the matching result reference, volume, number and pages in their own places, authors in the same order
- citations: the same references must be cited in the same order, footnotes included
- cross-references: the same figures, tables, equations and sections must be named in the same order
- tables: every value must stand in the same column of the same row
- links: every target must still be linked or printed
- counts: no picture, table or footnote may be lost
Exit code 0 only when all agree."""
import argparse
import difflib
import re
import sys
from collections import Counter
from pathlib import Path

from common import NOTES, read_text
from flatten import flatten, fold
from shapes import compare_shapes, lost_links

NOISE = set('and in of the a an on for to at doi https http org www vol no art others pp ed eds online available accessed arxiv preprint proc et al nd url'.split())


def words(s):
    return [re.sub(r'^((?:19|20)\d\d)[a-z]$', r'\1', w) for w in re.findall(r'\w+', fold(s.replace('–', '-').replace('_', ' '))) if w not in NOISE]


def outside_links(ref):
    """The numbers of a reference that do not only stand inside its DOI or web address."""
    return set(words(re.sub(r'(?i)(?:https?://|\bdoi\b[:.\s]*|\b10\.\d{4,}/)\S*', ' ', ref.text + ' ' + ref.optional)))


def match_refs(old, new):
    """Pair every original reference with the result reference that shares most words."""
    bags = {k: set(words(v.text + ' ' + v.optional)) for k, v in new.items()}
    pairs, free = {}, set(new)
    scores = sorted(((len(mine & bags[j]) / (len(mine | bags[j]) or 1), len(mine & bags[j]) / (len(mine) or 1), str(k), k, j) for k, v in old.items() for mine in [set(words(v.text))] for j in new), key=lambda x: (-x[0], x[2]))
    for _, share, _, k, j in scores:
        if k not in pairs and j in free and share > 0.4:
            pairs[k] = j
            free.discard(j)
    return pairs, free


def places(ref):
    """Volume, number and pages, each only when it is certain."""
    if ref.fields:
        found = {'volume': ref.fields.get('volume'), 'number': ref.fields.get('number') or ref.fields.get('issue'), 'pages': ref.fields.get('pages')}
    else:
        s = ref.text
        get = lambda p: (re.search(p, s) or [None, None])[1]
        both = re.search(r'(?<![\w.])(\d+)\s*\((?!(?:19|20)\d\d\))(\d+(?:[-–]\d+)?)\)', s)  # 034606 (2021) is a page and a year
        found = {'volume': get(r'\bvol\.?\s*(\w+(?:/\d+\.\d+)?)') or (both and both[1]), 'number': get(r'\bno\.?\s*(\d\w*)') or (both and both[2]), 'pages': get(r'\bpp?\.?\s*(\w?\d+(?:\s*[-–]+\s*\w?\d+)?)')}
        found['number'] = None if re.search(r'art(?:icle)?\.?\s*no', s, re.I) else found['number']
    return {k: re.sub(r'\W+', '-', v) for k, v in found.items() if v}


def author_order(a, b):
    """True when the names known from one side stand in another order on the other side."""
    known, typed = (a, b) if a.names else (b, a)
    if not known.names or fold(a.text) == fold(b.text):
        return False
    if typed.names:
        return [fold(n) for n in typed.names] != [fold(n) for n in known.names] and sorted(map(fold, typed.names)) == sorted(map(fold, known.names))
    text, at = fold(typed.text), 0
    for name in map(fold, known.names):  # one after the other: two authors may share a surname
        found = re.compile(r'(?<!\w)%s(?!\w)' % re.escape(name))
        here = found.search(text, at)
        if not here and found.search(text):
            return True
        at = here.end() if here else at
    return False


def author_details(a, b):
    """Initials that only one side has, and a lost or new 'et al.'."""
    given = lambda r: Counter(x for n in re.split(r'\s+and\s+', r.fields.get('author', '')) for x in re.findall(r'[^\W\d_]+', fold(n.partition(',')[2])))
    if a.fields.get('author') and b.fields.get('author'):
        gone, came = given(a) - given(b), given(b) - given(a)
        return [f'given names {sorted(gone)} -> {sorted(came)}'] if gone or came else []
    known, typed = (a, b) if a.fields.get('author') else (b, a)
    if not known.fields.get('author'):
        return []
    out, text = [], typed.text
    same_name = {}  # two authors may share a surname
    for n in re.split(r'\s+and\s+', known.fields['author']):
        last, comma, first = re.sub(r',\s*(?:Jr|Sr|I{2,3}|IV)\b\.?', '', n).partition(',')
        given_names = [w[0] for w in re.findall(r'[^\W\d_]+', fold(first))]
        if comma and given_names:
            same_name.setdefault(last.strip(), []).append(given_names)
    for last, mine in same_name.items():
        one = r'(?:[^\W\d_a-z][a-z]?\.[\s-]*)'
        before = [''.join(x) for x in re.findall(rf'((?:(?<![\w,.] )(?<!\w)[^\W\d_a-z][^\W\d_]+[ ~]+)?)({one}+){re.escape(last)}(?!\w)', text)]  # also Sergai A. Name
        before = [re.sub(r'([^\W\d_a-z])[^\W\d_]{2,}(?=[ ~])', r'\1.', x) for x in before]
        found = before or re.findall(rf'(?<!\w){re.escape(last)},\s*({one}+(?:[^\W\d_a-z](?=,))?)', text)
        there = [re.findall(r'[^\W\d_]', fold(re.sub(r'(?<=\w)[a-z](?=\.)', '', x))) for x in found]
        show = lambda people: ', '.join(' '.join(p).upper() for p in people)
        if there and sorted(there) != sorted(mine):
            out.append(f'initials of {last}: {show(mine)} on one side, {show(there)} on the other')
    short = lambda r: bool(re.search(r'\bet al\b|\bothers\b', r.fields.get('author', '') or r.text))
    return out + (['"et al." is only on one side'] if short(known) != short(typed) else [])


def check_refs(old, new):
    pairs, free, bad = *match_refs(old, new), 0
    for k, v in old.items():
        if k not in pairs:
            print(f'REFERENCE MISSING [{k}] {v.text[:140]}')
            bad += 1
            continue
        w = new[pairs[k]]
        a, b, a_all, b_all = words(v.text), words(w.text), words(v.text + ' ' + v.optional), words(w.text + ' ' + w.optional)
        joined_a, joined_b = ''.join(a_all), ''.join(b_all)
        lost = [x for x in dict.fromkeys(a) if x not in b_all and (x.isdigit() or len(x) > 1 and x not in joined_b)]
        lost += [x for x in dict.fromkeys(a) if x.isdigit() and x not in lost and x in outside_links(v) and x not in outside_links(w)]
        given = {w for n in re.split(r'\s+and\s+', v.fields.get('author') or w.fields.get('author', '')) for w in words(n.partition(',')[2] or ' '.join(n.split()[:-1])) if w[:1] in b_all}  # a style may shorten given names
        lost = [x for x in lost if x not in given]
        extra = [x for x in dict.fromkeys(b) if x not in a_all and (x.isdigit() or len(x) > 1 and x not in joined_a)]
        pa, pb = places(v), places(w)
        wrong = [f'{n} {pa[n]} -> {pb[n]}' for n in pa if n in pb and pa[n].lower() != pb[n].lower()]
        wrong += ['authors in another order'] if author_order(v, w) else []
        wrong += author_details(v, w)
        if lost or extra or wrong:
            bad += 1
            print(f'REFERENCE [{k}] -> {pairs[k]}:' + (f' lost {lost[:8]}' if lost else '') + (f' added {extra[:8]}' if extra else '') + (f' wrong place: {"; ".join(wrong)}' if wrong else ''))
    for j in free:
        print(f'REFERENCE ADDED {j}: {new[j].text[:100].strip()}')
    return pairs, bad + len(free)


def not_printed(new, aux):
    """Fields of the .bib that the style of the template leaves out of the printed list."""
    bbl = Path(aux).with_suffix('.bbl') if aux else None
    if not bbl or not bbl.is_file() or '\\field{' in (text := read_text(bbl)):
        return []  # biblatex keeps every field there
    signs = lambda x: re.sub(r'[\W_]|textsubscript|textsuperscript|ensuremath', '', x)
    flat = lambda x: re.sub(r'[\s{}\\–—-]', '', x).lower()
    printed, exact, out = flat(text), signs(text), []
    small = [i for i, r in new.items() if signs(r.fields.get('title', '')) not in exact and signs(r.fields.get('title', '')).lower() in exact.lower()]
    if small:
        out.append(f'the style changes capitals in the titles of {len(small)} references ({", ".join(small[:4])}): look at names and short forms such as DNA, and put braces around them in the .bib')
    for k in ('doi', 'url', 'eprint', 'eid', 'number', 'pages', 'note', 'year'):
        gone = [i for i, r in new.items() if r.fields.get(k) and flat(r.fields[k]) not in printed]
        out += [f'the printed list leaves out "{k}" of {len(gone)} references ({", ".join(gone[:4])}): is that the style of the template?'] if gone else []
    return out


def check_sequence(name, old, new):
    bad = 0
    for tag, a, b, c, d in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag != 'equal':
            bad += 1
            show = lambda seq: ' '.join(map(str, seq[:10])) or '(nothing)'
            print(f'{name} number {a + 1}: original {show(old[a:b])} -> result {show(new[c:d])}')
    return bad


def check_mentions(old, new):
    """Compare the numbers; with labels on one side (not compiled) every label must always stand for the same number."""
    a, b = old.mentions, new.mentions
    if old.linked and [n for _, n in a] == [n for _, n in new.keys]:
        return 0  # two LaTeX sources with the same labels in the same order: the numbers follow from them
    if old.linked == new.linked:
        return check_sequence('CROSS-REFERENCE', [' '.join(x) for x in a], [' '.join(x) for x in b])
    print('note: one side is LaTeX that was not compiled, so its labels were compared by consistency only (give --aux for the numbers)')
    to, back, x, y = {}, {}, [], []
    for (ka, na), (kb, nb) in zip(a, b):
        kind = ka if ka != '?' else kb
        x.append(f'{kind} {na}')
        good = '?' in (ka, kb) or ka == kb
        good = good and to.setdefault((kind, na), nb) == nb and back.setdefault((kind, nb), na) == na
        y.append(x[-1] if good else f'{kb} {nb}')
    return check_sequence('CROSS-REFERENCE', x + [' '.join(m) for m in a[len(b):]], y + [' '.join(m) for m in b[len(a):]])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('original')
    ap.add_argument('result')
    ap.add_argument('--aux', help='.aux file of the compiled result')
    ap.add_argument('--superscript-cites', action='store_true')
    ap.add_argument('--root')
    a = ap.parse_args()
    apart = all(Path(p).suffix.lower() == '.tex' for p in (a.original, a.result))
    old, new = flatten(a.original, a.superscript_cites, a.root, None, apart), flatten(a.result, a.superscript_cites, a.root, a.aux, apart)
    cited = {k for p in (old, new) for k in [*p.cites, *p.nocite]} | {k for p in (old, new) if '*' in p.nocite for k in p.refs}
    keep = lambda p: {k: r for k, r in p.refs.items() if not r.fields or k in cited}  # a .bib file may hold more than the paper cites
    pairs, bad = check_refs(keep(old), keep(new))
    back = {v: k for k, v in pairs.items()}
    if old.refs and not old.cites:
        print('note: no citations were recognised in the original; compare the citations by eye')
        bad += 1
    else:
        line = lambda groups, name: [x for g in groups for x in sorted(map(name, g), key=str)]  # the order inside one bracket belongs to the style
        bad += check_sequence('CITATION', line(old.groups, lambda c: c), line(new.groups, lambda c: back.get(c, f'?{c}')))
    bad += check_mentions(old, new)
    for k in ('pictures', 'tables', 'footnotes'):
        if new.counts[k] < old.counts[k]:
            bad += 1
            print(f'COUNT {k}: original {old.counts[k]} -> result {new.counts[k]}')
    if len(old.shapes) == len(new.shapes):
        found = compare_shapes(old.shapes, new.shapes)
    else:
        found = []
        print(f'note: {len(old.shapes)} tables became {len(new.shapes)}, so the place of each value was not compared: check the tables by eye')
    found += [f'LINK LOST: {x}' for x in lost_links(old, new)]
    bad += len(found)
    print(*found, sep='\n', end='\n' * bool(found))
    for name, a_n, b_n in (('equations with a number', old.numbered, new.numbered), ('different pictures', len(old.images), len(new.images))):
        if a_n != b_n and (b_n < a_n or 'number' in name):
            bad += 1
            print(f'COUNT {name}: original {a_n} -> result {b_n}')
    for n in dict.fromkeys(NOTES + not_printed(keep(new), a.aux)):
        print('note:', n)
    print(f'\nreferences {len(keep(old))} -> {len(keep(new))} | citations {len(old.cites)} -> {len(new.cites)} | cross-references {len(old.mentions)} -> {len(new.mentions)}')
    print('counts:', ' | '.join(f'{k} {old.counts[k]} -> {new.counts[k]}' for k in old.counts), '\nproblems:', bad)
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
