"""One test for each fault that the third independent check found. All texts are invented."""
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'scripts'), str(HERE)]

import docx  # noqa: E402

from check_parts import check_refs, not_printed  # noqa: E402
from check_text import compare  # noqa: E402
from common import plain, text_run as t  # noqa: E402
from flatten import Paper, Ref, Typed, flatten  # noqa: E402
from refs import cite_text, draft_entry, format_reference, link_document  # noqa: E402
from test_convert import run  # noqa: E402
from test_reported import DOT, latex_of, tex, texts, word, written  # noqa: E402
from test_reviewed import flat_tex, para, paper  # noqa: E402
from write_latex import bib_text  # noqa: E402

BOOKS = ['A. Fern, “Pumps,” J. Gardens, vol. 3, pp. 1–9, 2019.', 'B. Moss, “Valves,” J. Gardens, vol. 4, pp. 1–9, 2020.', 'C. Reed, “Pipes,” J. Gardens, vol. 5, pp. 1–9, 2021.']


def entry(typed, italic=''):
    head, mark, tail = typed.partition(italic) if italic else (typed, '', '')
    return draft_entry(1, [x for x in (t(head), t(mark, i=True), t(tail)) if x['s']], set())


# ---------------------------------------------------------------- citations
def test_citations_with_a_note():
    made = paper([para('As in [2, Ch. 3], then [see 3], then [1, Section 2] or [2, Table 3]; but [1], [3] too.')], BOOKS)
    link_document(made)
    found = [(r.get('pre', ''), r['keys'], r.get('post', '')) for r in made['blocks'][0]['inl'] if r['t'] == 'cite']
    assert [(p, len(k), q) for p, k, q in found] == [('', 1, 'Ch. 3'), ('see', 1, ''), ('', 1, 'Section 2'), ('', 1, 'Table 3'), ('', 2, '')], found
    assert not any(r['t'] == 'ref' for r in made['blocks'][0]['inl'])
    out, _ = latex_of(made)
    assert '[Ch. 3]' in out and '[see][]' in out, out
    out, _ = latex_of(made, 'cite')
    assert r'(see~\cite{' in out, out


def test_one_typed_bracket_stays_one_bracket():
    refs = ['Fern, A. (2019). Pumps. J. Gardens, 3(1), 1–9.', 'Moss, B. (2020). Valves. J. Gardens, 4(1), 1–9.']
    made = paper([para('Old numbers (see Fern, 2019, p. 4; Moss, 2020).')], refs)
    link_document(made)
    out, _ = latex_of(made, 'cite')
    assert re.search(r'\(see~\\cite\[p\. 4\]\{\w+\}, \\cite\{\w+\}\)\.', out), out


def test_a_float_of_the_appendix_stays_there():
    table = {'type': 'table', 'num': '1', 'caption': [t('Losses.')], 'label': 'tab:1', 'rows': [[{'inl': [t('a')]}, {'inl': [t('b')]}]], 'note': [t('Note. c')]}
    head = {'type': 'heading', 'level': 1, 'inl': [t('Lost')], 'label': 'sec:lost', 'appendix': True}
    out, _ = latex_of({'kind': 'docx', 'front': [], 'report': [], 'refs': [], 'blocks': [table, head, {**table, 'label': 'tab:2'}]})
    assert out.count('[tb]') == 1 and out.index('[tb]') < out.index('[!ht]'), out


def test_checker_reads_notes_and_raised_citations():
    refs = {n: Ref(r) for n, r in enumerate(BOOKS, 1)}
    one = Paper(refs)
    Typed(one)('See [2, Sec. 2] and [3, Table 1].')
    assert one.cites == [2, 3] and not one.mentions, (one.cites, one.mentions)
    two = Paper(refs)
    Typed(two, superscript=True)('pumps\ue1062,3 and valves.\ue1061')
    assert isinstance(two.cites, list)


def test_note_belongs_to_its_own_citation():
    refs = {1: Ref('Fern, A. (2019). Pumps.'), 2: Ref('Moss, B. (2020). Valves.')}
    a, b = Paper(refs), Paper(refs)
    x = Typed(a)('Old (see Fern, 2019, p. 14; Moss, 2020).')
    y = Typed(b)('Old [see 1, p. 14] [2].')
    assert x == y and a.cites == b.cites == [1, 2] and a.groups == b.groups, (x, y)


def test_superscript_option_runs():
    with tempfile.TemporaryDirectory() as tmp:
        d = docx.Document()
        p = d.add_paragraph('We tested pumps')
        p.add_run('1,2').font.superscript = True
        d.add_heading('References', 1)
        for n, r in enumerate(BOOKS, 1):
            d.add_paragraph(f'[{n}] {r}')
        d.save(Path(tmp) / 'a.docx')
        for script in ('check_text.py', 'check_parts.py'):
            run(script, Path(tmp) / 'a.docx', Path(tmp) / 'a.docx', '--superscript-cites')
        assert flatten(Path(tmp) / 'a.docx', True).cites == [1, 2]


# ---------------------------------------------------------------- references
def test_thesis_edition_editor_and_date_of_access():
    e = entry('K. Fern, “Lamps in Fog,” M.S. thesis, Dept. of Light, Moor Univ., Port Null, 2011.')
    assert e['type'] == 'mastersthesis' and e['fields']['type'] == 'M.S. thesis' and 'Moor Univ.' in e['fields']['school'] and 'note' not in e['fields'], e
    e = entry('Fern, K. (2011). Lamps in fog [Doctoral dissertation, Moor University].')
    assert e['type'] == 'phdthesis' and e['fields']['title'] == 'Lamps in fog' and 'Moor' in e['fields']['school'], e
    e = entry('A. Orlin and B. Marsh, Eds., Kilns, 2nd ed. Springtown: Example Press, 2004.', 'Kilns')
    assert 'author' not in e['fields'] and e['fields']['editor'] == 'Orlin, A. and Marsh, B.' and e['fields']['edition'] == '2nd' and e['fields']['address'] == 'Springtown', e
    e = entry('Moor Lamp Guild, “Lamp Data.” [Online]. Available: https://lamps.example/data. Accessed: May 4, 2022.')
    assert not {'volume', 'pages', 'journal'} & set(e['fields']) and 'May 4, 2022' in str(e['fields']), e


def test_reference_that_starts_with_its_title():
    e = entry('Safety of Small Kilns, NS Standard 4410, 2016.', 'Safety of Small Kilns')
    assert 'author' not in e['fields'] and e['fields']['title'] == 'Safety of Small Kilns' and e['fields']['year'] == '2016', e


def test_lowered_signs_in_a_title_are_kept():
    e = draft_entry(1, [t('A. Fern, “Pumps for H'), t('2', sub=True), t(' gas,” J. Gardens, vol. 3, 2019.')], set())
    assert e['fields']['title'] == 'Pumps for H₂ gas', e
    assert r'\textsubscript{2}' in bib_text([e]) or '_' in bib_text([e]), bib_text([e])


def test_accents_at_the_start_of_names_survive_bibtex():
    e = entry('Å. Ødegård and Ş. Çelik, “Pumps,” J. Gardens, vol. 3, 2019.')
    assert r"{\O}degård, {\r{A}}. and {\c{C}}elik, {\c{S}}." in bib_text([e]), bib_text([e])
    assert 'Ødegård, Å.' in bib_text([e], biblatex=True)


def test_report_number_is_printed_once():
    e = entry('World Pump Council. (2017). Guide to pumps (Report No. 12). Garden Press.')
    assert e['fields']['title'] == 'Guide to pumps' and e['fields']['type'] == 'Report No.' and e['fields']['number'] == '12', e


def test_printed_reference_keeps_editors_kind_and_junior():
    chapter = {'type': 'incollection', 'fields': {'author': 'Fern, Ada', 'editor': 'Moss, Bo and Reed, Cy', 'title': 'Pumps', 'booktitle': 'Gardens', 'year': '2019'}}
    thesis = {'type': 'mastersthesis', 'fields': {'author': 'Marrow, Jr., Dan', 'title': 'Valves', 'school': 'Moor University', 'year': '2020'}}
    for style in ('ieee', 'author-year'):
        a, b = (plain(format_reference(e, style, lambda s: s.replace('\\&', '&'))) for e in (chapter, thesis))
        assert 'B. Moss and C. Reed' in a and 'Eds.' in a, a
        assert 'Jr.' in b and 'Marrow' in b and 'thesis' in b, b


def test_formulas_in_titles_reach_word():
    refs = [{'n': 1, 'key': 'k', 'type': 'article', 'source': 'bib', 'fields': {'author': 'Fern, Ada', 'title': 'Pumps in $L_2$', 'journal': 'J. Gardens', 'year': '2019'}}]
    made, _ = written({'kind': 'tex', 'front': [], 'report': [], 'refs': refs, 'blocks': [{'type': 'para', 'inl': [t('A '), {'t': 'cite', 'keys': ['k'], 'mode': 'paren'}]}]})
    last = made.paragraphs[-1]._p
    assert 'Pumps in' in ''.join(last.itertext()) and '$' not in ''.join(last.itertext()) and not any('\uf000' <= c <= '\uf0ff' for c in ''.join(last.itertext()))


# ---------------------------------------------------------------- reading LaTeX
def test_numbers_with_units():
    doc = tex(r'At \SI{5}{\mega\hertz}, \SIrange{2}{4}{\kilo\gram}, \qty{3}{\metre\per\second\squared}, \num{1.5e-3}, \ang{30}, \SI{4}{\percent}.')
    line = texts(doc)[0].replace('\xa0', ' ')
    assert line == 'At 5 MHz, 2 kg to 4 kg, 3 m s-2, 1.5 × 10-3, 30°, 4 %.', line
    assert '5 MHz' in str(flat_tex(r'At \SI{5}{\mega\hertz}').blocks[-1])
    assert any('unit not known' in x for x in tex(r'\SI{5}{\blob}')['report'])


def test_labels_inside_parts_of_a_figure():
    body = r'\begin{figure}\begin{subfigure}[t]{0.4\linewidth}\includegraphics{a.png}\caption{One}\label{fig:a}\end{subfigure}\begin{subfigure}{0.4\linewidth}\includegraphics{b.png}\caption{Two}\label{fig:b}\end{subfigure}\caption{All}\label{fig:all}\end{figure}'
    doc = tex(body + '\n\nFigure~\\ref{fig:a}, part \\subref{fig:b}, Figure~\\ref{fig:all}.', {'a.png': DOT.read_bytes(), 'b.png': DOT.read_bytes()})
    figure = doc['blocks'][0]
    assert [(plain(s['inl']), s['label']) for s in figure['subs']] == [('One', 'fig:a'), ('Two', 'fig:b')] and plain(figure['caption']) == 'All', figure
    assert texts(doc)[-1].replace('\xa0', ' ') == 'Figure 1a, part b, Figure 1.', texts(doc)


def test_tag_takes_no_number_and_is_kept():
    doc = tex(r'\begin{equation}a\tag{A}\label{a}\end{equation}\begin{equation}b\label{b}\end{equation}See \eqref{a} and \eqref{b}.')
    assert [b['num'] for b in doc['blocks'][:2]] == ['A', '1'] and texts(doc) == ['See (A) and (1).'], doc['blocks']
    assert r'\tag{A}' in latex_of(doc)[0]


def test_list_goes_on_after_a_paragraph():
    doc = tex(r'\begin{enumerate}\item a\item b\end{enumerate}x\begin{enumerate}[resume]\item c\end{enumerate}')
    assert doc['blocks'][-1]['start'] == 3 and r'\setcounter{enumi}{2}' in latex_of(doc)[0]
    made, _ = written({**doc, 'front': []})
    assert 'startOverride' in made.part.numbering_part.element.xml


def test_theorems_have_numbers():
    body = r'\newtheorem{thm}{Theorem}\newtheorem{lem}[thm]{Lemma}\section{One}\begin{thm}[Bound]\label{t:a} It holds.\end{thm}\begin{lem}\label{l:a} Also.\end{lem}\begin{proof} Easy.\end{proof} By Theorem~\ref{t:a} and Lemma~\ref{l:a}.'
    found = [x.replace('\xa0', ' ') for x in texts(tex(body))]
    assert found == ['Theorem 1 (Bound). It holds.', 'Lemma 2. Also.', 'Proof. Easy.', 'By Theorem 1 and Lemma 2.'], found
    seen = [str(b).replace('\xa0', ' ') for b in flat_tex(body).blocks][-4:]
    assert seen == found, seen


def test_jr_in_names_of_a_citation():
    ref = {'n': 1, 'key': 'k', 'type': 'article', 'fields': {'author': 'de la Croix, Ada and Smith, Jr., Bo', 'title': 'Pumps', 'year': '2019'}}
    assert cite_text(ref, lambda s: s)[0] == 'de la Croix and Smith'


def test_capitals_of_typed_titles_are_protected():
    e = entry('A. Fern, “PID tuning for DNA pumps,” J. Gardens, vol. 3, 2019.')
    assert 'title = {{PID tuning for DNA pumps}}' in bib_text([e]), bib_text([e])
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'm.bbl').write_text('\\bibitem{a} A. Fern, “Pid tuning,” 2019.', encoding='utf-8')
        assert 'capitals' in not_printed({'a': Ref('x', '', [], {'title': 'PID tuning'})}, Path(tmp) / 'm.aux')[0]


# ---------------------------------------------------------------- reading Word
def test_headings_without_styles():
    def build(d):
        d.add_heading('Pumps at Night', 1)
        for line, look in (('I. INTRODUCTION', None), ('A. Old pumps', 'italic'), ('II. METHOD', None), ('APPENDIX A. LOST PUMPS', None)):
            run_ = d.add_paragraph().add_run(line)
            run_.italic = look == 'italic'
            d.add_paragraph('Some words about it stand here.')
    doc = word(build)
    found = [(b['level'], plain(b['inl'])) for b in doc['blocks'] + doc['front'] if b['type'] == 'heading']
    assert (1, 'INTRODUCTION') in found and (2, 'Old pumps') in found and (1, 'METHOD') in found and (1, 'LOST PUMPS') in found, found


def test_heading_without_style_is_reported_when_others_have_one():
    def build(d):
        for h in ('Introduction', 'Method', 'Tests'):
            d.add_heading(h, 1)
            d.add_paragraph('Some words about it stand here.')
        d.add_paragraph().add_run('3.1 Small pumps').bold = True
        d.add_paragraph('Words.')
    assert any('looks like a heading' in x and 'Small pumps' in x for x in word(build)['report'])


# ---------------------------------------------------------------- checkers
def test_raised_heading_levels_are_seen():
    old = flat_tex(r'\section{One}\subsection{Two}\subsection{Six}').blocks
    new = flat_tex(r'\section{One}\section{Two}\section{Six}').blocks
    assert compare(old, new)[0]


def test_heading_that_became_text_is_seen():
    assert compare(flat_tex('\\section{One}\n\nWords here.').blocks, flat_tex('One\n\nWords here.').blocks)[0]


def test_volume_that_only_the_doi_still_holds():
    typed = 'A. Fern, “Pumps,” J. Gardens, vol. 73, pp. 1–9, 2019, doi: 10.9999/jg.73.1.'
    good = Ref('Fern A. Pumps J. Gardens 73 1–9 2019 10.9999/jg.73.1', '', ['Fern'], {'author': 'Fern, A.', 'volume': '73'})
    bad = Ref('Fern A. Pumps J. Gardens 1–9 2019 10.9999/jg.73.1', '', ['Fern'], {'author': 'Fern, A.'})
    assert check_refs({1: Ref(typed)}, {'a': good})[1] == 0 and check_refs({1: Ref(typed)}, {'a': bad})[1]


def test_initials_are_compared_for_each_author():
    typed = Ref('C. D. Marrow and A. Fern, “Pumps,” J. Gardens, 2019.')
    make = lambda names: Ref(' '.join(names.split()) + ' Pumps J. Gardens 2019', '', ['Marrow', 'Fern'], {'author': names})
    assert check_refs({1: typed}, {'a': make('Marrow, C. D. and Fern, A.')})[1] == 0
    assert check_refs({1: typed}, {'a': make('Marrow, C. and Fern, A.')})[1]
    same = Ref('A. Fern and B. Fern, “Pumps,” J. Gardens, 2019.')
    assert check_refs({1: same}, {'a': Ref('Fern A. Fern B. Pumps J. Gardens 2019', '', ['Fern', 'Fern'], {'author': 'Fern, Ada and Fern, Bo'})})[1] == 0


def test_footnotes_and_title_notes_are_counted_apart():
    pre = r'\title{T\thanks{Paid by nobody.}}\author{A. Fern}'
    counts = flat_tex(r'\maketitle\section{One}Words\footnote{x}.', pre).counts
    assert counts['footnotes'] == 1 and counts['title notes'] == 1, counts


def test_fields_that_the_style_leaves_out():
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'm.bbl').write_text('\\bibitem{a} Fern, A.: Pumps. J. Gardens 3, 1--9 (2019)', encoding='utf-8')
        refs = {'a': Ref('x', '', [], {'pages': '1–9', 'doi': '10.9999/a', 'year': '2019'})}
        notes = not_printed(refs, Path(tmp) / 'm.aux')
        assert len(notes) == 1 and '"doi"' in notes[0], notes


def test_unknown_command_is_no_pass():
    with tempfile.TemporaryDirectory() as tmp:
        for name, body in (('a', 'Words \\blob here.'), ('b', 'Words here.')):
            (Path(tmp) / f'{name}.tex').write_text('\\documentclass{article}\\begin{document}\n%s\n\\end{document}' % body, encoding='utf-8')
        run('check_text.py', Path(tmp) / 'a.tex', Path(tmp) / 'b.tex', ok=(1,))
        (Path(tmp) / 'allow.txt').write_text('\\blob\n', encoding='utf-8')
        run('check_text.py', Path(tmp) / 'a.tex', Path(tmp) / 'b.tex', '--allow', Path(tmp) / 'allow.txt')


if __name__ == '__main__':
    from test_convert import run_all
    sys.exit(run_all(globals()))
