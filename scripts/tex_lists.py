"""One form for what papers write in several ways: a second reference list (multibib), a \\cite that prints names, the signs between keywords."""
import re

NEW_LIST = re.compile(r'\\newcites\s*\{([^{}]*)\}\s*\{([^{}]*)\}')
IEEE_CONTROL = re.compile(r'\\(?:bstctlcite\s*(?:\[[^\]]*\])?|nocite[A-Za-z]*\s*)\{\s*(?:IEEE\w*ctl(?::[\w-]*)?|(?:\w+:)?BSTcontrol)\s*\}')
NAMING_CITE = re.compile(r'\\(?:DeclareRobustCommand|(?:re)?newcommand)\*?\s*\{?\\cite\}?\s*\[2\]\s*\[\]\s*(?=\{)')
KEYWORDS = re.compile(r'\\keywords\s*\{(?:[^{}]|\{[^{}]*\})*\}|\\begin\s*\{(IEEEkeywords|keywords?)\}.*?\\end\s*\{\1\}', re.S)
VENUE = re.compile(r'\\(?:acmConference|acmYear|copyrightyear|acmDOI|acmISBN|acmJournal|acmVolume|acmNumber|acmArticle|acmMonth|acmPrice|acmBooktitle|acmSubmissionID|setcopyright|journal)(?![A-Za-z])\s*(?:\[[^\]]*\])?(?:\s*\{(?:[^{}]|\{[^{}]*\})*\}){1,3}')  # the journal fills these
MARKS = re.compile(r'\\(?:fnref|corref|tnoteref)\s*\{[^{}]*\}')  # signs at a name; the notes themselves are compared
RUNNING = re.compile(r'\\(?:authorrunning|titlerunning)\s*\{(?:[^{}]|\{[^{}]*\})*\}')  # short forms for the head of the page
NOTES = re.compile(r'\\(?:fntext|cortext|tnotetext)\s*(?:\[[^\]]*\])?\s*(?=\{)')
PLACE = re.compile(r'(?<![A-Za-z])(?:organization|addressline|city|postcode|state|country)\s*=\s*(?=\{)')  # keys of elsarticle
SIGN = re.compile(r'\s*[,;]?\s*\\(?:and|sep)(?![A-Za-z])\s*')


def second_lists(source: str) -> dict[str, str]:
    """{name: heading} of the lists that multibib adds."""
    return {name.strip(): title.strip() for m in NEW_LIST.finditer(source) for name, title in zip(m[1].split(','), m[2].split(','))}


def second_bibs(body: str) -> list[str]:
    """The .bib files of the second lists."""
    return [n.strip() for m in re.finditer(r'\\bibliography(?!style)[a-z]+\s*\{([^}]*)\}', body) for n in m[1].split(',') if n.strip()]


def one_list(source: str) -> str:
    """\\citelr, \\nocitelr and \\bibliographylr of a second list as the plain commands, its heading in the place where it is printed."""
    for name, title in second_lists(source).items():
        source = re.sub(r'\\bibliographystyle%s\s*\{[^{}]*\}' % name, '', source)
        source = re.sub(r'\\bibliography%s(?=\s*\{)' % name, lambda _, t=title: '\\section*{%s}\n\\bibliography' % t, source)
        source = re.sub(r'\\(nocite|cite[a-z]*?)%s(?![A-Za-z])' % name, r'\\\1', source)
    return NEW_LIST.sub('', source)


def naming_cite(source: str) -> str:
    r"""A paper whose \cite{x} prints "Roe [3]" and whose \cite[p. 2]{x} prints "[3, p. 2]" says so with \citet and \citep."""
    from tex_source import balanced
    m = NAMING_CITE.search(source)
    if not m:
        return source
    end = balanced(source, m.end())
    if r'\citet{#2}' not in source[m.end():end]:
        return source
    source = source[:m.start()] + source[end:]
    return re.sub(r'\\cite\s*(?=\{)', r'\\citet', re.sub(r'\\cite\s*(?=\[)', r'\\citep', source))


def commas(keywords: str) -> str:
    return SIGN.sub(', ', keywords)


def with_sign(keywords: str, sign: str) -> str:
    """The commas between keywords as the class wants them; one inside brackets or a formula belongs to the word."""
    out, depth, maths = [], 0, False
    for i, c in enumerate(keywords):
        depth += (c in '{([') - (c in '})]')
        maths ^= c == '$' and keywords[i - 1:i] != '\\'
        out.append(f' {sign} ' if c == ',' and not depth and not maths else c)
    return re.sub(r' {2,}', ' ', ''.join(out))


def one_form(source: str) -> str:
    """For the checkers: the paper and the result in the same form."""
    source = PLACE.sub('', NOTES.sub(lambda _: '\\thanks', MARKS.sub('', RUNNING.sub('', VENUE.sub('', IEEE_CONTROL.sub('', source))))))
    return KEYWORDS.sub(lambda m: commas(m[0]), naming_cite(one_list(source)))
