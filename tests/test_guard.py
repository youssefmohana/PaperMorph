"""An agent that repairs the layout may never change the text: the guard must put every such change back. All texts are invented."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUARD = HERE.parent / 'scripts' / 'guard.py'


def after(change, prepare=lambda folder: None):
    """Exit code of the guard, whether the files are as before, and what it printed, when an agent has made this change."""
    with tempfile.TemporaryDirectory() as tmp:
        folder, guard = Path(tmp) / 'result', Path(tmp) / 'guard'
        shutil.copytree(HERE / 'sample', folder)
        (folder / 'x.cls').write_text('% class of the template', encoding='utf-8')
        prepare(folder)
        before = {p.name: p.read_bytes() for p in folder.iterdir()}
        call = lambda *a: subprocess.run([sys.executable, str(GUARD), *map(str, a)], capture_output=True, text=True, encoding='utf-8')
        assert call('save', folder / 'paper.tex', '-o', guard).returncode == 0
        change(folder)
        done = call('check', guard)
        return done.returncode, {p.name: p.read_bytes() for p in folder.iterdir()} == before, done.stdout + done.stderr


def edit(old, new, name='paper.tex'):
    def change(folder):
        text = (folder / name).read_text(encoding='utf-8')
        assert old in text, old
        (folder / name).write_text(text.replace(old, new, 1), encoding='utf-8')
    return change


def test_layout_changes_are_kept():
    for change in (edit('width=\\linewidth', 'width=0.8\\linewidth'), edit('\\usepackage{amsmath', '\\usepackage{microtype,amsmath')):
        code, same, said = after(change)
        assert code == 0 and not same, said


def test_a_wide_table_may_become_a_full_width_one():
    def change(folder):
        edit('\\begin{table}[t]', '\\begin{table*}[t]\\footnotesize')(folder)
        edit('\\end{table}', '\\end{table*}')(folder)
    code, same, said = after(change)
    assert code == 0 and not same, said


def test_every_change_of_the_text_is_put_back():
    for old, new in (('The sample is small.', 'The sample is limited.'), ('The sample is small.', ''), ('We thank the gardeners.', 'We thank the gardeners. This shows the value of our work.'),
                     ('North & 21', 'North & 12'), ('P_k + R_k', 'P_k - R_k'), ('41 plants', '14 plants'), ('A dot. It means nothing.', 'A dot.'), ('\\citep{smith2019pumps,lee2020valves}', '\\citep{lee2020valves}')):
        code, same, said = after(edit(old, new))
        assert code == 1 and same and 'REFUSED' in said, (old, new, said)


def test_other_files_may_not_be_touched():
    for change in (edit('class', 'klass', 'x.cls'), lambda f: (f / 'new.sty').write_text('x', encoding='utf-8'), lambda f: (f / 'dot.png').write_bytes(b'x'), lambda f: (f / 'paper.tex').unlink()):
        code, same, said = after(change)
        assert code == 1 and same, said


ADDED = '''\\author{Ann Lee$^{1}$ and Bo Chan$^{2}$}
\\begin{document}
\\begin{tikzpicture}\\node {Accuracy 91 percent};\\end{tikzpicture}
'''


def with_more(folder):
    text = (folder / 'paper.tex').read_text(encoding='utf-8')
    (folder / 'paper.tex').write_text(text.replace('\\begin{document}\n', ADDED, 1), encoding='utf-8')


def test_what_no_reader_of_the_text_would_see_is_put_back():
    for old, new in (('Ann Lee$^{1}$ and Bo Chan$^{2}$', 'Bo Chan$^{1}$ and Ann Lee$^{2}$'), ('Accuracy 91', 'Accuracy 99'), ('The sample is small.', '{\\color{white}The sample is small.}'),
                     ('The sample is small.', '\\setcounter{section}{6}The sample is small.'), ('The sample is small.', '\\vspace{-3cm}The sample is small.'), ('The sample is small.', '\\iffalse The sample is small.\\fi')):
        code, same, said = after(edit(old, new), with_more)
        assert code == 1 and same and 'SOURCE CHANGED' in said, (old, new, said)


def test_a_second_picture_of_the_same_name_is_put_back():
    code, same, said = after(lambda f: (f / 'dot.pdf').write_bytes(b'x'))
    assert code == 1 and same and 'another picture' in said, said


def test_text_outside_the_folder_must_be_copied_first():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / 'result'
        folder.mkdir()
        (folder / 'a.tex').write_text('\\input{../shared/t}', encoding='utf-8')
        done = subprocess.run([sys.executable, str(GUARD), 'save', str(folder / 'a.tex'), '-o', str(Path(tmp) / 'g')], capture_output=True, text=True, encoding='utf-8')
        assert done.returncode and 'outside its folder' in done.stderr, done


def test_files_that_may_only_be_read_are_put_back_too():
    def change(folder):
        edit('The sample is small.', 'The sample is limited.')(folder)
        for name, data in (('new.sty', b'x'), ('dot.png', b'x')):
            (folder / name).write_bytes(data)
            (folder / name).chmod(0o444)
    code, same, said = after(change)
    assert code == 1 and same, said


def word_file(path, header, letters=''):
    from docx import Document
    from docx.oxml import OxmlElement
    d = Document()
    d.sections[0].header.paragraphs[0].text = header
    run = d.add_paragraph().add_run('Oars were counted twice.')
    if letters:
        run._r.get_or_add_rPr().append(OxmlElement(letters))
    d.save(path)


def test_a_word_file_keeps_its_header_and_shows_its_letters():
    for header, letters, wanted in (('Rivers in 1991', '', 0), ('Rivers in 1992', '', 1), ('Rivers in 1991', 'w:vanish', 1)):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'result'
            folder.mkdir()
            word_file(folder / 'a.docx', 'Rivers in 1991')
            call = lambda *a: subprocess.run([sys.executable, str(GUARD), *map(str, a)], capture_output=True, text=True, encoding='utf-8')
            assert call('save', folder / 'a.docx', '-o', Path(tmp) / 'g').returncode == 0
            word_file(folder / 'a.docx', header, letters)
            done = call('check', Path(tmp) / 'g')
            assert done.returncode == wanted, (header, letters, done.stdout, done.stderr)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
