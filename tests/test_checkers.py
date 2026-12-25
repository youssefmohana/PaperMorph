"""The checkers must see small damage and must stay quiet about what only a template changes. All texts are invented."""
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'scripts'))

import docx  # noqa: E402

from check_parts import check_mentions, check_refs, check_sequence  # noqa: E402
from check_text import cited_names, compare, read_allow  # noqa: E402
from flatten import Paper, Ref, Typed, flatten, flatten_tex  # noqa: E402

REFERENCES = ['Marrow, T. (2019a). Pumps at night. Journal of Gardens, 3(1), 11–19.', 'Marrow, T. (2019b). Pumps at noon. Journal of Gardens, 3(2), 20–29.', 'Ibekwe, C., & Zhou, L. (2020). Valves. Journal of Gardens, 4(1), 1–9.']


def tex(body, bib='', folder=None):
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'm.tex').write_text('\\begin{document}\n' + body + '\n\\bibliography{r}\\end{document}', encoding='utf-8')
        (Path(tmp) / 'r.bib').write_text(bib, encoding='utf-8')
        return flatten_tex(Path(tmp) / 'm.tex', False)


def word(build):
    with tempfile.TemporaryDirectory() as tmp:
        d = docx.Document()
        build(d)
        d.save(Path(tmp) / 'p.docx')
        return flatten(Path(tmp) / 'p.docx')


def with_refs(*texts):
    def build(d):
        for t in texts:
            d.add_paragraph(t)
        d.add_heading('References', 1)
        for r in REFERENCES:
            d.add_paragraph(r)
    return word(build)


def differs(a, b):
    problems, extras = compare([a], [b])
    return bool(problems or extras)


def test_small_damage_is_seen():
    for a, b in (('It is 72.5 long.', 'It is 725 long.'), ('See Table 2, 45% more.', 'See Table 2, 99% more.'), ('Table 2, 12.5 Hz.', 'Table 2, 99 Hz.'), ('r = 0.42 here', 'r = −0.42 here'), ('about 42 of', 'about 42% of'),
                 ('in [0, 1] always', 'in [5, 9] always'), ('It is now here.', 'It is nowhere.'), ('1 000 plants', '1000 plants'), ('10⁵ cells', '105 cells'), ('10⁻¹ cells', '10-1 cells'), ('costs $5 now', 'costs 5 now'), ('A & B', 'A B'),
                 ('the group (n = 2045) grew', 'the group (n = 2099) grew'), ('He did it.', 'He did it'), ('the Rule', 'the rule'), ('p < 0.05', 'p > 0.05'), ('2019 Was a dry year.', 'Was a dry year.'), ('x' * 130 + ' 12 Plants died.', 'x' * 130 + ' Plants died.')):
        pair = [with_refs(t).blocks[0] for t in (a, b)]
        assert differs(*pair), (a, b, pair)
        assert not differs(pair[0], pair[0])


def test_template_changes_are_not_reported():
    for a, b in (('It’s "good" – yes.', "It's “good” — yes."), ('See Table II.', 'See Table 2.'), ('In Figures 2 and 3 we', 'In Figs. 4 and 5 we'), ('1. Introduction', 'Introduction'), ('21 °C', '21 º C')):
        pair = [with_refs(t).blocks[0] for t in (a, b)]
        assert not differs(*pair), (a, b, compare([pair[0]], [pair[1]]))


def test_order_and_cells_are_compared():
    problems, _ = compare(['One sentence.', 'Two sentence.', 'Three sentence.'], ['Two sentence.', 'One sentence.', 'Three sentence.'])
    assert problems and problems[0][0] == 'MOVED'

    def table(values):
        def build(d):
            t = d.add_table(2, 2)
            for c, v in zip((c for r in t.rows for c in r.cells), values):
                c.text = v
        return word(build).blocks
    assert compare(table(['a', 'b', '4', '5']), table(['a', 'b', '5', '4']))[0]
    assert any(compare(table(['a', 'b', '4', '5']), table(['a', 'b', '45', ''])))


def test_text_after_the_references_is_kept():
    def build(d):
        d.add_heading('References', 1)
        for r in REFERENCES:
            d.add_paragraph(r)
        d.add_paragraph('The pumps were lent by a neighbour.')
        d.add_heading('A. More Data', 1)
        d.add_paragraph('Extra rows.')
    p = word(build)
    assert len(p.refs) == 3 and [str(b) for b in p.blocks][-3:] == ['The pumps were lent by a neighbour.', 'A. More Data', 'Extra rows.'], (p.refs, p.blocks)


def test_citations_in_both_forms():
    p = with_refs('Pumps fail (see Marrow, 2019b; Ibekwe & Zhou, 2020, p. 4). Ibekwe and Zhou (2020) agree (n = 2045).')
    assert p.cites == [2, 3, 3], p.cites  # 2019b is the second one
    assert 'see ' in p.blocks[0] and 'p. 4' in p.blocks[0] and '2045' in p.blocks[0]
    q = tex(r'Pumps fail \citep[see][p.~4]{b,c}. \citet{c} agree (n = 2045).', '@article{b, author={Marrow, Tom}, title={Pumps at noon}, year={2019}}\n@article{c, author="Chidi Ibekwe and Lin Zhou", title={Valves}, year=2020, volume=4}')
    assert q.cites == ['b', 'c', 'c'] and q.refs['c'].names == ['Ibekwe', 'Zhou'], q
    paper = Paper({1: Ref('a'), 2: Ref('b'), 3: Ref('c')})
    assert '[0, 1]' in Typed(paper)('in [0, 1] and [2], [3] or [1]–[3]') and paper.cites == [2, 3, 1, 2, 3], paper.cites


def test_names_printed_by_a_citation_are_a_note():
    a, b = tex(r'As in \cite{c}.', '@book{c, author={Marrow, Tom}, title={T}, year={2019}}'), tex(r'As in \citet{c}.', '@book{c, author={Marrow, Tom}, title={T}, year={2019}}')
    notes = []
    assert compare(a.blocks, b.blocks, set(), cited_names(a, b), notes) == ([], []) and notes


def test_latex_source_is_read_as_latex_prints_it():
    p = tex(r'''A \url{https://x.org/a%20b} stays. 50\% of \textbf{in}put, 10$^5$ and 21\,$^\circ$C. % gone
Still here.

\paragraph{Data.} We ask.
\begin{equation} y = \begin{cases} 1 & x \\ 0 & z \end{cases} \label{e} \end{equation}''')
    assert str(p.blocks[0]).startswith('A https://x.org/a%20b stays. 50% of input'), p.blocks[0]
    assert 'Still here.' in p.blocks[0] and 'gone' not in p.blocks[0]
    w = word(lambda d: d.add_paragraph('A https://x.org/a%20b stays. 50% of input, 10⁵ and 21 °C. Still here.'))
    assert compare(w.blocks, p.blocks[:1]) == ([], []), compare(w.blocks, p.blocks[:1])
    assert compare(['Data: We ask.'], [p.blocks[1]])[0] == [], 'the mark after a run-in heading belongs to the template'
    assert p.counts['display equations'] == 1


def test_reference_swaps_are_seen():
    typed = 'A. Smith and B. Jones, "Pumps and valves," J. Pumps, vol. 3, no. 2, pp. 11-19, 2019.'
    fields = {'volume': '3', 'number': '2', 'pages': '11--19'}
    same = Ref('Smith A. Jones B. Pumps and valves J. Pumps 3 2 11-19 2019', '', ['Smith', 'Jones'], fields)
    assert check_refs({1: Ref(typed)}, {'a': same})[1] == 0
    assert check_refs({1: Ref(typed)}, {'a': Ref(same.text, '', ['Smith', 'Jones'], {**fields, 'volume': '2', 'number': '3'})})[1]
    assert check_refs({1: Ref(typed)}, {'a': Ref(same.text, '', ['Jones', 'Smith'], fields)})[1]
    assert check_refs({1: Ref(typed)}, {'a': Ref(same.text.replace('11-19', '11-18'), '', ['Smith', 'Jones'], fields)})[1]
    assert check_refs({1: Ref(typed)}, {})[1]
    assert check_sequence('c', [1, 2, 3], [1, 3, 2]) and not check_sequence('c', [1, 2], [1, 2])


def test_labels_are_compared_without_a_compiled_file():
    old = Paper({}, mentions=[('fig', '1'), ('tab', '1'), ('fig', '1')])
    good, bad = (Paper({}, mentions=m, linked=True) for m in ([('fig', 'a'), ('tab', 'b'), ('fig', 'a')], [('fig', 'a'), ('tab', 'b'), ('fig', 'c')]))
    assert not check_mentions(old, good) and check_mentions(old, bad)


def test_allow_accepts_one_difference_only():
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / 'allow.txt'
        f.write_text('colour => color # house style\n', encoding='utf-8')
        allow = read_allow(f)
    assert compare(['The colour of 41 plants.'], ['The color of 41 plants.'], allow) == ([], [])
    assert compare(['The colour of 41 plants.'], ['The color of 42 plants.'], allow)[0]


if __name__ == '__main__':
    from test_convert import run_all
    sys.exit(run_all(globals()))
