"""Lock the author's files before the work, and prove afterwards that neither they nor the text changed.

usage: python audit.py lock PAPER -o WORK/lock.json
       python audit.py check WORK/lock.json PAPER RESULT [--allow FILE] [--aux FILE] [--root FOLDER] [--superscript-cites]
`lock` keeps a fingerprint of the paper; for a .tex file, of every file in its folder (or in --root).
`check` compares the fingerprints and runs check_text.py, check_parts.py and, when it was built, the second witness (engine/) at the same time. Exit code 0: the same, apart from the lines accepted in --allow, which it prints.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import common  # noqa: F401  (sets the console to UTF-8)

HERE = Path(__file__).resolve().parent
WITNESS = HERE.parent / 'engine' / 'target' / 'release' / ('witness.exe' if sys.platform == 'win32' else 'witness')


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


def launch(cmd):
    return subprocess.Popen(list(map(str, cmd)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')


def checker(name, args, extra):
    common_args = (['--root', args.root] if args.root else []) + (['--superscript-cites'] if args.superscript_cites else [])
    return launch([sys.executable, HERE / name, args.paper, args.result, *common_args, *extra])


def witness(args):
    """The second witness shares no code with check_text.py; it is coarse, so its lines are for judging and do not fail the audit.
    Returns the running process, or the reason why it did not start."""
    if not WITNESS.is_file():
        return 'build it once with  cargo build --release  in the folder engine'
    try:
        return launch([WITNESS, args.paper, args.result])
    except OSError as e:  # for example a Windows policy that blocks programs without a signature
        return f'the computer refused to start it ({e.strerror})'


def begin(args):
    """Start every check that does not need the built pages."""
    return {'text': checker('check_text.py', args, ['--allow', args.allow] if args.allow else []), 'witness': witness(args)}


def finish(args, running):
    """Run the check of the parts, collect all of them and return (exit code, report)."""
    marks = json.loads(Path(args.lock).read_text(encoding='utf-8'))
    if str(Path(args.paper).resolve()) not in marks:
        return 1, 'this paper is not the one that was locked'
    parts = checker('check_parts.py', args, ['--aux', args.aux] if args.aux else [])
    touched = changed_files(marks)
    accepted = [x for x in Path(args.allow).read_text(encoding='utf-8-sig').splitlines() if x.strip()] if args.allow else []
    out = ['original files: ' + ('CHANGED: ' + ', '.join(touched) if touched else f'untouched ({len(marks)})')]
    out += ['accepted differences, each needs a reason in the template:', *('  ' + x for x in accepted)] if accepted else []
    texts = {name: job.communicate()[0].rstrip() for name, job in (('text', running['text']), ('parts', parts))}
    out += ['\n--- check_text.py', texts['text'], '\n--- check_parts.py', texts['parts'], '\n--- second witness', *second_opinion(running['witness'])]
    good = not (touched or running['text'].returncode or parts.returncode)
    same = f'NOT YET PROVEN: the text differs in the {len(accepted)} accepted line(s) above, judge each one' if accepted else 'SAME TEXT'
    doubt = getattr(running['witness'], 'returncode', 0) == 1
    out.append('\nAUDIT: ' + (same if good else 'DIFFERENCES FOUND, judge every line above') + ('; the second witness has lines to judge too' if doubt else ''))
    return int(not good), '\n'.join(out)


def second_opinion(job):
    if isinstance(job, str):
        return [f'NOT RUN: {job}; only one program compared the words, say so in the answer']
    text = job.communicate()[0].rstrip()
    return [text] if job.returncode in (0, 1) else [f'NOT RUN: {text}']


def check(args):
    code, report = finish(args, begin(args))
    print(report)
    return code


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
