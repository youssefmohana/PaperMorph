"""The controller of PaperMorph: it runs the job step by step, keeps the state and says what comes next.

  python h2.py start PAPER TEMPLATE -o WORK [--result FOLDER] [--class NAME] [--options TEXT] [--root FOLDER] [--again]
  python h2.py round WORK [--author FILE] [--edits FILE] [--allow FILE] [--solo]
  python h2.py finish WORK [--verdict eagle-eye=PASS gatekeeper=PASS ...] [--solo]
  python h2.py status WORK

WORK/state.json holds the route, the rounds and the verdicts, so a job goes on after a break. The full answer of every script stands in
WORK/log-*.txt; the screen shows only what needs a decision. `finish` opens the gates G1 to G5 one by one and delivers only when all pass.
A verdict belongs to the files it was given for: after a change of the result it is STALE and must be given again.
--again: start once more with other options; the job and the result of before are kept in WORK-old-N.
--solo: no other agent can be started; the task files are printed and the verdicts are marked as given by the maker.
"""
import argparse
import datetime
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import harness
from common import read_text, save_json

HERE = Path(__file__).resolve().parent
ROUNDS = 3
ROLES = {'eagle-eye': 'G3', 'gatekeeper': 'G2', 'detail-hunter': 'G1', 'word-guardian': 'G1', 'seal': 'G5'}
NAMES = {'Eagle Eye': 'eagle-eye', 'Gatekeeper': 'gatekeeper', 'Detail Hunter': 'detail-hunter', 'Word Guardian': 'word-guardian'}
GATES = {'G1': 'text identity', 'G2': 'template', 'G3': 'layout', 'G4': 'guard', 'G5': 'seal'}
SOURCES = {'.tex', '.bib', '.cls', '.sty', '.bst', '.docx', '.png', '.jpg', '.jpeg', '.pdf', '.eps'}
PROBLEM = re.compile(r'^(?:ERROR|UNDEFINED|MISSING CHARACTER|TOO LARGE|DUPLICATE LABEL|ROUGH FONTS|CHANGED|MISSING|ADDED|MOVED|CITATION|REFERENCE|COUNT|TABLE|LINK LOST|CROSS-REFERENCE|NOT CHECKED|NOT RUN|EDITS|REFUSED|FORBIDDEN|FILE GONE|STOPPED)\b.*')
SHOWN = 40  # problem lines on the screen
PLACES = 6  # the widest lines, printed with their source
TASK_LETTERS = 2500  # of one task file on the screen


def tool(*args: object) -> tuple[int, str]:
    done = subprocess.run([sys.executable, str(HERE / str(args[0])), *map(str, args[1:])], capture_output=True, text=True, encoding='utf-8', errors='replace')
    return done.returncode, (done.stdout + done.stderr).rstrip()


def load(work: Path) -> dict:
    if not (work / 'state.json').is_file():
        raise SystemExit(f'{work}: no job here, run "h2.py start" first')
    return json.loads(read_text(work / 'state.json'))


def digest(state: dict) -> str:
    """Of everything a reader of the result can see; the delivered PDF is made from it and does not count."""
    main, seen = Path(state['main']), hashlib.sha256()
    for p in sorted(main.parent.rglob('*')):
        if p.is_file() and p.suffix.lower() in SOURCES and p != main.with_suffix('.pdf'):
            seen.update(p.relative_to(main.parent).as_posix().encode() + p.read_bytes())
    return seen.hexdigest()


def places(framed: str, main: Path) -> list[str]:
    """The source around the lines a report names, so that no further step is needed to open them."""
    if not main.is_file():
        return []
    lines, out = read_text(main).splitlines(), []
    wide = sorted(((float(pt or 999), int(n)) for n, pt in re.findall(r'main\.tex line (\d+)(?: is (\d+)pt)?', framed)), reverse=True)
    for n in dict.fromkeys(n for pt, n in wide[:PLACES] if pt > 8):
        out += [f'--- main.tex {n}'] + [f'{i}: {lines[i - 1][:170]}' for i in range(max(1, n - 1), min(len(lines), n + 5) + 1)]
    for name in dict.fromkeys(re.findall(r'BY HAND: (\\[A-Za-z@]+) is not defined', framed)):
        used = [f'{i}: {x.strip()[:170]}' for i, x in enumerate(lines, 1) if re.search(re.escape(name) + r'(?![A-Za-z@])', x)]
        out += [f'--- {name} stands in main.tex at'] + used[:3]
    return out[:90]


def start(args: argparse.Namespace) -> int:
    work, paper = Path(args.out).resolve(), Path(args.paper).resolve()
    result = Path(args.result).resolve() if args.result else work.with_name(work.name + '-result')
    if args.again and (work / 'state.json').is_file():
        kept = next(p for i in range(1, 1000) if not (p := work.with_name(f'{work.name}-old-{i}')).exists())
        shutil.move(work, kept)
        if result.is_dir():
            shutil.move(result, kept / 'result')
    latex = paper.suffix.lower() == '.tex' and Path(args.template).is_dir()
    given = [x for name in ('cls', 'options', 'root') if (v := getattr(args, name)) for x in (f'--{name.replace("cls", "class")}', v)]
    if latex:
        code, said = tool('morph.py', 'short', paper, args.template, '-o', work, '--result', result, *given)
    else:
        code, said = tool('morph.py', 'start', paper, args.template, '-o', work, *(['--root', args.root] if args.root else []))
    print('SKILL_ACTIVATED: papermorph\nHARNESS_MODE: harness2')
    print(re.sub(r'\n\nNEXT: .*', '', said, flags=re.S))
    if code:
        return code
    main = result / ('main.docx' if args.to == 'word' else 'main.tex')
    save_json(work / 'state.json', {'version': 'h2', 'route': 'short' if latex else 'long', 'paper': str(paper), 'main': str(main), 'started': datetime.datetime.now().isoformat(timespec='seconds'), 'rounds': [], 'verdicts': {}, 'refused': False})
    (work / 'log-start.txt').write_text(said, encoding='utf-8')
    if latex:
        print(*places(said, main), sep='\n')
    learned = harness.fitting(Path(args.memory), 'word' if paper.suffix.lower() == '.docx' else 'latex')
    print(*[f'LESSON: {x}' for x in learned[-3:]], sep='\n' if learned else '')
    author = 'write the author block to a file and every repair to one edits file, then' if latex else f'settle CHECK BY HAND, convert as references/long-way.md says into {main}, then'
    print(f'NEXT: {author}  h2.py round {args.out}' + (' --author FILE --edits FILE' if latex else ''))
    return 0


def digested(said: str) -> list[str]:
    """The lines of a check that need a decision, with the two sides of each change under them."""
    out, keep, seen = [], False, set()
    for line in said.split('=== REVIEWERS')[0].splitlines():
        if PROBLEM.match(line):
            same = line[:22] + line[line.rfind('\\'):] if line.startswith('ERROR') else line  # one unknown command is one fault
            if same in seen:
                keep = False
                continue
            seen.add(same)
            out, keep = [*out, line[:260]], True
        elif keep and line.startswith('      '):
            out = [*out, line[:260]]
        else:
            keep = False
            if line.startswith(('blocks compared', 'references ', 'counts:', 'words ', 'AUDIT:', 'LaTeX log:', 'Pages that look', 'No page looks')) or line.startswith('TOO WIDE') and float((re.search(r'\(([\d.]+)pt', line) or [0, 0])[1]) > 5:
                out = [*out, line[:260]]
    return out[:SHOWN] + ([f'... {len(out) - SHOWN} more lines in the log'] if len(out) > SHOWN else [])


def short_task(text: str) -> str:
    """A task file for a reader who has the digest already: equal tables and samples are left out."""
    kept = re.split(r'\n(?:samples:|script lines to judge:)', text)[0].splitlines()
    equal = [x for x in kept if 'all cells equal' in x and 'fault' not in x]
    rest = [x for x in kept if x.strip() and x not in equal]
    return '\n'.join(rest + ([f'{len(equal)} more table(s): all cells equal'] if equal else []))


def called(said: str) -> dict[str, str]:
    return {NAMES[n]: path for n, path in re.findall(r'^([A-Z][A-Za-z ]+): CALL \| (.*?) \|', said, re.M) if n in NAMES}


def whole_round(args: argparse.Namespace) -> int:
    work = Path(args.work).resolve()
    state = load(work)
    if len(state['rounds']) >= ROUNDS and not args.more:
        print(f'STOPPED: {ROUNDS} rounds are done. Tell the user what is left; --more only if the user wants another round')
        return 1
    given = [x for name in ('author', 'edits', 'allow', 'engine') if (v := getattr(args, name)) for x in (f'--{name}', v)]
    code, said = tool('morph.py', 'round', work, state['main'], *given, *(['--superscript-cites'] if args.superscript_cites else []))
    n = len(state['rounds']) + 1
    (work / f'log-round-{n}.txt').write_text(said, encoding='utf-8')
    if 'REFUSED' in said and '=== TEXT AND PARTS' not in said or 'STOPPED before the check' in said:
        save_json(work / 'state.json', {**state, 'refused': True})
        print(*said.splitlines()[-25:], 'G4 guard: FAIL, every edit was put back. NEXT: write the edits again without the refused line', sep='\n')
        return 1
    if '=== TEXT AND PARTS' not in said:
        print(said[-1500:])
        return code or 1
    calls = called(said)
    explained = re.search(r'AUDIT: NOT YET PROVEN: the text differs in the (\d+) accepted', said)
    same = bool(explained) or 'AUDIT: SAME TEXT' in said
    this = {'same': same, 'explained': int(explained[1]) if explained else 0, 'latex': 'LaTeX log: HAS PROBLEMS' not in said, 'calls': calls, 'edits': bool(args.edits), 'digest': digest(state)}
    state = {**state, 'rounds': [*state['rounds'], this], 'refused': False}
    save_json(work / 'state.json', state)
    print(f'ROUND {n} of {ROUNDS}', *digested(said), sep='\n')
    sheets = re.findall(r'^\s+(\S.*sheet-\d+\.png)\s*$', said, re.M)
    if args.solo:
        for role, path in calls.items():
            text = short_task(read_text(Path(path)))
            print(f'=== {role}: {path}\n{text[:TASK_LETTERS].rstrip()}' + ('\n... the rest stands in the file' if len(text) > TASK_LETTERS else ''))
    else:
        print(*[f'CALL {role}: {path}' for role, path in calls.items()], sep='\n')
    print('LOOK AT:', *sheets, sep='\n  ')
    clean = same and this['latex']
    do = 'look at every page once' if args.solo else 'send all CALLs in one message, look at the sheets, then the Seal'
    print(f'NEXT: {do}. ' + ('Nothing to repair:' if clean else 'Repair the true faults in one edits file and run round again, or, when every line is explained in --allow,') + f'  h2.py finish {args.work} --verdict ' + ' '.join(f'{r}=PASS' for r in [*calls, 'seal']) + (' --solo' if args.solo else ''))
    return int(not clean)


def gates(state: dict) -> dict[str, tuple[str, str]]:
    """PASS, FAIL, STALE or OPEN for each gate, with the reason."""
    if not state['rounds']:
        return {g: ('OPEN', 'no round yet') for g in GATES}
    last, now, given = state['rounds'][-1], digest(state), state['verdicts']
    needed = {role for one in state['rounds'] for role in one['calls']} | {'eagle-eye', 'seal'}

    def judged(gate: str) -> tuple[str, str]:
        for role in (r for r, g in ROLES.items() if g == gate and r in needed):
            if role not in given:
                return 'OPEN', f'no verdict of {role}'
            if given[role]['digest'] != now:
                return 'STALE', f'{role} saw an older version'
            if given[role]['verdict'] != 'PASS':
                return 'FAIL', f'{role} {given[role]["note"]}'.strip()
        return 'PASS', ', '.join(f'{r}{" (the maker)" if given[r]["solo"] else ""}' for r, g in ROLES.items() if g == gate and r in needed) or 'nothing to judge'
    out = {g: judged(g) for g in GATES}
    if last['digest'] != now:
        return {**out, 'G1': ('STALE', 'the result was changed after the last round')}
    if not last['same']:
        out['G1'] = ('FAIL', 'the check still reports differences: repair them, or explain them in --allow')
    elif last.get('explained') and out['G1'][0] == 'PASS':
        out['G1'] = ('PASS', f'{last["explained"]} line(s) explained in --allow, judged by the Seal: name them in the answer')
    if not last['latex']:
        out['G3'] = ('FAIL', 'LaTeX still reports problems')
    out['G4'] = ('FAIL', 'the last edits were refused') if state['refused'] else ('PASS', 'every edit kept the words') if any(r['edits'] for r in state['rounds']) else ('PASS', 'no repair was needed')
    return out


def shown(state: dict) -> bool:
    found = gates(state)
    print('GATES', *(f'{g} {GATES[g]}: {verdict} ({why})' for g, (verdict, why) in found.items()), sep='\n')
    have = 'not run in this job' if shutil.which('skillevaluator') else 'SkillEvaluator is not installed'
    print(f'G6 harness check, G7 static, G8 skill lift: NOT RUN ({have}); they judge the skill, not this paper')
    return all(verdict == 'PASS' for verdict, _ in found.values())


def finish(args: argparse.Namespace) -> int:
    work = Path(args.work).resolve()
    state = load(work)
    now, new = digest(state), {}
    for one in args.verdict or []:
        role, _, rest = one.partition('=')
        verdict, _, note = rest.partition(':')
        if role not in ROLES or verdict not in ('PASS', 'FAIL'):
            raise SystemExit(f'--verdict {one}: ROLE=PASS or ROLE=FAIL:why, roles are {", ".join(ROLES)}')
        new[role] = {'verdict': verdict, 'note': note, 'digest': now, 'solo': args.solo}
    if new and (not state['rounds'] or state['rounds'][-1]['digest'] != now):
        print('VERDICTS NOT TAKEN: no round has checked this version of the result')
        new = {}
    state = {**state, 'verdicts': {**state['verdicts'], **new}}
    save_json(work / 'state.json', state)
    print('PAPERMORPH-H2 REPORT')
    if not shown(state):
        print('NOT DELIVERED. NEXT: close the gates that are not PASS')
        return 1
    if Path(state['main']).suffix == '.tex':
        code, said = tool('morph.py', 'deliver', work, state['main'])
        print(said)
        if code:
            return code
    else:
        print(f'DELIVERED {state["main"]}')
    minutes = (datetime.datetime.now() - datetime.datetime.fromisoformat(state['started'])).total_seconds() / 60
    print('HARNESS_LEDGER', harness.remember_run(Path(args.memory), work, minutes), sep='\n')
    witness = [x[:200] for x in read_text(work / f'log-round-{len(state["rounds"])}.txt').splitlines() if x.startswith(('NOT RUN', 'NOT CHECKED', 'ROUGH FONTS'))]
    print('NOT CHECKED', *(witness or ['nothing left out by the scripts']), sep='\n')
    print('NEXT: the final answer: files, numbers, choices, what the author must fill in, possible mistakes in the text (listed, not changed)')
    return 0


def status(args: argparse.Namespace) -> int:
    state = load(Path(args.work).resolve())
    print(f'route: {state["route"]} | rounds: {len(state["rounds"])} of {ROUNDS} | result: {state["main"]}')
    return int(not shown(state))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)
    s, r, f = (sub.add_parser(x) for x in ('start', 'round', 'finish'))
    s.add_argument('paper')
    s.add_argument('template')
    s.add_argument('-o', '--out', required=True)
    s.add_argument('--to', choices=('latex', 'word'), default='latex')
    s.add_argument('--class', dest='cls')
    s.add_argument('--again', action='store_true')
    for name in ('result', 'options', 'root'):
        s.add_argument(f'--{name}')
    for one in (r, f, sub.add_parser('status')):
        one.add_argument('work')
    for name in ('author', 'edits', 'allow'):
        r.add_argument(f'--{name}')
    r.add_argument('--engine', choices=('pdflatex', 'xelatex', 'lualatex'))
    r.add_argument('--superscript-cites', action='store_true')
    r.add_argument('--more', action='store_true')
    f.add_argument('--verdict', nargs='+')
    for one in (r, f):
        one.add_argument('--solo', action='store_true')
    for one in (s, f):
        one.add_argument('--memory', default=str(harness.MEMORY))
    args = ap.parse_args()
    sys.exit({'start': start, 'round': whole_round, 'finish': finish, 'status': status}[args.command](args))


if __name__ == '__main__':
    main()
