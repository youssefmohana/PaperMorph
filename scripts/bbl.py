"""The compiled reference list (.bbl) stands in for a .bib that is not there: arXiv sources usually hold only the .bbl."""
import re
from pathlib import Path

from common import inside, note, read_text
from tex_source import balanced, strip_comments

BIB_COMMAND = re.compile(r'\\(?:bibliography|addbibresource(?:\[[^\]]*\])?)\s*\{([^}]*)\}')
ITEM = re.compile(r'\\bibitem\s*(?:\[([^\]]*)\])?\s*\{([^}]*)\}')
SECOND_ARGUMENT = re.compile(r'\\bib(?:info|field)\s*\{\w+\}\s*(?=\{)')  # \bibinfo{year}{2019} prints 2019
ONLY_ARGUMENT = re.compile(r'\\(?:natexlab|showarticletitle|showDOI|showURL|shownote|bibnamefont|bibfnamefont|enquote)\s*(?=\{)')
URL_NAME = re.compile(r'\\urldef\s*\\(\w+)\s*(\\url\s*\{[^{}]*\})(.*?)\\\1(?![A-Za-z])', re.S)  # ACM: \urldef\tempurl\url{..} \showURL{\tempurl}
HIDDEN = re.compile(r'\\show(?:ISSN|ISBNx|ISBNxiii|CODEN|LCCN)\s*\{[^{}]*\}')
SILENT = re.compile(r'\\(?:BIBentry\w+|BIBforeignlanguage\s*\{\w*\}|penalty\s*-?\d+|urlprefix)\s*')


def bib_names(source):
    return [n.strip() for m in BIB_COMMAND.finditer(source) for n in m[1].split(',') if n.strip()]


def bib_file(folder, name):
    return Path(folder) / (name if name.endswith('.bib') else name + '.bib')


def unwrap(text, pattern):
    """\\name{x}{TEXT} -> TEXT, also when they stand inside each other."""
    while m := pattern.search(text):
        end = balanced(text, m.end())
        text = text[:m.start()] + text[m.end() + 1:end - 1] + text[end:]
    return text


def plain_labels(text):
    """\\bibitem[\\protect\\citeauthoryear{Oar \\& Sail}{2015}]{..}, as named.bst, chicago.bst and mnras.bst write it, becomes the common [Oar \\& Sail(2015)]."""
    text = re.sub(r'\\protect\s*(?=\\citeauthoryear)|\\[be]group\b\s*(?:\\em\b\s*)?', '', text)
    return re.sub(r'\\citeauthoryear\s*\{([^{}]*)\}\s*(?:\{[^{}]*\}\s*)?\{([^{}]*)\}', r'\1(\2)', text)


def compiled_list(path, top):
    """The \\bibitems of the .bbl next to the main file, without the helper commands of its style; None when there is none."""
    bbl = Path(path).with_suffix('.bbl')
    if not bbl.is_file() or not inside(top, bbl):
        return None
    text = strip_comments(read_text(bbl))
    first, end = ITEM.search(text), text.find(r'\end{thebibliography}')
    if not first or end < 0:
        note(f'{bbl.name}: made by biblatex or empty, so it could not be read; the .bib file is needed')
        return None
    text = plain_labels(text)
    first, end = ITEM.search(text), text.find(r'\end{thebibliography}')
    items = HIDDEN.sub('', URL_NAME.sub(r'\3\2', text[first.start():end]))
    items = SILENT.sub('', re.sub(r'\\showeprint\s*(?:\[[^\]]*\])?\s*(?=\{)', 'arXiv:', items))
    return unwrap(unwrap(items, SECOND_ARGUMENT), ONLY_ARGUMENT)


BIG = 1_000_000  # letters; some papers carry the whole library of their field, 46 MB in one case
CITED = re.compile(r'\\[a-zA-Z]*[cC]ite[a-zA-Z]*\*?\s*(?:\[[^\]]*\]\s*){0,2}\{([^{}#]*)\}')


def cited_keys(source):
    return {k.strip() for keys in CITED.findall(source) for k in keys.split(',') if k.strip()}


def as_cited(entries, source):
    """BibTeX does not mind capitals in a key: \\cite{Bleu2002} finds @article{bleu2002. The entry gets the key that the text uses."""
    keys = {k.lower(): k for k in sorted(cited_keys(source))}
    return {k if k in keys.values() else keys.get(k.lower(), k): e for k, e in entries.items()}


def only_cited(text, source):
    """A very large .bib without the entries that the paper does not cite."""
    keys = {k.lower() for k in cited_keys(source)}
    if len(text) < BIG or '*' in keys:
        return text
    entries = re.split(r'\n(?=[ \t]*@\w+[ \t]*[{(])', text)
    key = lambda e: (re.match(r'\s*@(\w+)\s*[{(]\s*([^,\s]*)', e) or ('', '', ''))
    whole = {key(e)[2].lower(): e for e in entries}
    keys |= {m[1].strip().lower() for k in keys if k in whole and (m := re.search(r'crossref\s*=\s*[{"]([^}"]*)', whole[k], re.I))}
    return '\n'.join(e for e in entries if key(e)[1].lower() == 'string' or key(e)[2].lower() in keys)


def incomplete(source, folder):
    """A .bib that lacks cited works, such as the sample file of a template left in the folder."""
    texts = [read_text(bib_file(folder, n)) for n in bib_names(source) if inside(folder, bib_file(folder, n))]
    there = {k.strip().lower() for t in texts for k in re.findall(r'@\w+\s*\{\s*([^,\s}]+)', t)}
    cited = {k.lower() for k in cited_keys(source) if k != '*'}
    return bool(texts and cited - there)


def with_compiled_list(source, path, top):
    """The source, with the compiled list in the place of \\bibliography when one of its .bib files is missing."""
    if r'\begin{thebibliography}' in source:
        return plain_labels(source)
    folder = Path(path).parent
    missing = [n for n in bib_names(source) if not bib_file(folder, n).is_file()]
    items = compiled_list(path, top) if missing or incomplete(source, folder) else None
    if not items:
        return source
    note(f'{", ".join(missing or bib_names(source))}.bib is not there or lacks cited works: the references were read from {Path(path).stem}.bbl, as they were printed')
    made = '\n\n\\begin{thebibliography}{99}\n' + items + '\n\\end{thebibliography}\n\n'
    at = next(iter(re.finditer(r'\\(?:bibliography\s*\{|printbibliography\b)', source)), None)
    if not at:
        return source
    return BIB_COMMAND.sub('', source[:at.start()]) + made + BIB_COMMAND.sub('', source[at.start():])


def label_names(label):
    """natbib labels, already as plain text: 'Fern et al.(2019)Fern, Moss, and Reed' -> (['Fern', 'Moss', 'Reed'], 'Fern et al.', '2019')."""
    m = re.match(r'(.+?)\s*(?:\((\d{4}\w?|n\.d\.)\)|,\s*(\d{4}\w?)$)\s*(.*)', re.sub(r'\s+', ' ', label or '').strip())
    if not m:
        return [], '', ''
    short = m[1].strip()
    if m[4]:
        names = [n.strip() for n in re.split(r',\s*and\s+|\s+and\s+|,\s*', m[4]) if n.strip()]
    else:
        names = [short[:-6].strip(), 'others'] if short.endswith('et al.') else re.split(r'\s+(?:and|&)\s+', short)
    return names, short, m[2] or m[3]
