"""Did a change of the way of working help? Compares two runs of one paper by their reports, never by an opinion.

  python harness.py compare WORK_BEFORE WORK_AFTER --proposal "one line" [--tokens 90000 71000] [--reviewers 4 2] [--minutes 12 9] [--memory FILE]
  python harness.py lessons [--task "latex"] [--memory FILE]

`compare` prints a HARNESS_LEDGER block and adds one entry to the memory file. Both folders must hold the same paper and template.
The memory keeps numbers and the proposal only: no title, no text and no path of the paper. Do not put them into the proposal.
"""
import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from common import read_text

MEMORY = Path.home() / '.papermorph' / 'harness-memory.md'
NOISE = .10  # two runs of the same way of working differ by this much in tokens and time
VERDICTS = ('READY FOR THE COUNCIL', 'DIFFERENCES FOUND', 'PAGES NOT BUILT')


@dataclass(frozen=True)
class Run:
    verdict: str
    rounds: int
    differences: int  # lines that name a changed, lost or added thing
    latex: int
    checks: frozenset[str]
    refused: int
    task: str
    paper: frozenset[str]
    template: frozenset[str]


def digests(folder: Path) -> frozenset[str]:
    return frozenset(hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.rglob('*') if p.is_file())


def measured(work: Path) -> Run:
    """The facts of the last check of a work folder."""
    reports = sorted(work.glob('check-*.md'), key=lambda p: int(re.sub(r'\D', '', p.stem)))
    if not reports or not (work / 'lock.json').is_file():
        raise SystemExit(f'{work}: no finished check here, run "morph.py check" first')
    text = read_text(reports[-1])
    verdict = next((v for v in VERDICTS if v in text.splitlines()[0]), VERDICTS[-1])
    ran = {name for name, body in re.findall(r'^--- (.+)\n((?:(?!^--- ).*\n)*)', text, re.M) if 'NOT RUN' not in body}
    lock = json.loads(read_text(work / 'lock.json'))
    counts = dict(re.findall(r'(pictures|tables) (\d+) ->', text))
    kind = 'word' if any(str(n).lower().endswith('.docx') for n in lock) else 'latex'
    return Run(verdict, len(reports), len(re.findall(r'^(?!NOT RUN|AUDIT)[A-Z][A-Z ]+: ', text.split('## Text and parts')[-1], re.M)),
               len(re.findall(r'^(?:ERROR|UNDEFINED|BY HAND)\b', text, re.M)), frozenset(ran), sum(p.is_dir() for p in work.glob('guard*/refused')),
               f'{kind}, {counts.get("tables", "?")} tables, {counts.get("pictures", "?")} pictures', frozenset(map(str, lock.values())), digests(work / 'template'))


def decide(old: Run, new: Run, costs: dict[str, list[float] | None]) -> tuple[str, str]:
    """ACCEPT needs a measured gain and no loss. A saving never pays for a lost check."""
    if missing := sorted(old.checks - new.checks):
        return 'REJECT', 'a check did not run any more: ' + ', '.join(missing)
    quality = {'verdict': (VERDICTS.index(old.verdict), VERDICTS.index(new.verdict)), 'differences': (old.differences, new.differences), 'LaTeX faults': (old.latex, new.latex)}
    if worse := [f'{k} {a} -> {b}' for k, (a, b) in quality.items() if b > a]:
        return 'REJECT', 'worse: ' + ', '.join(worse)
    better = [f'{k} {a} -> {b}' for k, (a, b) in quality.items() if b < a]
    effort = {'rounds': (old.rounds, new.rounds, 0), **{k: (*v, 0 if k == 'reviewers' else NOISE) for k, v in costs.items() if v}}
    less = [f'{k} {a:g} -> {b:g}' for k, (a, b, noise) in effort.items() if b < a * (1 - noise)]
    more = [f'{k} {a:g} -> {b:g}' for k, (a, b, noise) in effort.items() if b > a * (1 + noise)]
    if better or less and not more:
        return 'ACCEPT', 'better: ' + ', '.join(better + less) + (f' (at a price: {", ".join(more)})' if more else '')
    if more and not less:
        return 'REJECT', 'the same result for more: ' + ', '.join(more)
    return 'NEEDS_MORE_DATA', 'mixed: ' + ', '.join(less + more) if less else 'no difference beyond the noise of two runs' + ('' if costs.get('tokens') else ', and the tokens are not known')


def compare(args: argparse.Namespace) -> int:
    old, new = measured(Path(args.before)), measured(Path(args.after))
    if old.paper != new.paper or old.template != new.template:
        raise SystemExit('the two runs do not have the same paper and template: this comparison would prove nothing')
    if '\n' in args.proposal or not args.proposal.strip():
        raise SystemExit('--proposal: one line that says what was changed in the way of working')
    decision, reason = decide(old, new, {'reviewers': args.reviewers, 'tokens': args.tokens, 'minutes': args.minutes})
    shown = lambda pair: f'{pair[0]:g} -> {pair[1]:g}' if pair else 'unknown'
    probe = f'verdict={old.verdict} -> {new.verdict} | differences={old.differences} -> {new.differences} | latex={old.latex} -> {new.latex} | rounds={old.rounds} -> {new.rounds} | reviewers={shown(args.reviewers)} | tokens={shown(args.tokens)} | minutes={shown(args.minutes)} | refusals={old.refused} -> {new.refused}'
    memory = Path(args.memory)
    before = read_text(memory) if memory.is_file() else '# Harness memory\n'
    n = len(re.findall(r'^## Harness entry \d+', before, re.M)) + 1
    memory.parent.mkdir(parents=True, exist_ok=True)
    memory.write_text(f'{before.rstrip()}\n\n## Harness entry {n}\n- Task: {new.task}\n- Proposed edit: {args.proposal.strip()}\n- Probe: {probe}\n- Decision: {decision}\n- Reason: {reason}\n- Runs: 1 pair\n', encoding='utf-8')
    print('HARNESS_LEDGER', f'proposal: {args.proposal.strip()}', f'probe: {probe}', f'decision: {decision}', f'reason: {reason}', f'library_entry: {memory}, entry {n}', sep='\n')
    return 0


def fitting(memory: Path, task: str) -> list[str]:
    """One line for each accepted or rejected edit of this kind of task."""
    entries = re.split(r'\n(?=## )', read_text(memory))[1:] if memory.is_file() else []
    found = lambda name, e: (re.search(rf'- {name}: (.*)', e) or ['', ''])[1]
    return [f'{found("Decision", e)}: {found("Proposed edit", e)} ({found("Reason", e)})' for e in entries if e.startswith('## Harness entry') and 'NEEDS_MORE_DATA' not in e and task in found('Task', e)]


def remember_run(memory: Path, work: Path, minutes: float) -> str:
    """The numbers of a finished job, as the base for later comparisons. Numbers only."""
    run = measured(work)
    line = f'- Run: {run.task} | rounds {run.rounds} | differences {run.differences} | latex {run.latex} | refusals {run.refused} | {minutes:.0f} min'
    try:
        memory.parent.mkdir(parents=True, exist_ok=True)
        before = read_text(memory) if memory.is_file() else '# Harness memory\n'
        memory.write_text(before.rstrip() + '\n\n' + line + '\n', encoding='utf-8')
    except OSError as e:
        return f'{line}\nnot kept: {memory} cannot be written ({e.strerror})'
    return f'{line}\nkept in {memory}; no change of the way of working was tried'


def lessons(args: argparse.Namespace) -> int:
    """Accepted and rejected edits for this kind of task; undecided ones teach nothing."""
    memory = Path(args.memory)
    entries = re.split(r'\n(?=## Harness entry )', read_text(memory))[1:] if memory.is_file() else []
    fits = [e.strip() for e in entries if 'NEEDS_MORE_DATA' not in e and args.task.lower() in (re.search(r'- Task: (.*)', e) or ['', ''])[1].lower()]
    print('\n\n'.join(fits) or 'no lesson for this kind of task yet: work as SKILL.md says')
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)
    c = sub.add_parser('compare')
    c.add_argument('before')
    c.add_argument('after')
    c.add_argument('--proposal', required=True)
    for name in ('tokens', 'reviewers', 'minutes'):
        c.add_argument(f'--{name}', nargs=2, type=float, metavar=('BEFORE', 'AFTER'))
    s = sub.add_parser('lessons')
    s.add_argument('--task', default='')
    for one in (c, s):
        one.add_argument('--memory', default=str(MEMORY))
    args = ap.parse_args()
    sys.exit({'compare': compare, 'lessons': lessons}[args.command](args))


if __name__ == '__main__':
    main()
