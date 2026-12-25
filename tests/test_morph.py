"""The two commands join the smaller scripts. All texts are invented."""
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'scripts'), str(HERE)]

from test_audit import TEXT, paper  # noqa: E402
from test_convert import make_template, run  # noqa: E402


def test_start_makes_everything_the_agents_need():
    with tempfile.TemporaryDirectory() as tmp:
        a, t, work = Path(tmp) / 'a.docx', Path(tmp) / 't.docx', Path(tmp) / 'w'
        paper(a, TEXT)
        make_template(t)
        run('morph.py', 'start', a, t, '-o', work)
        assert all((work / n).is_file() for n in ('lock.json', 'paper.json', 'job.json', 'template/report.md'))
        assert json.loads((work / 'job.json').read_text(encoding='utf-8'))['paper'] == str(a.resolve())
        run('morph.py', 'start', a, t, '-o', work, ok=(1,))


def test_wrong_input_stops():
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'a.pdf').write_bytes(b'%PDF-1.4')
        run('morph.py', 'start', Path(tmp) / 'a.pdf', Path(tmp) / 'a.pdf', '-o', Path(tmp) / 'w', ok=(1,))
        run('morph.py', 'check', Path(tmp) / 'w', Path(tmp) / 'a.pdf', ok=(1,))


if __name__ == '__main__':
    from test_convert import run_all
    sys.exit(run_all(globals()))
