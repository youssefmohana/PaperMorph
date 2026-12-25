"""The task files of the reviewers: they must show page faults and changed tables, and stay quiet about good ones."""
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'scripts'), str(HERE)]

import packets  # noqa: E402


def line(text, x, y):
    """Letters of 5 x 8 points, one after the other."""
    return [(c, x + 6 * k, y, x + 6 * k + 5, y + 8) for k, c in enumerate(text) if c != ' ']


def page(*lines):
    body = [c for k in range(20) for c in line('pumps drip at night and in the day', 50, 100 + 14 * k)]
    return {'chars': body + [c for x in lines for c in line(*x)], 'size': (300, 500), 'pictures': 0}


def faults(*lines):
    return {what for _, what, _ in packets.page_faults([page(), page(*lines), page()])}


def test_good_pages_have_no_fault():
    assert faults() == set() and faults(('a line above', 50, 450)) == set()


def test_page_faults_are_found():
    assert 'letters on top of other letters' in faults(('valves', 52, 101))
    assert 'text outside the usual margins' in faults(('a very long line that leaves the page here', 50, 450))
    assert 'an unknown reference is printed as ??' in faults(('see ??', 50, 450))


def table(*rows, num='1', caption='Losses of water.'):
    cell = lambda s: {'inl': [{'t': 'text', 's': s}]}
    return {'type': 'table', 'num': num, 'caption': [{'t': 'text', 's': caption}], 'rows': [[cell(s) for s in r] for r in rows]}


def test_tables_are_compared_and_placed():
    texts = ['nothing', packets.letters('Table 1. Losses of water. a 1'), packets.letters('TABLE II Losses of water. b 2')]
    old = {'blocks': [table(['a', '1']), table(['b', '2'], num='2')]}
    good = packets.tables(old, old, texts, [])
    assert 'page 2' in good[3] and 'page 3' in good[4] and good[4].endswith('all cells equal'), good
    bad = packets.tables(old, {'blocks': [table(['a', '1']), table(['b', '3'], num='2')]}, texts, [])
    assert 'all cells equal' not in bad[4] and "('2'" in bad[5], bad


def test_a_reviewer_is_called_again_only_for_something_new():
    assert packets.without_places('Table 1, page 3: 2 rows') == packets.without_places('Table 1, page 4: 2 rows')
    assert packets.without_places('Table 1, page 3: 2 rows') != packets.without_places('Table 1, page 3: 3 rows')


def test_lines_to_judge_come_from_the_report():
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / 'check-1.md'
        report.write_text('x\n## Text and parts\nblocks compared 3\nCHANGED: Pumps\n      original a -> result b\nAUDIT: SAME TEXT\n', encoding='utf-8')
        assert packets.judged_lines(report) == ['CHANGED: Pumps', '      original a -> result b']


if __name__ == '__main__':
    from test_convert import run_all
    sys.exit(run_all(globals()))
