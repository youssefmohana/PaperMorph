"""One test for each fault that published papers from arXiv showed. The texts here are invented."""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'scripts'), str(HERE)]

from check_text import compare, title_block  # noqa: E402
from common import plain  # noqa: E402
from flatten import Block, flatten  # noqa: E402
from tex_read import read_tex  # noqa: E402
from tex_source import expand_macros, read_macros  # noqa: E402

BBL = r"""% made by BibTeX
\begin{thebibliography}{2}
\providecommand{\natexlab}[1]{#1}
\ifx \showDOI \undefined \def \showDOI #1{#1}\fi

\bibitem[Fern et~al\mbox{.}(2019)]%
        {fern2019}
\bibfield{author}{\bibinfo{person}{Ada Fern}, \bibinfo{person}{Bo Moss}, {and} \bibinfo{person}{Cy Reed}.} \bibinfo{year}{2019}\natexlab{}.
\newblock \showarticletitle{Pumps in small gardens}. \bibinfo{journal}{\emph{J. Gardens}} \bibinfo{volume}{3} (\bibinfo{year}{2019}), \bibinfo{pages}{1--9}.

\bibitem[Moss and Reed(2020)Moss, and Reed]{moss2020}
Bo Moss and Cy Reed.
\newblock Valves that drip.
\newblock {\em J. Gardens}, 4(1):11--19, 2020.

\end{thebibliography}
"""
MAIN = r"""\documentclass{article}\usepackage{natbib}\usepackage{adjustbox}
\begin{document}
\title{Drips}\maketitle
\section{Start}
Water is lost \citep{fern2019}. \citet{moss2020} measured it.
\begin{table}\caption{Losses.}\begin{adjustbox}{width=\columnwidth, center}\begin{tabular}{ll}a & b \\ 1 & 2\end{tabular}\end{adjustbox}\end{table}
\bibliography{absent}
\end{document}
"""


def project(tmp, main=MAIN, bbl=BBL):
    (Path(tmp) / 'main.tex').write_text(main, encoding='utf-8')
    (Path(tmp) / 'main.bbl').write_text(bbl, encoding='utf-8')
    return Path(tmp) / 'main.tex'


def test_compiled_references_stand_in_for_a_missing_bib():
    with tempfile.TemporaryDirectory() as tmp:
        doc = read_tex(project(tmp))
        assert [r['key'] for r in doc['refs']] == ['fern2019', 'moss2020'], doc['report']
        assert 'Pumps in small gardens' in plain(doc['refs'][0]['inl']) and 'person' not in plain(doc['refs'][0]['inl'])
        assert any('main.bbl' in x for x in doc['report']) and not any('missing from' in x for x in doc['report'])


def test_checker_reads_the_compiled_references_too():
    with tempfile.TemporaryDirectory() as tmp:
        seen = flatten(project(tmp))
        assert list(seen.refs) == ['fern2019', 'moss2020'] and len(seen.cites) == 2
        assert any(b.count('Moss and Reed') for b in seen.blocks), seen.blocks
        assert not any('[?]' in b for b in seen.blocks)


def test_compiled_references_are_written_as_they_were_printed():
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'in').mkdir()
        main = project(Path(tmp) / 'in')
        for cmd in (['read_paper.py', main, '-o', Path(tmp) / 'w' / 'paper.json'], ['write_latex.py', Path(tmp) / 'w' / 'paper.json', '-o', Path(tmp) / 'out', '--cite', 'cite']):
            done = subprocess.run([sys.executable, str(HERE.parent / 'scripts' / cmd[0]), *map(str, cmd[1:])], capture_output=True, text=True, encoding='utf-8')
            assert not done.returncode, done.stderr
        made = (Path(tmp) / 'out' / 'references.tex').read_text(encoding='utf-8')
        assert r'\bibitem{fern2019}' in made and r'\emph{J. Gardens}' in made and '1--9' in made, made
        text = ''.join(p.read_text(encoding='utf-8') for p in (Path(tmp) / 'out' / 'sections').iterdir())
        assert r'Moss and Reed~\cite{moss2020}' in text, text


def test_box_options_are_not_text():
    with tempfile.TemporaryDirectory() as tmp:
        doc = read_tex(project(tmp))
        table = next(b for b in doc['blocks'] if b['type'] == 'table')
        assert 'width' not in plain(table.get('note')) and len(table['rows']) == 2, table


def test_a_choice_in_a_macro_is_settled():
    source = r'\newcommand{\vect}[1]{\ifthenelse{\isempty{#1}}{\mathbf{x}}{\mathbf{x}^{(#1)}}}'
    assert expand_macros(r'\vect{} \vect{i}', read_macros(source)) == r'\mathbf{x} \mathbf{x}^{(i)}'


def converted(body, head=''):
    """(source blocks, result blocks, LaTeX) of a paper that went through reader, writer and checker."""
    from write_latex import LatexWriter
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / 'a.tex'
        source.write_text(r'\documentclass{article}%s\begin{document}%s\end{document}' % (head, body), encoding='utf-8')
        doc = read_tex(source)
        writer = LatexWriter(doc, 'cite', 1)
        made = '\n\n'.join(writer.block(b) for b in doc['blocks'])
        result = Path(tmp) / 'b.tex'
        result.write_text('\\documentclass{article}\\begin{document}\n%s\n\\end{document}' % made, encoding='utf-8')
        return flatten(source), flatten(result), made


def same(body, head=''):
    old, new, made = converted(body, head)
    problems, extras = compare(old.blocks, new.blocks)
    assert not problems and not extras, (problems, extras, made)
    return old, new, made


def test_a_formula_after_a_line_break_does_not_swallow_the_paper():
    old, _, _ = same('We use the Pearson \\\\$\\chi^2$-distance here.\n\nThe next text stays. It costs \\$5 and $x$ more.')
    assert len(old.blocks) == 3 and "$5 and" in old.blocks[2], old.blocks


def test_many_lost_blocks_are_compared_fast():
    lines = [Block(f'Text number {i} tells about pump {i * 7} and valve {i * 13}.') for i in range(600)]
    start = time.perf_counter()
    problems, _ = compare([Block(' '.join(lines[:300])), *lines[300:]], [Block(x.replace('pump', 'tank')) for x in lines])
    assert problems and time.perf_counter() - start < 15


def test_macros_loaded_in_the_body_are_not_text():
    _, _, made = same('\\newcommand{\\diag}[1]{\\text{diag}(#1)}\\def\\vx{{\\mathbf{x}}}\\def\\two#1{#1}Take $\\diag{\\vx}$ now.')
    assert '#1' not in made and r'\text{diag}' in made, made


def test_accents_raised_words_and_cell_breaks():
    _, _, made = same('Ri\\v cards wrote \\ensuremath{A_k} here.\n\n\\begin{table}\\caption{T}\\begin{tabular}{ll}a & \\makecell{b \\\\\\cite{k}} \\\\ c & d\\end{tabular}\\end{table}')
    assert 'Ričards' in made and '$A_k$' in made and r'b \newline \cite{k}' in made, made


def test_tags_labels_and_silent_lines_of_equations():
    body = '\\begin{align*} a &= b \\tag{$q_{y}=1$} \\\\ c &= d \\\\ e &= f \\tag{loss} \\end{align*}\n\n\\begin{align} g &= h \\nonumber \\\\ &= i \\label{e} \\\\ j &= k \\end{align}'
    old, new, made = same(body)
    assert old.numbered == new.numbered == 4 and '\\label{equation:$' not in made, (old.numbered, new.numbered, made)


def test_a_part_of_a_figure_with_two_pictures_keeps_its_label():
    part = r'\begin{subfigure}{0.4\linewidth}\includegraphics{%s1}\includegraphics{%s2}\caption{Part %s}\label{f:%s}\end{subfigure}'
    with tempfile.TemporaryDirectory() as tmp:
        for name in ('x1', 'x2', 'y1', 'y2'):
            (Path(tmp) / f'{name}.png').write_bytes((HERE / 'sample' / 'dot.png').read_bytes())
        (Path(tmp) / 'a.tex').write_text(r'\documentclass{article}\begin{document}\begin{figure}%s%s\caption{All}\label{f}\end{figure} See \ref{f:y}.\end{document}' % tuple(part % ((n,) * 4) for n in 'xy'), encoding='utf-8')
        doc = read_tex(Path(tmp) / 'a.tex')
        from write_latex import LatexWriter
        made = LatexWriter(doc, 'cite', 2).block(doc['blocks'][0])
    assert made.count(r'\includegraphics') == 4 and made.count(r'\begin{subfigure}') == 2 and r'\label{f:y}' in made, made


def test_text_after_an_inner_list_stays_behind_it():
    _, _, made = same('\\begin{enumerate}\\item First. \\begin{itemize}\\item Inner. \\end{itemize} It goes on.\\item Second.\\end{enumerate}')
    assert made.index('Inner.') < made.index('It goes on.') < made.index('Second.') and made.count(r'\item') == 3, made


def test_theorem_titles_may_cite():
    _, _, made = same('\\begin{theorem}[after \\cite{k}] It holds.\\end{theorem}')
    assert r'\cite{k}' in made and 'textbackslash' not in made, made


def test_the_target_of_a_link_is_not_text():
    _, _, made = same('\\section{Lost}\\label{app}See \\hyperref[app]{Appendix B} for more.')
    assert 'Appendix B for more' in made and '[app]' not in made, made


def test_a_relation_of_eqnarray_keeps_its_equation_in_one_piece():
    _, _, made = converted('\\begin{eqnarray*} P &:=& \\frac{a}{b} \\\\ &\\approx& c \\\\ &\\le&d \\end{eqnarray*}')
    assert made.count('&') == 3 and '&:= ' in made and r'&\le d' in made, made


def test_a_long_word_widens_its_column():
    from write_latex import LatexWriter
    row = lambda *cells: [{'inl': [{'t': 'text', 's': s}]} for s in cells]
    first, second, third = LatexWriter.shares([row('Method', '1', '2'), row('GroupNorm2', '1.0', '2.0')], 3)
    assert first > second == third
    assert len(set(LatexWriter.shares([row('one', 'two'), row('six', 'ten')], 2))) == 1


def test_a_crowded_table_gets_smaller_letters():
    from write_latex import LatexWriter
    row = lambda n: [{'inl': [{'t': 'text', 's': '97.1+0.1'}]} for _ in range(n)]
    crowded, roomy = (LatexWriter({'refs': []}, 'cite', 2).table({'type': 'table', 'rows': [row(n)] * 3, 'header_rows': 1}) for n in (7, 3))
    assert 'tabcolsep}{2pt}' in crowded and 'tabcolsep}{' not in roomy, (crowded, roomy)


def test_formulas_are_measured_as_they_are_printed():
    from common import printed
    assert printed([{'t': 'text', 's': '81 '}, {'t': 'math', 'latex': r'\pm_{\mathrm{0.4}}'}]) == '81 xx0.4'


def test_four_pictures_stay_on_the_page():
    from write_latex import LatexWriter
    figure = {'type': 'figure', 'images': [f'{n}.png' for n in 'abcd'], 'caption': [{'t': 'text', 's': 'All'}], 'num': '1', 'label': 'f', 'wide': True}
    wide, small = (LatexWriter({'refs': []}, 'cite', 2).figure({**figure, 'wide': x}) for x in (True, False))
    assert wide.count('0.24') == 4 and small.count('0.48') == 4 and small.count(r'\par\smallskip') == 1, (wide, small)


WORD = r"""\documentclass{article}\usepackage{amsmath,graphicx,subcaption}
\begin{document}
\section{Start}\label{s}
Drops are counted (Section~\ref{s}, \ref{t}), see Figure~\ref{fa} and \cite{lee}. Here $D=\{x_1, \dots, x_n\}$ and $\Bar{x} = \gamma*\ensuremath{y}$ and $\text{``wet''}$.
\begin{align}
 a &= b + \Tilde{c} \tag{by $q_{\text{0-1}} = 1$} \\
 c &= d
\end{align}
\begin{figure}
\begin{subfigure}{.5\linewidth}\includegraphics{leak.old.pdf}\includegraphics{b.png}\caption{Two taps}\label{fa}\end{subfigure}
\begin{subfigure}{.5\linewidth}\includegraphics{b.png}\caption{One tap}\end{subfigure}
\caption{Taps with rate $r=2$.}\label{f}\end{figure}
\section{Tests}\label{t}
We tested it.
\begin{thebibliography}{1}
\bibitem[Lee et~al.(2020)Lee, Moss, and Lee]{lee} Ann Lee, Bo Moss, and Cy Lee. \newblock Taps. \newblock \emph{J. Gardens}, 4:1--9, 2020.
\end{thebibliography}
\end{document}
"""


def test_word_keeps_formulas_pictures_and_references():
    import docx
    from PIL import Image
    from test_convert import run
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / 'a.tex').write_text(WORD, encoding='utf-8')
        Image.new('RGB', (40, 30), 'blue').save(tmp / 'b.png')
        Image.new('RGB', (40, 30), 'red').save(tmp / 'leak.old.pdf')
        docx.Document().save(tmp / 't.docx')
        run('read_paper.py', tmp / 'a.tex', '-o', tmp / 'p.json')
        run('write_docx.py', tmp / 'p.json', '-o', tmp / 'o.docx', '--template', tmp / 't.docx')
        for name in ('check_text.py', 'check_parts.py'):
            done = subprocess.run([sys.executable, str(HERE.parent / 'scripts' / name), str(tmp / 'a.tex'), str(tmp / 'o.docx')], capture_output=True, text=True, encoding='utf-8')
            assert done.returncode == 0, done.stdout + done.stderr
        assert len(docx.Document(tmp / 'o.docx').inline_shapes) == 3


def test_authors_who_share_a_surname_are_in_order():
    from check_parts import author_order
    from flat_base import Ref
    known = Ref('x', names=['Lee', 'Moss', 'Lee'])
    assert not author_order(known, Ref('Ann Lee, Bo Moss, and Cy Lee. Taps.'))
    assert author_order(Ref('x', names=['Lee', 'Moss']), Ref('Bo Moss and Ann Lee. Taps.'))


def test_formulas_side_by_side_are_no_display():
    _, _, made = same('Loss \\ensuremath{A}$\\downarrow$ and more words.')
    assert '$$' not in made, made


def test_keywords_and_long_addresses_are_the_choice_of_the_template():
    address = 'Department of Computer Science, University of a Very Long Name, Street 140'
    start = [Block('Title of it', 'title'), Block('A. Fern')]
    text = [Block('We measured how much water old pumps lose at night, and why this is so.', 'abstract'), Block('Introduction', 'heading:2')]
    old = [*start, Block(address + ' Town'), Block('pumps, water', 'par:keywords'), *text]
    new = [*start, Block(address + ', Town'), *text[:1], Block('pumps, water'), *text[1:]]
    a, b, lost, added = title_block(old, new, set())
    assert not lost and not added and compare(a, b) == ([], []), (lost, added, compare(a, b))
    a, b, *_ = title_block(old, [x for x in new if x != 'pumps, water'], set())
    assert compare(a, b)[0], 'lost keywords must be seen'


if __name__ == '__main__':
    from test_convert import run_all
    sys.exit(run_all(globals()))
