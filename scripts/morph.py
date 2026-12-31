"""PaperMorph in a few commands. They run the smaller scripts in the right order.

usage: python morph.py start PAPER TEMPLATE -o WORK [--root FOLDER]
       python morph.py short PAPER.tex TEMPLATE_FOLDER -o WORK --result RESULT [--class NAME] [--options conference]
       python morph.py deliver WORK RESULT
       python morph.py round WORK RESULT [--author FILE] [--edits FILE] [--allow FILE]
       python morph.py check WORK RESULT [--allow FILE] [--superscript-cites] [--engine xelatex]

start: locks the paper (WORK/lock.json), reads it (WORK/paper.json) and reads the template (WORK/template/report.md).
short: LaTeX to LaTeX. Locks the paper, puts its unchanged body into the new frame (frame.py) and prints only what is left to do.
round: one whole round in one step: writes the author block, applies the layout edits behind the guard (edits.py), checks, prints the
       task files of the reviewers to call, and delivers when nothing differs.
deliver: puts the PDF and .bbl of the last check beside the main file; refuses when a file was changed after that check.
check: builds the pages in a new folder WORK/pages-N, compares every word and part with the locked paper and writes
       WORK/check-N.md, then a small task file for each reviewer in WORK/packets-N. Exit code 0: nothing differs apart from the lines accepted in --allow.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import audit
import common  # noqa: F401  (sets the console to UTF-8: a report may hold any sign)
import edits
import packets

HERE = Path(__file__).resolve().parent
TASK_LETTERS = 6000  # of one task file on the screen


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
    print(f'\nNEXT: settle every line under CHECK BY HAND, read {work / "template" / "report.md"}, then convert (references/long-way.md).')
    return 0


def short(args):
    """Everything before the first look, with an answer of one screen: the body of the paper is moved by script and need not be read."""
    work, paper = Path(args.out), Path(args.paper).resolve()
    if (work / 'job.json').exists():
        raise SystemExit(f'{work} holds a job already: choose a new folder')
    root = ['--root', args.root] if args.root else []
    work.mkdir(parents=True, exist_ok=True)
    options = [x for name in ('class', 'options', 'columns') if (value := getattr(args, name.replace('class', 'cls'))) for x in (f'--{name}', value)]
    code, said = collect_quiet(launch(command('audit.py', 'lock', paper, '-o', work / 'lock.json', *root)))
    if code:
        print(said)
        return code
    reading = launch(command('read_paper.py', paper, '-o', work / 'paper.json', *root))
    framing = launch(command('frame.py', paper, args.template, '-o', args.result, *options, *root))
    (code, framed), (failed, read) = collect_quiet(framing), collect_quiet(reading)
    (work / 'start.txt').write_text(read, encoding='utf-8')
    print(framed.rstrip())
    if code or failed:
        print('\nSTOPPED' + (f': the paper could not be read:\n{read[-800:]}' if failed else '') + '\nTake the long way: morph.py start')
        return 1
    (work / 'job.json').write_text(json.dumps({'paper': str(paper), 'root': args.root}, ensure_ascii=False), encoding='utf-8')
    print(f'\nNEXT: write the author block, then  morph.py round {args.out} {Path(args.result) / "main.tex"} --author FILE')
    return 0


def collect_quiet(process):
    out = process.communicate()[0]
    return process.returncode, out


def changed_pages(work, n):
    """Pages that look different from the last check: only these need another look."""
    old, new = ({p.name: p.read_bytes() for p in (work / f'pages-{k}').glob('page-*.png')} for k in (n - 1, n))
    if not old or not new:
        return []
    same = [name for name in new if old.get(name) == new[name]]
    if len(old) == len(new) and len(same) == len(new):
        return ['No page looks different from the last check: no new look is needed']
    names = [name for name in new if name not in same]
    return [f'Pages that look different from check {n - 1}: {", ".join(re.sub("[^0-9]", "", x).lstrip("0") for x in names)}. Look only at these']


def deliver(args):
    """The last check built a fresh copy, so its PDF is the proof that the folder stands alone."""
    work, result = Path(args.work), Path(args.result).resolve()
    n = max((int(p.name[6:]) for p in work.glob('pages-*') if p.name[6:].isdigit()), default=0)
    build = work / f'pages-{n}' / 'build'
    if not (build / f'{result.stem}.pdf').is_file():
        raise SystemExit(f'{build} holds no PDF: run "morph.py check" first')
    changed = [p.name for p in result.parent.rglob('*') if p.is_file() and p.suffix in ('.tex', '.bib', '.cls', '.bst', '.sty') and (not (twin := build / p.relative_to(result.parent)).is_file() or twin.read_bytes() != p.read_bytes())]
    if changed:
        raise SystemExit(f'changed after check {n}: {", ".join(changed[:8])}. Run "morph.py check" again')
    for ending in ('.pdf', '.bbl'):
        if (build / f'{result.stem}{ending}').is_file():
            shutil.copy(build / f'{result.stem}{ending}', result.parent)
    for more in build.glob('*.bbl'):
        if more.stem != result.stem:
            shutil.copy(more, result.parent)
    print(f'DELIVERED {result.parent}: ' + ', '.join(sorted(p.relative_to(result.parent).as_posix() for p in result.parent.rglob('*') if p.is_file())))
    return 0


def task_texts(say):
    """The task files marked CALL, printed: no further step is needed to open them."""
    for line in say:
        if ': CALL |' in line and (path := Path(line.split(' | ')[1])).is_file():
            text = path.read_text(encoding='utf-8')
            yield f'\n=== {path.name}\n{text[:TASK_LETTERS].rstrip()}' + (f'\n... the rest stands in {path}' if len(text) > TASK_LETTERS else '')


def whole_round(args):
    """Everything between two looks at the pages, so that the lead agent needs one step for it."""
    work, result = Path(args.work), Path(args.result).resolve()
    if args.author:
        edits.write_authors(result, common.read_text(args.author), work / 'author-written.tex')
    if args.edits and edits.guarded(work, result, edits.parse(common.read_text(args.edits))):
        print('\nSTOPPED before the check: write the edits again without the refused change')
        return 1
    args.show = True
    differs = check(args)
    n = max(int(p.stem[6:]) for p in work.glob('check-*.md') if p.stem[6:].isdigit())
    faulty = 'LaTeX log: HAS PROBLEMS' in (work / f'check-{n}.md').read_text(encoding='utf-8')
    if faulty:
        print('\nNOT DELIVERED: LaTeX reports problems, see PAGES')
    elif not differs:
        print()
        deliver(args)
    return int(bool(differs or faulty))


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
        say = task_files(work, n, result, log, report, measuring)
        print('\n=== REVIEWERS', *say, *(task_texts(say) if getattr(args, 'show', False) else []), sep='\n')
    print(*changed_pages(work, n), sep='\n')
    print('The sheets are for the layout. The words are compared above: do not read them, or the source, once more')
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
    c = sub.add_parser('short')
    c.add_argument('paper')
    c.add_argument('template')
    c.add_argument('-o', '--out', required=True)
    c.add_argument('--result', required=True)
    c.add_argument('--class', dest='cls')
    c.add_argument('--options')
    c.add_argument('--columns', choices=('1', '2'))
    c.add_argument('--root')
    d = sub.add_parser('deliver')
    d.add_argument('work')
    d.add_argument('result')
    w, b = sub.add_parser('round'), sub.add_parser('check')
    w.add_argument('--author')
    w.add_argument('--edits')
    for one in (w, b):
        one.add_argument('work')
        one.add_argument('result')
        one.add_argument('--allow')
        one.add_argument('--superscript-cites', action='store_true')
        one.add_argument('--engine', choices=['pdflatex', 'xelatex', 'lualatex'])
    args = ap.parse_args()
    sys.exit({'start': start, 'short': short, 'deliver': deliver, 'round': whole_round, 'check': check}[args.command](args))


if __name__ == '__main__':
    main()
