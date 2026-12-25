"""Lock the author's files before the work, and prove afterwards that neither they nor the text changed.

usage: python audit.py lock PAPER -o WORK/lock.json
       python audit.py check WORK/lock.json PAPER RESULT [--allow FILE] [--aux FILE] [--root FOLDER] [--superscript-cites]
`lock` keeps a fingerprint of the paper; for a .tex file, of every file in its folder (or in --root).
`check` compares the fingerprints and runs check_text.py and check_parts.py. Exit code 0: the same, apart from the lines accepted in --allow, which it prints.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def fingerprints(paper, root=None):
    paper = Path(paper).resolve()
    if not paper.is_file():
        raise SystemExit(f'not found: {paper}')
    files = [paper]
    if paper.suffix.lower() == '.tex':
        files = sorted(p for p in Path(root or paper.parent).resolve().rglob('*') if p.is_file() and '.git' not in p.parts)
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def lock(args):
    out = Path(args.out)
    if out.exists():
        raise SystemExit(f'{out} exists already: a lock is made once, before the work starts')
    out.parent.mkdir(parents=True, exist_ok=True)
    marks = fingerprints(args.paper, args.root)
    out.write_text(json.dumps(marks, indent=1, ensure_ascii=False), encoding='utf-8')
    print(f'locked {len(marks)} file(s) in {out}')
    return 0


def changed_files(marks):
    """Files of the author that are gone or have another content."""
    return [p for p, mark in marks.items() if not Path(p).is_file() or hashlib.sha256(Path(p).read_bytes()).hexdigest() != mark]


def run_checker(name, args, extra):
    print(f'\n--- {name}', flush=True)
    common = (['--root', args.root] if args.root else []) + (['--superscript-cites'] if args.superscript_cites else [])
    return subprocess.run([sys.executable, str(HERE / name), args.paper, args.result, *common, *extra]).returncode


def check(args):
    marks = json.loads(Path(args.lock).read_text(encoding='utf-8'))
    if str(Path(args.paper).resolve()) not in marks:
        raise SystemExit('this paper is not the one that was locked')
    touched = changed_files(marks)
    print('original files: ' + ('CHANGED: ' + ', '.join(touched) if touched else f'untouched ({len(marks)})'))
    accepted = [x for x in Path(args.allow).read_text(encoding='utf-8-sig').splitlines() if x.strip()] if args.allow else []
    if accepted:
        print('accepted differences, each needs a reason in the template:')
        print('\n'.join('  ' + x for x in accepted))
    text = run_checker('check_text.py', args, ['--allow', args.allow] if args.allow else [])
    parts = run_checker('check_parts.py', args, ['--aux', args.aux] if args.aux else [])
    good = not (touched or text or parts)
    same = f'NOT YET PROVEN: the text differs in the {len(accepted)} accepted line(s) above, judge each one' if accepted else 'SAME TEXT'
    print('\nAUDIT: ' + (same if good else 'DIFFERENCES FOUND, judge every line above'))
    return int(not good)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)
    a = sub.add_parser('lock')
    a.add_argument('paper')
    a.add_argument('-o', '--out', required=True)
    a.add_argument('--root')
    b = sub.add_parser('check')
    for name in ('lock', 'paper', 'result'):
        b.add_argument(name)
    for name in ('--allow', '--aux', '--root'):
        b.add_argument(name)
    b.add_argument('--superscript-cites', action='store_true')
    args = ap.parse_args()
    sys.exit(lock(args) if args.command == 'lock' else check(args))


if __name__ == '__main__':
    main()
