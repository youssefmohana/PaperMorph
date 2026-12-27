"""The layout repairs of the short way: only the form changes. All texts here are invented."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'scripts'), str(HERE)]

from frame_bib import control_entry, keep_capitals, names_in, protect, same_but_braces  # noqa: E402
from frame_body import keep_listed, numeric_cites, set_widths, shrink  # noqa: E402
from frame_front import split_front  # noqa: E402
from frame_look import CITE_MARKS, class_theorems, headings, level_columns, plain_displays, ruled_tables, without_forced_breaks  # noqa: E402
from frame_place import late, pull  # noqa: E402
from frame_tables import next_step, tidy  # noqa: E402
from tex_source import strip_comments, without_switched_off  # noqa: E402

NAMES = {'oar': ('Oar and Sail', '2015')}


def test_names_keep_their_capitals_and_other_words_do_not():
    names = names_in('We use the Hafen force here. A boat is small, and the Hafen model holds. The Boat sinks.')
    assert names == {'Hafen'}
    assert keep_capitals('The Hafen Effect in Small Boats With MgO and GPT-4', names) == 'The {Hafen} Effect in Small Boats With {MgO} and {GPT-4}'
    assert keep_capitals('Boats near the {Nile} river in Egypt', names) == 'Boats near the {Nile} river in {Egypt}'


def test_only_braces_may_change_in_a_bib():
    old = '@article{a, title = {On Hafen boats}, year = 2001}\n'
    assert protect(old, {'Hafen'}) == '@article{a, title = {On {Hafen} boats}, year = 2001}\n'
    assert same_but_braces(old, protect(old, {'Hafen'}))
    for a, b in ((old, old.replace('boats', 'ships')), ('t={The rapist}', 't={Therapist}'), ('a={G\\"odel}', 'a={G\\odel}'), ('$x^{10}$', '$x^10$'), ('{\\emph {Boat}s}', '{\\emph Boats}'), ('x', 'x@IEEEtranBSTCTL{c,\n}\n@misc{fake,\n}')):
        assert not same_but_braces(a, b)


def test_code_is_kept_letter_for_letter():
    for name in ('Verbatim', 'alltt', 'verbatim'):
        code = '\\begin{%s}\n%% load\nx = 1; %% one \\verb|a_b|\n\\end{%s}' % (name, name)
        assert strip_comments('A % note\n' + code) == 'A ' + code
    assert strip_comments('\\verb|a%b| c % note') == '\\texttt{a\\%b} c '


def test_only_what_is_switched_off_goes():
    assert without_switched_off(r'a\iffalse old \iftrue x\else y\fi $\iff$ \else KEPT\fi b') == 'a KEPT b'
    assert without_switched_off(r'a\iffalse old\fi b') == 'a b' and without_switched_off(r'\iffalse x') == r'\iffalse x'


def test_a_work_cited_by_its_year_stays_in_the_list():
    old = r'In \citeyear[p.~5]{oar} we row.'
    new = keep_listed(old, numeric_cites(old, NAMES, False, []))
    assert new.split('\n') == ['In 2015, p.~5 we row.', r'\nocite{oar}', '']


def test_web_addresses_are_printed_only_when_the_old_list_had_them():
    assert 'use_url = "no"' in control_entry(r'\bibitem{a} Oar, 2001.')
    assert 'use_url' not in control_entry(r'\url{https://example.org}')


def test_names_are_typed_only_where_the_sentence_needs_them():
    assert numeric_cites(r'Flamingo \cite{oar} is fast', NAMES, True, []) == r'Flamingo \cite{oar} is fast'
    assert numeric_cites(r'as shown by \cite{oar}', NAMES, True, []) == r'as shown by Oar and Sail~\cite{oar}'


def test_breaks_at_the_end_of_a_paragraph_go_and_those_of_tables_stay():
    assert without_forced_breaks('One.\\\\\n\nTwo.') == 'One.\n\nTwo.'
    table = '\\begin{tabular}{l}a\\\\\n\nb\\end{tabular}'
    assert without_forced_breaks(table) == table


def test_headings_get_the_numbers_of_the_template():
    body = r'\section*{Boats}x\subsection*{Oars}\section*{Sails}\section*{Ropes}\section*{Acknowledgements}y'
    assert headings(body) == r'\section{Boats}x\subsection{Oars}\section{Sails}\section{Ropes}\section*{Acknowledgements}y'
    assert headings(r'\section{Boats}\section{Acknowledgment}') == r'\section{Boats}\section*{Acknowledgment}'


def test_old_displays_become_align():
    assert plain_displays(r'\begin{eqnarray*}a&=&b\\ &<&c\end{eqnarray*}') == r'\begin{align*}a&= b\\ &< c\end{align*}'
    assert plain_displays('$$x$$') == r'\[x\]'


def test_theorems_take_the_style_of_the_class_unless_the_paper_needs_amsthm():
    assert class_theorems('\\usepackage{amsthm,bm}\\theoremstyle{plain}', '') == ('\\usepackage{bm}', True)
    assert class_theorems('\\usepackage{amsthm}\\newtheorem*{x}{X}', '')[1] is False


def test_ruled_tables_get_rules_with_room():
    out = ruled_tables(r'\begin{ruledtabular}\begin{tabular}{lr}A & 1\\ \hline B & 2\end{tabular}\end{ruledtabular}')
    assert r'\toprule' in out and r'\midrule' in out and out.index('B & 2') < out.index(r'\bottomrule') and 'ruledtabular' not in out


def test_a_squeezed_table_gets_readable_letters():
    table = '\\begin{tabular}{lll}A & a very long text that must be broken over lines & B\\\\\\end{tabular}'
    box = '\\resizebox{\\linewidth}{!}{' + table + '}'
    assert next_step('table', box, [(250, 200)], 2, True) == ('table', table)
    assert next_step('table', box, [(250, 600)], 2, True)[0] == 'table*'
    kind, inner = next_step('table*', box, [(505, 900)], 2, True)
    assert kind == 'table*' and 'p{' in inner and 'resizebox' not in inner and 'a very long text that must be broken over lines' in inner


def test_a_float_stands_in_the_middle_of_its_column():
    assert tidy('\\includegraphics{a}').startswith('\\centering')
    assert tidy('\\centering x') == '\\centering x'
    assert '\\resizebox{\\linewidth}{!}{\\begin{tabular}' in tidy('\\begin{adjustbox}{width=0.5\\linewidth}\\begin{tabular}{l}a\\end{tabular}\\end{adjustbox}')


def test_a_picture_that_takes_both_columns_is_wide_enough_to_read():
    assert set_widths(r'\includegraphics[width=0.5\textwidth]{a}', True, True) == r'\includegraphics[width=0.8\linewidth]{a}'
    pair = '\\begin{figure*}[!t]\\begin{tabular}{ll}\\includegraphics{a}&\\includegraphics{b}\\end{tabular}\\end{figure*}'
    assert '\\setlength{\\tabcolsep}{0pt}\\begin{tabular}' in shrink(pair, {0: 24})


def test_an_abstract_before_the_document_and_typed_labels():
    pre, _, parts = split_front('\\title{T}\\begin{abstract}{\\bf Abstract:} We row.\\\\ \\textbf{Keywords:} oars; boats\\end{abstract}', '\\maketitle\\section{A}x')
    assert (parts['abstract'], parts['keywords']) == ('We row.', 'oars; boats') and 'abstract' not in pre


def test_a_late_float_moves_to_its_first_mention_and_never_over_another():
    def figure(n):
        return '\\begin{figure*}[!t]\\caption{c}\\label{f%d}\\end{figure*}' % n
    filler = 'Words of the paper. ' * 40
    text = '\\begin{document}\\section{A}\n\nSee \\ref{f1}.' + filler + '\n\n' + filler + '\n\n' + figure(1) + '\n\nSee \\ref{f2}.\n\n' + figure(2)
    moved = pull(text, 0)
    assert moved.index('label{f1}') < moved.index('See \\ref{f1}') and sorted(moved.split()) == sorted(text.split())
    assert late('PMAT<0><7>\nPMSAID<0><4>\nPMAT<1><4>\nPMSAID<1><4>') == [0]


def test_the_last_columns_are_levelled_only_when_no_float_can_vanish():
    words, refs = 'Words of the paper. ' * 900, '\\bibliographystyle{IEEEtran}\\bibliography{a}'
    assert '\\balance\n' + refs in level_columns(words + refs)
    for near in (words + '\\begin{table*}x\\end{table*}' + refs, words + refs + '\\appendix\\begin{table*}x\\end{table*}'):
        assert level_columns(near) == near


def test_citation_marks_are_those_of_the_class():
    assert CITE_MARKS.sub('', '\\renewcommand{\\citepunct}{,\\penalty\\citepunctpenalty\\,}\\renewcommand{\\citedash}{--}\\newcommand{\\boat}{x}') == '\\newcommand{\\boat}{x}'


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
