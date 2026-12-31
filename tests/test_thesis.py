"""Finished chapters into one thesis. All chapters, names and numbers here are invented."""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'scripts'), str(HERE)]

import docx  # noqa: E402

import thesis  # noqa: E402
import thesis_parts as parts  # noqa: E402
import thesis_review as review  # noqa: E402
from thesis_sample import word_thesis  # noqa: E402

ONE = r'''\documentclass[11pt]{article}
\usepackage{amsmath,subfig}
\newcommand{ \speed }{ 7.5 }
\newcommand{\boat}{Gull}
\title{Rowing at Night}
\author{Ann Oar}
\begin{document}
\maketitle
\begin{abstract}
We row 12 boats at night.
\end{abstract}
\section{Boats}\label{sec:one}
The boat \boat{} reaches \speed{} knots~\cite{Oar2015}. See Section~\ref{sec:one}.
\begin{equation}\label{eq:v} v = \frac{s}{t} + 12.5 \end{equation}
Equation~\eqref{eq:v} holds for all boats.
\bibliographystyle{plain}
\bibliography{one}
\end{document}
'''
TWO = r'''\documentclass{article}
\newcommand{\boat}{Tern}
\title{Sailing by Day}
\begin{document}
\maketitle
\section{Sails}\label{sec:one}
The boat \boat{} has 3 sails~\cite{oar2015}, as Section~\ref{sec:one} shows.
\bibliography{two}
\end{document}
'''
BIB_ONE = '@article{oar2015,\n  title = {Boats at night},\n  author = {Oar, Ann},\n  journal = {J. Sea},\n  year = {2015}\n}\n'
BIB_TWO = '@article{oar2015,\n  title = {Sails and wind},\n  author = {Oar, Ann},\n  journal = {J. Wind},\n  year = {2015}\n}\n'
TEMPLATE = r'''\documentclass{harbour}
\usepackage[numbers]{natbib}
\begin{document}
\include{front/abstract}
\tableofcontents
\include{chapters/introduction}
\include{chapters/methods}
\bibliographystyle{plainnat}
\bibliography{sample}
\appendix
\include{chapters/extra}
\end{document}
'''


def write(folder: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, encoding='utf-8')


def call(*args: object) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(HERE.parent / 'scripts' / 'thesis.py'), *map(str, args)], capture_output=True, text=True, encoding='utf-8', errors='replace')


def word_chapter(path: Path) -> None:
    d = docx.Document()
    d.add_heading('Harbours in Winter', 1)
    d.add_paragraph('Ice covers 40 % of the harbour in winter.')
    d.add_heading('Ice', 2)
    d.add_paragraph('The ice is 12 cm thick.')
    d.save(path)


def test_same_names_in_two_chapters_do_not_meet():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        write(folder, {'one.tex': ONE, 'one.bib': BIB_ONE, 'two.tex': TWO, 'two.bib': BIB_TWO})
        chapters = [parts.from_tex(1, folder / 'one.tex', Path('none'), ''), parts.from_tex(2, folder / 'two.tex', Path('none'), '')]
    (one, two), entries, notes = parts.apart(chapters)
    assert one.title == 'Rowing at Night' and two.title == 'Sailing by Day'
    assert r'\label{ch1:sec:one}' in one.body and r'\ref{ch1:sec:one}' in one.body and r'\ref{ch2:sec:one}' in two.body
    assert r'\eqref{eq:v}' in one.body  # nobody else uses it: it keeps its name
    assert 'Ann Oar' not in one.body and any('author block' in n for n in one.notes)
    assert len(entries) == 2 and len(notes) >= 1
    lines, local, _ = parts.one_preamble([one, two], '')
    assert not any('harbour' in x for x in lines) and 'Tern' in ' '.join(local[2]) and 'Gull' in ' '.join(local[1])


def test_levels_and_titles():
    assert parts.leveled('\\chapter{Boats}\nText', '') == ('Boats', '\nText')
    assert parts.leveled('\\section{Boats}\\subsection{Oars}', '') == ('Boats', '\\section{Oars}')
    assert parts.leveled('\\section{A}\\section{B}', '') == ('', '\\section{A}\\section{B}')  # the author has to name it


def test_a_label_in_a_small_figure_is_not_lost():
    assert parts.labels_to_captions(r'\subfloat[Slow]{\includegraphics{a}\label{f:a}}x') == r'\subfloat[Slow\label{f:a}]{\includegraphics{a}}x'


def test_a_whole_thesis_with_word_chapter_and_open_marks():
    if not shutil.which('pdflatex'):
        return
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        write(folder, {'one.tex': ONE, 'one.bib': BIB_ONE, 'two.tex': TWO, 'two.bib': BIB_TWO, 'fields.txt': 'title: Boats of the North\nauthor: Ann Oar\n'})
        word_chapter(folder / 'three.docx')
        begun = call('start', folder / 'one.tex', folder / 'three.docx', '--appendix', folder / 'two.tex', '-o', folder / 'w', '--result', folder / 'r', '--fields', folder / 'fields.txt')
        assert begun.returncode == 0, begun.stderr
        text = (folder / 'r' / 'main.tex').read_text(encoding='utf-8')
        assert 'Boats of the North' in text and r'\missing{abstract}' in text and r'\missing{supervisor}' in text
        assert text.index('01-') < text.index('02-') < text.index(r'\bibliography{') < text.index(r'\appendix') < text.index('03-')
        done = call('round', folder / 'w')
        assert done.returncode == 0 and (folder / 'r' / 'main.pdf').is_file(), done.stdout[-3000:]
        assert done.stdout.count('SAME TEXT') == 3 and 'main.tex: abstract' in done.stdout
        # a repair of the layout goes through, a change of the text does not
        chapter = next((folder / 'r' / 'chapters').glob('01-*.tex'))
        name = f'chapters/{chapter.name}'
        before = chapter.read_text(encoding='utf-8')
        write(folder, {'good.txt': f'@@ {name}\n<<<\nEquation~\\eqref{{eq:v}}\n===\n\\smallskip Equation~\\eqref{{eq:v}}\n>>>\n', 'bad.txt': f'@@ {name}\n<<<\nholds for all boats\n===\nholds for most boats\n>>>\n'})
        bad = call('round', folder / 'w', '--edits', folder / 'bad.txt')
        assert bad.returncode == 1 and 'REFUSED' in bad.stdout and chapter.read_text(encoding='utf-8') == before
        good = call('round', folder / 'w', '--edits', folder / 'good.txt')
        assert good.returncode == 0 and r'\smallskip' in chapter.read_text(encoding='utf-8'), good.stdout[-2000:]
        # a word changed behind the back of the guard is found
        chapter.write_text(chapter.read_text(encoding='utf-8').replace('all boats', 'most boats'), encoding='utf-8')
        found = call('round', folder / 'w')
        assert found.returncode == 1 and 'most' in found.stdout and 'NOT DELIVERED' in found.stdout


def test_the_template_of_a_university_keeps_its_look():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        write(folder, {'one.tex': ONE, 'one.bib': BIB_ONE, 'two.tex': TWO, 'two.bib': BIB_TWO, 't/main.tex': TEMPLATE, 't/harbour.cls': '\\LoadClass[12pt]{report}\n',
                       't/front/abstract.tex': '\\chapter*{Abstract}\nWrite your abstract.\n', 't/chapters/introduction.tex': '\\chapter{Introduction}\nSample.\n',
                       't/chapters/methods.tex': '\\chapter{Methods}\nSample.\n', 't/chapters/extra.tex': '\\chapter{Extra}\nSample.\n'})
        done = call('start', folder / 'one.tex', folder / 'two.tex', '-o', folder / 'w', '--result', folder / 'r', '--template', folder / 't')
        assert done.returncode == 0, done.stderr
        text = (folder / 'r' / 'main.tex').read_text(encoding='utf-8')
        assert text.startswith('\\documentclass{harbour}') and r'\include{front/abstract}' in text and r'\bibliography{references}' in text
        assert 'chapters/introduction' not in text and 'chapters/extra' not in text and r'\appendix' not in text
        assert 'front/abstract' in done.stdout  # said: the words of the author are missing there
        if shutil.which('pdflatex'):
            built = call('round', folder / 'w')
            assert built.returncode == 0, built.stdout[-2500:]


def test_wrong_order_and_a_pdf_are_not_accepted():
    with tempfile.TemporaryDirectory() as tmp:
        main = Path(tmp) / 'main.tex'
        main.write_text('\\input{chapters/02-b}\n\\input{chapters/01-a}', encoding='utf-8')
        job = {'chapters': [{'file': '01-a'}, {'file': '02-b'}]}
        assert thesis.whole_faults(job, main)
        main.write_text('\\input{chapters/01-a}\n\\input{chapters/02-b}', encoding='utf-8')
        assert not thesis.whole_faults(job, main)
        (Path(tmp) / 'c.pdf').write_bytes(b'%PDF')
        done = call('start', Path(tmp) / 'c.pdf', '-o', Path(tmp) / 'w', '--result', Path(tmp) / 'r')
        assert done.returncode and 'source' in done.stderr


def test_one_word_thesis_into_a_template_with_marks_for_the_author():
    if not shutil.which('pdflatex'):
        return
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        source = word_thesis(folder / 'thesis.docx')
        before = source.read_bytes()
        write(folder, {'t/main.tex': TEMPLATE, 't/harbour.cls': '\\LoadClass[12pt]{report}\n', 't/front/abstract.tex': '\\chapter*{Abstract}\nWrite your abstract.\n',
                       't/chapters/introduction.tex': '\\chapter{Introduction}\nSample.\n', 't/chapters/methods.tex': '\\chapter{Methods}\nSample.\n', 't/chapters/extra.tex': '\\chapter{Extra}\nSample.\n'})
        begun = call('start', source, '-o', folder / 'w', '--result', folder / 'r', '--template', folder / 't')
        assert begun.returncode == 0, begun.stderr
        page = (folder / 'r' / 'front' / 'abstract.tex').read_text(encoding='utf-8')
        assert 'We measured the ice in 12 harbours' in page and 'Write your' not in page
        # the template has no acknowledgements and no title page: that is said, and nothing is delivered before it is there
        assert 'BY HAND: put the page "acknowledgements"' in begun.stdout and 'Supervisor: Prof. Bo Sail' in begun.stdout
        stopped = call('round', folder / 'w')
        assert stopped.returncode == 1 and 'NOT IN THE RESULT YET: acknowledgements' in stopped.stdout and not (folder / 'r' / 'review').exists()
        main = folder / 'r' / 'main.tex'
        given = '\n'.join(['\\begin{titlepage}', 'Harbours of the North in Winter', 'A thesis submitted for the degree of Master of Science', 'Ann Oar', 'Supervisor: Prof. Bo Sail', 'June 2026', '\\end{titlepage}', '\\chapter*{Acknowledgements}', 'Thanks to the harbour master for the boat.'])
        main.write_text(main.read_text(encoding='utf-8').replace('\\begin{document}', '\\begin{document}\n' + given), encoding='utf-8')
        done = call('round', folder / 'w')
        assert done.returncode == 0, done.stdout[-3000:]
        said = (folder / 'r' / 'review' / 'updates.md').read_text(encoding='utf-8')
        for words in ('TODO: add the research questions', 'XX days', '| Calibration | MUST | this heading has no text', 'Figure 7 is mentioned'):
            assert words in said, words
        assert (folder / 'r' / 'review' / 'main-review.pdf').is_file() and source.read_bytes() == before
        marked = docx.Document(str(folder / 'r' / 'review' / 'thesis-review.docx'))
        assert [p.text for p in marked.paragraphs] == [p.text for p in docx.Document(str(source)).paragraphs]
        assert any(r.font.highlight_color is not None and r.text == 'Figure 7' for p in marked.paragraphs for r in p.runs)


def test_word_into_a_word_template():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        docx.Document().save(folder / 'template.docx')
        done = call('start', word_thesis(folder / 'thesis.docx'), '-o', folder / 'w', '--result', folder / 'r', '--template', folder / 'template.docx')
        assert (folder / 'r' / 'thesis.docx').is_file() and 'changed 0 | missing 0' in done.stdout, done.stdout[-2500:] + done.stderr[-800:]
        assert (folder / 'r' / 'review' / 'thesis-review.docx').is_file()


def test_an_agent_can_only_mark_words_that_stand_there():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        write(folder, {'f.txt': '@@ SHOULD | Results\nquote: 12.5 cm in North Bay\nwhy: which method gave this number?\n@@ MUST | Results\nquote: 99 cm\nwhy: invented\n@@ MUST | Nowhere\nwhy: no such place\n@@ LOOK | Results\nquote: 12.5 cm\n'})
        sections = [review.Section('Results', 1, ('The mean was 12.5 cm in North Bay.',))]
        found, refused = review.from_agents(folder / 'f.txt', sections, review.squeeze('The mean was 12.5 cm in North Bay.'))
        assert [f.why for f in found] == ['which method gave this number?'] and len(refused) == 3


if __name__ == '__main__':
    for name, function in list(globals().items()):
        if name.startswith('test_'):
            function()
            print('ok', name)
