"""Read a paper (.docx or main .tex) into paper.json, the structure every other script uses.

usage: python read_paper.py PAPER -o WORK/paper.json
Prints an inventory and a "check by hand" list. Read both: they say what the scripts could not carry over."""
import argparse
from collections import Counter
from pathlib import Path

from common import plain, save_json
from tex_read import read_tex


def summary(doc):
    counts = Counter(b['type'] for b in doc['blocks'])
    print('source:', doc['source'], '\nblocks:', dict(counts), '\nreferences:', len(doc['refs']))
    for b in doc['front']:
        print(f"  front {b.get('role')}: {plain(b.get('inl'))[:100]}")
    for b in doc['blocks']:
        if b['type'] == 'heading':
            print('  ' + '  ' * b['level'] + f"{b['num'] or '-'} {plain(b['inl'])}")
        elif b['type'] in ('figure', 'table'):
            print(f"        [{b['type']} {b['num'] or '?'}] {plain(b['caption'])[:80]}")
        elif b['type'] == 'equation':
            print(f"        [equation {b['num'] or '-'}] {b['latex'][:80]}")
    print('CHECK BY HAND:', *(doc['report'] or ['nothing reported']), sep='\n  ')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('paper')
    ap.add_argument('-o', '--out', required=True)
    ap.add_argument('--root', help='LaTeX only: the folder that holds the whole project, when the main file uses ../')
    a = ap.parse_args()
    path, media = Path(a.paper), Path(a.out).resolve().parent / 'media'
    if path.is_dir():
        mains = [p for p in sorted(path.rglob('*.tex')) if '\\begin{document}' in p.read_text(encoding='utf-8', errors='replace')]
        if len(mains) != 1:
            raise SystemExit(f'{path} holds {len(mains)} main .tex files: name the right one' + ''.join(f'\n  {p}' for p in mains))
        path = mains[0]
    kind = path.suffix.lower()
    if kind == '.doc':
        raise SystemExit('old .doc file: save it as .docx in Word first')
    if kind not in ('.docx', '.dotx', '.docm', '.tex'):
        raise SystemExit(f'cannot read {kind}: give a .docx or the main .tex file')
    if Path(a.out).exists() or media.is_dir() and any(media.iterdir()):
        raise SystemExit(f'{a.out} or {media} exists already; choose a new folder, so that no corrections are lost')
    if kind == '.tex':
        doc = read_tex(path, a.root)
    else:
        from docx_read import read_docx  # needs lxml, a .tex paper does not
        doc = {**read_docx(path, media), 'media': str(media)}
    save_json(a.out, doc)
    summary(doc)


if __name__ == '__main__':
    main()
