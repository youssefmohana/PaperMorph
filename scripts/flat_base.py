"""What both sides of the checkers share: private marks, blocks, papers, and citations and cross-references typed as text."""
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

# Private characters stand for things whose printed form belongs to the template.
CITE, SUP, SUB, MATH, END, ROW = '\ue100', '\ue106', '\ue107', '\ue108', '\ue109', '\ue10a'
STRUCK, LINK, LINK_END, EQ_LINK = '\ue10b', '\ue10c', '\ue10d', '\ue10e'  # struck-through words; the hidden target of a link; before a number that is linked to an equation
MARK = {'fig': '\ue101', 'tab': '\ue102', 'sec': '\ue103', 'eq': '\ue104', 'alg': '\ue142', '?': '\ue105'}
LITERAL = {c: chr(0xe200 + i) for i, c in enumerate('\\{}$&%#_^~\n')}
UNLITERAL = {v: k if k != '\n' else ' ' for k, v in LITERAL.items()}
KIND = r'(?:Figures?|Figs?\.?|Tables?|Tabs?\.|Sections?|Secs?\.|§+|Equations?|Eqs?\.?|Appendix|Appendices)'
NUM = r'(?:\d+(?:\.\d+)*|[A-Z]\.?\d+(?![A-Za-z])|[IVXLC]+(?:-[A-Z](?:-?\d)?)?(?![A-Za-z])|[A-Z](?:\.\d+)*(?![A-Za-z]))'
PART = NUM + r'(?:(?<=\d)[a-h](?![A-Za-z]))?'  # also 1a, one part of a figure
YEAR = r'(?:(?:1[89]|20)\d\d[a-z]?|n\.d\.)'
PARTICLE = r"(?:(?:van|von|de|der|den|del|di|da|le|la|el|al|dos)\s+){0,3}"
NAME = PARTICLE + r"[^\W\d_a-z][\w'’-]*(?:\s+[^\W\d_a-z][\w'’-]*){0,5}"
POST = r'(?i:(?:pp?|chap|ch|sect?|figs?|tab|eqs?|vol|art|app|thm|def|alg)\.|(?:pages?|chapters?|sections?|figures?|tables?|equations?|parts?|appendix|appendices|theorem|lemma|definition|algorithm)\b)[^\[\]();]{0,80}'  # a note behind a citation
PRE = r'(?:see also|see|e\.g\.,?|i\.e\.,?|cf\.|for example,?)'
MATH_ENVS = 'equation|align|gather|multline|eqnarray|displaymath|alignat|flalign|math|dmath'
VERBATIM = 'verbatim|lstlisting|minted|Verbatim|alltt'
REFS_HEAD = re.compile(r'^\s*(?:[\dIVX]+\.?\s*)?(?:references|bibliography|works cited|literature cited)\s*$', re.I)
AFTER_REFS = re.compile(r'\s*(appendix|appendices|annex|acknowledge?ments?|supplementary|author contributions?|funding|data availability)\b', re.I)
REF_LIKE = re.compile(r"^\s*\[\d+\]|^\s*(?:[A-Z]\.[\s-]?)+\s*[^\W\d_]|^[^\W\d_][\w'’ -]{1,40},\s+(?:[A-Z]\.|[A-Z]\w+[,.])|\((?:19|20)\d\d[a-z]?\)|\bdoi\b|https?://|arXiv|\bvol\.|\bpp\.|Accessed", re.I)
CAPTION = re.compile(r'^\s*(?i:Fig(?:ure|\.)?|Table)\s*' + NUM + r'(?:\s*[.:|–—-]\s*|\s+(?=[A-Z(])|\s*$)')


class Block(str):
    """Text of one paragraph, cell, caption or note. lead: the text of a run-in heading or bold start, whose last mark a template may change."""
    kind, lead, sure, what = 'par', '', True, ''

    def __new__(cls, text, kind='par', lead=''):
        out = super().__new__(cls, text)
        out.sure = not kind.endswith('?')  # 'heading?' only looks like a heading
        kind, _, out.what = kind.rstrip('?').partition(':')  # 'caption:tab' belongs to a table
        out.kind, out.lead = kind, lead
        return out


@dataclass
class Ref:
    text: str                                    # what must be found again
    optional: str = ''                           # what a reference style may leave out
    names: list = field(default_factory=list)    # family names, when known for sure (from .bib)
    fields: dict = field(default_factory=dict)
    cited_as: str = ''                           # the names a citation prints, when the list was compiled


@dataclass
class Paper:
    refs: dict
    blocks: list = field(default_factory=list)
    cites: list = field(default_factory=list)
    groups: list = field(default_factory=list)   # the same, one list for each bracket
    numbered: int = 0                            # equations with a number
    images: set = field(default_factory=set)     # different picture files
    mentions: list = field(default_factory=list)
    counts: dict = field(default_factory=dict)
    keys: list = field(default_factory=list)     # the labels behind the mentions, when the numbers are known
    linked: bool = False                         # mentions hold labels, not numbers
    nocite: set = field(default_factory=set)     # printed in the list without being cited
    shapes: list = field(default_factory=list)   # filled columns of every table row
    links: list = field(default_factory=list)    # targets that are not printed
    unknown: Counter = field(default_factory=Counter)


def fold(s):
    s = unicodedata.normalize('NFKD', s.replace('ø', 'o').replace('ł', 'l').replace('ı', 'i').replace('’', "'"))
    return ''.join(c for c in s if not unicodedata.combining(c)).lower()


# ---------------------------------------------------------------- typed citations and cross-references
def numbers(text):
    text, out = re.sub(r'\]\s*[-–—]\s*\[', '-', text), []
    for a, b in re.findall(r'(\d+)(?:\s*[-–—]\s*(\d+))?', text):
        out += range(int(a), int(b or a) + 1) if 0 <= int(b or a) - int(a) < 60 else [int(a), int(b)]
    return out


class Typed:
    """Finds citations typed as text. Only what fits the paper's own reference list counts, so [0, 1] and (n = 2045) stay text."""

    def __init__(self, paper, superscript=False):
        self.paper, self.superscript, self.found = paper, superscript, []
        self.stored = []  # notes of citations: 'Sec. 2' of another work is no cross-reference
        self.folded = {k: fold(r.text + ' ' + r.optional) for k, r in paper.refs.items()}

    def by_number(self, text):
        ids = numbers(text)
        return ids if ids and all(n in self.paper.refs for n in ids) else None

    def by_name(self, names, year):
        first = fold(re.sub(r"['’]s$", '', re.split(r'\s+et al|\s*,\s*|\s+(?:and|&)\s+', names.strip(' ,'))[0]))
        hits = [k for k, t in self.folded.items() if first and re.search(r'(?<!\w)' + re.escape(first) + r'(?!\w)', t[:400]) and (year[:4] in t or year == 'n.d.')]
        exact = [k for k in hits if len(year) == 5 and year in self.folded[k]]
        return (exact or hits or [None])[0]

    def cite(self, ids):
        self.found.append(ids)
        return f'{CITE}\ue130{len(self.found) - 1}\ue131'  # resolved at the end, in reading order

    def note(self, text):
        self.stored.append(text)
        return f', \ue132{len(self.stored) - 1}\ue133'

    def resolve(self, m):
        """Marks that stand side by side count as one bracket: (A; B) and [2], [5] hold the same."""
        ids = [i for k in re.findall('\ue130(\\d+)\ue131', m[0]) for i in self.found[int(k)]]
        self.paper.cites += ids
        self.paper.groups += [ids] if ids else []
        return re.sub('\ue130\\d+\ue131', '', m[0])

    def bracket(self, m):
        inner = re.fullmatch(r'\s*(' + PRE + r'\s+)?(\d+(?:\s*[-–—,;]\s*\d+)*)(?:,\s*(' + POST + r'))?\s*', m[1])
        ids = self.by_number(inner[2]) if inner else None
        return (inner[1] or '') + self.cite(ids) + (self.note(inner[3]) if inner[3] else '') if ids else m[0]

    def paren(self, m):
        out = []
        for part in m[1].split(';'):
            q = re.fullmatch(r'\s*(' + PRE + r'\s)?\s*(.+?),?\s+(' + YEAR + r'(?:,\s*' + YEAR + r')*)(?:,\s*(' + POST + r'))?\s*', part)
            found = [self.by_name(q[2], y) for y in re.findall(YEAR, q[3])] if q else [None]
            if None in found:
                return m[0]
            out.append((q[1] or '') + self.cite(found) + (self.note(q[4]) if q[4] else ''))
        return '; '.join(out)

    def textual(self, m):
        names = m[1]
        while names and not re.match(r'(?:and|&)\s', names):  # 'However, Orlin et al. (2020)': the name may start later
            found = [self.by_name(names, y) for y in re.findall(YEAR, m[2])]
            if None not in found:
                return m[1] + self.cite(found) + (self.note(m[3]) if m[3] else '')
            names = re.sub(r'^\S+\s*', '', names)
        return m[0]

    def equation_link(self, m):
        self.paper.mentions.append(('eq', arabic(m[1])))
        return m[1]

    def mention(self, m):
        if m[7]:
            return self.equation_link(re.match('(.*)', m[7]))
        m = [m[0], *(m.groups()[:3] if m[1] else m.groups()[3:6])]
        word, key = m[1], kind_of(m[1])
        nums = [m[2]] + (re.findall(PART, m[3]) if m[3] else [])
        self.paper.mentions += [(key, number_with_letter(n)) for n in nums]
        return MARK[key] + (')' if m[0].endswith(')') and '(' not in m[0] else '')  # '(Section 4)': the bracket belongs to the sentence

    def __call__(self, text):
        maths = []
        text = re.sub(MATH + '.*?' + END, lambda m: maths.append(m[0]) or MATH + str(len(maths) - 1) + END, text, flags=re.S)
        text = re.sub(r'(\[\d+)\]\s*[-–—]\s*\[(?=\d+\])', r'\1–', text)  # [5]–[8] is one range
        name = r'(?<!\w)(' + NAME + r'(?:(?:,\s*' + NAME + r')*,?\s+(?:and|&)\s+' + NAME + r'|\s+et al\.?)?)'
        text = re.sub(name + r'\s*\((' + YEAR + r'(?:,\s*' + YEAR + r')*)(?:,\s*(' + POST + r'))?\)', self.textual, text)
        text = re.sub(r'\(([^()]{0,600}?' + YEAR + r'(?:,\s*' + POST + r')?)\)', self.paren, text)
        text = re.sub(r'\[([^\[\]]{1,200})\]', self.bracket, text)
        if self.superscript:
            text = re.sub(r'(?:(?<=[a-z]{3})|(?<=\w[.,;:)]))' + SUP + r'(\d+(?:\s*[,–-]\s*\d+)*)', lambda m: self.cite(self.by_number(m[1])) if self.by_number(m[1]) else m[0], text)
        plural = r'((?i:Figures|Figs\.?|Tables|Tabs\.|Sections|Secs\.|Equations|Eqs\.?|Appendices|§§))[\s\xa0]*\(?(' + PART + r')\)?((?:\s*(?:,\s*and|,|and|&|to|–|-)\s*\(?' + PART + r'\)?(?!\w|\s*%|\.\d))*)'
        single = r'((?i:Figure|Fig\.?|Table|Tab\.|Section|Sec\.|Equation|Eq\.?|Appendix|§))[\s\xa0]*\(?(' + PART + r')\)?((?:\s*,\s*' + PART + r'(?=[,)]))*)'  # '(Section 6, 7)'
        for _ in range(3 * (EQ_LINK in text)):  # 'Eqs. (2), (3) and (4)'
            text = re.sub(r'((?i:\b(?:equations?|eqs?\b\.?))[^A-Za-z]{0,12}(?:(?:and|to)[^A-Za-z]{0,4})?)' + EQ_LINK, r'\1', text)  # the word before the number names it already
        text = re.sub(r'(?<!\w)(?:' + plural + '|' + single + ')|' + EQ_LINK + '(' + NUM + ')', self.mention, text).replace(EQ_LINK, '')
        one = '\ue130\\d+\ue131'
        text = re.sub('(\ue132\\d+\ue133)[\\s;,]+(?=(?:' + PRE + r'\s+)?' + CITE + ')', r'\1 ', text)  # a note ends the bracket on one side and a part of it on the other
        text = re.sub(f'{one}(?:[\\s,;–-]*(?:and\\s+)?{CITE}{one})*', self.resolve, text)
        text = re.sub(r'\(((?:' + PRE + r')[\s~]+' + CITE + '(?:, \ue132\\d+\ue133)?(?:[\\s,;]*(?:' + PRE + r'[\s~]+)?' + CITE + '(?:, \ue132\\d+\ue133)?)*)\\)', r'\1', text)  # (see [4]) and [see 4] are the same
        text = re.sub('\ue132(\\d+)\ue133', lambda m: self.stored[int(m[1])], text)
        return re.sub(MATH + r'(\d+)' + END, lambda m: maths[int(m[1])], text)


def kind_of(word):
    w = word.lower()
    return 'fig' if w.startswith('fig') else 'tab' if w.startswith('tab') else 'eq' if w.startswith('eq') else 'sec'


def number_with_letter(num):
    return arabic(num) + (re.search(r'(?<=\d)[a-h]$', num.strip()) or [''])[0]


ROMAN = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100}


def arabic(num):
    """III -> 3, V-A -> 5.1, V-D3 -> 5.4.3, 2 -> 2, A.2 -> A.2"""
    def one(x):
        if x.isdigit():
            return x
        if re.fullmatch('[IVX]|[IVXLC]{2,}', x):  # a single C or L is the letter of an appendix
            v = [ROMAN[c] for c in x]
            return str(sum(-a if a < b else a for a, b in zip(v, v[1:] + [0])))
        return x
    head, *rest = re.findall(r'\d+|[IVXLC]+(?![A-Za-z])|[A-Z]', num) or ['0']
    return '.'.join([one(head)] + [r if r.isdigit() else str(ord(r[0]) - 64) for r in rest])
