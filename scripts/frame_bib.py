"""The author's .bib in the copy for a template: names keep their capitals, and nothing is printed that the old list did not print. Braces only; no letter of an entry changes."""
import re

from tex_source import balanced

TITLE = re.compile(r'(?i)(?<![A-Za-z])title\s*=\s*')
WORD = re.compile(r"[^\W\d_][\w'’/+.-]*", re.UNICODE)
CONTROL, CONTROL_FILE = 'PaperMorph:BSTcontrol', 'IEEEcontrol'
SENTENCE_CASE, LONG_WORD = 0.4, 4


def names_in(text):
    """Words that stand with a capital in the middle of a sentence and never without one: names such as Casimir."""
    text = re.sub(r'\\(?:cite\w*|ref|label|eqref|includegraphics|begin|end)\*?\s*(?:\[[^\]]*\])?\{[^}]*\}|\$[^$]*\$|[{}]', ' ', re.sub(r'(?<!\\)%.*', '', text))
    small = set(re.findall(r"(?<![\w\\])[a-z][\w'’]*", text))
    return {w for w in re.findall(r"(?<=[a-z,] )([A-Z][\w'’]*)", text) if w.lower() not in small and len(w) > 2}


def spans(value):
    """(start, end) of the parts outside of braces, formulas and commands."""
    pos = start = 0
    while pos < len(value):
        if value[pos] in '{$\\':
            yield start, pos
            if value[pos] == '{':
                pos = balanced(value, pos)
            elif value[pos] == '$':
                pos = value.find('$', pos + 1) + 1 or len(value)
            else:
                pos = re.compile(r'\\(?:[A-Za-z]+\s*|.)(?:\{[^{}]*\})?', re.S).match(value, pos).end()
            start = pos
        else:
            pos += 1
    yield start, pos


def keep_capitals(value, names):
    """The title with braces around the words that a sentence-case style must not make small."""
    outside = [(a, b) for a, b in spans(value) if b > a]
    words = [m for a, b in outside for m in WORD.finditer(value, a, b)]
    long_words = [m[0] for m in words[1:] if len(m[0]) >= LONG_WORD]
    sentence = not long_words or sum(w[0].isupper() for w in long_words) / len(long_words) < SENTENCE_CASE
    shouted = value.upper() == value

    def is_name(w):
        if shouted or w == 'A' or not any(c.isupper() for c in w):
            return False
        return sentence or any(c.isupper() for c in w[1:]) and not re.fullmatch(r"(?:[A-Z][a-z'’]+[-/])+[A-Z]?[a-z'’]*", w) or re.sub(r"['’]s$", '', w) in names or w.split('-')[0] in names
    out, pos = [], 0
    for n, m in enumerate(words):
        if is_name(m[0]) and (n or any(c.isupper() for c in m[0][1:])):
            end = m.end() - (m[0][-1] in '.-/')
            out += [value[pos:m.start()], '{', value[m.start():end], '}']
            pos = end
    return ''.join(out) + value[pos:]


def protect(bib, names):
    """Every title of a .bib, with the capitals of its names kept."""
    out, pos = [], 0
    for m in TITLE.finditer(bib):
        at = m.end()
        if at < pos or bib[at:at + 1] not in ('{', '"'):
            continue
        end = balanced(bib, at) if bib[at] == '{' else bib.find('"', at + 1) + 1
        if end <= at + 1:
            continue
        out += [bib[pos:at + 1], keep_capitals(bib[at + 1:end - 1], names)]
        pos = end - 1
    return ''.join(out) + bib[pos:]


def control_entry(old_list, old_style=''):
    """Settings for IEEEtran.bst: no dashes for repeated authors, and web addresses only if the old list (or, without it, the old style) printed them."""
    printed = re.search(r'\\url|\\href|\\path|https?:', old_list) if old_list else not old_style or re.search(r'\burl\b', old_style)
    url = '' if printed else '  CTLuse_url = "no",\n'
    return '@IEEEtranBSTCTL{%s,\n%s  CTLdash_repeated_names = "no"\n}\n' % (CONTROL, url)


def same_but_braces(old, new):
    """True when the new .bib is the old one with braces added around whole words, as keep_capitals sets them. Nothing else may differ."""
    old, new = old.replace('\r\n', '\n'), new.replace('\r\n', '\n')
    a = b = 0
    while b < len(new):
        if a < len(old) and old[a] == new[b]:
            a, b = a + 1, b + 1
            continue
        word = re.compile(r'\{(' + WORD.pattern + r')\}').match(new, b)
        if not word or not old.startswith(word[1], a) or re.search(r'[^\W\d]$|[\^\\]$|=\s*$|\\[A-Za-z]\s*$', old[max(0, a - 30):a]):
            return False
        a, b = a + len(word[1]), word.end()
    return a == len(old)
