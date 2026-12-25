"""One test for each fault found in reviews and trials, so that none comes back. All texts are invented."""
import sys
import tempfile
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'scripts'), str(HERE)]

import docx  # noqa: E402
from docx.oxml import parse_xml  # noqa: E402
from docx.shared import Pt  # noqa: E402

from common import NOTES, load_json, plain, read_text, save_json, text_run  # noqa: E402
from docx_read import read_docx  # noqa: E402
from docx_setup import document_from_spec, guess_styles  # noqa: E402
from mathconv import latex_to_omml  # noqa: E402
from refs import draft_entry, format_reference, link_document, split_authors  # noqa: E402
from tex_read import read_tex  # noqa: E402
from write_docx import DocxWriter  # noqa: E402
from write_latex import LatexWriter, bib_text, esc, safe_url  # noqa: E402
from test_convert import run  # noqa: E402

DOT = HERE / 'sample' / 'dot.png'
SPEC = {'page_mm': [216, 279], 'columns': 2, 'column_gap_mm': 5, 'margins_mm': {'left': 17, 'right': 17, 'top': 18, 'bottom': 25}, 'body': {'font': 'Times New Roman', 'size': 10, 'leading': 12, 'align': 'justify'}}
t = text_run


def tex(body, files=None, whole=False):
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in (files or {}).items():
            (Path(tmp) / name).parent.mkdir(parents=True, exist_ok=True)
            (Path(tmp) / name).write_bytes(text if isinstance(text, bytes) else text.encode())
        (Path(tmp) / 'm.tex').write_text(body if whole else '\\begin{document}\n' + body + '\n\\end{document}', encoding='utf-8')
        return read_tex(Path(tmp) / 'm.tex')


def word(build):
    with tempfile.TemporaryDirectory() as tmp:
        d = docx.Document()
        build(d)
        d.save(Path(tmp) / 'p.docx')
        return read_docx(Path(tmp) / 'p.docx', Path(tmp) / 'media')


def texts(doc):
    return [plain(b['inl']) for b in doc['blocks'] if b['type'] == 'para']


def latex_of(doc, cite='natbib'):
    writer = LatexWriter(doc, cite)
    return '\n'.join(writer.block(b) for b in doc['blocks']), writer


def written(doc, **options):
    with tempfile.TemporaryDirectory() as tmp:
        made = document_from_spec(SPEC)
        writer = DocxWriter(doc, made, guess_styles(made), options.get('refs', 'numeric'), 'ieee', None, tmp, (), 'separate', {'abstract_in_front': False})
        writer.write()
        return made, writer


# ---------------------------------------------------------------- LaTeX reader
def test_percent_in_links_and_comments_before_empty_lines():
    d = tex('See \\url{https://x.org/a%20b} now. % remark\n\nNext one.')
    assert texts(d) == ['See https://x.org/a%20b now.', 'Next one.'], texts(d)


def test_sign_without_its_end_does_not_hang():
    start = time.time()
    d = tex(r'Text one \[ x = 1 and more words.' + '\n\nLast words.')
    assert time.time() - start < 5 and 'Last words.' in ' '.join(texts(d)) and any('without its end' in r for r in d['report'])


def test_group_with_a_font_size_keeps_its_blocks():
    d = tex(r'{\small \begin{itemize}\item one \item two\end{itemize}}')
    assert [b['type'] for b in d['blocks']] == ['list'] and len(d['blocks'][0]['items']) == 2


def test_file_without_document_environment():
    assert texts(tex('Only a body.', whole=True)) == ['Only a body.']


def test_nested_lists_keep_their_level():
    d = tex(r'\begin{itemize}\item a \begin{enumerate}\item b \item c\end{enumerate}\item d\end{itemize}')
    items = [(plain(i['inl']).strip(), i['level'], i['ordered']) for i in d['blocks'][0]['items']]
    assert items == [('a', 0, False), ('b', 1, True), ('c', 1, True), ('d', 0, False)], items
    out, _ = latex_of(d)
    assert out.count('\\begin{enumerate}') == 1 and out.index('\\item c') < out.index('\\end{enumerate}') < out.index('\\item d')


def test_words_in_floats_are_kept():
    d = tex(r'\begin{table}Units are litres.\begin{tabular}{lr}a&1\\b&2\end{tabular}Source: garden book.\caption{T}\end{table}\begin{figure}\includegraphics[width=0.5\linewidth]{dot.png}Seen from above.\caption{F}\end{figure}', {'dot.png': DOT.read_bytes()})
    table, figure = d['blocks']
    assert 'Units are litres.' in plain(table['note']) and 'garden book' in plain(table['note']) and 'above' in plain(figure['note'])
    assert table['align'] == ['l', 'r'] and figure['scales'] == [0.5]


def test_rules_of_a_table_are_no_text():
    d = tex(r'\begin{table}\caption{T}\begin{tabular}{lcc}&\multicolumn{2}{c}{Use}\\\cmidrule(lr){2-3}K&A&B\\\midrule x&1&2\end{tabular}\end{table}')
    assert '2-3' not in str(d['blocks'][0]['rows']), d['blocks'][0]['rows']


def test_every_line_of_align_has_its_number():
    d = tex(r'\begin{align} a&=1\label{e1}\\ b&=2\label{e2}\end{align} See \eqref{e2}.')
    assert [b['num'] for b in d['blocks'] if b['type'] == 'equation'] == ['1', '2'] and '(2)' in str(d['blocks'][-1]['inl'])


def test_small_formulas_become_text():
    runs = tex(r'At 21\,$^\circ$C and 5 m$^3$ with $x^2$.')['blocks'][0]['inl']
    assert '°C' in plain(runs) and any(r.get('sup') and r['s'] == '3' for r in runs) and sum(r['t'] == 'math' for r in runs) == 1


def test_files_outside_the_project_are_not_read():
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'secret.tex').write_text('SECRET', encoding='utf-8')
        (Path(tmp) / 'p').mkdir()
        (Path(tmp) / 'p/m.tex').write_text('\\begin{document}Hello \\input{../secret}\\end{document}', encoding='utf-8')
        NOTES.clear()
        d = read_tex(Path(tmp) / 'p/m.tex')
        assert 'SECRET' not in str(d['blocks']) and any('outside' in r for r in d['report'])
        assert 'SECRET' in str(read_tex(Path(tmp) / 'p/m.tex', tmp)['blocks'])


def test_encodings():
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / 'a.tex'
        f.write_bytes('Žluť ok — Café '.encode() + b'\x92')
        NOTES.clear()
        assert read_text(f) == 'Žluť ok — Café ’' and NOTES
        f.write_bytes('\\usepackage[latin2]{inputenc} Žluť'.encode('iso8859-2'))
        assert read_text(f).endswith('Žluť')


# ---------------------------------------------------------------- Word reader
def test_table_with_words_and_a_formula_is_no_equation():
    def build(d):
        p = d.add_table(1, 1).cell(0, 0).paragraphs[0]
        p.add_run('The loss is ')
        p._p.append(latex_to_omml('x', []))
        p.add_run(' per bed.')
    d = word(build)
    assert d['blocks'][0]['type'] == 'table' and 'per bed' in str(d['blocks'][0])


def test_pictures_in_tables_keep_their_labels():
    def build(d):
        table = d.add_table(2, 2)
        for c in table.rows[0].cells:
            c.paragraphs[0].add_run().add_picture(str(DOT))
        table.cell(1, 0).text, table.cell(1, 1).text = '(a) dry', '(b) wet'
    d = word(build)
    out, writer = latex_of(d)
    assert '(a) dry' in out and out.count('\\includegraphics') == 2 and writer.files


def test_two_heading_rows_and_dagger_notes():
    def build(d):
        d.add_paragraph('Table 1. Beds', style='Caption')
        table = d.add_table(4, 3)
        table.cell(0, 1).merge(table.cell(0, 2)).text = 'Use'
        table.cell(0, 0).merge(table.cell(1, 0)).text = 'Bed'
        for (r, c), v in {(1, 1): 'A', (1, 2): 'B', (2, 0): 'x', (3, 0): 'y'}.items():
            table.cell(r, c).text = v
        d.add_paragraph('† Replaced in week 3.')
    b = word(build)['blocks'][0]
    assert b['header_rows'] == 2 and 'Replaced' in plain(b['note']), b


def test_text_after_the_references_stays_in_the_body():
    def build(d):
        d.add_paragraph('Body text.')
        d.add_heading('References', 1)
        d.add_paragraph('[1] T. Marrow, “Pumps,” J. Gardens, vol. 3, 2019.')
        d.add_paragraph('Appendix A')
        d.add_paragraph('Extra rows of data.')
        d.add_paragraph()._p.append(latex_to_omml('a=b', [], True))
    d = word(build)
    assert len(d['refs']) == 1 and 'Extra rows of data.' in str(d['blocks']) and d['refs_at'] is not None
    LatexWriter(link_document(d))


def test_empty_table_does_not_crash():
    d = word(lambda d: d.add_table(1, 2))
    for b in d['blocks']:
        LatexWriter(d).block(b)


# ---------------------------------------------------------------- references and citations
def test_authors():
    assert split_authors('Smith, A. (2019). Pumps. J. X, 3, 1–2.')[0] == ['Smith, A.']
    start = time.time()
    split_authors('a ' * 4000 + 'b')
    draft_entry(1, [t('Marrow, T. (2019). Title here. ' + 'word ' * 3000 + '.')], set())
    assert time.time() - start < 5
    book = draft_entry(1, [t('T. Marrow, '), t('A Benchmark for Wilting', i=True), t('. Springtown, U.K.: Example House Press, 2008.')], set())
    assert book['fields']['author'] == 'Marrow, T.' and book['fields']['title'] == 'A Benchmark for Wilting' and book['key'].startswith('marrow2008benchmark'), book
    art = draft_entry(1, [t('T. Marrow, “Pumps,” '), t('J. Invented Hortic.', i=True), t(', vol. 3, 2008.')], set())
    assert art['fields']['journal'] == 'J. Invented Hortic.'


def test_years_with_letters_and_words_before_citations():
    refs = [{'n': k, 'inl': [t(s)]} for k, s in enumerate(('Marrow, T. (2019a). Pumps at night. J. X, 3, 1–2.', 'Marrow, T. (2019b). Pumps at noon. J. X, 4, 1–2.'), 1)]
    doc = {'kind': 'docx', 'front': [], 'refs': refs, 'report': [], 'blocks': [{'type': 'para', 'role': None, 'inl': [t('It fails (see Marrow, 2019b, p. 4) and (Marrow, 2019).')]}]}
    cites = [r for r in link_document(doc)['blocks'][0]['inl'] if r['t'] == 'cite']
    assert len(cites) == 1 and 'noon' in cites[0]['keys'][0] or cites[0]['keys'][0].endswith('2'), cites
    assert cites[0]['pre'] == 'see' and cites[0]['post'] == 'p. 4'


def test_wrong_author_name_is_reported():
    doc = {'kind': 'docx', 'front': [], 'refs': [{'n': 1, 'inl': [t('B. O’Dell, “Pumps,” J. X, vol. 3, 2008.')]}], 'report': [], 'blocks': [{'type': 'para', 'role': None, 'inl': [t('Orlin et al. [1] agree.')]}]}
    assert any('Orlin' in r for r in link_document(doc)['report'])


def test_printed_references_lose_nothing_and_invent_nothing():
    clean = lambda v: v.replace('{', '').replace('}', '')
    book = {'key': 'b', 'type': 'book', 'fields': {'author': 'Marrow, Tom', 'title': 'Pumps', 'edition': '2nd', 'publisher': 'House', 'year': '1999'}}
    web = {'key': 'w', 'type': 'misc', 'fields': {'author': '{Garden Club}', 'title': 'Data', 'url': 'https://x.org', 'urldate': '2025-01-05'}}
    assert '2nd ed.' in plain(format_reference(book, 'ieee', clean)) and '2nd ed.' in plain(format_reference(book, 'author-year', clean))
    shown = plain(format_reference(web, 'ieee', clean))
    assert 'n.d.' not in shown and 'Accessed: Jan. 5, 2025' in shown, shown
    assert '@online' in bib_text([{**web, 'n': 1, 'fields': {**web['fields'], 'note': 'Accessed: Jan. 5, 2025'}}], True)


# ---------------------------------------------------------------- LaTeX writer
def test_citations_and_references_keep_their_words():
    d = tex(r'\section{S}\label{s} Pumps \citep[see][p.~5]{k} in \autoref{s} by \citeyear{k}. \bibliography{r}', {'r.bib': '@book{k, author={Marrow, Tom}, title={T}, year=2019}'})
    out, _ = latex_of(d)
    assert '\\citep[see][p.~5]{k}' in out and 'Section~\\ref{s}' in out and '\\citeyear{k}' in out, out


def test_nothing_can_break_out_of_an_argument():
    assert '}' not in safe_url('https://x.org/}\\input{evil}') and '\\' not in safe_url('a\\b')
    out, _ = latex_of({'blocks': [{'type': 'code', 'text': 'a\n\\end{verbatim}\\input{evil}'}], 'refs': [], 'front': []})
    assert '\\input{evil}' not in out and '\\begin{verbatim}' not in out, out
    assert esc('$<5') == r'\$$<$5' and esc('≤≥').count('$') == 2


def test_tables_without_caption_take_no_number_and_pictures_stay_apart():
    d = tex(r'\begin{tabular}{ll}a&b\end{tabular} \begin{figure}\includegraphics{one/dot.png}\caption{A}\end{figure}\begin{figure}\includegraphics{two/dot.png}\caption{B}\end{figure}', {'one/dot.png': DOT.read_bytes(), 'two/dot.png': DOT.read_bytes()})
    out, writer = latex_of(d)
    assert 'None' not in out and '\\begin{table}' not in out and len(writer.files) == 2 and ':' not in out.split('figures/')[1][:12]


def test_quotes_follow_the_text_before_them():
    out = LatexWriter({'blocks': [], 'refs': []}).inline([t('the '), t('Rule', i=True), t('" and "dry"')])
    assert "\\emph{Rule}'' and ``dry''" in out, out


def test_existing_work_is_not_overwritten():
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'out').mkdir()
        (Path(tmp) / 'out/references.bib').write_text('mine', encoding='utf-8')
        save_json(Path(tmp) / 'paper.json', {'kind': 'tex', 'front': [], 'blocks': [], 'refs': [], 'report': []})
        run('write_latex.py', Path(tmp) / 'paper.json', '-o', Path(tmp) / 'out', ok=(1,))
        run('read_paper.py', HERE / 'sample/paper.tex', '-o', Path(tmp) / 'paper.json', ok=(1,))
        assert (Path(tmp) / 'out/references.bib').read_text(encoding='utf-8') == 'mine' and load_json(Path(tmp) / 'paper.json')['blocks'] == []


# ---------------------------------------------------------------- Word writer
def test_word_page_from_a_measured_pdf():
    d = tex(r'''\title{Pumps}\author{Tom Marrow\thanks{Mail tom@example.org}}\begin{abstract}Short.\end{abstract}\section{One} 5 m$^3$ and \textsubscript{i}.
\begin{table}\caption{T}\begin{tabular}{lrr}Bed&\multicolumn{2}{c}{Use}\\ &A&B\\\midrule x&1&2\end{tabular}\end{table}
\begin{enumerate}\item a\end{enumerate} Then \begin{enumerate}\item b\end{enumerate}''')
    made, writer = written(d)
    runs = [r for p in made.paragraphs for r in p.runs]
    assert any(r.text == '3' and r.font.superscript for r in runs) and any(r.text == 'i' and r.font.subscript for r in runs)
    assert not writer.notes and 'tom@example.org' in '\n'.join(p.text for p in made.paragraphs), 'a footnote above the columns moves the text to page 2'
    body = [p.text for p in made.paragraphs]
    assert 'Abstract' in body[body.index('Tom Marrow') + 1:], body
    table = made.tables[0]
    widths = {sum(c.width for c in dict.fromkeys(docx.table._Cell(tc, table) for tc in row._tr.tc_lst)) for row in table.rows}
    assert max(widths) - min(widths) < 100 and max(widths) <= writer.text_width(), widths
    assert made.styles['Body Text'].paragraph_format.line_spacing == Pt(12) and made.styles['Body Text'].paragraph_format.line_spacing_rule == 3, 'exact line spacing cuts equations'
    ids = [p._p.pPr.numPr.numId.val for p in made.paragraphs if p.style.name == 'List Number']
    assert len(set(ids)) == 2, 'the second list has to start at 1 again'
    assert made.core_properties.author == 'Tom Marrow' and 'python' not in made.core_properties.comments


def test_name_with_year_becomes_name_with_number():
    d = tex(r'As \citeauthor{k} (\citeyear{k}) says. \bibliography{r}', {'r.bib': '@book{k, author={Marrow, Tom}, title={T}, year=2019}'})
    made, _ = written(d)
    assert 'As Marrow [1] says.' in '\n'.join(p.text for p in made.paragraphs).replace('\xa0', ' ')


def test_picture_in_a_table_cell_reaches_word():
    picture = str(DOT)
    d = {'front': [], 'refs': [], 'report': [], 'blocks': [{'type': 'table', 'caption': None, 'num': None, 'note': None, 'rows': [[{'inl': [t('many words ' * 10)]}, {'inl': [{'t': 'image', 'src': picture}]}]]}]}
    made, _ = written(d)
    assert len(made.element.body.findall('.//{http://schemas.openxmlformats.org/drawingml/2006/main}blip')) == 1


# ---------------------------------------------------------------- archives
def test_archives_are_limited():
    with tempfile.TemporaryDirectory() as tmp:
        good = Path(tmp) / 'kit.zip'
        with zipfile.ZipFile(good, 'w') as z:
            z.writestr('README.txt', 'You must not change the margins of this template.')
        run('inspect_template.py', good, '-o', Path(tmp) / 'o')
        assert 'must not change the margins' in (Path(tmp) / 'o/report.md').read_text(encoding='utf-8')
        run('inspect_template.py', good, '-o', Path(tmp) / 'o', ok=(1,))


if __name__ == '__main__':
    from test_convert import run_all
    sys.exit(run_all(globals()))
