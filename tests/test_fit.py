"""What the first round of the benchmark on the new architecture found: false alarms and steps that a script can take. Invented texts only."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import check_parts  # noqa: E402
import edits  # noqa: E402
import frame  # noqa: E402
import guard_source  # noqa: E402
from flatten import flatten  # noqa: E402
from frame_fit import appendix_letters, class_theorems, fit_tables, ieee_proofs, without_natbib_code  # noqa: E402
from tex_lists import naming_cite, one_form, one_list, with_sign  # noqa: E402


def faults(old: str, new: str) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        a, b = Path(tmp) / 'a', Path(tmp) / 'b'
        for folder, text in ((a, old), (b, new)):
            folder.mkdir()
            (folder / 'main.tex').write_text('\\documentclass{article}\n\\begin{document}\n' + text + '\n\\end{document}\n', encoding='utf-8')
        return guard_source.tex_faults(a / 'main.tex', b / 'main.tex')


def flat(text: str, apart: bool = True):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'main.tex'
        path.write_text('\\documentclass{article}\n\\begin{document}\n' + text + '\n\\end{document}\n', encoding='utf-8')
        return flatten(path, False, None, None, apart)


def test_guard_lets_line_breaking_helpers_pass():
    assert not faults('The boat sails home.', '\\emergencystretch=1em \\begin{sloppypar}The boat\\linebreak[4] sails home.\\end{sloppypar}')


def test_guard_still_refuses_a_word_and_a_number():
    assert faults('The boat sails home.', '\\sloppy The boat sails out.')
    assert faults('We saw 12 boats.', 'We saw 13 boats.')


def test_a_float_may_stand_elsewhere_but_text_and_floats_keep_their_order():
    table = '\\begin{table}\\caption{%s}\\begin{tabular}{l}a\\\\\\end{tabular}\\end{table}'
    one, two, three = 'The first long paragraph about boats.', 'The second long paragraph about sails.', table % 'Masts of the fleet'
    texts = lambda *x: [str(b) for b in flat('\n\n'.join(x)).blocks]
    assert texts(one, two, three) == texts(three, one, two)
    assert texts(one, two, three) != texts(two, one, three)
    other = table % 'Ropes of the fleet'
    assert texts(one, three, other) != texts(one, other, three)


def test_labels_are_compared_when_both_sides_are_latex():
    old, new = flat('See \\ref{fig:a} and \\ref{fig:b}.'), flat('See \\ref{fig:a} and \\ref{fig:b}.')
    new.keys, new.linked, new.mentions = list(new.mentions), False, [('fig', '1'), ('fig', '1')]
    assert check_parts.check_mentions(old, new) == 0
    new.keys = [('?', 'fig:b'), ('?', 'fig:a')]
    assert check_parts.check_mentions(old, new) > 0


def test_second_list_becomes_plain_and_keeps_its_heading():
    source = one_list('\\newcites{data}{Data Sources}\\nocitedata{x}\\bibliographystyledata{plain}\\bibliographydata{more}')
    assert source == '\\nocite{x}\\section*{Data Sources}\n\\bibliography{more}'


def test_settings_of_the_old_style_are_no_reference():
    assert one_form('\\bstctlcite{IEEEctl:nodash}\\nocite{IEEEctl:nodash}\\nocite{roe2020}') == '\\nocite{roe2020}'


def test_cite_that_prints_names():
    head = '\\DeclareRobustCommand{\\cite}[2][]{\\if\\relax#1\\relax\\citet{#2}\\else\\citep[#1]{#2}\\fi}'
    assert naming_cite(head + '\\cite{a} \\cite[p.~2]{b}') == '\\citet{a} \\citep[p.~2]{b}'
    assert naming_cite('\\cite{a}') == '\\cite{a}'


def test_signs_between_keywords():
    assert with_sign('boats, sails (long, short), $a,b$', '\\and') == 'boats \\and sails (long, short) \\and $a,b$'
    assert one_form('\\keywords{boats \\and sails}') == one_form('\\keywords{boats, sails}')


def test_theorems_of_the_class_stay_with_the_counter_of_the_paper():
    pre, option = class_theorems('\\newtheorem{theorem}{Theorem}\\newtheorem{lemma}[theorem]{Lemma}\\newtheorem{rule}{Rule}')
    assert (pre, option) == ('\\newtheorem{rule}{Rule}', 'envcountsame')


def test_proof_of_the_old_class():
    pre, found = ieee_proofs('\\newenvironment{proof}{\\IEEEproof}{\\endIEEEproof}')
    assert found and '\\renewenvironment{proof}' in pre and pre.index('{IEEEproof}') < pre.index('\\renewenvironment')
    assert without_natbib_code('\\def\\NAT@x{a{b}}\\let\\NAT@y\\NAT@x\\newcommand{\\boat}{B}') == '\\newcommand{\\boat}{B}'


def test_wide_tables_are_fitted_or_turned():
    table = '\\begin{table*}[t]\\caption{C}\\begin{tabular}{l}a\\\\\\end{tabular}\\end{table*}'
    assert '\\resizebox{\\linewidth}' in fit_tables(table, {0: 100}, 350)
    turned = fit_tables(table.replace('\\caption', '\\scriptsize\\caption'), {0: 100}, 350)
    assert turned.startswith('\\begin{sidewaystable}\\scriptsize') and 'resizebox' not in turned
    assert fit_tables(table, {}, 350) == table


def test_appendix_word_is_not_printed_twice():
    assert '\\thesection' in appendix_letters('see Appendix~\\ref{a} \\appendix')
    assert '\\thesection' not in appendix_letters('see \\ref{a} \\appendix')


def test_a_second_list_keeps_its_own_file():
    with tempfile.TemporaryDirectory() as tmp:
        root, out = Path(tmp) / 'p', Path(tmp) / 'r'
        root.mkdir()
        out.mkdir()
        for name in ('one', 'two'):
            (root / f'{name}.bib').write_text('@misc{%s, title={Boats}}' % name, encoding='utf-8')
        body = '\\cite{one}\\bibliographystyle{x}\\bibliography{one}\\bibliographydata{two}'
        made = frame.bibliography(body, root / 'main.tex', root, {'cite': 'natbib'}, root / 'plain.bst', out, [])
        assert '\\bibliography{one}' in made and '\\bibliographydata{two}' in made and (out / 'two.bib').is_file()


def test_running_heads_are_no_new_text():
    assert one_form('\\authorrunning{A. Oar et al.}\\author{Ada Oar}') == '\\author{Ada Oar}'


def test_author_block_can_be_written_again():
    with tempfile.TemporaryDirectory() as tmp:
        main, before = Path(tmp) / 'main.tex', Path(tmp) / 'before.tex'
        main.write_text('\\author{AUTHORS}\nText', encoding='utf-8')
        edits.write_authors(main, '\\author{A. Oar}', before)
        edits.write_authors(main, '\\author{Ada Oar}', before)
        assert main.read_text(encoding='utf-8') == '\\author{Ada Oar}\nText'


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
