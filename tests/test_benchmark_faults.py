"""One test for each fault that the benchmark papers showed. All texts are invented; no line comes from a real paper."""
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'scripts'), str(HERE)]

import bbl  # noqa: E402
from bbl import as_cited, only_cited  # noqa: E402
from common import plain  # noqa: E402
from refs import parse_bib  # noqa: E402
from test_convert import run  # noqa: E402
from test_reported import tex  # noqa: E402
from tex_floats import separate  # noqa: E402
from tex_source import apart, closed_groups, common_forms, settle_counters, settle_ifs, without_lengths  # noqa: E402

CLASS = '\\documentclass{article}\n\\usepackage{graphicx,algorithm,algorithmic,tikz,makecell,amsmath}\n'


def convert(body, files=None, head=''):
    """(text of all written files, result of check_text) for a small paper that goes through the converter."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for name, text in (files or {}).items():
            (tmp / name).write_text(text, encoding='utf-8')
        (tmp / 'm.tex').write_text(f'{CLASS}{head}\\begin{{document}}\n\\section{{Boats}}\n{body}\n\\end{{document}}\n', encoding='utf-8')
        run('read_paper.py', tmp / 'm.tex', '-o', tmp / 'w' / 'paper.json', ok=(0, 1))
        run('write_latex.py', tmp / 'w' / 'paper.json', '-o', tmp / 'out', '--cite', 'cite', '--columns', '2')
        names = sorted((tmp / 'out' / 'sections').glob('*.tex'))
        (tmp / 'out' / 'main.tex').write_text(CLASS + '\\begin{document}\n' + ''.join(f'\\input{{sections/{n.stem}}}\n' for n in names) + ('\\input{references}' if (tmp / 'out' / 'references.tex').exists() else '\\bibliographystyle{plain}\\bibliography{references}') + '\n\\end{document}\n', encoding='utf-8')
        written = ''.join(p.read_text('utf-8') for p in [*names, *(tmp / 'out').glob('*.bib'), *(tmp / 'out').glob('paper-setup.tex')])
        return written, run('check_text.py', tmp / 'm.tex', tmp / 'out' / 'main.tex', ok=(0, 1))


def same(report):
    assert 'changed 0 | missing 0 | moved 0 | added 0' in report, report


def test_an_algorithm_stays_as_it_is():
    steps = '\\begin{algorithm}\\caption{Rowing}\\label{alg:row}\\begin{algorithmic}\\STATE pull the oar\\IF{tired}\\STATE rest\\ENDIF\\end{algorithmic}\\end{algorithm}'
    written, report = convert('Algorithm \\ref{alg:row} moves the boat.\n\n' + steps)
    assert '\\begin{algorithmic}' in written and '\\IF{tired}' in written
    assert 'algorithmic' in written[written.index('\\usepackage'):]
    same(report)


def test_a_drawn_figure_stays_a_drawing():
    written, report = convert('See the boat.\n\n\\begin{figure}\\begin{tikzpicture}\\draw (0,0) -- (1,1);\\end{tikzpicture}\\caption{A drawn boat}\\label{fig:b}\\end{figure}')
    assert '\\draw (0,0) -- (1,1);' in written and 'A drawn boat' in written
    same(report)


def test_an_equation_stays_in_its_list_item():
    written, report = convert('\\begin{itemize}\\item The speed is\n\\begin{equation} v = d / t \\end{equation}\nfor every boat.\\item The second boat waits.\\end{itemize}')
    assert written.index('v = d') < written.index('for every boat') < written.index('second boat waits') < written.index('\\end{itemize}')
    same(report)


def test_two_captions_in_one_float_are_two_tables():
    two = '\\begin{tabular}{c}a\\end{tabular}'.join(('\\caption{One}\\label{t1}', '\\caption{Two}\\label{t2}', ''))
    assert [p.count('\\caption') for p in separate('table', two)] == [1, 1]
    pictures = '\\includegraphics{a}\\caption{One}\\label{f1}\\includegraphics{b}\\caption{Two}\\label{f2}'
    assert ['f1' in separate('figure', pictures)[0], 'f2' in separate('figure', pictures)[1]] == [True, True]
    parts = '\\begin{subfigure}{1cm}\\includegraphics{a}\\caption{x}\\end{subfigure}\\caption{Both}'
    assert separate('figure', parts) == [parts]


def test_the_class_of_letters_in_a_key_does_not_matter():
    assert list(as_cited({'boat2020': 1, 'Other': 2}, 'We row \\citep{Boat2020}.')) == ['Boat2020', 'Other']
    written, report = convert('We row \\cite{Boat2020}.\n\n\\bibliographystyle{plain}\\bibliography{b}', {'b.bib': '@article{boat2020, title={On rowing}, author={Oar, Ann}, journal={J. Boats}, year={2020}}'})
    assert '{Boat2020,' in written and '\\cite{Boat2020}' in written
    same(report)


def test_a_sign_for_columns_in_a_key_does_not_end_the_cell():
    _, report = convert('We row \\cite{2020A&A...1}, and then we rest.\n\n\\bibliographystyle{plain}\\bibliography{b}', {'b.bib': '@article{2020A&A...1, title={On rowing}, author={Oar, Ann}, journal={J. Boats}, year={2020}}'})
    same(report)


def test_a_huge_bib_is_read_only_where_it_is_cited():
    big, bbl.BIG = bbl.BIG, 10
    try:
        text = '@string{J = "Boats"}\n@article{a, title={A}, journal=J}\n@article{b, title={B}}\n@article{c, title={C}, crossref={d}}\n@book{d, title={D}}\n'
        kept = only_cited(text, '\\cite{a,c}')
        assert ['{a,' in kept, '{b,' in kept, '{c,' in kept, '{d,' in kept, '@string' in kept] == [True, False, True, True, True]
        assert only_cited(text, '\\nocite{*}') == text
    finally:
        bbl.BIG = big


def test_a_broken_bib_keeps_its_other_entries():
    entries = parse_bib('@article{a, title={Never closed}, year={2020}\n@article{b, title={Good}, year={2021}}\n@article(c, title={Round}, year={2022})\n')
    assert list(entries) == ['a', 'b', 'c']


def test_a_shorthand_may_hold_a_colon():
    entry = parse_bib('@string{BOATS:2020:1 = "Proceedings of Boats"}\n@inproceedings{a, title={T}, booktitle = BOATS:2020:1}')['a']
    assert 'Proceedings of Boats' in str(entry)


def test_switches_of_the_author_are_settled():
    assert settle_ifs('\\newif\\ifdraft\\drafttrue A\\ifdraft B\\else C\\fi D').split() == ['ABD']
    assert 'C' in settle_ifs('\\newif\\ifdraft\\draftfalse \\ifdraft B\\else C\\fi') and 'B' not in settle_ifs('\\newif\\ifdraft\\draftfalse \\ifdraft B\\else C\\fi')
    assert settle_ifs('\\ificcvfinal final\\fi') == 'final'
    assert settle_ifs('\\ifx\\a\\b one\\fi') == '\\ifx\\a\\b one\\fi'


def test_a_change_of_letters_adds_no_space():
    written, report = convert('Clouds of H{\\sc i} are cold. {\\bf \\textit{Rain}} falls.')
    assert 'H\\textsc{i}' in written, written
    same(report)


def test_counters_made_by_the_author_are_counted():
    text = settle_counters('\\newcounter{Aff}\\newcounter{Next}\\setcounter{Aff}{1}[\\theAff]\\stepcounter{Aff}\\setcounter{Next}{\\theAff}\\addtocounter{Next}{2}[\\theAff,\\theNext]\\thepage')
    assert text == '[1][2,4]\\thepage'
    kept = '\\newcounter{Case}\\newcommand{\\case}{\\stepcounter{Case}\\theCase}\\case'
    assert settle_counters(kept) == kept


def test_a_note_in_front_of_a_citation_keeps_its_brackets():
    written, report = convert('It is a law \\citep[KS relation;][]{a}.\n\n\\bibliographystyle{plain}\\bibliography{b}', {'b.bib': '@article{a, title={On rowing}, author={Oar, Ann}, journal={J. Boats}, year={2020}}'})
    assert '(KS relation;~\\cite{a})' in written, written
    same(report)


def test_the_names_of_a_typed_list_are_the_names_of_the_label():
    written, report = convert('A review (see \\citealt{a}).\n\n\\begin{thebibliography}{9}\\bibitem[\\protect\\citeauthoryear{Oar \\& Sail}{2015}]{a} Oar P., Sail B., 2015, J. Boats, 5, 1\\end{thebibliography}')
    assert 'Oar \\& Sail~\\cite{a}' in written, written
    assert 'changed 0 | missing 0' in report, report


def test_other_ways_to_write_the_same_command():
    assert common_forms('\\begin {abstract} \\multirow{2}*{Boat}') == '\\begin{abstract} \\multirow{2}{*}{Boat}'
    assert common_forms('\\icmltitle{Boats}') == '\\title{Boats}'


def test_a_theorem_may_carry_its_label_behind_its_text():
    written, report = convert('\\begin{lemma}(Oar)\\label{l}Boats float.\\end{lemma}\n\nBy Lemma \\ref{l} we row.', head='\\newtheorem{lemma}{Lemma}\n')
    assert 'By Lemma 1 we row' in written, written
    same(report)


def test_a_definition_of_an_environment_in_the_text_is_not_text():
    written, report = convert('\\renewenvironment{abstract}\n{\\begin{center}\\textbf{Abstract}}\n{\\end{center}}\n\nBoats float.')
    assert 'textbf{Abstract}' not in written and 'Boats float.' in written
    same(report)


def test_two_formulas_side_by_side_are_no_display():
    assert apart('\\begin{document}Ann$^b$$^,$$^c$ and $$x$$ \\$ $y$') == '\\begin{document}Ann$^b${}$^,${}$^c$ and $$x$$ \\$ $y$'
    _, report = convert('\\begin{table}\\caption{Boats}\\label{t}\\begin{tabular}{ccc}a & $$ & b \\\\ 1 & 2 & 3 \\\\\\end{tabular}\\end{table}\n\nRowing is slow.')
    same(report)


def test_a_year_keeps_its_link_to_the_reference():
    written, _ = convert('Oar et al. (\\citeyear{a}) row $ $ here.\n\n\\bibliographystyle{plain}\\bibliography{b}', {'b.bib': '@article{a, title={On rowing}, author={Oar, Ann}, journal={J. Boats}, year={2020}}'})
    assert '(2020~\\cite{a})' in written and '$$' not in written, written


def test_short_forms_of_a_style_file_keep_their_text():
    style = '\\DeclareRobustCommand\\onedot{\\futurelet\\next\\@onedot}\n\\def\\etal{\\emph{et al}\\onedot} \\def\\eg{\\emph{e.g}\\onedot}\n'
    written, report = convert('Oar \\etal~row, \\eg boats, and Sail \\etal. Then \\etal, too.', {'boats.sty': style}, head='\\usepackage{boats}\n')
    text = ' '.join(re.sub(r'\\emph\{([^}]*)\}', r'\1', written).split())
    assert 'Oar et al.~row, e.g. boats, and Sail et al. Then et al., too.' in text, written
    same(report)


def test_a_switch_counts_from_its_place_on():
    from tex_source import settle_ifs
    s = '\\newif\\iflong \\longtrue \\iflong Printed.\\else No.\\fi \\longfalse \\iflong Hidden $a \\iff b$.\\fi End.'
    assert ' '.join(settle_ifs(s).split()) == 'Printed. End.', settle_ifs(s)


def test_a_group_that_never_ends_hides_nothing():
    text = '\\begin{document}{\\bf a} {b \\{ \\section{C} d'
    assert closed_groups(text) == '\\begin{document}{\\bf a} b \\{ \\section{C} d'


def test_an_abstract_before_the_document_is_found():
    doc = tex('\\documentclass{article}\\title{Boats}\\begin{abstract}We row.\\end{abstract}\\begin{document}\\maketitle\\section{A}Text.\\end{document}', whole=True)
    assert [plain(b['inl']) for b in doc['front'] if b['role'] == 'abstract'] == ['We row.']


def test_plain_tex_rows_end_like_others():
    assert without_lengths('a & b\\cr c & d') == 'a & b\\\\ c & d'
    assert '\\cref{x}' in without_lengths('\\cref{x}')


def test_authors_keep_the_marks_of_their_addresses():
    doc = tex('\\documentclass{article}\\begin{document}\\title{Boats}\\author[1]{Ann Oar}\\author[2]{Ben Sail}\\affil[1]{Lake School}\\affil[2]{Sea School}\\maketitle\\section{A}Text.\\end{document}', whole=True)
    lines = [plain(b['inl']) for b in doc['front']][1:5]
    assert lines == ['Ann Oar1', 'Ben Sail2', '1Lake School', '2Sea School'], lines


def test_lines_of_one_cell_stay_one_cell():
    _, report = convert('\\begin{table}\\caption{Boats}\\label{t}\\begin{tabular}{cc}\\makecell[c]{Rowing\\\\(speed)} & Sail \\\\ 1 & 2 \\\\\\end{tabular}\\end{table}\n\nRowing is slow.')
    same(report)


def test_a_wide_kept_figure_gets_both_columns():
    from tex_keep import written
    wide = {'tex': '\\begin{figure}[t]\\begin{tcolorbox}x\\end{tcolorbox}\\end{figure}', 'inl': []}
    assert '\\begin{figure*}' in written(wide, None, 2) and '\\begin{figure}' in written(wide, None, 1)




if __name__ == '__main__':
    failed = 0
    for name, test in list(globals().items()):
        if name.startswith('test_') and callable(test):
            try:
                test()
                print('pass', name)
            except Exception as e:  # noqa: BLE001
                failed += 1
                print('FAIL', name, type(e).__name__, str(e)[-700:])
    sys.exit(bool(failed))
