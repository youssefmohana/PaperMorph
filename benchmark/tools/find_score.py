"""Round 4: which hidden changes did each side report? usage: find_score.py R4 > scores.txt (writes R4/pairs-round4.json when R4/cost.json is there)
A hidden change is found when an entry names its line (2 lines of room) in its file, or quotes its place, and shows the changed words."""
import json
import pathlib
import re
import sys

ROOM = 2


def plain(s):
    return re.sub(r'\s+', ' ', re.sub(r'[{}$~\\\\]', ' ', str(s or ''))).strip().lower()


def words(s):
    return re.findall(r'[\w.+-]+', plain(s))


def shows(hit, entry):
    """The entry shows the old text in the original or the new text in the new version."""
    old, new = plain(hit['old']), plain(hit['new'])
    was, now = plain(entry.get('original')), plain(entry.get('new'))
    if was == now:
        return False
    has = lambda text, part: re.search(r'(?<!\w)' + re.escape(part) + r'(?!\w)', text)
    if not new:  # something is gone
        first = ' '.join(old.split()[:4])
        return bool(has(was, first)) and len(re.findall(re.escape(first), was)) > len(re.findall(re.escape(first), now))
    return bool(has(was, old) or has(now, new))


def quotes(hit, entry):
    before = words(hit['around'].split('[[')[0])[1:][-3:]
    text = ' '.join(words(entry.get('original')) + ['|'] + words(entry.get('new')))
    return len(before) >= 2 and ' '.join(before) in text


def score(hidden, found):
    left, got = list(found), []
    for h in hidden:
        same_file = lambda e: pathlib.PurePath(str(e.get('file', 'main.tex'))).name == pathlib.PurePath(h['file']).name
        near = lambda e: same_file(e) and str(e.get('line', '')).strip().isdigit() and abs(int(e['line']) - h['line']) <= ROOM
        hit = next((e for e in left if (near(e) or quotes(h, e)) and shows(h, e)), None)
        if hit:
            left.remove(hit)
            got.append(h['kind'])
    return got, left


def main():
    root = pathlib.Path(sys.argv[1])
    hidden, out = json.loads((root / 'hidden.json').read_text('utf8')), {}
    cost = json.loads((root / 'cost.json').read_text('utf8')) if (root / 'cost.json').is_file() else {}
    for paper, changes in hidden.items():
        out[paper] = {}
        for side, name in (('k', 'with'), ('p', 'alone')):
            file = root / 'runs' / f'{paper}-{side}' / 'work' / 'found.json'
            found = json.loads(file.read_text('utf8')) if file.is_file() else []
            got, left = score(changes, found)
            missed = [h for h in changes if h['kind'] not in got]
            out[paper][name] = {'hidden': len(changes), 'found': len(got), 'share': round(100 * len(got) / len(changes), 1), 'others': len(left), **cost.get(f'{paper}-{side}', {})}
            print(paper, name, f'{len(got)}/{len(changes)}', 'others', len(left), '' if file.is_file() else 'NO ANSWER FILE')
            for h in missed:
                print('   MISSED', h['kind'], h['file'], h['line'], ascii(h['around']), '->', ascii(h['new']))
            for e in left:
                print('   OTHER', ascii(e)[:400])
    if cost:
        (root / 'pairs-round4.json').write_text(json.dumps(out, indent=1), 'utf8')


if __name__ == '__main__':
    main()
