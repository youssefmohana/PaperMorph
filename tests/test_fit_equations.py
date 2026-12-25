"""Wide equations are broken at good places, and no sign of the maths changes."""
import re
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'scripts'), str(HERE)]

import fit_equations as fe  # noqa: E402


def broken(tex, column, letter=5):
    """Fit with invented widths: every sign is `letter` points wide."""
    m = fe.DISPLAY.search(tex)
    display = fe.read_display(m)
    widths = {t: letter * len(fe.signs(t)) for t in fe.wanted(display)}
    out, _, after = fe.fit(display, widths, column, 10)
    assert out is None or fe.signs(out) == fe.signs(m[0]), out
    return out, after


def rows(tex):
    return [r.replace('\\end{aligned}', '').strip() for r in re.split(r'\\\\\n', re.sub(r'\\(?:begin|end)\{equation\*?\}|\\begin\{aligned\}', '', tex))]


def test_an_equation_that_fits_is_left_alone():
    assert broken(r'\begin{equation*} a = b + c \end{equation*}', 100) == (None, 25)


def test_breaks_stand_before_relations_and_signs():
    out, after = broken(r'\[ y = aaaaaaaa + bbbbbbbb = cccccccc - dddddddd \]', 120)
    assert after <= 120 and rows(out) == ['y &= aaaaaaaa + bbbbbbbb', '&= cccccccc - dddddddd'], out
    out, _ = broken(r'\[ y = aaaaaaaa + bbbbbbbb - cccccccc \]', 80)
    assert rows(out) == ['y &= aaaaaaaa', r'&\quad {}+ bbbbbbbb', r'&\quad {}- cccccccc'], out


def test_a_condition_goes_to_its_own_line_first():
    out, _ = broken(r'\[ xxxx = yyyyyyyy + zzzzzzz \qquad kkkk = 1 \]', 130)
    assert rows(out) == ['xxxx &= yyyyyyyy + zzzzzzz', r'&\quad kkkk = 1'], out


def test_no_break_in_scripts_fractions_or_delimiters_or_after_a_unary_minus():
    kept = r'\frac{a+b}{c=d} \left( e + f \right)^{g+h} \sum_{i=1} \begin{pmatrix} p & q \\ r + s & t \end{pmatrix}'
    assert fe.breaks(kept) == []
    assert [i for i, _ in fe.breaks(r'a = -b \cdot -c, -d')] == [2, 7, 17]
    assert [s for _, s in fe.breaks('a + (b + (c + d))')] == [fe.SUM, fe.WEAK, fe.NESTED]
    assert fe.breaks(r'a \quad , b')[0][1] == fe.WEAK  # a comma never begins a line


def test_labels_tags_and_numbers_stay_on_the_last_line():
    out, _ = broken('\\begin{equation}\n aaaaaaaaaa = bbbbbbbbbb + cccccccccc\\label{eq:x}\n\\end{equation}', 120)
    assert out.count('\\label{eq:x}') == 1 and out.index('\\end{aligned}') < out.index('\\label{eq:x}'), out
    out, _ = broken(r'\begin{align} a &= bbbbbbbbbb + cccccccccc \tag{A}\label{p} \\ d &= e \label{q} \end{align}', 80)
    lines = out.split('\\\\\n')
    assert lines[0].strip().endswith(r'\notag') and r'\tag{A}\label{p}' in lines[1] and r'\label{q}' in lines[2], out


def test_empty_and_double_columns_are_read():
    out, _ = broken(r'\begin{align} && aaaaaa &= bbbbbbbb + cccccc && \label{x} \end{align}', 100)
    assert r'aaaaaa &= bbbbbbbb' in out and out.count('&') == 2, out


def test_real_widths_and_a_second_run():
    if not shutil.which('pdflatex'):
        print('     (no pdflatex: the measuring was not tested)')
        return
    with tempfile.TemporaryDirectory() as tmp:
        main = Path(tmp) / 'main.tex'
        wide = ' + '.join(r'\frac{a_{%d}}{b}' % k for k in range(40))
        source = '\\documentclass[twocolumn]{article}\n\\usepackage{amsmath}\n\\begin{document}\nText \\[ x = 1 \\] and\n\\begin{equation}\n  y = %s\n  \\label{e}\n\\end{equation}\nend\n\\begin{verbatim}\n\\[ y \\]\n\\end{verbatim}\n\\end{document}\n' % wide
        main.write_text(source, encoding='utf-8')
        assert fe.fit_files(main)[-1].startswith('1 equation(s) broken')
        done = main.read_text(encoding='utf-8')
        assert r'Text \[ x = 1 \] and' in done and '\\[ y \\]\n\\end{verbatim}' in done and done.count(r'\frac') == 40, done
        assert fe.fit_files(main)[-1].startswith('0 equation(s) broken') and main.read_text(encoding='utf-8') == done


if __name__ == '__main__':
    from test_convert import run_all
    sys.exit(run_all(globals()))
