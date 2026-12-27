"""Print the table of the test papers from results/*.json. usage: python benchmark/tools/table.py"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parents[1]
KINDS = ('changed', 'missing', 'moved', 'added')


def load(name):
    return {r['id']: r for r in json.loads((HERE / 'results' / name).read_text('utf8'))}


def cell(r):
    if 'stopped' in r:
        return 'stopped, no result'
    out = [' '.join(f'{n} {kind}' for n, kind in zip(r['chg'], KINDS) if n)] if any(r['chg']) else []
    for key, name in (('refs', 'references'), ('cites', 'citations')):
        before, after = r[key].split(' -> ')
        if before != after:
            out.append(f'{name} {before} → {after}')
    out += [f'{r[key]} {name}' for key, name in (('err', 'build errors'), ('undef', 'broken links'), ('wide', 'too wide')) if r[key]]
    if r['parts'] != '0':
        out.append(f"{r['parts']} open points")
    return '; '.join(out) or '**clean**'


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8')
    split = json.loads((HERE / 'papers.json').read_text('utf8'))['split']
    first, after = load('scripts-first-run.json'), load('scripts-after-repairs.json')
    print('| Paper | First run, unseen | After the repairs |\n|---|---|---|')
    for i in split['test']:
        print(f'| [{i}](https://arxiv.org/abs/{i}) | {cell(first[i])} | {cell(after[i])} |')
