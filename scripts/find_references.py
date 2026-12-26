"""Optional: check the reference list against public databases and suggest related papers. Writes one separate file; the paper is never changed.

usage: python find_references.py WORK/paper.json [-o suggested-references.md] [--send] [--check-only] [--words "label noise; graph learning"]

Without --send nothing leaves the computer: it prints what would be sent, and where. Ask the author before you add --send.
Check: each reference is looked up in arXiv, Crossref (DOI) and OpenAlex, with Crossref as the second try (year, DOI, first author, retraction, listed twice).
Suggest: works that several of your references cite and you do not, and works found with the title and keywords (or --words) of the paper.
"Not found" only means that these databases do not know the text; it does not mean that the reference is wrong."""
import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ElementTree
from collections import Counter
from pathlib import Path

from common import ascii_fold, load_json, plain
from refs import reference_title

CROSSREF, OPENALEX, ARXIV = 'https://api.crossref.org/works', 'https://api.openalex.org/works', 'https://export.arxiv.org/api/query'
PAUSE = {CROSSREF: 1.1, OPENALEX: 0.2, ARXIV: 3.1}  # seconds between two requests, as these services ask for
TRIES, LONGEST_WAIT = 3, 30
HEADER = '# Reference check and suggestions'
DOI = re.compile(r'\b10\.\d{4,9}/[^\s"<>{}]*[^\s"<>{}.,;)\]]')
ARXIV_ID = re.compile(r'(?i)(?:arxiv[:.\s/]*(?:abs/|preprint\s*)?(?:arxiv:)?|10\.48550/arxiv\.)(\d{4}\.\d{4,5})')
YEAR = re.compile(r'(?<!\d)(?:19|20)\d\d(?!\d)')
SHORT_TITLE = 15        # letters; a shorter title also needs the first author, or it matches by chance
SHARED, SUGGESTIONS = 3, 12   # cited by this many of your references; how many suggestions of each kind
BATCH = 50              # identifiers in one OpenAlex request
QUICK = 80              # titles searched in OpenAlex: it is quick, but gives about 100 free searches a day; Crossref takes the rest
COMMON = set('a an the of for and or in on to with by from via using use based toward towards into at as is are be do does can how what when why not new novel approach method methods study analysis learning model models data'.split())


class Unavailable(Exception):
    """The database did not answer. This is never the same as 'not found'."""


# ---------------------------------------------------------------- web
last_request, closed = {}, {}  # closed: databases that said 'not before tomorrow'


def fetch(url):
    """Body of a page, or None when the database says that it does not exist."""
    base = next(b for b in PAUSE if url.startswith(b))
    if base in closed:
        raise Unavailable(closed[base])
    for attempt in range(TRIES):
        time.sleep(max(0, last_request.get(base, 0) + PAUSE[base] - time.monotonic()))
        last_request[base] = time.monotonic()
        wait = 2 ** attempt * 2
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'papermorph-reference-check'}), timeout=30) as answer:
                return answer.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code != 429 and e.code < 500:
                raise Unavailable(f'{base} refused the request ({e.code})') from e
            after = e.headers.get('Retry-After') or ''
            wait, problem = int(after) if after.isdigit() else wait, f'{base} answers {e.code}'
            if wait > LONGEST_WAIT:
                closed[base] = f'{problem}, its limit for today is reached'
                break
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            problem = f'{base} cannot be reached ({e})'
        if attempt < TRIES - 1:
            time.sleep(wait)
    raise Unavailable(problem)


def ask(base, path='', **query):
    body = fetch(base + path + ('?' + urllib.parse.urlencode(query) if query else ''))
    try:
        return json.loads(body) if body else {}
    except ValueError as e:
        raise Unavailable(f'{base} sent no readable answer') from e


# ---------------------------------------------------------------- texts
def clean(s):
    """Text of a database for one line of Markdown: no tags, links or line breaks."""
    s = re.sub(r'<[^>]+>', '', html.unescape(html.unescape(s or '')))
    return re.sub(r'([\\`*_\[\]<>|#])', r'\\\1', re.sub(r'\s+', ' ', s).strip()[:300])


def letters(s):
    s = re.sub(r'<[^>]+>', '', html.unescape(s or ''))
    s = re.sub(r'\\[A-Za-z]+(?![A-Za-z])|\\.', '', s)
    return re.sub(r'[^a-z0-9]', '', ascii_fold(s).lower())


def reference_text(ref):
    f = ref.get('fields') or {}
    named = ' '.join(str(f.get(k) or '') for k in ('author', 'editor', 'title', 'journal', 'booktitle', 'publisher', 'year', 'date', 'doi', 'eprint', 'url', 'note'))
    links = ' '.join(r.get('url', '') for r in ref.get('inl') or [] if r['t'] == 'link')
    return re.sub(r'\s+', ' ', named if f.get('title') else plain(ref.get('inl') or []) + ' ' + links).strip()


def second_sentence(text):
    """The title in "Authors. Title. Venue" or "Authors. 2018. Title. Venue"; good enough for a search."""
    parts = [p.strip() for p in re.split(r'(?<!\b[A-Z])[.?!]\s+', text)]
    return next((p for p in parts[1:] if len(p.split()) > 1 and not YEAR.fullmatch(p)), '')


def title_of(ref, text):
    return re.sub(r'[{}\\]', '', (ref.get('fields') or {}).get('title') or (not re.search('["“]', text) and second_sentence(text)) or reference_title(text) or '')


def reference_years(ref, text):
    f = ref.get('fields') or {}
    return set(YEAR.findall(str(f.get('year') or f.get('date') or '')) or YEAR.findall(re.sub(r'https?://\S+|10\.\d{4,}/\S+', ' ', ARXIV_ID.sub(' ', text))))


def same_work(record, text):
    """True when the title of the record stands in the reference."""
    title, own = letters(record['title']), letters(text)
    return bool(title) and title in own and (len(title) >= SHORT_TITLE or bool(record['first']) and letters(record['first']) in own)


def whole_title(record, text, title):
    """True when the title of the record is the whole title of the reference, not only its beginning."""
    words = r'\W+'.join(re.findall(r'\w+', ascii_fold(record['title'])))
    return letters(record['title']) == letters(title) or bool(re.search(rf'(?i)(?:^|[.,:;"“”)]\s*){words}\s*(?:[.,?!"“”(]|$)', ascii_fold(text)))


def best_match(records, text, title):
    """The found record that is this reference: the first author fits, or the whole title does."""
    same = [r for r in records if same_work(r, text)]
    by_author = [r for r in same if r['first'] and letters(r['first']) in letters(text)]
    return next(iter(by_author or [r for r in same if whole_title(r, text, title)]), None)


# ---------------------------------------------------------------- records: {title, first, years, doi, url, retracted, source}
def from_crossref(item):
    years = {str(item[k]['date-parts'][0][0]) for k in ('issued', 'published', 'published-print', 'published-online') if (item.get(k) or {}).get('date-parts', [[None]])[0][0]}
    title, people = ' '.join(item.get('title') or []), item.get('author') or []
    retracted = title.upper().startswith('RETRACTED') or any(u.get('type') == 'retraction' for u in item.get('updated-by') or [])
    return {'title': re.sub(r'(?i)^retracted(?: article)?:\s*', '', title), 'first': people[0].get('family', '') if people else '', 'years': years, 'doi': item.get('DOI', '').lower(),
            'url': 'https://doi.org/' + item.get('DOI', ''), 'retracted': retracted, 'source': 'Crossref'}


def from_openalex(item):
    people, doi = item.get('authorships') or [], (item.get('doi') or '').lower().replace('https://doi.org/', '')
    name = (people[0].get('author') or {}).get('display_name') or '' if people else ''
    return {'title': item.get('display_name') or '', 'first': name.split()[-1] if name else '', 'years': {str(item['publication_year'])} if item.get('publication_year') else set(), 'doi': doi,
            'url': item.get('doi') or item.get('id') or '', 'retracted': bool(item.get('is_retracted')), 'source': 'OpenAlex', 'id': (item.get('id') or '').rsplit('/', 1)[-1],
            'cites': [w.rsplit('/', 1)[-1] for w in item.get('referenced_works') or []], 'cited': item.get('cited_by_count') or 0}


def arxiv_records(ids):
    """{arXiv number: record}; one request serves the whole list."""
    if not ids:
        return {}
    body = fetch(ARXIV + '?' + urllib.parse.urlencode({'id_list': ','.join(ids), 'max_results': len(ids)})) or b''
    atom, out = '{http://www.w3.org/2005/Atom}', {}
    try:
        entries = ElementTree.fromstring(body).iter(atom + 'entry')
    except ElementTree.ParseError as e:
        raise Unavailable('arXiv sent no readable answer') from e
    for e in entries:
        number = re.search(r'(\d{4}\.\d{4,5})', e.findtext(atom + 'id') or '')
        name = e.findtext(f'{atom}author/{atom}name') or ''
        if number:
            out[number[1]] = {'title': re.sub(r'\s+', ' ', e.findtext(atom + 'title') or ''), 'first': name.split()[-1] if name else '', 'years': {(e.findtext(atom + d) or '')[:4] for d in ('published', 'updated')} - {''},
                              'doi': '', 'url': f'https://arxiv.org/abs/{number[1]}', 'retracted': False, 'source': 'arXiv'}
    return out


# ---------------------------------------------------------------- check
def by_openalex(text, title):
    words = re.sub(r'[^\w\s-]', ' ', title or text)[:200]
    return best_match([from_openalex(x) for x in ask(OPENALEX, search=words, per_page=5).get('results') or []], text, title)


def by_crossref(text, title):
    items = ask(CROSSREF, **{'query.bibliographic': f'{title} {text}'[:300], 'rows': 3}).get('message', {}).get('items') or []
    return best_match([from_crossref(x) for x in items], text, title)


def search_title(text, title, quick):
    """The record found by title; Unavailable only when a silent database could have known it."""
    silent = None
    for search in (by_openalex, by_crossref) if quick else (by_crossref,):
        try:
            record = search(text, title)
        except Unavailable as e:
            silent = e
            continue
        if record:
            return record
    if silent:
        raise silent
    return None


def look_up(text, title, arxiv, quick=True):
    """(record or None, problems) of one reference."""
    problems, number, doi = [], ARXIV_ID.search(text), DOI.search(text)
    if number and arxiv is not None:
        record = arxiv.get(number[1])
        if record and same_work(record, text):
            return record, problems
        problems.append(f'arXiv {number[1]} ' + (f'has another title: "{clean(record["title"])}"' if record else 'was not found at arXiv'))
    if doi and not doi[0].lower().startswith('10.48550/'):
        item = ask(CROSSREF, '/' + urllib.parse.quote(doi[0], safe=''))
        record = from_crossref(item['message']) if item else None
        if record and same_work(record, text):
            return record, problems
        problems.append(f'DOI {clean(doi[0])} ' + (f'has another title: "{clean(record["title"])}"' if record else 'was not found at Crossref (some publishers register elsewhere)'))
    return search_title(text, title, quick), problems


def years_apart(years, record):
    return min((abs(int(a) - int(b)) for a in years for b in record['years']), default=0)


def compare(ref, text, record):
    """What differs between a reference and the record of the same work."""
    out, years = [], reference_years(ref, text)
    known = ' or '.join(sorted(record['years']))
    if record['retracted']:
        out.append(f'RETRACTED according to {record["source"]}: read the notice before you cite it')
    if not years:
        out.append(f'no year here, {known or "none"} at {record["source"]}')
    elif known and years_apart(years, record) > 1:
        out.append(f'year {", ".join(sorted(years))} here, {known} at {record["source"]} (a preprint or another edition may explain it)')
    if record['first'] and letters(record['first']) not in letters(text):
        out.append(f'first author at {record["source"]} is {clean(record["first"])}, who is not named here')
    return out


def check(refs):
    """[{ref, text, record, problems, state}]; state: found, not found or not checked."""
    texts = [reference_text(r) for r in refs]
    try:
        arxiv = arxiv_records(sorted({m[1] for t in texts for m in [ARXIV_ID.search(t)] if m}))
    except Unavailable as e:
        arxiv = None
        print(f'NOTE: {e}; the arXiv numbers were not checked')
    out, seen = [], {}
    for k, (ref, text) in enumerate(zip(refs, texts), 1):
        try:
            record, problems = look_up(text, title_of(ref, text), arxiv, k <= QUICK)
            state = 'found' if record else 'not found'
        except Unavailable as e:
            record, problems, state = None, [str(e)], 'not checked'
        if record:
            problems = problems + compare(ref, text, record)
            twin = seen.setdefault(letters(record['title']), ref)
            if twin is not ref:
                problems.append(f'the same work as reference {twin.get("n")}')
        out.append({'ref': ref, 'text': text, 'record': record, 'problems': problems, 'state': state})
        if k % 10 == 0 or k == len(refs):
            print(f'checked {k} of {len(refs)}', flush=True)
    return out


# ---------------------------------------------------------------- suggest
def paper_words(paper):
    """(title, keywords) of the paper."""
    of = lambda role: ' '.join(plain(b.get('inl') or []) for b in paper['front'] if b.get('role') == role)
    return re.sub(r'\s+', ' ', of('title')).strip(), [w for w in (x.strip(' .') for x in re.split(r'[;,·•]|\s\|\s', of('keywords'))) if w]


def searches(title, keywords, words):
    """What is typed into the search field of OpenAlex."""
    if words:
        return [w.strip() for w in words.split(';') if w.strip()]
    main = [w for w in re.findall(r'[\w-]+', title) if w.lower() not in COMMON]
    return [s for s in (' '.join(main[:8]), ' '.join(f'"{k}"' for k in keywords[:2])) if s]


def chunks(items):
    return [items[k:k + BATCH] for k in range(0, len(items), BATCH)]


def co_cited(checked):
    """Works that several references of the paper cite: [(record, how many)]"""
    dois = sorted({c['record']['doi'] for c in checked if c['record'] and c['record']['doi'] and not re.search(r'[,|]', c['record']['doi'])})
    known = [from_openalex(x) for part in chunks(dois) for x in ask(OPENALEX, filter='doi:' + '|'.join(part), per_page=BATCH, select='id,doi,display_name,referenced_works').get('results') or []]
    votes = Counter(w for r in known for w in set(r['cites']))
    for r in known:
        votes.pop(r['id'], None)
    best = [w for w, n in votes.most_common(3 * SUGGESTIONS) if n >= SHARED]
    found = [from_openalex(x) for part in chunks(best) for x in ask(OPENALEX, filter='openalex:' + '|'.join(part), per_page=BATCH).get('results') or []]
    return sorted(((r, votes[r['id']]) for r in found), key=lambda x: -x[1])


def place(paper, title):
    """Heading of the section that talks most about the words of this title."""
    wanted, best, head, texts = {w for w in re.findall(r'[a-z]{4,}', title.lower()) if w not in COMMON}, (0, None), None, {}
    for b in paper['blocks']:
        if b['type'] == 'heading':
            head = (f"{b['num']} " if b.get('num') else '') + plain(b['inl'])
        elif b['type'] == 'para' and head:
            texts[head] = texts.get(head, '') + ' ' + plain(b['inl']).lower()
    for head, text in texts.items():
        words = Counter(re.findall(r'[a-z]{4,}', text))
        score = sum(min(words[w], 3) for w in wanted)
        if score > best[0] and sum(w in words for w in wanted) >= min(2, len(wanted)):
            best = (score, head)
    return best[1]


def suggest(paper, checked, words):
    """[(why, [(record, detail)])]; works that the paper cites already are left out."""
    title, keywords = paper_words(paper)
    own, used = letters(title) + ' ' + ' '.join(letters(c['text']) for c in checked), set()

    def fresh(records):
        out = []
        for record, detail in records:
            name = letters(record['title'])
            if name and name not in own and name not in used and not record['retracted'] and len(out) < SUGGESTIONS:
                used.add(name)
                out.append((record, detail))
        return out

    shared = fresh((r, f'cited by {n} of your references') for r, n in co_cited(checked))
    found = [from_openalex(x) for q in searches(title, keywords, words) for x in ask(OPENALEX, search=q, per_page=SUGGESTIONS).get('results') or []]
    return [('Cited by several of your references, but not by you', shared), ('Found with the words of your paper', fresh((r, f'cited {r["cited"]} times') for r in found))]


# ---------------------------------------------------------------- report
def line_of(c):
    return f'[{c["ref"].get("n")}] {clean(c["text"])[:160]}'


def check_lines(checked):
    doubtful = [c for c in checked if c['problems'] and c['state'] != 'not checked']
    lines = ['', '## Look at these references', '']
    for c in doubtful:
        lines += [f'- {line_of(c)}', *(f'  - {p}' for p in c['problems']), *([f'  - record: {c["record"]["url"]}'] if c['record'] else [])]
    lines += [] if doubtful else ['None of the references that were found differs in year, DOI or first author.']
    for state, meaning in (('not found', 'These databases do not know them. Books, web pages and some conferences are often missing, so this is no proof of a mistake.'), ('not checked', 'A database did not answer. Run the check again later.')):
        some = [c for c in checked if c['state'] == state]
        if some:
            lines += ['', f'## {state.capitalize()} ({len(some)})', '', meaning, '', *(f'- {line_of(c)}' + (f' - {c["problems"][0]}' if state == 'not checked' else '') for c in some)]
    near = [c for c in checked if c['record'] and years_apart(reference_years(c['ref'], c['text']), c['record']) == 1]
    if near:
        lines += ['', f'## Year differs by one ({len(near)})', '', 'Nearly always the preprint or online version against the printed one. Take the year of the version you read.', '',
                  '; '.join(f'[{c["ref"].get("n")}] {"/".join(sorted(reference_years(c["ref"], c["text"])))} here, {"/".join(sorted(c["record"]["years"]))} there' for c in near)]
    no_doi = [c for c in checked if c['record'] and c['record']['doi'] and not DOI.search(c['text'])]
    if no_doi:
        lines += ['', f'## DOIs you could add ({len(no_doi)})', '', 'Only if the journal asks for them.', '', *(f'- [{c["ref"].get("n")}] {c["record"]["url"]}' for c in no_doi)]
    return lines


def suggestion_lines(paper, suggested):
    lines = []
    for why, records in suggested:
        lines += ['', f'## {why} ({len(records)})', '']
        for r, detail in records:
            where = place(paper, r['title'])
            lines.append(f'- **{clean(r["title"])}** ({clean(r["first"])}, {"/".join(sorted(r["years"])) or "no year"}), {detail}. {r["url"]}' + (f' - may fit in "{clean(where)}"' if where else ''))
        lines += [] if records else ['Nothing new was found.']
    return lines


def report(paper, checked, suggested, notes):
    count = Counter(c['state'] for c in checked)
    return '\n'.join([HEADER, '', 'Nothing in your paper was changed. Read a work before you cite it. Titles and names below come from public databases.', '',
                      f'{len(checked)} references: {count["found"]} found, {count["not found"]} not found, {count["not checked"]} not checked.',
                      *(f'- NOT DONE: {n}' for n in notes), *check_lines(checked), *suggestion_lines(paper, suggested)]) + '\n'


def announce(paper, check_only, words):
    """Say exactly what would leave the computer."""
    print(f'Would be sent to api.crossref.org, api.openalex.org and export.arxiv.org:\n- the text, DOI or arXiv number of {len(paper["refs"])} references')
    if not check_only:
        print(*(f'- these search words (api.openalex.org): {q}' for q in searches(*paper_words(paper), words)), sep='\n')
    print('No other text of the paper, none of its authors and no file is sent.\nNothing was sent yet. Ask the author, then run it again with --send. --check-only sends no search words; --words "..." replaces them.')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('paper')
    ap.add_argument('-o', '--out')
    ap.add_argument('--send', action='store_true', help='the author agreed: ask the databases')
    ap.add_argument('--check-only', action='store_true', help='check the references, suggest nothing')
    ap.add_argument('--words', help='search words in place of title and keywords, separated by ;')
    a = ap.parse_args()
    paper, out = load_json(a.paper), Path(a.out) if a.out else Path(a.paper).with_name('suggested-references.md')
    if out.exists() and not out.read_text(encoding='utf-8', errors='replace').startswith(HEADER):
        raise SystemExit(f'{out} exists and is not a report of this script: choose another name')
    if not a.send:
        announce(paper, a.check_only, a.words)
        return
    checked, suggested, notes = check(paper['refs']), [], []
    if not a.check_only:
        try:
            suggested = suggest(paper, checked, a.words)
        except Unavailable as e:
            notes.append(f'no suggestions, {e}')
    out.write_text(report(paper, checked, suggested, notes), encoding='utf-8', newline='\n')
    print(*(f'NOT DONE: {n}' for n in notes), f'report: {out}', sep='\n')
    sys.exit(1 if notes or any(c['state'] == 'not checked' for c in checked) else 0)


if __name__ == '__main__':
    main()
