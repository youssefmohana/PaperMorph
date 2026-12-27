"""LaTeX to LaTeX by changing only the frame. All papers here are invented."""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'scripts'), str(HERE)]

from frame_body import caption_above, columns_of, fit_floats, items_of, numeric_cites, set_widths, shrink, without_labels  # noqa: E402
from frame_front import split_front  # noqa: E402
from frame_rules import OTHER, packages, without_settings  # noqa: E402
from test_convert import run  # noqa: E402

NAMES = {'oar': ('Oar and Sail', '2015'), 'mast': ('Mast et al.', '2018')}
PAPER = r'''\documentclass[11pt]{article}
\usepackage[margin=1in]{geometry}
\usepackage{harbour}
\usepackage[round]{natbib}
\usepackage{amsmath,booktabs}
\newcommand{\boat}[1]{\emph{#1}}
\setlength{\parindent}{0pt}
\title{Rowing \\ at Night}
\author{Ann Oar\thanks{Paid by the harbour.} \and Bo Sail}
\begin{document}
\maketitle
\begin{abstract}
We row 12 boats, \etal
\end{abstract}
\section{Boats}\label{s:b}
As \citet{oar} say, \boat{Gull} is fast \citep[p.~3]{mast}. See Table~\ref{t:x} and Section~\ref{s:b}.
\begin{table}[h]
\begin{tabular}{lr}\toprule Boat & Speed\\ Gull & 7.5\\\bottomrule\end{tabular}
\caption{Speeds of boats.}\label{t:x}
\end{table}
\newpage
\begin{equation}\label{e:v} v = \frac{s}{t} + 12.5 \end{equation}
\begin{thebibliography}{9}
\bibitem[Oar and Sail(2015)]{oar} A. Oar and B. Sail. Boats. \emph{J. Sea}, 3:1--9, 2015.
\bibitem[Mast et~al.(2018)Mast, Keel, and Rope]{mast} C. Mast, D. Keel, and E. Rope. Oars. \emph{J. Sea}, 6:4--8, 2018.
\end{thebibliography}
\end{document}
'''
STYLE = '\\textwidth=5in\n\\newcommand{\\etal}{\\emph{et al.}}\n\\newcommand{\\unused}{x}\n'


def test_citations_keep_what_was_printed():
    say = []
    out = numeric_cites(r'\citet{oar} and \citep[see][p. 2]{mast,oar} and \citeauthor{mast} (\citeyear{mast}) and \citep{oar}', NAMES, False, say)
    assert out == r'Oar and Sail~\cite{oar} and see \cite[p. 2]{mast,oar} and Mast et al. (2018) and \cite{oar}' and not say


def test_an_unknown_name_is_reported_not_guessed():
    say = []
    assert numeric_cites(r'\citet{ghost}', NAMES, False, say) == r'\cite{ghost}' and 'BY HAND' in say[0]


def test_plain_cite_prints_names_only_in_an_author_year_style():
    assert numeric_cites(r'\cite{oar}', NAMES, True, []) == r'Oar and Sail~\cite{oar}'
    assert numeric_cites(r'\cite{oar}', NAMES, False, []) == r'\cite{oar}'


def test_labels_with_deep_braces_and_brackets():
    text = '\\bibitem[{{{B\\"uy{\\H{u}}k}, {van Dijk} [ed.]}(2017)}]{k1} One.\n\\bibitem{k2} Two.'
    assert [k for _, k, _, _ in items_of(text)] == ['k1', 'k2']
    assert without_labels(text) == '\\bibitem{k1} One.\n\\bibitem{k2} Two.'


def test_page_settings_go_and_the_authors_commands_stay():
    dropped = []
    pre = without_settings('\\setlength{\\textwidth}{6in}\\parskip=2pt\n\\pagestyle{empty}\\newcommand{\\editor}{Ann}\\renewcommand{\\baselinestretch}{1.5}\\setlength{\\fboxsep}{1pt}', dropped)
    assert '\\newcommand{\\editor}{Ann}' in pre and '\\setlength{\\fboxsep}{1pt}' in pre
    assert not re.search('textwidth|parskip|pagestyle|baselinestretch', pre) and len(dropped) == 4


def test_packages_of_the_page_go_and_options_stay():
    out, seen = packages('\\usepackage{geometry,booktabs}\\usepackage[ruled]{algorithm2e}\\usepackage{booktabs}', OTHER, ['venue'], [])
    assert out == '\\usepackage{booktabs}\\usepackage[ruled]{algorithm2e}' and seen == {'booktabs', 'algorithm2e'}


def test_title_block_is_taken_apart_word_for_word():
    pre, body, parts = split_front('\\title{\\vspace{-2mm}Rowing \\\\ at Night-\\\\Time}\\author{Ann}\\newcommand{\\x}{1}', '\n\\maketitle\\begin{abstract}We row.\\end{abstract}\\keywords{oars}\nText before. \\section{One}')
    assert parts == {'title': 'Rowing at Night-Time', 'abstract': 'We row.', 'keywords': 'oars', 'rest': '\\author{Ann}'}
    assert body.strip() == 'Text before. \\section{One}' and '\\newcommand{\\x}{1}' in pre


def test_a_caption_moves_above_its_table_with_its_label():
    out = caption_above('\\centering\\begin{tabular}{l}a\\end{tabular}\\caption{Boats {of} wood}\\label{t}')
    assert out.replace('\n', '') == '\\centering\\caption{Boats {of} wood}\\label{t}\\begin{tabular}{l}a\\end{tabular}'


def test_widths_follow_the_column():
    assert set_widths(r'\includegraphics[width=0.5\textwidth]{a}', True) == r'\includegraphics[width=\linewidth]{a}'
    assert set_widths(r'\includegraphics[width=12cm]{a}', False) == r'\includegraphics[width=\linewidth]{a}'
    two = r'\includegraphics[width=0.4\textwidth]{a}\includegraphics[width=0.4\textwidth]{b}'
    assert set_widths(two, True) == two.replace('textwidth', 'linewidth')


def test_many_columns_take_the_whole_page():
    assert columns_of(r'\begin{tabular}{l*{3}{c}|p{2cm}@{}r}') == 6
    wide = fit_floats(r'\begin{table}[h]\begin{tabular}{lcccccccc}x\end{tabular}\end{table}', '.', 2, True, True)
    assert wide.startswith(r'\begin{table*}[!t]') and wide.endswith(r'\end{table*}')


def test_a_wide_table_gets_smaller_letters_then_both_columns():
    once = shrink(r'\begin{table}[!t]\begin{tabular}{l}x\end{tabular}\end{table}', {0: 30})
    assert r'[!t]\footnotesize' in once and 'table*' not in once
    assert r'\begin{table*}' in shrink(once, {0: 30})


def framed(folder, *options):
    (folder / 'paper').mkdir()
    (folder / 'template').mkdir()
    (folder / 'paper' / 'm.tex').write_text(PAPER, encoding='utf-8')
    (folder / 'paper' / 'harbour.sty').write_text(STYLE, encoding='utf-8')
    (folder / 'template' / 'journal.cls').write_text('\\NeedsTeXFormat{LaTeX2e}\\ProvidesClass{journal}\\LoadClass[twocolumn]{article}\n', encoding='utf-8')
    said = run('morph.py', 'short', folder / 'paper' / 'm.tex', folder / 'template', '-o', folder / 'work', '--result', folder / 'result', '--columns', '2', *options)
    return said, (folder / 'result' / 'main.tex').read_text('utf-8')


def refused(script, *args):
    done = subprocess.run([sys.executable, str(HERE.parent / 'scripts' / script), *map(str, args)], capture_output=True, text=True, encoding='utf-8')
    assert done.returncode == 1, done.stdout
    return done.stderr


def test_the_short_way_from_end_to_end():
    if not shutil.which('pdflatex'):
        print('  (pdflatex is not installed: skipped)')
        return
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        said, text = framed(folder)
        assert 'Paid by the harbour' in said and '\\author{AUTHORS}' in text
        assert '\\newcommand{\\etal}{\\emph{et al.}}' in text and 'unused' not in text, 'only the lost command is taken from the old style'
        assert 'geometry' not in text and '\\newpage' not in text and '\\newcommand{\\boat}[1]{\\emph{#1}}' in text
        main, result = folder / 'result' / 'main.tex', folder / 'work'
        first = run('morph.py', 'check', result, main, ok=(0, 1))
        assert 'title block' in first, 'a missing author block must be seen'
        main.write_text(text.replace('\\author{AUTHORS}', '\\author{Ann Oar\\thanks{Paid by the harbour.} \\and Bo Sail}'), encoding='utf-8')
        assert 'changed after check' in refused('morph.py', 'deliver', result, main)
        second = run('morph.py', 'check', result, main, ok=(0, 1))
        assert 'missing 0 | moved 0' in second and 'no errors' in second and 'references 2 -> 2 | citations 2 -> 2' in second, second
        assert 'Pages that look different from check 1' in second
        assert 'main.pdf' in run('morph.py', 'deliver', result, main) and (folder / 'result' / 'main.pdf').is_file()


def test_code_and_a_far_bib_come_through_unharmed():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        code = '\\begin{verbatim}\n\\newpage % keep\necho $$ and $$ \\cite{oar}\n\\end{verbatim}'
        (tmp / 'paper').mkdir()
        bib = '@article{oar, title = {On Hafen boats}, author = {Ann Oar}, journal = {Sea}, year = 2015}\n'
        (tmp / 'paper' / 'refs.bib').write_text(bib, encoding='utf-8')
        (tmp / 'paper' / 'm.tex').write_text('\\documentclass{article}\\title{T}\\author{A}\\begin{document}\\maketitle\\section{Boats}\n' + code + '\nThe Hafen \\cite{oar}.\\bibliographystyle{plain}\\bibliography{../paper/refs}\\end{document}', encoding='utf-8')
        (tmp / 'kit').mkdir()
        (tmp / 'kit' / 'IEEEtran.cls').write_text('\\NeedsTeXFormat{LaTeX2e}\\ProvidesClass{IEEEtran}\\LoadClass[twocolumn]{article}\n', encoding='utf-8')
        run('frame.py', tmp / 'paper' / 'm.tex', tmp / 'kit', '-o', tmp / 'result', '--options', 'conference')
        out = (tmp / 'result' / 'main.tex').read_text(encoding='utf-8')
        assert code in out and '{IEEEcontrol,refs}' in out and (tmp / 'result' / 'refs.bib').is_file()
        assert (tmp / 'paper' / 'refs.bib').read_text(encoding='utf-8') == bib


def test_a_used_folder_is_not_overwritten():
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'result').mkdir()
        (Path(tmp) / 'result' / 'mine.txt').write_text('mine')
        (Path(tmp) / 'm.tex').write_text(PAPER, encoding='utf-8')
        assert 'not empty' in refused('frame.py', Path(tmp) / 'm.tex', tmp, '-o', Path(tmp) / 'result')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_') and callable(test):
            test()
            print('ok', name)
