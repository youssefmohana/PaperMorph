"""One test for each fault that the independent code review and the second trial found. All texts are invented."""
import sys
import tempfile
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'scripts'), str(HERE)]

import docx  # noqa: E402
from docx.enum.style import WD_STYLE_TYPE  # noqa: E402
from docx.oxml import parse_xml  # noqa: E402

import inspect_template  # noqa: E402

from check_text import CITE, HARD, norm, compare, read_allow  # noqa: E402
from common import W, plain, save_json, text_run as t  # noqa: E402
from docx_read import single_romans  # noqa: E402
from flatten import flatten  # noqa: E402
from mathconv import latex_to_omml, omml_to_latex  # noqa: E402
from refs import format_reference, link_document, split_authors  # noqa: E402
from test_convert import run  # noqa: E402
from test_reported import DOT, latex_of, tex, texts, word, written  # noqa: E402
from write_latex import bib_text  # noqa: E402

NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def paper(body, refs, kind='docx'):
    return {'kind': kind, 'front': [], 'blocks': body, 'refs': [{'n': n, 'raw': r, 'inl': [t(r)]} for n, r in enumerate(refs, 1)], 'report': []}


def para(s, **more):
    return {'type': 'para', 'inl': [t(s)], **more}


def cites(doc):
    return [(r['mode'], r['keys']) for b in doc['blocks'] for r in b['inl'] if r['t'] == 'cite']


def tex_files(doc):
    with tempfile.TemporaryDirectory() as tmp:
        save_json(Path(tmp) / 'p.json', doc)
        run('write_latex.py', Path(tmp) / 'p.json', '-o', Path(tmp) / 'o')
        return '\n'.join(p.read_text(encoding='utf-8') for p in (Path(tmp) / 'o').rglob('*.tex'))


def flat_tex(body, pre=''):
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'm.tex').write_text(f'\\documentclass{{article}}{pre}\\begin{{document}}\n{body}\n\\end{{document}}', encoding='utf-8')
        return flatten(Path(tmp) / 'm.tex')


# ---------------------------------------------------------------- LaTeX in and out
def test_signs_after_a_line_break_are_no_options():
    table = {'type': 'table', 'caption': [t('T')], 'label': 'tab:a', 'num': '1', 'header_rows': 1, 'rows': [[{'inl': [t('a')]}, {'inl': [t('b')]}], [{'inl': [t('[1] x')]}, {'inl': [t('*y')]}]], 'note': []}
    out, _ = latex_of({'front': [], 'blocks': [table, {'type': 'para', 'inl': [t('one'), {'t': 'br'}, t('*two')]}], 'refs': [], 'report': []})
    assert '{}[1] x' in out and r'\\{} *two' in out, out


def test_abstract_in_the_preamble():
    doc = tex('\\documentclass{x}\\title{T}\\abstract{Pumps were counted.}\\begin{document}Hello.\\end{document}', whole=True)
    assert [plain(b['inl']) for b in doc['front'] if b['role'] == 'abstract'] == ['Pumps were counted.']


def test_line_break_with_space_is_no_equation():
    doc = tex('One\\\\[3pt] two \\[x=1\\] three')
    assert [b['type'] for b in doc['blocks']] == ['para', 'equation', 'para']


def test_authors_of_ieee_and_braces_in_names():
    doc = tex('\\documentclass{x}\\title{T}\\author{\\IEEEauthorblockN{Ada {\\\\ }Fern\\IEEEauthorrefmark{1}}\\IEEEauthorblockA{\\IEEEauthorrefmark{1}Pump School\\\\ Port Null}}\\begin{document}\\maketitle x\\end{document}', whole=True)
    names = [plain(b['inl']) for b in doc['front'] if b['role'] == 'author']
    assert len(names) == 3 and names[1].endswith('Pump School') and names[2] == 'Port Null', names


def test_small_table_inside_a_cell():
    doc = tex('\\begin{table}\\begin{tabular}{ll}\\begin{tabular}{c}Soil\\\\type\\end{tabular} & B\\\\ 1 & 2\\end{tabular}\\end{table}')
    rows = doc['blocks'][0]['rows']
    assert len(rows) == 2 and len(rows[0]) == 2 and plain(rows[0][0]['inl']).split() == ['Soil', 'type'], rows


def test_parts_of_a_figure_keep_caption_and_label():
    doc = tex('See \\ref{f:b}.\n\n\\begin{figure}\\subfloat[Pump\\label{f:a}]{\\includegraphics{a.png}}\\subfloat[Valve\\label{f:b}]{\\includegraphics{b.png}}\\caption{Both.}\\label{f}\\end{figure}', {'a.png': b'x', 'b.png': b'x'})
    fig = next(b for b in doc['blocks'] if b['type'] == 'figure')
    assert [(plain(s['inl']), s['label']) for s in fig['subs']] == [('Pump', 'f:a'), ('Valve', 'f:b')] and fig['label'] == 'f'


def test_appendices_get_letters():
    for mark in ('\\appendix', '\\appendices'):
        doc = tex('\\section{One}\nx\n' + mark + '\n\\section{Proof}\ny')
        heads = [b for b in doc['blocks'] if b['type'] == 'heading']
        assert heads[1]['num'].endswith('A') and heads[1].get('appendix'), (mark, heads)


def test_nocite_is_kept():
    doc = tex('\\nocite{b}Text \\cite{a}.\\bibliography{r}', {'r.bib': '@misc{a, title={A}}\n@misc{b, title={B}}\n@misc{c, title={C}}'})
    assert [r['key'] for r in doc['refs']] == ['a', 'b'] and texts(doc) == ['Text .']
    assert r'\nocite{b}' in tex_files(doc)


def test_typed_text_cannot_become_a_command_in_formulas_or_bib():
    ns = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'
    for typed in ('\\input', 'a^b', 'x\\y'):
        out = omml_to_latex(parse_xml(f'<m:oMath {ns}><m:r><m:t>{typed}</m:t></m:r></m:oMath>'))
        assert '\\input' not in out.replace(' ', '') and '\\y' not in out and 'a^b' not in out, out
        latex_to_omml(out)
    refs = [{'key': 'k', 'n': 1, 'type': 'misc', 'raw': 'Bad @misc{x,\n y}', 'fields': {'author': 'Marrow}, T.', 'title': 'T', 'url': 'https://e.example/a}b'}}]
    out = bib_text(refs)
    assert out.count('{') == out.count('}') and '@misc{x' not in out, out


# ---------------------------------------------------------------- Word reader
def test_character_styles_hidden_and_struck_text():
    def build(d):
        d.styles.add_style('Up', WD_STYLE_TYPE.CHARACTER).font.superscript = True
        p = d.add_paragraph('Ten')
        p.add_run('5', style='Up')
        p.add_run(' secret').font.hidden = True
        p.add_run(' old').font.strike = True
    doc = word(build)
    runs = doc['blocks'][0]['inl']
    assert any(r['s'] == '5' and r.get('sup') for r in runs) and any(r.get('strike') for r in runs)
    assert 'secret' not in plain(runs) and any('hidden' in x for x in doc['report'])
    assert r'\sout{' in latex_of(doc)[0]


def test_columns_left_out_of_a_row():
    def build(d):
        table = d.add_table(2, 2)
        for c, s in zip((c for r in table.rows for c in r.cells), 'abcd'):
            c.text = s
        row = table.rows[1]._tr
        row.remove(row.findall(W + 'tc')[0])
        row.insert(0, parse_xml(f'<w:trPr {NS}><w:gridBefore w:val="1"/></w:trPr>'))
    rows = next(b for b in word(build)['blocks'] if b['type'] == 'table')['rows']
    assert [plain(c['inl']) for c in rows[1]] == ['', 'd']


def test_one_roman_letter_is_a_number_only_in_a_series():
    head = lambda s, num=None: {'type': 'heading', 'level': 1, 'num': num, 'inl': [t(s)]}
    assert single_romans([head('I beg to differ')])[0]['num'] is None
    assert [b['num'] for b in single_romans([head('I Pumps'), head('Valves', 'II')])] == ['I', 'II']


# ---------------------------------------------------------------- citations and references
def test_ranges_that_go_down_are_no_citations():
    refs = [f'A. Fern, “Pump {n},” J. Gardens, vol. {n}, 20{n:02}.' for n in range(1, 21)]
    doc = link_document(paper([para('In [14-2] and [2020-01] and [3].')], refs))
    assert len(cites(doc)) == 1 and '[14-2]' in plain(doc['blocks'][0]['inl'])


def test_names_must_match_as_a_whole():
    refs = ['Lee, A. (2020). Pumps. Garden Press.', 'World Pump Council. (2017). Guide (Report No. 12). Garden Press.', 'Marrow, Z. (2019a). One. Garden Press.', 'Marrow, Z. (2019b). Two. Garden Press.', 'Ødegård, Å., Nuñez, M., & Fern, P. (2018). Radar. Garden Press.']
    doc = link_document(paper([para('It (Ashlee, 2020) is not (Lee, 2020). Marrow (2019a, 2019b), Marrow’s (2019b), (see Ødegård et al., 2018, p. 14; World Pump Council, 2017).')], refs))
    keys = [k for _, k in cites(doc)]
    assert [len(k) for k in keys] == [1, 2, 1, 1, 1] and '(Ashlee, 2020)' in plain(doc['blocks'][0]['inl']), keys
    assert 'Marrow’s ' in plain(doc['blocks'][0]['inl']) and any('Ashlee' in x for x in doc['report'])
    assert [doc['refs'][1]['fields'][k] for k in ('title', 'type', 'number')] == ['Guide', 'Report No.', '12']


def test_initials_with_accents():
    assert split_authors('Ödman, Ö., & Écu, É.')[0] == ['Ödman, Ö.', 'Écu, É.']


def test_numbers_of_the_appendix_are_linked_and_kept():
    def build(d):
        for s in ('Method', 'Appendix A. Lost pumps'):
            d.add_heading(s, 1)
            d.add_paragraph('See Table A1 in Appendix A.' if s == 'Method' else 'All are gone.')
        d.add_paragraph('Table A1. Pumps')
        for c in d.add_table(2, 2)._cells:
            c.text = 'x'
    doc = link_document(word(build))
    assert [r['label'] for b in doc['blocks'] if b['type'] == 'para' for r in b['inl'] if r['t'] == 'ref'] == ['tab:A1', next(b['label'] for b in doc['blocks'] if b.get('num') == 'Appendix A')]
    assert r'\renewcommand{\thetable}{\Alph{section}\arabic{table}}' in latex_of(doc)[0]
    made, _ = written({**doc, 'report': []})
    assert 'See Table A1 in Appendix A.' in [p.text for p in made.paragraphs], [p.text for p in made.paragraphs]


# ---------------------------------------------------------------- Word writer
def test_nested_numbers_and_new_lists():
    item = lambda s, level=0: {'inl': [t(s)], 'level': level, 'ordered': True}
    doc = {'kind': 'tex', 'front': [], 'refs': [], 'report': [], 'blocks': [{'type': 'list', 'ordered': True, 'items': [item('one'), item('deep', 1), item('two')]}, para('x'), {'type': 'list', 'ordered': True, 'items': [item('again')]}]}
    made, _ = written(doc)
    found = [(int(n.find(W + 'numId').get(W + 'val')), int(n.find(W + 'ilvl').get(W + 'val'))) for n in made.element.body.iter(W + 'numPr')]
    if found:  # the style of the list has its own numbering
        assert found[0][0] == found[1][0] == found[2][0] != found[3][0] and [x[1] for x in found] == [0, 1, 0, 0], found
    else:
        assert [p.text[:2] for p in made.paragraphs if p.text.endswith(('one', 'deep', 'two', 'again'))] == ['1.', 'a)', '2.', '1.']


def test_numbers_that_word_would_count_wrongly_are_fixed():
    table = lambda num: {'type': 'table', 'caption': [t('T')], 'label': 'tab:' + num, 'num': num, 'header_rows': 1, 'rows': [[{'inl': [t('a')]}]], 'note': []}
    made, _ = written({'kind': 'tex', 'front': [], 'refs': [], 'report': [], 'blocks': [table('1'), table('A1')]})
    codes = [x.text for x in made.element.body.iter(W + 'instrText') if 'SEQ' in x.text]
    assert len(codes) == 1 and 'A1' in ''.join(x.text or '' for x in made.element.body.iter(W + 't')), codes


def test_author_year_paper_is_numbered_by_citation():
    refs = ['Alder, A. (2020). Pumps. Garden Press.', 'Birch, B. (2021). Valves. Garden Press.']
    with tempfile.TemporaryDirectory() as tmp:
        save_json(Path(tmp) / 'p.json', paper([para('Late (Birch, 2021) and early (Alder, 2020).')], refs))
        docx.Document().save(Path(tmp) / 't.docx')
        for name, extra, first in (('a', (), 'Birch'), ('b', ('--ref-order', 'listed'), 'Alder')):
            run('write_docx.py', Path(tmp) / 'p.json', '-o', Path(tmp) / f'{name}.docx', '--template', Path(tmp) / 't.docx', *extra)
            lines = [p.text for p in docx.Document(Path(tmp) / f'{name}.docx').paragraphs]
            assert first in lines[-2], lines


def test_links_in_footnotes_and_citations_without_a_mode():
    refs = [{'n': 1, 'key': 'k', 'type': 'misc', 'raw': 'Fern 2020', 'inl': [t('Fern 2020')], 'fields': {'author': 'Fern, A.', 'year': '2020', 'title': 'T'}}]
    note = {'t': 'footnote', 'inl': [t('See '), {'t': 'link', 'url': 'https://e.example/?a=1&b=2', 'inl': [t('here')]}]}
    with tempfile.TemporaryDirectory() as tmp:
        save_json(Path(tmp) / 'p.json', {'kind': 'tex', 'front': [], 'report': [], 'refs': refs, 'blocks': [{'type': 'para', 'inl': [t('A'), note, t(' b '), {'t': 'cite', 'keys': ['k']}]}]})
        docx.Document().save(Path(tmp) / 't.docx')
        run('write_docx.py', Path(tmp) / 'p.json', '-o', Path(tmp) / 'o.docx', '--template', Path(tmp) / 't.docx')
        with zipfile.ZipFile(Path(tmp) / 'o.docx') as z:
            assert 'a=1&amp;b=2' in z.read('word/_rels/footnotes.xml.rels').decode() and '<w:hyperlink' in z.read('word/footnotes.xml').decode()
        assert '[1]' in '\n'.join(p.text for p in docx.Document(Path(tmp) / 'o.docx').paragraphs)


def test_parts_of_a_figure_and_equation_numbers_in_word():
    doc = tex('See \\ref{f:b} and \\eqref{e}.\n\n\\begin{equation}x=1\\label{e}\\end{equation}\n\n\\begin{figure}\\subfloat[Pump\\label{f:a}]{\\includegraphics{a.png}}\\subfloat[Valve\\label{f:b}]{\\includegraphics{b.png}}\\caption{Both.}\\label{f}\\end{figure}', {'a.png': DOT.read_bytes(), 'b.png': DOT.read_bytes()})
    fig = next(b for b in doc['blocks'] if b['type'] == 'figure')
    fig['images'] = [str(DOT), str(DOT)]
    made, writer = written(doc)
    with tempfile.TemporaryDirectory() as tmp:
        made.save(Path(tmp) / 'o.docx')
        flat = flatten(Path(tmp) / 'o.docx')
    assert 'See 1b and (1).' in [p.text for p in made.paragraphs] and not any('unknown label' in x for x in writer.report)
    assert {'(a) Pump', '(b) Valve'} <= set(map(str, flat.blocks)) and flat.mentions == [('eq', '1')] and flat.counts['tables'] == 0, (flat.blocks, flat.mentions, flat.counts)


def test_and_sign_between_authors_is_printed():
    entry = {'n': 1, 'key': 'k', 'type': 'book', 'fields': {'author': 'Fern, Ada and Marsh, Bo', 'year': '2020', 'title': 'Pumps', 'publisher': 'Garden Press', 'address': 'Port Null'}}
    made, writer = written({'kind': 'tex', 'front': [], 'refs': [], 'report': [], 'blocks': [para('x')]})
    out = plain(format_reference(entry, 'author-year', writer.clean))
    assert 'Fern, A., & Marsh, B.' in out and 'Port Null: Garden Press' in out, out


# ---------------------------------------------------------------- template
def test_own_files_are_not_overwritten_and_pages_are_read_fast():
    with tempfile.TemporaryDirectory() as tmp:
        kit, out = Path(tmp) / 'k.zip', Path(tmp) / 'o'
        with zipfile.ZipFile(kit, 'w') as z:
            z.writestr('README.txt', 'You must keep the margins.')
        out.mkdir()
        (out / 'report.md').write_text('my own notes', encoding='utf-8')
        run('inspect_template.py', kit, '-o', out, ok=(1,))
        assert (out / 'report.md').read_text(encoding='utf-8') == 'my own notes'
    started = time.time()
    for page in ('<a href="x">' * 20000, '<script ' * 20000, '<b' * 20000):
        inspect_template.without_parts(page)
    assert time.time() - started < 5


# ---------------------------------------------------------------- checkers
def test_damage_that_was_missed_is_seen():
    for a, b in (('H\\textsuperscript{2}', 'H2'), ('\\section{One}\\subsection{Two}\\subsection{Six}', '\\section{One}\\subsection{Two}\\subsubsection{Six}'), ('see \\sout{old} new', 'see old new')):
        old, new = (flat_tex(x + '\n\nSame words here.') for x in (a, b))
        problems, extras = compare(old.blocks, new.blocks)
        assert problems or extras, (a, b)


def test_lost_author_is_seen_although_the_name_is_in_the_text():
    make = lambda names: flat_tex('\\maketitle Fern built the pump.', '\\title{T}\\author{%s}' % names)
    problems, extras = compare(make('Ada Fern \\and Bo Marsh').blocks, make('Bo Marsh').blocks)
    assert problems or extras


def test_allow_list_reads_the_marks_of_the_report():
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'a.txt').write_text('(2020) => [cite]\n, => |\n', encoding='utf-8')
        allow = read_allow(Path(tmp) / 'a.txt')
        assert (norm('(2020)'), norm(CITE)) in allow and (norm(','), norm(HARD)) in allow, allow
        (Path(tmp) / 'b.txt').write_text(',\n', encoding='utf-8')
        try:
            read_allow(Path(tmp) / 'b.txt')
        except SystemExit:
            return
        raise AssertionError('a bare comma would hide every lost comma')


if __name__ == '__main__':
    from test_convert import run_all
    sys.exit(run_all(globals()))
