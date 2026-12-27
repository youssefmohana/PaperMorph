"""Keep the author's words safe while an agent repairs the layout.

usage: python guard.py save RESULT -o WORK/guard-N      before the agent starts
       python guard.py check WORK/guard-N               after it has finished
RESULT is the main .tex file or the .docx. `check` compares every word, number, equation, cell, reference and citation with the
saved copy, and in the source only layout commands may differ (guard_source.py). If anything else changed, or another file was touched, ALL of the agent's changes are put back and
its version is kept in WORK/guard-N/refused. Exit code 0: only the layout changed; 2: a file is held
open by another program: close it and run `check` again.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import common  # noqa: F401  (sets the console to UTF-8)
from common import read_text
from frame_bib import same_but_braces
from guard_source import outside, source_faults, twins

HERE = Path(__file__).resolve().parent
MAY_CHANGE = ('.tex', '.docx')
BUILT = ('.aux', '.log', '.out', '.blg', '.bcf', '.toc', '.gz', '.fls', '.fdb_latexmk', '.pdf', '.xml')


def files(folder):
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.rglob('*')) if p.is_file()}


def save(args):
    result, out = Path(args.result).resolve(), Path(args.out).resolve()
    if result.suffix.lower() not in MAY_CHANGE or not result.is_file():
        raise SystemExit(f'{result}: give the main .tex file or the .docx')
    if out.exists() or out.is_relative_to(result.parent):
        raise SystemExit(f'{out}: choose a new folder outside {result.parent}')
    if far := outside(result.parent):
        raise SystemExit('The paper reads files outside its folder. Copy them into it first:\n' + '\n'.join(far))
    shutil.copytree(result.parent, out / 'saved')
    (out / 'guard.json').write_text(json.dumps({'result': str(result), 'files': files(result.parent)}, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'saved {result.parent}. The agent may start; run "guard.py check {out}" when it has finished.')
    return 0


def only_braces(name, saved, folder):
    """Braces in a .bib keep the capitals of a name when the style prints titles small; the entry itself is the same."""
    return name.lower().endswith('.bib') and (folder / name).is_file() and same_but_braces(read_text(saved / name), read_text(folder / name))


def forbidden(before, now, saved, folder):
    """Files that only the template or the author may change. A PDF that is new was built by the agent and does no harm."""
    changed = [n for n in before if before[n] != now.get(n) and Path(n).suffix.lower() not in MAY_CHANGE and not only_braces(n, saved, folder)]
    added = [n for n in now if n not in before and Path(n).suffix.lower() not in (*MAY_CHANGE, *BUILT)]
    return [f'FILE CHANGED: {n}' for n in changed] + [f'FILE ADDED: {n}' for n in added] + twins(before, now)


def compared(old, new):
    """What the two checkers say about the version of the agent against the saved one."""
    out = []
    for script, extra in (('check_text.py', ['--with-refs']), ('check_parts.py', [])):
        done = subprocess.run([sys.executable, str(HERE / script), str(old), str(new), *extra], capture_output=True, text=True, encoding='utf-8', errors='replace')
        if done.returncode:
            out += [line for line in (done.stdout + done.stderr).splitlines() if line.strip() and not line.startswith('note:')]
    return out


def put_back(saved, folder):
    """Restore the saved files, the text first. Returns the files that another program holds open."""
    then, now, held = files(saved), files(folder), []
    for name in sorted(then.keys() | now.keys(), key=lambda n: (Path(n).suffix.lower() not in MAY_CHANGE, n)):
        place = folder / name
        if then.get(name) == now.get(name):
            continue
        try:
            if place.exists():
                place.chmod(0o666)
            if name in then:
                place.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(saved / name, place)
            else:
                place.unlink()  # a copy stands in `refused`
        except OSError as e:
            held.append(f'NOT PUT BACK: {name} ({e.strerror})')
    return held


def check(args):
    guard = Path(args.guard).resolve()
    job = json.loads((guard / 'guard.json').read_text(encoding='utf-8'))
    result, saved, refused, open_end = Path(job['result']), guard / 'saved', guard / 'refused', guard / 'not-finished'
    if refused.exists() and not open_end.exists():
        raise SystemExit(f'{guard} has refused a version already: save again with a new folder')
    faults = []
    if not refused.exists():
        faults = forbidden(job['files'], files(result.parent), saved, result.parent)
        faults += compared(saved / result.name, result) + source_faults(saved / result.name, result) if result.is_file() else [f'FILE GONE: {result.name}']
        if not faults:
            print('SAME TEXT: only the layout changed')
            return 0
        open_end.touch()
        shutil.copytree(result.parent, refused)
    held = put_back(saved, result.parent)
    print(*faults, *held, sep='\n')
    if held:
        print(f'\nREFUSED, but some files are held open. Close the program that shows them and run "guard.py check {guard}" again.')
        return 2
    open_end.unlink()
    print(f'\nREFUSED: the changes were put back. The refused version is in {refused}')
    return 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)
    a = sub.add_parser('save')
    a.add_argument('result')
    a.add_argument('-o', '--out', required=True)
    sub.add_parser('check').add_argument('guard')
    args = ap.parse_args()
    sys.exit(save(args) if args.command == 'save' else check(args))


if __name__ == '__main__':
    main()
