"""PaperMorph in two commands. They run the smaller scripts in the right order.

usage: python morph.py start PAPER TEMPLATE -o WORK [--root FOLDER]
       python morph.py check WORK RESULT [--allow FILE] [--superscript-cites] [--engine xelatex]

start: locks the paper (WORK/lock.json), reads it (WORK/paper.json) and reads the template (WORK/template/report.md).
check: builds the pages in a new folder WORK/pages-N, compares every word and part with the locked paper and writes
       WORK/check-N.md, then a small task file for each reviewer in WORK/packets-N. Exit code 0: nothing differs apart from the lines accepted in --allow.
"""
import argparse
import json
import re
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import audit
import common  # noqa: F401  (sets the console to UTF-8: a report may hold any sign)
import packets

HERE = Path(__file__).resolve().parent


def command(script, *args):
    return [sys.executable, str(HERE / script), *map(str, args)]


def collect(process, title):
    out = process.communicate()[0]
    print(f'\n=== {title}\n{out.rstrip()}')
    return process.returncode, out


def launch(cmd):
    return subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')


def start(args):
    work, paper = Path(args.out), Path(args.paper).resolve()
    if (work / 'job.json').exists():
        raise SystemExit(f'{work} holds a job already: choose a new folder')
    if paper.suffix.lower() not in ('.docx', '.tex') or not paper.is_file():
        raise SystemExit(f'{paper}: give the .docx or the main .tex file')
    root = ['--root', args.root] if args.root else []
    code, _ = collect(launch(command('audit.py', 'lock', paper, '-o', work / 'lock.json', *root)), 'LOCK')
    if code:
        return code
    jobs = [('PAPER', launch(command('read_paper.py', paper, '-o', work / 'paper.json', *root))),
            ('TEMPLATE', launch(command('inspect_template.py', args.template, '-o', work / 'template')))]
    failed = [title for title, job in jobs if collect(job, title)[0]]
    if failed:
        print('\nSTOPPED: could not read ' + ' and '.join(failed) + '. Repair this and start again in a new folder.')
        return 1
    (work / 'job.json').write_text(json.dumps({'paper': str(paper), 'root': args.root}, ensure_ascii=False), encoding='utf-8')
    print(f'\nNEXT: settle every line under CHECK BY HAND, read {work / "template" / "report.md"}, then convert (SKILL.md, stage 2).')
    return 0


def built_aux(process, lines):
    """Read the output of render.py until it names the .aux file: from then on the parts can be checked, while the page images are still made."""
    for line in process.stdout:
        lines.append(line)
        if line.startswith('aux: '):
            return line[5:].rsplit(' (for check_parts.py)', 1)[0].strip()
    return None


def task_files(work, n, result, log, report, measuring):
    """Lines that say which reviewers to call, and with which small file."""
    out = work / f'packets-{n}'
    try:
        measured = measuring.result() if measuring else packets.measure(work / 'paper.json', result, re.search(r'(?m)^pdf: *\n? *(\S.*)$', log)[1].strip(), out)
        return packets.write(measured, out, report, work / f'packets-{n - 1}')
    except ImportError as e:
        return [f'NO TASK FILES: {e}. Install pypdfium2 and Pillow (ask first), or give the reviewers the full files']


def check(args):
    """The comparison of the words, the second witness and LaTeX run at the same time."""
    work, result = Path(args.work), Path(args.result).resolve()
    if not (work / 'job.json').is_file():
        raise SystemExit(f'{work}: no job here, run "morph.py start" first')
    job = json.loads((work / 'job.json').read_text(encoding='utf-8'))
    n = next(i for i in range(1, 1000) if not (work / f'pages-{i}').exists())
    pages = work / f'pages-{n}'
    todo = argparse.Namespace(lock=work / 'lock.json', paper=job['paper'], result=result, allow=args.allow, aux=None, root=job['root'], superscript_cites=args.superscript_cites)
    render = launch(command('render.py', result, '-o', pages, *(['--engine', args.engine] if args.engine else [])))
    running, lines = audit.begin(todo), []
    todo.aux = built_aux(render, lines)
    with ProcessPoolExecutor(1) as pool:  # a LaTeX PDF is ready when its .aux file is named: measure it now
        measuring = pool.submit(packets.measure, work / 'paper.json', result, Path(todo.aux).with_suffix('.pdf'), work / f'packets-{n}') if todo.aux else None
        differs, compared = audit.finish(todo, running)
        log = (''.join(lines) + render.communicate()[0]).rstrip()
    built = render.returncode
    print(f'\n=== PAGES\n{log}\n\n=== TEXT AND PARTS\n{compared}')
    verdict = 'PAGES NOT BUILT' if built else 'DIFFERENCES FOUND' if differs else 'READY FOR THE COUNCIL'
    report = work / f'check-{n}.md'
    report.write_text(f'# Check {n}: {verdict}\n\nPaper: {job["paper"]}\nResult: {result}\n\n## Pages\n\n```\n{log}\n```\n\n## Text and parts\n\n```\n{compared}\n```\n', encoding='utf-8')
    if not built:
        print('\n=== REVIEWERS', *task_files(work, n, result, log, report, measuring), sep='\n')
    print(f'\n{verdict}. Report: {report}. Pages to look at: {pages}')
    return int(bool(built or differs))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)
    a = sub.add_parser('start')
    a.add_argument('paper')
    a.add_argument('template')
    a.add_argument('-o', '--out', required=True)
    a.add_argument('--root')
    b = sub.add_parser('check')
    b.add_argument('work')
    b.add_argument('result')
    b.add_argument('--allow')
    b.add_argument('--superscript-cites', action='store_true')
    b.add_argument('--engine', choices=['pdflatex', 'xelatex', 'lualatex'])
    args = ap.parse_args()
    sys.exit(start(args) if args.command == 'start' else check(args))


if __name__ == '__main__':
    main()
