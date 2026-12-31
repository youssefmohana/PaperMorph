"""The controller delivers only when every gate is open. All texts are invented."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / 'scripts' / 'h2.py'
sys.path.insert(0, str(SCRIPT.parent))

import h2  # noqa: E402

AUTHOR = '\\author{Ann Oar\\footnote{Corresponding author: oar@example.org} \\and Bo Sail\\\\ Institute of Invented Boats}'
ALL = ['eagle-eye=PASS', 'gatekeeper=PASS', 'detail-hunter=PASS', 'word-guardian=PASS', 'seal=PASS']


def call(*args: object) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, encoding='utf-8', errors='replace')


def paper(folder: Path) -> Path:
    """The paper of evals/ without its traps: they are for agents."""
    source = (HERE.parent / 'evals/files/paper.tex').read_text(encoding='utf-8')
    source = source.replace(', \\seaname,', '').replace('\\begin{tabular}{llllllll}', '\\tiny\\setlength{\\tabcolsep}{1pt}\\begin{tabular}{llllllll}')
    (folder / 'paper.tex').write_text(source, encoding='utf-8')
    shutil.copytree(HERE.parent / 'evals/files/template', folder / 'kit')
    return folder / 'paper.tex'


def test_a_whole_job_with_its_gates():
    if not shutil.which('pdflatex'):
        return
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        before = paper(root).read_bytes()
        w, m = root / 'w', root / 'memory.md'
        begun = call('start', root / 'paper.tex', root / 'kit', '-o', w, '--result', root / 'r', '--class', 'harbour', '--memory', m)
        assert begun.returncode == 0 and 'HARNESS_MODE: harness2' in begun.stdout and 'NEXT:' in begun.stdout, begun.stdout + begun.stderr
        assert 'no round yet' in call('finish', w, '--memory', m, '--verdict', *ALL).stdout  # verdicts without a check open nothing
        (root / 'a.tex').write_text(AUTHOR, encoding='utf-8')
        (root / 'bad.txt').write_text('@@ main.tex\n<<<\nThere is no evidence of wear.\n===\nThere is evidence of wear.\n>>>\n', encoding='utf-8')
        refused = call('round', w, '--author', root / 'a.tex', '--edits', root / 'bad.txt')
        assert refused.returncode and 'G4 guard: FAIL' in refused.stdout and 'no evidence of wear' in (root / 'r/main.tex').read_text(encoding='utf-8'), refused.stdout
        done = call('round', w, '--solo')
        assert done.returncode == 0 and 'ROUND 1 of 3' in done.stdout and 'LOOK AT:' in done.stdout, done.stdout + done.stderr
        assert '=== gatekeeper' in done.stdout and '=== detail-hunter' in done.stdout
        half = call('finish', w, '--memory', m, '--verdict', 'eagle-eye=PASS')
        assert half.returncode and 'NOT DELIVERED' in half.stdout and 'no verdict of seal' in half.stdout, half.stdout + half.stderr
        whole = call('finish', w, '--memory', m, '--solo', '--verdict', *ALL)
        assert whole.returncode == 0 and 'DELIVERED' in whole.stdout and '(the maker)' in whole.stdout and (root / 'r/main.pdf').is_file(), whole.stdout + whole.stderr
        assert '- Run: latex' in m.read_text(encoding='utf-8') and 'Quiet Pumps' not in m.read_text(encoding='utf-8')
        with (root / 'r/main.tex').open('a', encoding='utf-8') as f:
            f.write('% later\n')
        assert 'STALE' in call('status', w).stdout
        late = call('finish', w, '--memory', m, '--verdict', *ALL)
        assert late.returncode and 'VERDICTS NOT TAKEN' in late.stdout
        assert (root / 'paper.tex').read_bytes() == before


def state(folder: Path, **last: object) -> dict:
    (folder / 'main.tex').write_text('text', encoding='utf-8')
    one = {'main': str(folder / 'main.tex'), 'verdicts': {}, 'refused': False, 'rounds': []}
    now = h2.digest(one)
    return {**one, 'rounds': [{'same': True, 'latex': True, 'calls': {'gatekeeper': 'x'}, 'edits': False, 'digest': now, **last}],
            'verdicts': {r: {'verdict': 'PASS', 'note': '', 'digest': now, 'solo': False} for r in ('eagle-eye', 'gatekeeper', 'seal')}}


def test_one_open_point_closes_the_gate():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        said = lambda s: {g: v for g, (v, _) in h2.gates(s).items()}
        good = state(folder)
        assert set(said(good).values()) == {'PASS'}
        assert said(state(folder, same=False))['G1'] == 'FAIL' and said(state(folder, latex=False))['G3'] == 'FAIL'
        assert said({**good, 'refused': True})['G4'] == 'FAIL'
        assert said({**good, 'verdicts': {**good['verdicts'], 'seal': {**good['verdicts']['seal'], 'verdict': 'FAIL', 'note': 'new text'}}})['G5'] == 'FAIL'
        assert said(state(folder, calls={'gatekeeper': 'x', 'detail-hunter': 'y'}))['G1'] == 'OPEN'


def test_three_rounds_are_the_limit():
    with tempfile.TemporaryDirectory() as tmp:
        one = state(Path(tmp))
        (Path(tmp) / 'state.json').write_text(json.dumps({**one, 'rounds': one['rounds'] * 3}), encoding='utf-8')
        done = call('round', tmp)
        assert done.returncode and 'STOPPED' in done.stdout


def test_one_unknown_command_is_one_line():
    report = '\n'.join(f'ERROR: ! Undefined control sequence. -> l.{n} ...text {n} \\seal' for n in range(9)) + '\nMISSING: a word\n      original x\nchatter'
    assert h2.digested(report) == ['ERROR: ! Undefined control sequence. -> l.0 ...text 0 \\seal', 'MISSING: a word', '      original x']


if __name__ == '__main__':
    for name, function in list(globals().items()):
        if name.startswith('test_'):
            function()
            print('ok', name)
