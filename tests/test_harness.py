"""The decision about a new way of working comes from the reports. All numbers and texts are invented."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'
WITNESS = 'blocks compared 9'


def work(folder: Path, verdict: str = 'READY FOR THE COUNCIL', faults: str = '', latex: str = '', rounds: int = 1, witness: str = WITNESS, paper: str = 'aa') -> Path:
    (folder / 'template').mkdir(parents=True)
    (folder / 'template' / 'x.cls').write_text('class', encoding='utf-8')
    (folder / 'lock.json').write_text(json.dumps({'secret-title.tex': paper}), encoding='utf-8')
    for n in range(1, rounds + 1):
        (folder / f'check-{n}.md').write_text(f'# Check {n}: {verdict}\n\nPaper: x\n\n## Pages\n\n```\n{latex}\n```\n\n## Text and parts\n\n```\n--- check_text.py\n{faults}\nblocks compared 9\n\n--- check_parts.py\ncounts: pictures 1 -> 1 | tables 2 -> 2\n\n--- second witness\n{witness}\n```\n', encoding='utf-8')
    return folder


def judged(before: dict, after: dict, *more: str) -> tuple[subprocess.CompletedProcess, str]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        a, b = work(root / 'a', **before), work(root / 'b', **after)
        done = subprocess.run([sys.executable, str(SCRIPTS / 'harness.py'), 'compare', str(a), str(b), '--proposal', 'one edit for all repairs', '--memory', str(root / 'm.md'), *more], capture_output=True, text=True, encoding='utf-8')
        return done, (root / 'm.md').read_text(encoding='utf-8') if (root / 'm.md').exists() else ''


def test_a_measured_gain_is_accepted_and_kept_without_the_paper():
    done, memory = judged({'rounds': 3}, {'rounds': 1}, '--tokens', '90000', '60000')
    assert 'decision: ACCEPT' in done.stdout and 'rounds 3 -> 1' in done.stdout, done.stdout + done.stderr
    assert 'Harness entry 1' in memory and 'latex, 2 tables, 1 pictures' in memory and 'secret-title' not in memory


def test_a_saving_does_not_pay_for_a_lost_check_or_a_new_fault():
    cheap = ('--tokens', '90000', '1000')
    assert 'decision: REJECT' in judged({}, {'witness': 'NOT RUN: left out'}, *cheap)[0].stdout
    assert 'decision: REJECT' in judged({}, {'verdict': 'DIFFERENCES FOUND', 'faults': 'MISSING: a word'}, *cheap)[0].stdout
    assert 'decision: REJECT' in judged({}, {'latex': 'ERROR: ! Undefined'}, *cheap)[0].stdout


def test_noise_and_unknown_costs_prove_nothing():
    assert 'NEEDS_MORE_DATA' in judged({}, {}, '--tokens', '90000', '86000')[0].stdout
    assert 'tokens are not known' in judged({}, {})[0].stdout


def test_two_papers_are_not_compared():
    done, memory = judged({}, {'paper': 'bb'})
    assert done.returncode and 'same paper' in done.stderr and not memory


def test_only_decided_lessons_come_back():
    with tempfile.TemporaryDirectory() as tmp:
        memory = Path(tmp) / 'm.md'
        memory.write_text('# Harness memory\n\n## Harness entry 1\n- Task: latex, 2 tables\n- Decision: ACCEPT\n\n## Harness entry 2\n- Task: latex, 1 tables\n- Decision: NEEDS_MORE_DATA\n\n## Harness entry 3\n- Task: word, 1 tables\n- Decision: REJECT\n', encoding='utf-8')
        ask = lambda task: subprocess.run([sys.executable, str(SCRIPTS / 'harness.py'), 'lessons', '--task', task, '--memory', str(memory)], capture_output=True, text=True, encoding='utf-8').stdout
        assert 'entry 1' in ask('latex') and 'entry 2' not in ask('') and 'entry 3' not in ask('latex') and 'no lesson' in ask('pdf')


if __name__ == '__main__':
    for name, function in list(globals().items()):
        if name.startswith('test_'):
            function()
            print('ok', name)
