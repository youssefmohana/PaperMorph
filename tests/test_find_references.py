"""The reference finder with an invented web: nothing is sent without --send, doubts are reported, the paper stays as it is."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, unquote_plus, urlparse

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'scripts'), str(HERE)]

import find_references as fr  # noqa: E402

text = lambda s: [{'t': 'text', 's': s}]
ref = lambda n, s: {'n': n, 'key': f'k{n}', 'fields': {}, 'inl': text(s)}
work = lambda title, family, year, doi: {'title': [title], 'author': [{'family': family}], 'issued': {'date-parts': [[year]]}, 'DOI': doi}

WORKS = [work('Thirsty Gardens and Their Pumps', 'Marrow', 2019, '10.1234/a'), work('Leaks in Invented Greenhouses', 'Orlin', 2020, '10.1234/b'),
         work('RETRACTED: Wilting Without Water at Noon', 'Vesk', 2018, '10.1234/c')]
REFS = [ref(1, 'T. Marrow. Thirsty gardens and their pumps. J. Gardens, 2019.'), ref(2, 'P. Orlin. Leaks in Invented Greenhouses. 2015.'), ref(3, 'Vesk, A. (2018). Wilting without water at noon.'),
        ref(4, 'T. Marrow. Leaks in Invented Greenhouses. 2020. doi:10.1234/a'), ref(5, 'A book that nobody knows. 1999.'), ref(6, 'Q. Tarn. Valves at Night. arXiv:2001.00001, 2020.')]
PAPER = {'front': [{'role': 'title', 'inl': text('Dripping Valves')}, {'role': 'keywords', 'inl': text('valves; night watering')}], 'refs': REFS,
         'blocks': [{'type': 'heading', 'level': 1, 'num': '1', 'inl': text('Intro')}, {'type': 'para', 'inl': text('We water.')},
                    {'type': 'heading', 'level': 1, 'num': '2', 'inl': text('Soil')}, {'type': 'para', 'inl': text('Clay soil keeps moisture. Clay is heavy.')}]}
ATOM = b'''<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2001.00001v2</id><title>Valves at
  Night</title><published>2020-01-01T0</published><updated>2021-01-01T0</updated><author><name>Quin Tarn</name></author></entry></feed>'''


def alex(number, title, cites=(), doi=None):
    return {'id': f'https://openalex.org/W{number}', 'display_name': title, 'doi': doi and 'https://doi.org/' + doi, 'publication_year': 2017, 'referenced_works': [f'https://openalex.org/W{c}' for c in cites],
            'authorships': [{'author': {'display_name': 'Ada Fenn'}}], 'cited_by_count': 5}


def fake_web(url):
    assert not any(s in unquote_plus(url) for s in ('We water', 'Clay')), 'text of the paper was sent'
    parts, query = urlparse(url), {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    if 'arxiv' in parts.netloc:
        return ATOM
    if 'crossref' in parts.netloc:
        if parts.path != '/works':
            item = next((w for w in WORKS if w['DOI'] == unquote_plus(parts.path[len('/works/'):])), None)
            return json.dumps({'message': item}).encode() if item else None
        return json.dumps({'message': {'items': WORKS}}).encode()
    if query.get('filter', '').startswith('doi:'):
        return json.dumps({'results': [alex(k, w['title'][0], (90, 91), w['DOI']) for k, w in enumerate(WORKS, 1)]}).encode()
    if 'filter' in query:
        return json.dumps({'results': [alex(90, 'Clay Soil and [its](http://x) <b>Moisture</b>'), alex(91, 'Valves at Night')]}).encode()
    if query['search'].startswith('Slow lane'):
        raise fr.Unavailable('limit reached')
    return json.dumps({'results': [alex(77, 'Dripping Valves'), alex(78, 'Slow Taps of the North')]}).encode()


def with_web(web, job):
    real, fr.fetch = fr.fetch, web
    try:
        return job()
    finally:
        fr.fetch = real


def test_doubts_are_reported_and_good_references_are_quiet():
    found = with_web(fake_web, lambda: fr.check(REFS))
    problems = {c['ref']['n']: ' | '.join(c['problems']) for c in found}
    assert problems[1] == '' and problems[6] == '', problems
    assert 'year 2015 here, 2020' in problems[2] and 'RETRACTED' in problems[3], problems
    assert 'DOI 10.1234/a has another title' in problems[4] and 'Orlin' in problems[4] and 'same work as reference 2' in problems[4], problems
    assert [c['state'] for c in found] == ['found', 'found', 'found', 'found', 'not found', 'found']


def test_title_of_a_typed_reference_is_found_for_the_search():
    for typed in ('Ada M. Fenn and Bo Lund. Pumps in every garden. In Proc. Taps, 2020.', 'A. M. Fenn et al. 2020. Pumps in every garden. J. Taps 3.', 'A. M. Fenn, Bo Lund, et al. Pumps in every garden. J. Taps 3, 2020.'):
        assert fr.title_of(ref(1, typed), typed) == 'Pumps in every garden', typed


def test_a_shorter_title_by_others_is_another_work():
    record = {'title': 'Pumps in Every Garden', 'first': 'Fenn'}
    assert fr.best_match([record], 'O. Lund. Pumps in every garden of the North. 2020.', 'Pumps in every garden of the North') is None


def test_crossref_steps_in_and_a_year_beside_it_is_no_alarm():
    refs = [ref(1, 'P. Orlin. Leaks in Invented Greenhouses. 2019.'), ref(2, 'Slow lane. Unknown. 1999.')]
    found = with_web(fake_web, lambda: fr.check(refs))
    assert [c['state'] for c in found] == ['found', 'not checked'] and not found[0]['problems'], found
    assert '[1] 2019 here, 2020 there' in fr.report(PAPER, found, [], [])


def test_a_silent_database_is_not_a_missing_reference():
    def down(url):
        raise fr.Unavailable('no answer')
    assert {c['state'] for c in with_web(down, lambda: fr.check(REFS))} == {'not checked'}


def test_suggestions_are_new_placed_and_harmless():
    def job():
        checked = fr.check(REFS)
        return fr.report(PAPER, checked, fr.suggest(PAPER, checked, None), [])
    before = json.dumps(PAPER)
    made = with_web(fake_web, job)
    shared = made.split('## Cited by several')[1]
    assert 'cited by 3 of your references' in shared and 'may fit in "2 Soil"' in shared, shared
    assert '<b>' not in made and '[its](' not in made, 'text of a database must not become a link or a tag'
    assert '**Valves at Night**' not in made and '**Dripping Valves**' not in made and '**Slow Taps of the North**' in made, shared
    assert json.dumps(PAPER) == before


def test_nothing_is_sent_or_written_without_send():
    with tempfile.TemporaryDirectory() as tmp:
        paper = Path(tmp) / 'paper.json'
        paper.write_text(json.dumps(PAPER), encoding='utf-8')
        run = lambda *args: subprocess.run([sys.executable, str(HERE.parent / 'scripts/find_references.py'), str(paper), *args], capture_output=True, text=True, encoding='utf-8')
        done = run()
        assert done.returncode == 0 and 'Nothing was sent yet' in done.stdout and 'Dripping Valves' in done.stdout, done.stdout + done.stderr
        assert 'Dripping' not in run('--check-only').stdout and [p.name for p in Path(tmp).iterdir()] == ['paper.json']
        (Path(tmp) / 'mine.md').write_text('my notes', encoding='utf-8')
        assert run('-o', str(Path(tmp) / 'mine.md'), '--send').returncode and (Path(tmp) / 'mine.md').read_text(encoding='utf-8') == 'my notes'


if __name__ == '__main__':
    from test_convert import run_all
    sys.exit(run_all(globals()))
