"""Faults that once passed as SAME TEXT, DELIVERED or TAKEN. Each must be reported. All texts are invented."""
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / 'scripts'
sys.path.insert(0, str(SCRIPTS))

import refs_rebuild  # noqa: E402
import style_fix  # noqa: E402
import thesis  # noqa: E402
import thesis_whole  # noqa: E402

INTRO = 'We use 5 mg for the pump and 50 mg for the tank. We did not observe any wear in the valves of the harbour.'
CHANGED = 'We use 50 mg for the pump and 5 mg for the tank. We did observe not any wear in the valves of the harbour.'


def test_the_first_paragraph_is_compared_in_its_order():
    with tempfile.TemporaryDirectory() as tmp:
        for head in ('\\chapter{Water pumps}', '\\title{Water pumps}\\author{Ann Oar}\\maketitle'):
            for name, intro in (('old', INTRO), ('new', CHANGED)):
                (Path(tmp) / f'{name}.tex').write_text(f'\\documentclass{{report}}\n\\begin{{document}}\n{head}\n\n{intro}\n\\section{{Method}}\nWe drill.\n\\end{{document}}\n', encoding='utf-8')
            check = lambda a, b: subprocess.run([sys.executable, str(SCRIPTS / 'check_text.py'), str(Path(tmp) / a), str(Path(tmp) / b)], capture_output=True).returncode
            assert check('old.tex', 'new.tex') and not check('old.tex', 'old.tex'), head


def test_a_heading_that_is_also_in_the_keywords_is_missed():
    chapter = {'front': '\\author{A. Oar}', 'keywords': 'pumps, robust control'}
    report = 'MISSING: {}\nblocks compared 3\nexit code 1'
    assert thesis.without_title_block(report.format('Control'), chapter, 'T', '').endswith('exit code 1')
    assert thesis.without_title_block(report.format('pumps, robust control'), chapter, 'T', '').endswith('exit code 0')
    assert thesis.without_title_block('ADDED: ...\nblocks compared 3\nexit code 1', chapter, 'T', '').endswith('exit code 1')


def test_two_front_pages_in_one_file_and_a_lost_point():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / 'front.tex').write_text('\\chapter*{Declaration}\nSample.\n\\chapter*{Acknowledgements}\nSample.\n', encoding='utf-8')
        _, pages, left = thesis_whole.put_front(folder, '', {'declaration': 'I declare.', 'acknowledgements': 'Thanks for 3.5 boats.'}, '')
        assert 'I declare.' in pages['front.tex'] and 'Thanks for 3.5' in pages['front.tex'] and 'Sample' not in pages['front.tex'] and not left
        (folder / 'front.tex').write_text(pages['front.tex'], encoding='utf-8')
        assert not thesis.not_in_result(folder, {'x': 'Thanks for 3.5 boats.'}) and thesis.not_in_result(folder, {'x': 'Thanks for 35 boats.'})


def test_small_words_of_a_title_are_not_dropped():
    line, printed = 'A. Roe, No evidence of pump wear, Sea J. 3, 7 (2015).', 'A. Roe, "{}," Sea J., vol. 3, p. 7, 2015.'
    fields = {'author': 'Roe, A.', 'journal': 'Sea J.', 'volume': '3', 'pages': '7', 'year': '2015'}
    judge = lambda title: refs_rebuild.fault(line, 'article', {**fields, 'title': title}, printed.format(title))
    assert 'is lost' in judge('Evidence of pump wear') and not judge('No evidence of pump wear')


def test_definitions_bring_no_text_and_hide_none():
    fault = lambda s, paper='': style_fix.fault(s, paper, set(), paper)
    assert 'prints words' in fault('\\newcommand{\\y}{\\color{red}{Zebras sing}}')
    assert 'prints words' in fault('\\newcommand{\\z}[1][Zebras sing]{#1}')
    assert 'keeps that meaning' in fault('\\renewcommand{\\method}{}', '\\newcommand{\\method}{SeaNet}')


if __name__ == '__main__':
    for name, function in list(globals().items()):
        if name.startswith('test_'):
            function()
            print('ok', name)
