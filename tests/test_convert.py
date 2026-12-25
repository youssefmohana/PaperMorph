"""Run: python -m pytest tests -q   (or: python tests/test_convert.py). Needs python-docx only; no LaTeX or Word."""
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / 'scripts'
sys.path.insert(0, str(SCRIPTS))

import docx  # noqa: E402

from check_text import cited_names, compare  # noqa: E402
from flatten import flatten  # noqa: E402
from common import plain  # noqa: E402
from docx_read import read_docx  # noqa: E402
from mathconv import latex_to_omml, omml_to_latex  # noqa: E402
from refs import draft_entry, link_crossrefs, link_document  # noqa: E402
from tex_read import read_tex  # noqa: E402

PAPER = HERE / 'sample' / 'paper.tex'


def run(script, *args, ok=(0,)):
    done = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True, encoding='utf-8', errors='replace', env={**__import__('os').environ, 'PYTHONUTF8': '1'})
    assert done.returncode in ok, f'{script} {args}\n{done.stdout[-3000:]}\n{done.stderr[-3000:]}'
    return done.stdout


def make_template(path):
    """A small publisher template with its own style names, sample text and two columns after the front matter."""
    doc = docx.Document()
    for name in ('papertitle', 'author', 'address', 'abstract', 'keywords', 'heading1', 'heading2', 'p1a', 'figurecaption', 'tablecaption', 'referenceitem'):
        doc.styles.add_style(name, 1)
    for name, text in (('papertitle', 'Contribution Title'), ('author', 'First Author'), ('address', 'Some University'), ('abstract', 'Abstract. The abstract should summarize.'), ('heading1', 'First Section'), ('p1a', 'Sample text.'), ('figurecaption', 'Fig. 1. A caption.'), ('tablecaption', 'Table 1. A caption.'), ('referenceitem', 'Author, F.: Article title.')):
        doc.add_paragraph(text, style=name)
    doc.sections[0].header.paragraphs[0].text = 'Journal header'
    doc.save(path)


def make_dotx(source, path):
    with zipfile.ZipFile(source) as a, zipfile.ZipFile(path, 'w') as b:
        for n in a.namelist():
            data = a.read(n)
            b.writestr(n, data.replace(b'wordprocessingml.document.main+xml', b'wordprocessingml.template.main+xml') if n == '[Content_Types].xml' else data)


def differences(a, b):
    old, new = flatten(a), flatten(b)
    problems, extras = compare(old.blocks, new.blocks, set(), cited_names(old, new))
    return [(k, raw[:80], d) for k, raw, d in problems], extras


# ---------------------------------------------------------------- whole conversions
def test_latex_to_word_template_and_back_keeps_every_word():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        run('read_paper.py', PAPER, '-o', tmp / 'a/paper.json')
        make_template(tmp / 't.docx')
        make_dotx(tmp / 't.docx', tmp / 't.dotx')
        for template in ('t.docx', 't.dotx'):
            out = tmp / f'out-{template[2:]}.docx'
            run('write_docx.py', tmp / 'a/paper.json', '-o', out, '--template', tmp / template, '--refs', 'author-year')
            made = docx.Document(out)
            styles = {p.style.name for p in made.paragraphs if p.text.strip()}
            assert {'papertitle', 'heading1', 'heading2', 'figurecaption', 'tablecaption', 'referenceitem'} <= styles, styles
            assert made.sections[0].header.paragraphs[0].text == 'Journal header'
            assert 'Contribution Title' not in '\n'.join(p.text for p in made.paragraphs)
            problems, extras = differences(PAPER, out)
            assert not problems and not extras, (problems, extras)
        run('read_paper.py', out, '-o', tmp / 'b/paper.json')
        run('write_latex.py', tmp / 'b/paper.json', '-o', tmp / 'tex')
        parts = sorted((tmp / 'tex/sections').glob('*.tex'))
        (tmp / 'tex/main.tex').write_text('\\begin{document}\n\\input{front}\n' + ''.join(f'\\input{{sections/{p.stem}}}\n' for p in parts) + '\\bibliography{references}\\end{document}', encoding='utf-8')
        problems, extras = differences(PAPER, tmp / 'tex/main.tex')
        assert not problems and not extras, (problems, extras)
        body = ''.join(p.read_text(encoding='utf-8') for p in parts)
        assert '\\footnote{' in body and '\\multicolumn{2}' in body and '\\citet{' in body and '\\begin{equation}' in body


def test_numbers_and_cross_references_in_word():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        run('read_paper.py', PAPER, '-o', tmp / 'paper.json')
        make_template(tmp / 't.docx')
        run('write_docx.py', tmp / 'paper.json', '-o', tmp / 'o.docx', '--template', tmp / 't.docx')
        text = '\n'.join(p.text for p in docx.Document(tmp / 'o.docx').paragraphs).replace('\xa0', ' ')
        assert 'Table 1' in text and 'in Section 2.1' in text and '[1]' in text and '??' not in text, text


# ---------------------------------------------------------------- the checkers must see small changes
def test_checker_sees_every_kind_of_change():
    base = ['The model reached 72.5% accuracy on 41 plants (p < 0.05).', 'It’s "good", isn’t it?', 'See Table 2 for details.']
    assert compare(base, list(base), set()) == ([], [])
    assert compare(base, ['The model reached 72.5% accuracy on 41 plants (p < 0.05).', "It's “good”, isn't it?", 'See Table 2 for details.'], set()) == ([], [])
    for new in ('The model reached 72.6% accuracy on 41 plants (p < 0.05).', 'the model reached 72.5% accuracy on 41 plants (p < 0.05).', 'The model reached 72.5% accuracy on 41 plants (p < 0.05)', 'The models reached 72.5% accuracy on 41 plants (p < 0.05).', 'The model reached 72.5% accuracy on 41 plants (p > 0.05).'):
        problems, extras = compare(base, [new] + base[1:], set())
        assert problems or extras, new
    assert compare(base, base[:2], set())[0]
    assert compare(base, base + ['A new sentence.'], set())[1]


# ---------------------------------------------------------------- parts that went wrong once
def test_plain_words_are_not_cross_references():
    run_ = {'t': 'text', 's': 'The tables in Section V show it; Tables I and II too; the figure can help.'}
    targets = {'table': {'I': 'tab:1', '1': 'tab:1', 'II': 'tab:2'}, 'figure': {'C': 'x'}, 'section': {'V': 'sec:v'}, 'equation': {}}
    out = link_crossrefs(run_, targets)
    assert [r['label'] for r in out if r['t'] == 'ref'] == ['sec:v', 'tab:1', 'tab:2']
    assert plain(out).startswith('The tables in Section')


def test_reference_fields():
    t = lambda s, **k: {'t': 'text', 's': s, **k}
    e = draft_entry(1, [t('B. Q. Orlin and R. Vale Torrin, “Pumps vs. valves,” '), t('J. Pumps', i=True), t(', vol. 6, no. 2, Art. no. 10, 2026, doi: 10.1/x.y.')], set())
    assert e['fields']['author'] == 'Orlin, B. Q. and Vale Torrin, R.' and e['fields']['eid'] == '10' and e['fields']['number'] == '2' and e['fields']['doi'] == '10.1/x.y'
    web = draft_entry(2, [t('Northfield Example University. “The Pump Catalogue.” Accessed: Jan. 5, 2025. [Online]. Available: https://a.org/b')], set())
    assert 'year' not in web['fields'] and web['fields']['note'] == 'Accessed: Jan. 5, 2025' and web['fields']['author'].startswith('{')
    book = draft_entry(3, [t('T. Marrow, '), t('Watering for Beginners', i=True), t('. Springtown, U.K.: Example House Press, 1984.')], set())
    assert book['type'] == 'book' and book['fields']['publisher'] == 'Example House Press'


def test_math_round_trip():
    for tex in (r'\frac{a}{b}', r'\sum_{k=1}^{K} x_{k}', r'\sqrt{x^{2}+1}', r'P(L \mid x)', r'\begin{pmatrix} a & b \\ c & d \end{pmatrix}', r'\hat{y}=\alpha \beta', r'\left\{ x \right\}'):
        unknown = []
        once = omml_to_latex(latex_to_omml(tex, unknown, False))
        assert not unknown, (tex, unknown)
        assert once == omml_to_latex(latex_to_omml(once, unknown, False)), (tex, once)
    unknown = []
    latex_to_omml(r'\strangecommand{x}', unknown, False)
    assert unknown


def test_author_year_citations_are_linked():
    with tempfile.TemporaryDirectory() as tmp:
        d = docx.Document()
        d.add_paragraph('A Title', style='Title')
        d.add_heading('Introduction', 1)
        d.add_paragraph('Watering helps (Smith & Jones, 2019; Lee et al., 2020). Smith and Jones (2019) agree.')
        d.add_heading('References', 1)
        d.add_paragraph('Lee, K., Park, J., & Kim, S. (2020). Watering at night. Journal of Gardens, 4(2), 1–9.')
        d.add_paragraph('Smith, A., & Jones, B. (2019). Pumps and valves. Journal of Gardens, 3(1), 11–19.')
        d.save(Path(tmp) / 'p.docx')
        doc = link_document(read_docx(Path(tmp) / 'p.docx', Path(tmp) / 'm'))
        cites = [r for b in doc['blocks'] if b.get('inl') for r in b['inl'] if r['t'] == 'cite']
        assert sorted(len(c['keys']) for c in cites) == [1, 2], cites


def test_heading_labels_do_not_collide():
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / 'm.tex'
        p.write_text(r'\begin{document}\section{A}\subsection{Same Name}\label{sec:same-name}x \section{B}\paragraph{Same name} y \ref{sec:same-name}\end{document}', encoding='utf-8')
        labels = [b['label'] for b in read_tex(p)['blocks'] if b['type'] == 'heading']
        assert len(labels) == len(set(labels))


def test_template_archive_cannot_write_outside():
    with tempfile.TemporaryDirectory() as tmp:
        bad = Path(tmp) / 'bad.zip'
        with zipfile.ZipFile(bad, 'w') as z:
            z.writestr('../evil.txt', 'x')
        run('inspect_template.py', bad, '-o', Path(tmp) / 'out', ok=(1,))
        assert not (Path(tmp) / 'evil.txt').exists()


def run_all(names):
    failed = 0
    for name, test in list(names.items()):
        if name.startswith('test_'):
            try:
                test()
                print('pass', name)
            except Exception as e:
                failed += 1
                print('FAIL', name, type(e).__name__, str(e)[:1500])
    return bool(failed)


if __name__ == '__main__':
    sys.exit(run_all(globals()))
