"""References: draft .bib entries from typed references, read .bib/.bbl files, link citations, print references for Word."""
import re

from common import ascii_fold, merge_runs, number_of, plain, text_run, to_roman, walk_inlines

MONTHS = 'Jan. Feb. Mar. Apr. May Jun. Jul. Aug. Sep. Oct. Nov. Dec.'.split()
CAP = '[A-ZÀ-ÖØ-ÞĀ-Ž]'  # initials such as Ö. and É. too
STOP = set('a an the on how from who to can what when is in of for and with by at as are do does'.split())
YEAR = re.compile(r'(?<![\d./:-])(1[89]\d\d|20\d\d)([a-z]?)(?![\d/]|\.\d)')
CSL_TYPES = {'article-journal': 'article', 'paper-conference': 'inproceedings', 'chapter': 'incollection', 'book': 'book', 'thesis': 'phdthesis', 'report': 'techreport'}


# ---------------------------------------------------------------- typed reference -> draft entry
def reference_year(raw):
    clean = re.sub(r'doi:?\s*\S+|https?://\S+|arXiv:\s*\S+|(?:accessed|retrieved|last visited)\b.*', ' ', raw, flags=re.I)
    found = YEAR.findall(clean)
    in_parens = re.search(r'\(((?:19|20)\d\d)[a-z]?\b', clean)
    return in_parens[1] if in_parens else found[-1][0] if found else ''


def split_authors(raw):
    """Author part of a typed reference, as (list of 'Last, First' or 'First Last', et_al)."""
    quoted = re.split(r',?\s*["“]', raw, maxsplit=1)
    if len(quoted) == 2 and len(quoted[0]) < 600:
        part = quoted[0]
    else:
        part = re.split(r'\.?\s*\(\d{4}[a-z]?[^)]*\)|(?<=[a-z]{2})\.\s|\.\s(?=(?:19|20)\d\d)', raw, maxsplit=1)[0]
    et_al = bool(re.search(r'\bet al', part))
    part = re.sub(r',?\s*\bet al\.?', '', part[:3000]).strip(' ,.')
    if ',' in part:
        part = re.sub(rf'(\b{CAP})$', r'\1.', part)  # the last initial lost its point when the end was trimmed
    initials_first = re.match(rf'(?:{CAP}[a-z]?\.[\s-]?)+\s*[^\W\d_]', part)
    if not initials_first and re.search(rf"[^\W\d_][\w'’-]+,\s*(?:{CAP}\.[\s-]?)+", part):
        names = re.findall(rf"((?:[a-z]{{1,8}} ){{0,4}}[^\W\d_][\w'’ -]{{0,60}}?),\s*((?:{CAP}\.[\s-]?){{1,6}})", part)
        return [f'{last.strip()}, {first.strip()}' for last, first in names], et_al
    names = [n.strip() for n in re.split(r',\s*(?:and|&)\s+|\s+(?:and|&)\s+|,\s*', part) if n.strip()]
    return names, et_al


def surname(name):
    if ',' in name:
        return name.split(',')[0].strip()
    bare = re.sub(rf'^(?:{CAP}[a-z]?\.[\s-]*)+', '', name).strip()
    words = (bare or name).split()
    if bare != name.strip() or not words:
        return bare or name
    k = next((i for i, w in enumerate(words) if w in ('van', 'von', 'de', 'der', 'del', 'di', 'da', 'le', 'la', 'el', 'al')), len(words) - 1)
    return ' '.join(words[k:])


def make_key(names, year, title, used):
    word = next((w for w in re.findall(r'[a-z]+', ascii_fold(title).lower()) if w not in STOP), '')
    first = surname(names[0]) if names and not bib_name(names[0]).startswith('{') else names[0].split()[0] if names else 'anon'
    base = re.sub(r'[^a-z]', '', ascii_fold(first).lower()) + (year or 'nd') + word
    key, k = base, 1
    while key in used:
        k += 1
        key = f'{base}{k}'
    return key


def reference_title(raw):
    quoted = re.search(r'["“](.+?)[,.]?["”]', raw)
    if quoted:
        return quoted[1].rstrip(',.')
    after = re.search(r'\(\d{4}[a-z]?[^)]*\)[.,:]?\s*(.+?[a-z)\]?!](?<!\bNo)(?<!\bVol)(?<!\bvs)(?<!\bSt)(?<!\bDr))[.?!]\s', raw + ' ')
    found = after[1] if after else ''
    kind = re.match(r'(.+?)\s*[\[(][^\[\]()]*(?:thesis|dissertation)[^\[\]()]*[\])]$', found, re.I)  # 'Lamps [Doctoral dissertation, Moor University]'
    return kind[1] if kind else found


THESIS = r"(?:\b(?:Ph\.?\s?D\.?|M\.?\s?Sc?\.?|M\.?\s?A\.?|M\.?\s?Eng\.?|M\.?\s?Phil\.?|D\.?\s?Phil\.?|Master(?:['’]?s)?|Doctoral|Diploma)\s+)?(?:thesis|dissertation)\b"
ACCESSED = r'[\s,.;(\[]*\b(?:accessed|retrieved|last (?:visited|accessed))\b.*'
EDITION = r'\(?\b(\d+(?:st|nd|rd|th)|revised|rev\.)\s+ed(?:ition|n)?\b\.?\)?'


def starts_with_title(raw, names, first):
    """A standard or web page without an author begins with its title."""
    if first and raw.lstrip(' "“').startswith(first) and len(first) > 12 and ' ' in first:
        return first.strip(' ,.')
    lead = names[0] if names else ''
    if re.search(r'[^\W\d_]{3,}.* (?:of|for|in|on|to|with|a|an) ', lead) and not bib_name(lead).startswith('{') and ',' not in lead:
        return lead
    return None


def entry_type(raw):
    low = raw.lower()
    if re.search(r'\bin:?\s+(?:proc|\w+ (?:conf|symp|work)|advances)|proceedings|\bproc\.|conference|symposium', low):
        return 'inproceedings'
    thesis = re.search(THESIS, raw, re.I)
    if thesis:
        return 'mastersthesis' if re.match(r'\W*m', thesis[0], re.I) else 'phdthesis'
    if re.search(r'\breport no\b|technical report|working paper', low):
        return 'techreport'
    return 'article' if re.search(r'\bvol\.|\bno\.|\bj\.|journal|trans\.|\d+\s*\(\d+\)', low) else 'misc'


def bib_name(name):
    """'R. Vale Torrin' -> 'Vale Torrin, R.' and '{Some University}', so BibTeX cannot split the name wrongly."""
    m = re.match(r'((?:[^\W\d_][a-z]?\.[\s-]*)+)(\S.*)', name)
    if ',' in name or not m:
        group = re.search(r'\b(universit|institut|organi[sz]ation|association|committee|ministry|department|center|centre|group|consortium|team|council|society|foundation|agency|guild|union|board|office|bureau|authority|museum|college|laborator|network|federation|league|inc|ltd|google|openai|microsoft|meta)', name, re.I)
        return '{%s}' % name if ',' not in name and (group or len(name.split()) > 4) else name
    return f'{m[2].strip()}, {m[1].strip()}'


def leftovers(raw, title, taken):
    """What a typed reference says after its title that no other field holds: publisher, place, month, notes."""
    rest = raw[raw.find(title) + len(title):] if title and title in raw else ''
    for value in sorted(filter(None, taken), key=len, reverse=True):
        rest = rest.replace(value, '\0', 1)
    for label in (r'\[Online\]\.?', r'Available( at)?:', r'(?:https?://)?(?:dx\.)?doi(?:\.org/|:)', r'arXiv:', r'https?://', r'\bart(?:icle)?\.? ?no\.?', r'\b(?:vol|no|pp?)\.', r'\bin:?\s(?=\0)'):
        rest = re.sub(label, '\0', rest, flags=re.I)
    parts = [re.sub(r'^\W+|[\s,;:.("“”\[]+$', '', p) for p in rest.split('\0')]
    parts = [p for p in parts if re.search(r'[^\W\d_]{2,}', p)]
    out = {}
    for p in parts:
        maker = re.fullmatch(r'(.+?):\s*(.+)', p)
        month = re.fullmatch(r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?(\s\d+([-–]\d+)?)?', p)
        if maker and not re.match(r'(accessed|retrieved|available|last)', p, re.I):
            out.update(address=maker[1], publisher=maker[2])
        elif month:
            out['month'] = p
        else:
            out['note'] = out['note'] + ', ' + p if 'note' in out else p
    return out


def draft_entry(n, inl, used):
    raw = re.sub(r'\s+', ' ', plain(inl)).strip()
    first = next((r['s'].strip() for r in inl if r['t'] == 'text' and r.get('i') and len(r['s'].strip(' ,.')) > 2 and 'et al' not in r['s']), None)
    lead = raw[:raw.find(first)] if first and first in raw else ''
    if not re.search(r'["“]|\(?\b(?:19|20)\d\d', lead) and 3 < len(lead) < 400 and not re.search(r'[a-z]{3}\.\s', lead):  # a book: authors, then the title in italics
        names, et_al = split_authors(lead.rstrip(' ,') + ' (2000) x')
    else:
        names, et_al = split_authors(raw)
    title, year = reference_title(raw), reference_year(raw)
    alone = None if re.search(r'["“]|\((?:19|20)\d\d', raw) else starts_with_title(raw, names, first)
    if alone:
        names, et_al, title = [], False, alone
    editors = bool(names) and any(re.fullmatch(r'\(?Eds?\.?\)?', x) for x in names)
    names = [x for x in names if re.search(r'[^\W\d_]', x) and not re.fullmatch(r'\(?Eds?\.?\)?', x)]
    fields = {'author': ' and '.join(map(bib_name, names)) + (' and others' if et_al else ''), 'title': title, 'year': year}
    if editors:
        fields = {'editor': fields.pop('author'), **fields}
    edition = re.search(EDITION, raw, re.I)
    italic = [r['s'].strip(' ,.') for r in inl if r['t'] == 'text' and r.get('i') and len(r['s'].strip(' ,.')) > 2 and r['s'].strip(' ,.') != 'et al']
    kind, found = entry_type(raw), []
    if italic and not (title and (italic[0].lower().startswith(title.lower()) or title.lower().startswith(italic[0].lower()))):  # else it is the title itself: a book
        point = '.' if title and re.search(re.escape(italic[0]) + r'\.\s*,', raw) else ''  # J. Invented Hortic., vol. 3
        fields['title' if not title else 'booktitle' if kind == 'inproceedings' else 'journal'] = italic[0] + point
    for name, pat in (('volume', r'\bvol\.?\s*(\d\w*|[A-Z]\d+)'), ('eid', r'\bart(?:icle)?\.? ?no\.?\s*(\w+)'), ('number', r'(?<!art\. )(?<!article )\bno\.?\s*(\d\w*)'), ('pages', r'\bpp?\.?\s*(\w?\d+\s*[-–—]+\s*\w?\d+)'),
                      ('doi', r'(?:doi:?\s*|doi\.org/)(10\.\S+?)[.,;]?(?=\s|$)'), ('eprint', r'arXiv:\s*(\d{4}\.\d{4,5})'), ('url', r'(https?://\S+?)[.,;]?(?=\s|$)')):
        m = re.search(pat, raw, re.I)
        if m:
            fields[name] = re.sub(r'\s*[-–—]+\s*', '--', m[1]) if name == 'pages' else m[1]
            found.append(m[1])
    apa = re.search(r'(?P<where>[^.?!\d]{3,250}?(?:\d{1,4}[^.?!\d]{1,80}?)?),?\s*(?P<volume>\d{1,6})\s*(?:\((?P<number>[\w–-]+)\))?\s*[,:]\s*(?P<pages>[A-Za-z]?\d{1,8}(?:\s*[-–]+\s*[A-Za-z]?\d{1,8})?)\s*(?:\.|$)', re.sub(ACCESSED, '', raw[raw.find(title) + len(title) + 1:], flags=re.I)) if title and 'volume' not in fields else None
    if apa and re.search(r'[^\W\d_]{3}', apa['where']) and apa['pages'] != year:
        kind = 'article' if kind == 'misc' else kind
        holder = 'booktitle' if kind == 'inproceedings' else 'journal'
        fields[holder] = re.sub(r'^\W*(?:In:?\s+)?', '', apa['where'])
        fields.update({k: re.sub(r'\s*[-–]+\s*', '--', apa[k]) for k in ('volume', 'number', 'pages') if apa[k]})
        found.append(apa[0].strip(' ."”'))
    thesis = re.search(THESIS, raw, re.I) if kind in ('phdthesis', 'mastersthesis') else None
    fields.update(leftovers(raw, title or fields['title'], [*found, *italic[:1], year, *([thesis[0]] if thesis else []), *([edition[0]] if edition else [])]))
    small = str.maketrans('0123456789+-−–', '₀₁₂₃₄₅₆₇₈₉₊₋₋₋'), str.maketrans('0123456789+-−–', '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁻')
    signs = re.sub(r'\s+', ' ', ''.join(plain([{**r, 's': r['s'].translate(small[bool(r.get('sup'))])}]) if r.get('sub') or r.get('sup') else plain([r]) for r in inl)).strip()
    if fields['title'] and fields['title'] in raw and len(signs) == len(raw):  # H2 with a lowered 2 stays so
        fields['title'] = signs[raw.find(fields['title']):][:len(fields['title'])]
    if edition:
        fields['edition'] = edition[1]
    if thesis:  # the kind of thesis is printed as typed, not twice
        fields['type'] = thesis[0].strip()
        school = [x for x in (fields.pop('publisher', ''), fields.pop('address', ''), re.sub(r'^[\W_]+|[\s(\[]+$', '', fields.pop('note', ''))) if x]
        fields['school'] = ', '.join(school)
    numbered = re.search(r'\s*\(((?:Technical |Tech\. )?(?:Report|Rep\.)(?: No\.)?)\s*' + re.escape(fields.get('number', '-')) + r'\)$', fields['title'] or '', re.I)
    if kind == 'techreport' and numbered:  # 'Guide (Report No. 12)': the style prints both words again
        fields['title'], fields['type'] = fields['title'][:numbered.start()], numbered[1]
    if kind == 'inproceedings' and re.fullmatch(r'[^\W\d_a-z][^\W\d_]+(?:[ ,]+[^\W\d_a-z][\w.]*)*', fields.get('note', '')):
        fields['address'] = fields.pop('note')
    if fields.get('publisher') and kind == 'misc':
        kind = 'book'
    if 'eprint' in fields:
        fields['archiveprefix'] = 'arXiv'
    if 'doi' in fields and 'doi.org' in fields.get('url', ''):
        fields.pop('url')
    return {'n': n, 'key': make_key(names, year, title or fields['title'] or raw, used), 'type': kind, 'raw': raw, 'fields': {k: v for k, v in fields.items() if v}, 'names': [x if bib_name(x).startswith('{') else surname(x) for x in names], 'et_al': et_al, 'suffix': (re.search(r'\b(?:19|20)\d\d([a-z])\b', raw) or ['', ''])[1], 'inl': inl}


def csl_entry(item):
    person = lambda a: f"{a.get('family', '')}, {a.get('given', '')}".strip(', ') if a.get('family') else a.get('literal', '')
    date = (item.get('issued') or {}).get('date-parts') or [['']]
    pairs = {'author': ' and '.join(map(person, item.get('author', []))), 'editor': ' and '.join(map(person, item.get('editor', []))), 'title': item.get('title'),
             'year': str(date[0][0]), 'volume': item.get('volume'), 'number': item.get('issue'), 'pages': str(item.get('page') or '').replace('-', '--').replace('–', '--'),
             'doi': item.get('DOI'), 'url': item.get('URL'), 'publisher': item.get('publisher')}
    kind = CSL_TYPES.get(item.get('type'), 'misc')
    pairs['journal' if kind in ('article', 'misc') else 'booktitle'] = item.get('container-title')
    return kind, {k: str(v) for k, v in pairs.items() if v}


def build_refs(doc):
    """Turn the typed reference list into draft entries, using reference-manager data when Word has it."""
    out, used = [], set()
    csl = {re.sub(r'\W', '', (c.get('title') or '').lower()): c for c in doc.get('csl', []) if c.get('title')}
    for r in doc['refs']:
        entry = draft_entry(r['n'], r['inl'], used)
        flat = re.sub(r'\W', '', entry['raw'].lower())
        hit = next((c for t, c in csl.items() if len(t) > 12 and t in flat), None)
        if hit:
            kind, fields = csl_entry(hit)
            entry = {**entry, 'type': kind, 'fields': fields, 'source': 'reference manager'}
        used.add(entry['key'])
        out.append(entry)
    return out


# ---------------------------------------------------------------- link typed citations and cross-references
BEFORE = r'(?:see also|see|e\.g\.,?|i\.e\.,?|cf\.|for example,?)'
AFTER = r'(?i:(?:pp?|chap|ch|sect?|figs?|tab|eqs?|vol|art|app|thm|def|alg)\.|(?:pages?|chapters?|sections?|figures?|tables?|equations?|parts?|appendix|appendices|theorem|lemma|definition|algorithm)\b)[^\[\]();]{0,80}'  # a note such as 'p. 12' or 'Appendix B'
NUMBERS = r'\d+(?:\s*[,;–—-]\s*\d+)*'
ONE_CITE = rf'\[(?:{BEFORE}\s+)?{NUMBERS}(?:,\s*{AFTER})?\]'
NUM_CITE = re.compile(rf'{ONE_CITE}(?:\s*(?:,|;|–|—|-|and)?\s*{ONE_CITE})*')
NOTED = re.compile(rf'\[({BEFORE}(?=\s))?\s*({NUMBERS})(?:,\s*({AFTER}))?\]')


def cite_numbers(s):
    s = re.sub(r'\]\s*[–—-]\s*\[', '-', s)
    out = []
    for a, b in re.findall(r'(\d+)(?:\s*[–—-]\s*(\d+))?', s):
        if not 0 <= int(b or a) - int(a) < 60:
            return []  # [14-2], [2020-01]: no range of references
        out += range(int(a), int(b or a) + 1)
    return out


def author_forms(entry):
    n = [re.escape(x) for x in entry['names']]
    if not n:
        return None
    if entry['et_al'] or len(n) > 2:
        return n[0] + r"(?: et al\.?|,? and colleagues)"
    return n[0] + r'(?: and | & )' + n[1] if len(n) == 2 else n[0]


def split_by(pattern, run, build):
    """Split one text run around matches; build(match) returns an inline or None to leave the text alone."""
    out, last = [], 0
    for m in pattern.finditer(run['s']):
        new = build(m)
        if new:
            out += [{**run, 's': run['s'][last:m.start()]}, *({**run, **x} if x['t'] == 'text' else x for x in (new if isinstance(new, list) else [new]))]
            last = m.end()
    return merge_runs(out + [{**run, 's': run['s'][last:]}])


def link_numeric(run, by_n):
    def build(m):
        parts = list(NOTED.finditer(m[0]))
        pre, post = (parts[0][1] or '', parts[0][3] or '') if len(parts) == 1 else ('', '')
        ns = cite_numbers(re.sub(NOTED, lambda x: f'[{x[2]}]', m[0]))
        if not ns or not all(n in by_n for n in ns) or len(parts) > 1 and any(x[1] or x[3] for x in parts):
            single = re.compile(r'\[[^\]]*\]')
            if len(parts) < 2:
                return None
            return split_by(single, {**run, 's': m[0]}, lambda x: link_numeric({**run, 's': x[0]}, by_n))  # one wrong bracket must not hide the others
        before = run['s'][:m.start()]
        form = author_forms(by_n[ns[0]]) if len(ns) == 1 else None
        named = form and re.search('(?:' + form + r')\s*$', before)
        return {'t': 'cite', 'keys': [by_n[n]['key'] for n in ns], 'mode': 'named' if named else 'paren', 'raw': m[0], 'pre': pre, 'post': post}
    return split_by(NUM_CITE, run, build)


def link_author_year(run, refs):
    index = [(re.compile('^(?:' + author_forms(r).replace(' & ', ' and ') + r')$'), r) for r in refs if author_forms(r)]

    def find(names, year):
        hits = [r for form, r in index if r['fields'].get('year', '')[:4] == year[:4] and form.search(names.strip(' ,;(').replace(' & ', ' and '))]
        exact = [r for r in hits if r.get('suffix', '') == year[4:]]
        return exact[0]['key'] if len(exact) == 1 else hits[0]['key'] if len(hits) == 1 and not year[4:] else None  # unsure: leave the text as typed

    def build(m):
        if m[1]:
            cites = []
            for part in m[1].split(';'):
                q = re.match(r'\s*((?:see also|see|e\.g\.,?|cf\.|for example,?)\s)?(.*?),?\s*((?:19|20)\d\d[a-z]?(?:,\s*(?:19|20)\d\d[a-z]?)*)(?:,\s*(' + AFTER + r'))?\s*$', part)
                keys = [find(q[2], y) for y in re.findall(r'\d{4}[a-z]?', q[3])] if q else [None]
                if not all(keys):
                    return None
                pre, post = (q[1] or '').strip(), q[4] or ''
                if cites and not pre and not cites[-1]['post']:  # one bracket holds all of them
                    cites[-1] = {**cites[-1], 'keys': cites[-1]['keys'] + keys, 'post': post}
                else:  # LaTeX allows one note for a bracket: 'see A, p. 4; B' becomes two brackets
                    cites.append({'t': 'cite', 'keys': keys, 'mode': 'paren', 'raw': m[0], 'pre': pre, 'post': post, **({'joined': True} if cites else {})})
            return [x for k, c in enumerate(cites) for x in ([text_run(' ')] if k else []) + [c]]
        keys = [find(re.sub(r"['’]s$", '', m[2]), y) for y in re.findall(r'\d{4}[a-z]?', m[4])]
        return [text_run(m[2] + m[3]), {'t': 'cite', 'keys': keys, 'mode': 'named', 'raw': f'({m[4]})', 'pre': '', 'post': m[5] or ''}] if all(keys) else None  # the typed names stay as they are
    name = r"(?<!\w)[^\W\d_][\w'’-]+"
    pattern = re.compile(r'\(([^()]{0,400}?(?:19|20)\d\d[a-z]?(?:,\s*' + AFTER + r')?)\)|(' + name + r'(?:(?: and | & )' + name + r'| et al\.?)?)(\s*)\(((?:19|20)\d\d[a-z]?(?:,\s*(?:19|20)\d\d[a-z]?)*)(?:,\s*(' + AFTER + r'))?\)')
    return split_by(pattern, run, build)


def section_numbers(blocks):
    """Map every way of writing a section number ('2.1', 'II-A', 'V') to its label. Uses the order of the headings."""
    out, count = {}, [0] * 9
    for b in blocks:
        if b['type'] != 'heading' or not b.get('label'):
            continue
        k = b['level'] - 1
        unnumbered = b['level'] == 1 and re.match(r'(acknowledg|references|funding|data avail|conflict|author contrib)', plain(b['inl']), re.I)
        if unnumbered or b.get('starred'):
            continue
        appendix = re.match(r'Appendix ([A-Z])$', b.get('num') or '')
        if appendix:  # letters of their own, the sections do not count on
            out.setdefault(appendix[1], b['label'])
            continue
        count[k] += 1
        count[k + 1:] = [0] * (8 - k)
        ieee = [to_roman(count[0]) if count[0] else '', chr(64 + count[1]) if count[1] else '', str(count[2]) if count[2] else '']
        for form in {'.'.join(map(str, count[:k + 1])), '-'.join(x for x in ieee[:k + 1] if x), b.get('num') if k == 0 else None}:
            if form:
                out.setdefault(form, b['label'])
    return out


def link_crossrefs(run, targets):
    words = {'fig': 'figure', 'tab': 'table', 'sec': 'section', 'eq': 'equation', 'app': 'section', '§': 'section'}
    num = r'(?:\d+(?:\.\d+)*(?![A-Za-z]{2})|[A-Z]\.?\d+(?![A-Za-z])|[IVXLC]+(?:-[A-Z](?:-?\d)?)?(?![A-Za-z])|[A-Z](?![A-Za-z]))'
    pattern = re.compile(r'\b((?i:Figures?|Figs?\.?|Tables?|Tab\.|Sections?|Secs?\.|Equations?|Eqs?\.|Appendix)|§)([\s\u00a0]*)(\(?)(' + num + r')(\)?)')
    out, last, s, kind = [], 0, run['s'], None
    joined = re.compile(r'(\s*(?:,|and|&|to|–|-|,\s*and)\s*)(\(?)(' + num + r')(\)?)(?![\w%.]*\w)')
    pos = 0
    while True:
        m = pattern.search(s, pos)
        if not m:
            break
        kind = words[re.match(r'fig|tab|sec|eq|app|§', m[1], re.I)[0].lower()]
        label = targets[kind].get(m[4]) or targets[kind].get(m[4].upper())
        close = m[5] if m[3] else ''
        end = m.end(4) + len(close)
        if label:
            out += [{**run, 's': s[last:m.start(3)]}, {'t': 'ref', 'kind': kind, 'label': label, 'raw': m[3] + m[4] + close}]
            last = end
            plural = re.match(r'(figure|table|section|equation|fig|sec|eq)s', m[1], re.I)
            j = joined.match(s, end) if plural else None
            while j and targets[kind].get(j[3]):
                out += [{**run, 's': j[1]}, {'t': 'ref', 'kind': kind, 'label': targets[kind][j[3]], 'raw': j[2] + j[3] + (j[4] if j[2] else '')}]
                last = end = j.end(3) + (len(j[4]) if j[2] else 0)
                j = joined.match(s, end)
        pos = end
    return merge_runs(out + [{**run, 's': s[last:]}])


def collect_targets(blocks):
    targets = {'section': section_numbers(blocks), 'figure': {}, 'table': {}, 'equation': {}}
    seen = {'figure': 0, 'table': 0, 'equation': 0}
    for b in blocks:
        kind = b['type']
        if kind in seen and (b.get('num') or kind != 'equation'):
            seen[kind] += 1
            b['label'] = b.get('label') or f'{kind[:3] if kind != "equation" else "eq"}:{number_of(b["num"]) or b["num"] if b.get("num") else "auto" + str(seen[kind])}'
            if b.get('num'):
                targets[kind][b['num']] = b['label']
                if number_of(b['num']):
                    targets[kind][str(number_of(b['num']))] = b['label']
    return targets


def link_document(doc):
    """Replace typed citations and cross-references by linked ones. Returns (doc, report)."""
    refs = build_refs(doc)
    by_n, targets = {r['n']: r for r in refs}, collect_targets(doc['blocks'])
    numeric = any(NUM_CITE.search(plain(b.get('inl'))) for b in doc['blocks'])

    def process(inl):
        out = []
        for run in inl:
            if run['t'] != 'text':
                out.append({**run, 'inl': process(run['inl'])} if run.get('inl') else run)
                continue
            for part in (link_numeric(run, by_n) if numeric else link_author_year(run, refs)):
                out += link_crossrefs(part, targets) if part['t'] == 'text' else [part]
        return merge_runs(out)
    for owner, key in walk_inlines(doc['front'] + doc['blocks']):
        owner[key] = process(owner[key])
    cited = {k for o, key in walk_inlines(doc['front'] + doc['blocks']) for r in flat(o[key]) if r['t'] == 'cite' for k in r['keys']}
    report = [f"reference [{r['n']}] is never cited: {r['raw'][:80]}" for r in refs if r['key'] not in cited]
    for o, key in walk_inlines(doc['blocks']):
        report += name_mismatches(o[key], refs)
        for at, r in enumerate(o[key]):
            if r['t'] == 'text':
                report += [f'citation not linked: {m} in "...{r["s"][max(0, r["s"].find(m) - 40):][:90]}..."' for m in NUM_CITE.findall(r['s'])]
                report += [f'looks like a citation, not linked: {m} (its number is not updated)' for m in re.findall(r'\[(?:' + BEFORE + r'\s+)?\d+[,;][^\[\]]*[A-Za-z][^\[\]]*\]', r['s']) if refs and numeric and not NUM_CITE.fullmatch(m)]
                report += [f'"{m[0]}" may mean equation {m[1]}, not linked' for m in re.finditer(r'\b(?:see|by|in|from|of|with|using|and) \((\w?\d+)\)', r['s']) if m[1] in targets['equation']]
                if refs and not numeric:
                    report += [f'looks like a citation, not linked: {m}' for m in re.findall(r"(?:[^\W\d_][\w'’.-]*(?: et al\.?)? )?\([^()]{0,200}?\b(?:19|20)\d\d[a-z]?(?:,[^()]{0,40})?\)", r['s'])]
                sup = r['s'].strip()
                before = o[key][at - 1].get('s', '') if at else ''
                if r.get('sup') and re.fullmatch(r'[\d,–-]+', sup) and not re.search(r'(?<!\w)[^\W\d_]$', before):  # not for R²
                    report.append(f'superscript number "{sup}" may be a citation: check')
    return {**doc, 'refs': refs, 'numeric': numeric, 'report': doc['report'] + report}


def name_mismatches(inl, refs):
    """'Orlin et al. [4]' while reference 4 is by somebody else: a likely slip of the author, reported and never changed."""
    out, by_key = [], {r['key']: r for r in refs}
    for a, b in zip(inl, inl[1:]):
        m = re.search(r"([^\W\d_a-z][\w'’-]+)(?: et al\.?| and co-workers| and colleagues| (?:and|&) [^\W\d_a-z][\w'’-]+)\s*$", a.get('s') or '') if a['t'] == 'text' and b['t'] == 'cite' else None
        ref = by_key.get(b['keys'][0]) if m and b['keys'] else None
        if ref and ref.get('names') and m[1].lower() not in ' '.join(ref['names']).lower():
            out.append(f'the text says "{m[0].strip()}" but the reference cited there is by {ref["names"][0]}: ask the author')
    return out


def flat(inl):
    for r in inl or []:
        yield r
        if r.get('inl'):
            yield from flat(r['inl'])


# ---------------------------------------------------------------- .bib reading
def parse_bib(text):
    """Small BibTeX reader: {key: {'type','fields'}}; handles nested braces, quotes, @string and # joins."""
    out, strings, pos = {}, {}, 0
    while True:
        m = re.compile(r'@(\w+)\s*[{(]').search(text, pos)
        if not m:
            return out
        depth, i = 1, m.end()
        close = ')' if text[m.end() - 1] == '(' else '}'
        following = re.compile(r'\n[ \t]*@\w+[ \t]*[{(]').search(text, i)
        limit = following.start() if following else len(text)
        while i < limit and depth:
            depth += {'{': 1, '}': -1}.get(text[i], 0) if text[i - 1] != '\\' else 0
            depth = 0 if close == ')' and text[i] == ')' and depth == 1 else depth
            i += 1
        body, pos, kind = text[m.end():i - 1 if not depth else i], i, m[1].lower()  # an entry that is never closed ends where the next one starts
        if kind in ('comment', 'preamble', 'ieeetranbstctl'):
            continue
        key, rest = ('', body) if kind == 'string' else (body.split(',', 1) + [''])[:2]
        fields = bib_fields(rest, strings)
        if kind == 'string':
            strings.update(fields)
        else:
            out[key.strip()] = {'type': kind, 'fields': fields}


def bib_fields(s, strings):
    out, pos = {}, 0
    name = re.compile(r'\s*,?\s*([^\s=,{}"#%()]+)\s*=\s*')  # also a shorthand such as SUSTAINLP:2023:1
    while True:
        m = name.match(s, pos)
        if not m:
            return out
        pos, value = m.end(), ''
        while pos < len(s):
            if s[pos] in '{"':
                close, start, depth = {'{': '}', '"': '"'}[s[pos]], pos + 1, 0
                pos += 1
                while pos < len(s) and not (s[pos] == close and depth == 0):
                    depth += {'{': 1, '}': -1}.get(s[pos], 0) if s[pos - 1] != '\\' else 0
                    pos += 1
                value += s[start:pos]
                pos += 1
            else:
                w = re.compile(r'[^\s,#]+').match(s, pos)
                if not w:
                    break
                value += strings.get(w[0].lower(), w[0])
                pos = w.end()
            joined = re.compile(r'\s*#\s*').match(s, pos)
            if not joined:
                break
            pos = joined.end()
        out[m[1].lower()] = re.sub(r'\s+', ' ', value).strip()


# ---------------------------------------------------------------- printing references for Word
def person_parts(name):
    if ',' in name:
        bits = [x.strip() for x in name.split(',')]
        return ' '.join(bits[:-1]) if len(bits) > 2 else bits[0], bits[-1]  # 'Smith, Jr., Ann'
    if name.startswith('{') and name.endswith('}'):
        return name.strip('{}'), ''
    last = surname(name)
    return last, name[:len(name) - len(last)].strip()


def initials(first):
    return ' '.join('-'.join(p[0] + '.' for p in w.split('-') if p) for w in first.replace('.', '. ').split())


def authors_text(value, style):
    names = [n.strip() for n in re.split(r'\s+and\s+', value) if n.strip()]
    et_al = names and names[-1].lower() == 'others'
    people = [person_parts(n) for n in (names[:-1] if et_al else names)]
    show = [f'{initials(f)} {l}'.strip() if style == 'ieee' else f'{l}, {initials(f)}'.strip(', ') for l, f in people]
    if et_al:
        return ', '.join(show) + ' et al.'
    joiner = 'and' if style == 'ieee' else r'\&'  # the text is cleaned as LaTeX afterwards
    return show[0] if len(show) == 1 else f' {joiner} '.join(show) if len(show) == 2 and style == 'ieee' else ', '.join(show[:-1]) + f', {joiner} {show[-1]}' if show else ''


def format_reference(entry, style, clean):
    """Inline list for a reference in 'ieee' (numbered) or 'author-year' style. `clean` turns LaTeX field text into plain text."""
    f = {k: clean(v) if k not in ('url', 'doi', 'eprint') else v.replace('\\', '') for k, v in entry['fields'].items()}
    raw_authors = entry['fields'].get('author') or entry['fields'].get('editor', '')
    who, title = clean(authors_text(raw_authors, style)), f.get('title', '')
    editors = clean(authors_text(entry['fields']['editor'], 'ieee')) if f.get('author') and f.get('editor') else ''
    several = ' and ' in entry['fields'].get('editor', '')
    sort = f.get('type') or {'phdthesis': 'PhD thesis', 'mastersthesis': 'Master’s thesis', 'techreport': 'Tech. Rep.'}.get(entry['type'], '')
    where = f.get('journal') or f.get('journaltitle') or f.get('booktitle') or ''
    maker = f.get('publisher') or f.get('school') or f.get('institution') or f.get('howpublished') or f.get('organization') or ''
    year = f.get('year') or f.get('date', '')[:4] or ('' if style == 'ieee' else 'n.d.')
    edition = f.get('edition', '')
    edition = edition + {'1': 'st', '2': 'nd', '3': 'rd'}.get(edition[-1:] if edition[-2:-1] != '1' else '', 'th') if edition.isdigit() else edition
    edition = '' if not edition else edition if re.search(r'\bed', edition) else f'{edition} ed.'
    seen = re.match(r'(\d{4})-(\d\d)-(\d\d)$', f.get('urldate', ''))
    seen = f'Accessed: {MONTHS[int(seen[2]) - 1]} {int(seen[3])}, {seen[1]}' if seen and 0 < int(seen[2]) < 13 else ''
    pages, eid = f.get('pages', '').replace('--', '–'), f.get('eid') or f.get('articleno', '')
    link = f"doi: {f['doi']}" if f.get('doi') else f"arXiv:{f['eprint']}" if f.get('eprint') else f.get('url', '')
    book = entry['type'] in ('book', 'phdthesis', 'mastersthesis')
    i, t = (lambda s: text_run(s, i=True)), text_run
    if style == 'ieee':
        out = [t(f'{who}, ' if who else '')] + ([i(title), t(', ')] if book else [t(f'“{title},” ')])
        out += ([t('in ')] if entry['type'] == 'inproceedings' else []) + ([i(where), t(', ')] if where else [])
        bits = [f"{editors}, {'Eds.' if several else 'Ed.'}" if editors else '', edition, sort, f"ser. {f['series']}" if f.get('series') else '', f"vol. {f['volume']}" if f.get('volume') else '', f"no. {f['number']}" if f.get('number') else '', f'pp. {pages}' if pages else '', f"Art. no. {eid}" if eid else '', f"{f['address']}: {maker}" if f.get('address') and maker else maker or f.get('address', ''), ' '.join(x for x in (f.get('month', '').capitalize(), year) if x), link, seen, f.get('note', '')]
        return merge_runs(out + [t(', '.join(b for b in bits if b) + '.')])
    out = [t(f'{who} ({year}). ' if who else '')] + ([i(title)] if book else [t(title)]) + ([t(f' ({edition})')] if edition else []) + ([t(' [' + sort + (' ' + f['number'] if f.get('number') and entry['type'] == 'techreport' else '') + ']')] if sort else []) + [t('. ' if not title.endswith(('?', '!')) else ' ')]
    if where:
        out += ([t('In ' + (f"{editors} ({'Eds.' if several else 'Ed.'}), " if editors else ''))] if entry['type'] in ('inproceedings', 'incollection', 'inbook') or editors else []) + [i(where + (f", {f['volume']}" if f.get('volume') else '')), t((f"({f['number']})" if f.get('number') else '') + (f', {pages or eid}' if pages or eid else '') + '. ')]
    return merge_runs(out + [t(f"{f['address']}: {maker}. " if maker and f.get('address') and entry['type'] != 'inproceedings' else ', '.join(x for x in (maker, f.get('address', '')) if x) + '. ' if maker or f.get('address') else ''), t(link), t(''.join(f'. {x}' for x in (seen, f.get('note')) if x))])


def cite_text(entry, clean):
    """('Smith et al.', '2020') for author-year citations."""
    if entry.get('cited_as'):  # the label that LaTeX printed for a compiled reference
        return tuple(entry['cited_as'])
    f = entry['fields']
    names = [n.strip() for n in re.split(r'\s+and\s+', f.get('author') or f.get('editor') or clean(f.get('title', entry['key']))[:30]) if n.strip()]
    last = [re.sub(r'\s+(?:Jr|Sr|I{2,3}|IV)\.?$', '', clean(person_parts(n)[0])) for n in names]  # a citation leaves out 'Jr.'
    who = last[0] if len(last) == 1 else f'{last[0]} et al.' if len(last) > 2 or last[1].lower() == 'others' else f'{last[0]} and {last[1]}'
    return who, f.get('year') or f.get('date', '')[:4] or 'n.d.'
