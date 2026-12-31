"""Definitions for an unusual old style are taken only when they add and lose no word. The paper is invented."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / 'scripts'
sys.path.insert(0, str(SCRIPTS))

import frame  # noqa: E402
import style_fix  # noqa: E402

OLD = r'''\NeedsTeXFormat{LaTeX2e}
\newenvironment{tide}[1]{\par\textbf{Tide} #1}{\par}
\newcommand{\harbour}[2]{Harbour #1, #2}
'''
PAPER = r'''\documentclass{article}
\usepackage{sea}
\begin{document}
\harbour{North}{Bay} and \begin{tide}{high}water\end{tide}
\end{document}
'''


def apply(folder: Path, fixes: str, *more: str) -> subprocess.CompletedProcess:
    (folder / 'fixes.tex').write_text(fixes, encoding='utf-8')
    return subprocess.run([sys.executable, str(SCRIPTS / 'style_fix.py'), 'apply', str(folder / 'r/main.tex'), str(folder / 'fixes.tex'), '--paper', str(folder / 'p/paper.tex'), *more], capture_output=True, text=True, encoding='utf-8')


def test_definitions_are_split_and_judged():
    found = style_fix.statements('\\newcommand{\\a}[1]{Tide #1}\\newenvironment{b}{x}{y}\n\\usepackage[z]{c}\\let\\d\\relax\n\\def\\e#1{#1}')
    assert len(found) == 5, found
    assert not style_fix.fault(found[0], 'the tide is high', set())
    assert 'prints words' in style_fix.fault(found[0], 'nothing', set())
    assert 'would vanish' in style_fix.fault('\\newcommand{\\a}[2]{#1}', '', set()) and not style_fix.fault('\\newcommand{\\a}[2]{#1}', '', {'a'})
    assert 'not allowed' in style_fix.fault('\\newcommand{\\a}{\\input{secret}}', 'secret', set())
    try:
        style_fix.statements('A new sentence.')
        raise AssertionError('text was accepted')
    except SystemExit as e:
        assert 'only definitions' in str(e)


def test_a_repair_must_make_the_paper_better():
    if not shutil.which('pdflatex'):
        return
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / 'p').mkdir()
        (folder / 'r').mkdir()
        (folder / 'p/sea.sty').write_text(OLD, encoding='utf-8')
        (folder / 'p/paper.tex').write_text(PAPER, encoding='utf-8')
        main = folder / 'r/main.tex'
        main.write_text(PAPER.replace('\\usepackage{sea}', '%% END OF PREAMBLE'), encoding='utf-8')
        before = main.read_text(encoding='utf-8')
        seen = subprocess.run([sys.executable, str(SCRIPTS / 'style_fix.py'), 'look', str(main), '--paper', str(folder / 'p/paper.tex')], capture_output=True, text=True, encoding='utf-8').stdout
        assert '\\harbour: 1 times' in seen and 'Harbour #1, #2' in seen and 'environment tide' in seen, seen
        for fixes in ('\\newcommand{\\harbour}[2]{Port #1, #2}', '\\newcommand{\\harbour}[2]{Harbour #1}', '\\newcommand{\\other}{}'):
            assert apply(folder, fixes).returncode == 1 and main.read_text(encoding='utf-8') == before, fixes
        done = apply(folder, '\\newcommand{\\harbour}[2]{Harbour #1, #2}\n\\newenvironment{tide}[1]{\\par Tide #1}{\\par}')
        assert done.returncode == 0 and '-> 0' in done.stdout, done.stdout + done.stderr


def test_a_definition_that_hides_words_is_never_copied():
    with tempfile.TemporaryDirectory() as tmp:
        old = Path(tmp) / 'old.cls'
        old.write_text('\\newcommand{\\acks}[1]{\\section*{Thanks}#1}\n\\ifanon\\renewcommand{\\acks}[1]{}\\fi\n\\newcommand{\\gone}[1]{}\n', encoding='utf-8')
        assert 'Thanks' in frame.definition('acks', [old]) and frame.definition('gone', [old]) is None


if __name__ == '__main__':
    for name, function in list(globals().items()):
        if name.startswith('test_'):
            function()
            print('ok', name)
