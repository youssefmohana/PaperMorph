"""The audit must see a touched original and any new, lost or rewritten word. All texts are invented."""
import argparse
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'scripts'), str(HERE)]

import docx  # noqa: E402

import audit  # noqa: E402

from check_text import read_allow, without_accepted  # noqa: E402
from test_convert import run  # noqa: E402

TEXT = ['The pump recieved water at night.', 'It ran for 12 hours and did not stop.']


def paper(path, lines):
    d = docx.Document()
    d.add_heading('Method', 1)
    for line in lines:
        d.add_paragraph(line)
    d.save(path)


def outcome(lines, touch=False):
    """0 when the audit accepts a result with these lines."""
    with tempfile.TemporaryDirectory() as tmp:
        a, b, lock = (Path(tmp) / n for n in ('a.docx', 'b.docx', 'w/lock.json'))
        paper(a, TEXT)
        run('audit.py', 'lock', a, '-o', lock)
        paper(b, lines)
        if touch:
            paper(a, ['The pump received water at night.', TEXT[1]])
        try:
            run('audit.py', 'check', lock, a, b)
        except AssertionError:
            return 1
        return 0


def test_same_text_passes_with_its_typo():
    assert outcome(TEXT) == 0


def test_every_kind_of_new_text_fails():
    for lines in (['The pump received water at night.', TEXT[1]], [*TEXT, 'This shows its value.'], TEXT[:1], [TEXT[0], 'It ran for 12 hours without a stop.']):
        assert outcome(lines), lines


def test_touched_original_fails():
    assert outcome(['The pump received water at night.', TEXT[1]], touch=True)


def test_a_line_of_the_report_is_accepted_as_printed():
    printed = [('CHANGED', 'Keywords', [(';', '|'), ('now', 'not')]), ('CHANGED', 'Thanks', [('heading level 1', 'level 4, unlike the other headings of this level')])]
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'a.txt').write_text('; => | # keywords\nheading level 1 => level 4, unlike the other headings of this level # run-in heading\n', encoding='utf-8')
        long = [('CHANGED', 'x', [('; ' + 'a' * 90, '| ' + 'b' * 90)])]
        assert without_accepted(long, read_allow(Path(tmp) / 'a.txt')) == long
        assert without_accepted(printed, read_allow(Path(tmp) / 'a.txt')) == [('CHANGED', 'Keywords', [('now', 'not')])]


def test_a_blocked_second_witness_is_told_and_does_not_stop_the_audit():
    kept = audit.WITNESS
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for made in (False, True):
                audit.WITNESS = Path(tmp) / 'witness.exe'
                if made:
                    audit.WITNESS.write_text('no program', encoding='utf-8')
                told = audit.second_opinion(audit.witness(argparse.Namespace(paper='a', result='b')))
                assert told[0].startswith('NOT RUN'), told
    finally:
        audit.WITNESS = kept


def test_lock_is_made_once():
    with tempfile.TemporaryDirectory() as tmp:
        paper(Path(tmp) / 'a.docx', TEXT)
        run('audit.py', 'lock', Path(tmp) / 'a.docx', '-o', Path(tmp) / 'l.json')
        run('audit.py', 'lock', Path(tmp) / 'a.docx', '-o', Path(tmp) / 'l.json', ok=(1,))


if __name__ == '__main__':
    from test_convert import run_all
    sys.exit(run_all(globals()))
