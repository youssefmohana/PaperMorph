"""The body of a LaTeX paper in a new frame: citations, floats and page commands change their form; no word is touched."""
import re
from pathlib import Path

from bbl import bib_file, bib_names, compiled_list, label_names, only_cited, plain_labels
from common import read_text
from refs import cite_text, parse_bib
from tex_source import balanced

CITE = re.compile(r'\\(citep|citet|Citep|Citet|citealp|citealt|citeauthor|citeyearpar|citeyear|parencite|autocite|textcite|citenum|citen|onlinecite|cite)(\*?)\s*((?:\[[^\]]*\]\s*){0,2})\{([^}]*)\}')
TEXTUAL = {'citet', 'Citet', 'citealt', 'textcite'}
FLOAT = re.compile(r'\\begin\s*\{(figure|table|wrapfigure|wraptable|sidewaysfigure|sidewaystable|SCfigure|teaserfigure)(\*?)\}(.*?)\\end\s*\{\1\2\}', re.S)
TABULAR = re.compile(r'\\begin\s*\{(tabular\*?|tabularx|tabulary|tblr|longtable)\}')
WIDTH = re.compile(r'(width\s*=\s*)([\d.]*)\s*\\(?:textwidth|linewidth|columnwidth|hsize)')
ABSOLUTE = re.compile(r'(width\s*=\s*)([\d.]+)\s*(cm|mm|in|pt)')
CENTIMETRES = {'cm': 1, 'mm': 0.1, 'in': 2.54, 'pt': 0.0351}
WIDE_LEAST = 0.8
COLUMN_CM, MANY_COLUMNS, FLAT_PICTURE = 8.8, 8, 2.6
WIDE_PAGE_CM, SMALL_LETTER_PT, TWO_PANELS = 16.5, 5, 1.9
ASKS_FOR_NAME = re.compile(r'(?:^|[.!?:]|\n\s*\n|\\\\)\s*$|\b(?:by|in|of|from|following|to|with|than|and|see|as|both|while|like|unlike|per|via)[\s~]*$')
PAGE_BREAKS = re.compile(r'\\(?:newpage|clearpage|cleardoublepage|onecolumngrid|twocolumngrid|onecolumn|balance|FloatBarrier|flushbottom|sloppy|doublespacing|singlespacing|linenumbers|nolinenumbers|raggedbottom|twocolumn(?!\s*\[))(?![A-Za-z])|\\(?:thispagestyle|pagestyle|pagenumbering)\s*\{\w*\}|\\[vh]space\*?\s*\{\s*-[^{}]*\}')


def items_of(text):
    """(label, key, start, end) of every \\bibitem; a label may hold brackets and any depth of braces."""
    for m in re.finditer(r'\\bibitem\s*', text):
        i, label = m.end(), ''
        if text[i:i + 1] == '[':
            k = i + 1
            while k < len(text) and text[k] != ']':
                k = balanced(text, k) if text[k] == '{' else k + 2 if text[k] == '\\' else k + 1
            label, i = text[i + 1:k], re.compile(r'\s*').match(text, k + 1).end()
        if text[i:i + 1] == '{':
            end = balanced(text, i)
            yield re.sub(r'\s+', ' ', label), text[i + 1:end - 1].strip(), m.start(), end


def without_labels(source):
    out, pos = [], 0
    for _, key, start, end in items_of(source):
        out += [source[pos:start], f'\\bibitem{{{key}}}']
        pos = end
    return ''.join(out) + source[pos:]


def names_of(source, path, top):
    """{key: 'Smith et al.'} as the old style printed them; from the .bbl, else from the .bib."""
    out = {}
    for text in (compiled_list(path, top) or '', plain_labels(source)):
        for label, key, _, _ in items_of(text):
            label = re.sub(r'\{\s*(\\(?:ss|o|O|l|L|ae|AE|oe|OE|aa|AA|i|j))\s*\}', '\\1\x01', label.replace('~', ' '))
            label = re.sub(r'[{}]|\\protect\s*', '', label)
            names, short, year = label_names(label)
            if short:
                out.setdefault(key, (re.sub(r'\s*\\&\s*', ' and ', short).replace('\x01', '{}'), year))
    for name in bib_names(source):
        file = bib_file(Path(path).parent, name)
        if file.is_file():
            for key, entry in parse_bib(only_cited(read_text(file), source)).items():
                out.setdefault(key, cite_text({'key': key, **entry}, lambda s: re.sub(r'[{}]', '', s)))
    return out


def numeric_cites(body, names, textual_cite, say):
    r"""\citep and its family as \cite; where the old style printed the names, they are typed: Smith et al.~\cite{x}."""
    def one(m):
        kind, notes, keys = m[1], re.findall(r'\[([^\]]*)\]', m[3]), [k.strip() for k in m[4].split(',') if k.strip()]
        before, after = (notes[0], notes[1]) if len(notes) == 2 else ('', notes[0] if notes else '')
        known = all(k in names for k in keys)
        if kind in ('citeauthor', 'citeyear', 'citeyearpar') and known:
            text = (before + ' ' if before else '') + ', '.join(names[k][0 if kind == 'citeauthor' else 1] for k in keys) + (', ' + after if after else '')
            return f'({text})' if kind == 'citeyearpar' else text
        option = f'[{after}]' if after else ''
        subject = kind in TEXTUAL or kind == 'cite' and textual_cite and len(keys) == 1 and ASKS_FOR_NAME.search(m.string[max(0, m.start() - 40):m.start()])
        if subject and known:
            return (before + ' ' if before else '') + ', '.join(f'{names[k][0]}~\\cite{option}{{{k}}}' for k in keys)
        if kind in TEXTUAL or kind.startswith('citeauthor') or kind.startswith('citeyear'):
            say.append(f'BY HAND: {m[0]}: the names of this citation are not known')
        return (before.rstrip() + ' ' if before else '') + f'\\cite{option}{{{",".join(keys)}}}'
    return CITE.sub(one, body)


def keep_listed(old, new):
    r"""A work that was cited only by \\citeyear or \\citeauthor stays in the reference list."""
    keys = lambda s: [k.strip() for m in CITE.finditer(s) for k in m[4].split(',') if k.strip()]
    left = set(keys(new))
    lost = [k for k in dict.fromkeys(keys(old)) if k not in left]
    return new.rstrip() + '\n\\nocite{' + ','.join(lost) + '}\n' if lost else new


def picture_shape(folder, name):
    """Width divided by height, None when the file cannot be measured."""
    found = next((p for ext in ('', '.pdf', '.png', '.jpg', '.jpeg') if (p := Path(folder) / (name + ext)).is_file()), None)
    try:
        if found and found.suffix.lower() == '.pdf':
            import pypdfium2
            doc = pypdfium2.PdfDocument(str(found))
            w, h = doc[0].get_size()
            doc.close()
            return w / h
        if found and found.suffix.lower() in ('.png', '.jpg', '.jpeg'):
            from PIL import Image
            with Image.open(found) as im:
                return im.width / im.height
    except Exception:  # a broken picture is reported by LaTeX itself
        return None
    return None


def letter_size(folder, name):
    """(usual letter size in a PDF picture in points, its width in cm), or None."""
    found = next((p for ext in ('', '.pdf') if (p := Path(folder) / (name + ext)).is_file() and p.suffix.lower() == '.pdf'), None)
    if not found:
        return None
    try:
        import pypdfium2
        import pypdfium2.raw as raw
        doc = pypdfium2.PdfDocument(str(found))
        page = doc[0]
        text = page.get_textpage()
        sizes = sorted(b[3] - b[1] for i in range(0, text.count_chars(), 1 + text.count_chars() // 300) if (b := text.get_charbox(i)) and b[3] > b[1] and raw.FPDFText_GetUnicode(text, i) > 32)
        width = page.get_width()
        doc.close()
        return (sizes[len(sizes) // 2] * 1.35, width * CENTIMETRES['pt']) if sizes else None
    except Exception:  # a broken picture is reported by LaTeX itself
        return None


def too_small(inner, folder):
    """Would the letters of a picture that was wide be too small to read in one column?"""
    for m in re.finditer(r'\\includegraphics\*?\s*(?:\[([^\]]*)\])?\s*\{([^}]*)\}', inner):
        given = WIDTH.search(m[1] or '')
        exact = ABSOLUTE.search(m[1] or '')
        size = letter_size(folder, m[2].strip())
        was = float(given[2] or 1) * WIDE_PAGE_CM if given else float(exact[2]) * CENTIMETRES[exact[3]] if exact else min(WIDE_PAGE_CM, size[1]) if size else 0
        if was > COLUMN_CM * 1.25 and size and size[0] * COLUMN_CM / size[1] < SMALL_LETTER_PT:
            return True
        if was > COLUMN_CM * 1.6 and not size and (picture_shape(folder, m[2].strip()) or 0) >= TWO_PANELS:
            return True
    return False


def columns_of(text):
    m = TABULAR.search(text)
    if not m:
        return 0
    at = text.find('{', m.end())
    spec = text[at:balanced(text, at)] if at >= 0 else ''
    spec = re.sub(r'\*\s*\{(\d+)\}\s*\{([^{}]*)\}', lambda x: x[2] * int(x[1]), spec)
    return len(re.findall(r'[lcrXLCRSpmb]', re.sub(r'(?<=[pmb])\{[^{}]*\}|[@!><]\{(?:[^{}]|\{[^{}]*\})*\}', '', spec)))


def wants_two_columns(kind, inner, folder):
    if 'table' in kind:
        return columns_of(inner) >= MANY_COLUMNS or len(TABULAR.findall(inner)) > 2
    pictures = re.findall(r'\\includegraphics\*?\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}', inner)
    if len(pictures) >= 3:
        return True
    shapes = [s for p in pictures if (s := picture_shape(folder, p.strip()))]
    return bool(shapes) and max(shapes) >= FLAT_PICTURE or too_small(inner, folder)


def caption_above(inner):
    """A caption below its table moves above it, with its label."""
    captions = list(re.finditer(r'\\caption\s*(?:\[[^\]]*\]\s*)?(?=\{)', inner))
    box = re.search(r'\\(?:resizebox|scalebox|adjustbox|begin\s*\{(?:adjustbox|threeparttable|minipage|tabular\*?|tabularx|tabulary|tblr)\})', inner)
    if len(captions) != 1 or not box or captions[0].start() < box.start() or re.search(r'\\begin\s*\{(?:subtable|minipage|threeparttable)', inner):
        return inner
    end = balanced(inner, captions[0].end())
    label = re.compile(r'\s*\\label\s*\{[^}]*\}').match(inner, end)
    end = label.end() if label else end
    text = inner[captions[0].start():end]
    inner = inner[:captions[0].start()] + inner[end:]
    return inner[:box.start()] + text + '\n' + inner[box.start():]


def set_widths(inner, one_column_before, wide_now=False):
    """Widths follow the column. A single picture that took half of a wide page takes the whole of a narrow column."""
    single = len(re.findall(r'\\includegraphics', inner)) == 1 and not re.search(r'\\begin\s*\{(?:minipage|subfigure|subtable)', inner)

    def share(m):
        part = min(1, float(m[2] or 1) * (2 if single and one_column_before and not wide_now else 1))
        if wide_now and single and one_column_before and part < WIDE_LEAST:
            part = WIDE_LEAST  # it takes both columns so that its letters can be read
        return f'{m[1]}{"" if part == 1 else format(part, ".3g")}\\linewidth'
    inner = WIDTH.sub(share, inner)
    if wide_now:
        return inner
    inner = ABSOLUTE.sub(lambda m: m[1] + '\\linewidth' if float(m[2]) * CENTIMETRES[m[3]] > COLUMN_CM else m[0], inner)
    return re.sub(r'\\(?:textwidth|hsize|columnwidth)(?![A-Za-z])', r'\\linewidth', inner)


def fit_floats(body, folder, columns, one_column_before, above):
    grid = body.find('\\onecolumngrid')  # REVTeX sets a supplement over the whole page

    def one(m, was=one_column_before):
        one_column_before = was or 0 <= grid < m.start()
        kind, star, inner = m[1], m[2], m[3]
        plain = 'table' if 'table' in kind else 'figure'
        inner = re.sub(r'^\s*(?:\[[^\]]*\]\s*)?\{[^{}]*\}(?:\[[^\]]*\]\s*)?(?:\{[^{}]*\})?', '', inner) if kind.startswith(('wrap', 'SC')) else re.sub(r'^\s*\[[^\]]*\]', '', inner)
        wide = columns == 2 and (bool(star) and not one_column_before or kind.startswith(('sideways', 'teaser')) or one_column_before and wants_two_columns(kind, inner, folder))
        inner = set_widths(inner, one_column_before and not wide and columns == 2) if columns == 2 and not wide else set_widths(inner, one_column_before, True) if wide and one_column_before else inner
        inner = caption_above(inner) if above and plain == 'table' else inner
        name = plain + ('*' if wide else '')
        return f'\\begin{{{name}}}[!t]{inner}\\end{{{name}}}'
    return FLOAT.sub(one, body)


def shrink(body, faults):
    """The next step for each float that is too wide: smaller letters, then both columns. faults: {number of the float: points}"""
    count = iter(range(10 ** 6))

    def one(m):
        n = next(count)
        if n not in faults:
            return m[0]
        name, star, inner = m[1], m[2], m[3]
        small = '\\footnotesize\\setlength{\\tabcolsep}{3pt}'
        if name == 'table' and small not in inner and faults[n] < 90:
            place = re.match(r'\s*\[[^\]]*\]', inner)
            at = place.end() if place else 0
            return f'\\begin{{{name}{star}}}{inner[:at]}{small}{inner[at:]}\\end{{{name}{star}}}'
        tight = '\\setlength{\\tabcolsep}{0pt}'
        if name == 'figure' and TABULAR.search(inner) and '\\includegraphics' in inner and tight not in inner:
            return f'\\begin{{{name}{star}}}{inner[:TABULAR.search(inner).start()]}{tight}{inner[TABULAR.search(inner).start():]}\\end{{{name}{star}}}'
        code = re.search(r'\\begin\s*\{(?:verbatim|lstlisting|Verbatim|alltt)\*?\}', inner)
        if code and star and '\\footnotesize\n' not in inner[:code.start()]:
            return f'\\begin{{{name}{star}}}{inner[:code.start()]}\\footnotesize\n{inner[code.start():]}\\end{{{name}{star}}}'
        return m[0] if star else m[0].replace(f'{{{name}}}', f'{{{name}*}}')
    return FLOAT.sub(one, body)
