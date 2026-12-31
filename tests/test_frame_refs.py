"""A typed reference list in the style of the new template. All works and people here are invented."""
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'scripts'), str(HERE)]

import edits  # noqa: E402
import frame_refs  # noqa: E402

LIST = r'''Boats \cite{oar} and oars \cite{mast}.
\begin{thebibliography}{9}
\bibitem{oar} A.~Oar and B.~Sail, ``Boats at night,'' \emph{Journal of Sea Travel}, vol.~3, no.~2, pp. 1--9, 2015.
\bibitem{mast} C.~Mast, D.~Keel, and E.~Rope, ``Oars and rope,'' \emph{Journal of Sea Travel}, vol.~6, pp. 4--8, 2018.
\end{thebibliography}
'''


def style() -> Path | None:
    found = shutil.which('kpsewhich') and subprocess.run(['kpsewhich', 'IEEEtran.bst'], capture_output=True, text=True).stdout.strip()
    return Path(found) if found and shutil.which('bibtex') else None


def test_a_typed_list_gets_the_new_style():
    if not (bst := style()):
        return
    source, bib, said = frame_refs.restyle(LIST, bst)
    assert r'\bibliography{references}' in source and 'thebibliography' not in source and '2 of 2' in said
    assert 'Boats at night' in bib and '2015' in bib and 'Rope, E.' in bib


def test_a_list_that_cannot_be_read_stays_as_typed():
    if not (bst := style()):
        return
    odd = re.sub(r'(?m)^(\\bibitem\{\w+\}).*$', lambda m: m[1] + ' see the harbour master', LIST)
    assert frame_refs.restyle(odd, bst) is None


def test_a_changed_word_is_noticed():
    fields = {'author': 'Oar, A.', 'title': '{Boats at night}', 'year': '2015'}
    assert frame_refs.same('A. Oar, Boats at night, 2015.', fields, 'A. Oar, Boats at night, 2015.')
    assert not frame_refs.same('A. Oar, Boats at night, 2015.', fields, 'A. Oar, Boats at noon, 2015.')
    assert not frame_refs.same('A. Oar, Boats at night, 2015.', fields, 'A. Oar, Boats at night, 2016.')
    assert not frame_refs.same('P. Roe, Boats at night, 2015.', fields, 'Boats at night, 2015.')


def test_a_family_name_of_two_words_is_never_cut():
    assert frame_refs.person('Ann Abu Oar') == '{Ann Abu Oar}'
    assert frame_refs.person('Ann B. Oar') == 'Ann B. Oar' and frame_refs.person('Ann van der Oar') == 'Ann van der Oar'


def test_long_author_lists_do_not_hang():
    begin = time.perf_counter()
    frame_refs.people(', '.join(['Annabella Oarsman Longname'] * 300) + ', and 7')
    frame_refs.people('; '.join(['Oar, A. B.'] * 300) + '; ?')
    assert time.perf_counter() - begin < 2


def test_edits_all_or_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / 'main.tex').write_bytes(b'one\r\ntwo  \r\nthree\r\n')
        good = '@@ main.tex\n<<<\none\ntwo\n===\nONE\ntwo\n>>>\n'
        assert edits.apply(folder, edits.parse(good)) == ['main.tex'] and (folder / 'main.tex').read_text().startswith('ONE\ntwo')
        kept = (folder / 'main.tex').read_bytes()
        for wrong in (good, good.replace('main.tex', '../main.tex'), '@@ main.tex\n<<<\nthree\n===\nx\n'):
            try:
                edits.apply(folder, edits.parse(wrong))
            except SystemExit:
                assert (folder / 'main.tex').read_bytes() == kept
            else:
                raise AssertionError(wrong)


def test_an_agent_takes_the_rest_apart_and_cannot_change_a_word():
    if not (shutil.which('bibtex') and shutil.which('kpsewhich')):
        return
    with tempfile.TemporaryDirectory() as tmp:
        main, work = Path(tmp) / 'main.tex', Path(tmp) / 'w'
        typed = '\\documentclass{IEEEtran}\n\\begin{document}\nIce \\cite{a} and \\cite{b}.\n\\begin{thebibliography}{9}\n' \
                '\\bibitem{a} A. Roe and B. Poe, \\apjs \\textbf{12}, 34 (2015).\n\\bibitem{b} \\BibitemOpen \\bibfield {author} {\\bibinfo {author} {\\bibfnamefont {C.} \\bibnamefont {Oar}}, }\\href@noop {} {\\bibinfo {journal} {Sea J.} \\textbf {3}, 7 (2016)}\\BibitemShut {NoStop}\n\\end{thebibliography}\n\\end{document}\n'
        main.write_text(typed, encoding='utf-8')
        tool = [sys.executable, str(HERE.parent / 'scripts' / 'refs_rebuild.py')]
        go = lambda *a: subprocess.run([*tool, *map(str, a)], capture_output=True, text=True, encoding='utf-8')
        assert go('open', main, '-o', work).returncode == 0
        assert '== b\nC. Oar, Sea J.' in (work / 'references-open.txt').read_text(encoding='utf-8')
        good_b = '@article{b, author={Oar, C.}, journal={Sea J.}, volume={3}, pages={7}, year={2016}}'
        for wrong, why in (('@article{a, author={Roe, A. and Poe, B.}, journal={\\apjs}, volume={12}, pages={34}, year={2016}}', 'does not stand'),
                           ('@article{a, author={Roe, A. and Poe, B.}, journal={\\apjs}, volume={12}, pages={34}, year={2015}, doi={10.1/2}}', 'does not stand'),
                           ('@article{a, author={Roe, A.}, journal={\\apjs}, volume={12}, pages={34}, year={2015}}', 'without: '),
                           ('@article{a, author={Roe, A. and Poe, B.}, volume={12}, pages={34}, year={2015}}', '\\apjs is lost')):
            (work / 'd.bib').write_text(wrong + '\n' + good_b, encoding='utf-8')
            done = go('apply', main, work, work / 'd.bib')
            assert done.returncode == 1 and why in done.stdout and main.read_text(encoding='utf-8') == typed, (why, done.stdout, done.stderr)
        (work / 'd.bib').write_text('@article{a, author={Roe, A. and Poe, B.}, journal={\\apjs}, volume={12}, pages={34}, year={2015}}\n' + good_b, encoding='utf-8')
        done = go('apply', main, work, work / 'd.bib')
        assert done.returncode == 0, done.stdout + done.stderr
        now = main.read_text(encoding='utf-8')
        assert '\\bibliography{IEEEcontrol,references}' in now and 'thebibliography' not in now and '\\bstctlcite' in now and (main.parent / 'references.bib').is_file()


if __name__ == '__main__':
    for name, function in list(globals().items()):
        if name.startswith('test_'):
            function()
            print('ok', name)
