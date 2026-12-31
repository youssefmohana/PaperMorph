"""Second rule of the guard: in the source itself, only the layout commands named here may differ. Everything else is refused,
also what no reader of the text would notice: another order of the authors, a word in a drawing, a counter, white letters."""
import re
import zipfile
from collections import Counter
from xml.etree import ElementTree

from common import read_text
from tex_source import balanced, strip_comments

LENGTH = r'(?:\d*\.?\d+\s*)?\\(?:linewidth|textwidth|columnwidth|hsize|baselineskip)|\d*\.?\d+\s*(?:pt|em|ex|cm|mm|in)'
SIZES = r'\\(?:normalsize|small|footnotesize|large|Large)(?![A-Za-z])'
QUIET = re.compile('|'.join((
    SIZES, r'\\(?:begin|end)\{sloppypar\}|\\(?:linebreak|pagebreak|nolinebreak|nopagebreak)\s*\[[0-4]\]',
    r'\\(?:emergencystretch|lineskip|lineskiplimit)\s*=?\s*(?:%s)(?:\s*\\relax)?' % LENGTH,
    r'\\(?:centering|raggedright|raggedbottom|flushbottom|sloppy|fussy|noindent|newpage|clearpage|pagebreak|FloatBarrier|balance|smallskip|medskip|bigskip|hfill|linebreak|newline|allowbreak|IEEEauthorblockN|IEEEauthorblockA)(?![A-Za-z])',
    r'\\(?:setlength|addtolength)\s*(?:\{\\(?:tabcolsep|arraycolsep|columnsep|emergencystretch)\}|\\(?:tabcolsep|arraycolsep|columnsep|emergencystretch))\s*\{\s*(?:%s)\s*\}' % LENGTH,
    r'\\[vh]space\*?\s*\{\s*(?:%s)\s*\}' % LENGTH,
    r'\\renewcommand\s*\{?\\arraystretch\}?\s*\{\s*(?:0\.[89]\d*|1(?:\.\d+)?)\s*\}',
    r'(?<=\\\\)\s*\[\s*(?:%s)\s*\]' % LENGTH, r'\\[ ,;:]', '~')))
PACKAGES = {'microtype', 'balance', 'array', 'tabularx', 'stfloats', 'dblfloatfix', 'rotating', 'lmodern', 'placeins'}
SPEC = re.compile(r'(?:[lcrXpmb|*\d.\s{}()>]|@\{\}|\\(?:raggedright|raggedleft|centering|arraybackslash)(?![A-Za-z])|%s)*' % LENGTH)
VERBATIM = re.compile(r'\\begin\{(verbatim|Verbatim|BVerbatim|LVerbatim|alltt|minted|lstlisting)\*?\}.*?\\end\{\1\*?\}', re.S)
FLOAT = re.compile(r'\\begin\{(figure|table|algorithm)\}.*?\\end\{\1\}', re.S)
MATHS = re.compile(r'\\begin\{(equation|align|gather|multline|eqnarray)(\*?)\}(.*?)\\end\{\1\2\}', re.S)
OUTSIDE = re.compile(r'\\(?:input|include|subfile|includegraphics|graphicspath|bibliography|addbibresource|lstinputlisting|import)\b[^\n]*?\{\s*(?:\.\.|/|[A-Za-z]:)')
PICTURES = ('.pdf', '.png', '.jpg', '.jpeg', '.eps')


def whole(path, folder, seen):
    """The source with its \\input files, and the literal listings; `seen` collects the files."""
    seen.add(path)
    raw = read_text(path)

    def include(m):
        for p in (folder / m[1].strip(), folder / (m[1].strip() + '.tex')):
            if p.is_file() and p.resolve() not in seen:
                return whole(p.resolve(), folder, seen)
        return m[0]
    literal = VERBATIM.findall(raw) and [m[0] for m in VERBATIM.finditer(raw)] or []
    kept = VERBATIM.sub(lambda m: '\\LITERAL{%s}' % m[0].encode('utf-8').hex(), raw) if literal else raw
    return re.sub(r'\\(?:input|include|subfile)\s*\{([^}]+)\}', include, strip_comments(kept))


def without_columns(s):
    """Leave out the width and the columns of a table, but only if they print nothing."""
    out, at = [], 0
    for m in re.finditer(r'\\begin\{(tabular|tabularx|tabular\*|minipage)\}\s*(?:\[[tbc]\])?\s*', s):
        if m.start() < at:
            continue
        end = m.end()
        for _ in range(1 if m[1] in ('tabular', 'minipage') else 2):
            stop = balanced(s, end) if s[end:end + 1] == '{' else end
            if stop > end and SPEC.fullmatch(s[end + 1:stop - 1]):
                end = stop
        out += [s[at:m.start()], r'\begin{%s}' % ('minipage' if m[1] == 'minipage' else 'tabular')]
        at = end
    return re.sub(r'\\end\{tabular[x*]\}', r'\\end{tabular}', ''.join(out) + s[at:])


def packages(m):
    names = [n.strip() for n in m[2].split(',') if n.strip() not in PACKAGES]
    return m[0] if m[1] and len(names) == len(m[2].split(',')) else r'\usepackage{%s}' % ','.join(names) if names else ''


def tokens(s):
    return re.findall(r'\\[A-Za-z@]+\*?|\\.|[^\W_]+|[^\s{}]', s)


def shape(s):
    """(running source, floats in their order) without the layout commands."""
    s = re.sub(r'\\usepackage\s*(\[[^\]]*\])?\s*\{([^}]*)\}', packages, s)
    s = re.sub(r'\\(begin|end)\{sidewaystable\*?\}', r'\\\1{table}', s)
    s = re.sub(r'\\(begin|end)\{(figure|table|algorithm)\*\}', r'\\\1{\2}', s)
    s = re.sub(r'(\\begin\{(?:figure|table|algorithm)\})\s*\[[htbpH!]*\]', r'\1', s)
    s = re.sub(r'(\\includegraphics)\s*\[((?:\s*(?:width|height)\s*=\s*(?:%s)\s*,?|\s*scale\s*=\s*\d*\.?\d+\s*,?|\s*keepaspectratio\s*,?)*)\]' % LENGTH, r'\1', s)
    s = re.sub(r'(?<=[\[,\s])(?:width|height)\s*=\s*(?:%s)\s*(?=[,\]])' % LENGTH, '', s)  # of a box or a plot
    s = MATHS.sub(lambda m: r'\begin{maths%s}%s\end{maths}' % (m[2], re.sub(r'\\(?:begin|end)\{(?:split|aligned)\}|\\\\|(?<!\\)&', '', m[3]) if m[1] in ('equation', 'multline') else m[1] + m[3]), s)
    s = QUIET.sub(' ', without_columns(s))
    floats = [tokens(m[0]) for m in FLOAT.finditer(s)]
    return tokens(FLOAT.sub(' ', s)), {k: [f for f in floats if f[2] == k] for k in ('figure', 'table', 'algorithm')}


def first_difference(a, b):
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return f'"{" ".join(a[max(0, i - 4):i + 6])}" -> "{" ".join(b[max(0, i - 4):i + 6])}"'


def tex_faults(old, new):
    seen_old, seen_new = set(), set()
    (text, floats), (text2, floats2) = shape(whole(old.resolve(), old.resolve().parent, seen_old)), shape(whole(new.resolve(), new.resolve().parent, seen_new))
    out = [] if text == text2 else [f'SOURCE CHANGED: {first_difference(text, text2)}']
    for kind in floats:
        if len(floats[kind]) != len(floats2[kind]):
            out.append(f'SOURCE CHANGED: {len(floats[kind])} -> {len(floats2[kind])} times {kind}')
        out += [f'SOURCE CHANGED: {kind} {n}: {first_difference(a, b)}' for n, (a, b) in enumerate(zip(floats[kind], floats2[kind]), 1) if a != b]
    read = {p.relative_to(old.resolve().parent) for p in seen_old}
    for p in sorted(old.resolve().parent.rglob('*.tex')):
        name = p.relative_to(old.resolve().parent)
        other = new.resolve().parent / name
        if name not in read and (not other.is_file() or other.read_bytes() != p.read_bytes()):
            out.append(f'FILE CHANGED: {name.as_posix()} (the paper does not read it with \\input)')
    return out


W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
HIDING = re.compile(rb'<w:(?:vanish|webHidden)\b[^>]*>|<w:color [^>]*w:val="(?:[fF]{6}|[eEfF][0-9a-fA-F][eEfF][0-9a-fA-F][eEfF][0-9a-fA-F])"')


def word_parts(path):
    """Printed text of every part of a Word file, paragraph by paragraph, its fields and pictures, and marks that hide letters."""
    parts, hidden = {}, 0
    with zipfile.ZipFile(path) as z:
        for name in sorted(z.namelist()):
            data = z.read(name)
            if name.startswith('word/media/') or name in ('word/numbering.xml', 'word/_rels/document.xml.rels'):
                parts[name] = [data]
            elif name.startswith('word/') and name.endswith('.xml'):
                hidden += len(HIDING.findall(data))
                kept = [''.join(e.text or '' if e.tag in (W + 't', W + 'instrText', W + 'delText') else ' ' if e.tag in (W + 'tab', W + 'br') else '' for e in p.iter()) for p in ElementTree.fromstring(data).iter(W + 'p')]
                parts[name] = [' '.join(t.split()) for t in kept if t.strip()]
    return parts, hidden


def word_faults(old, new):
    (a, hidden), (b, hidden2) = word_parts(old), word_parts(new)
    out = [f'WORD FILE CHANGED: {n}' for n in sorted(a.keys() | b.keys()) if a.get(n, []) != b.get(n, [])]
    return out + ([f'WORD FILE CHANGED: letters were hidden ({hidden} -> {hidden2} places)'] if hidden2 > hidden else [])


def source_faults(old, new):
    return word_faults(old, new) if old.suffix.lower() == '.docx' else tex_faults(old, new)


def outside(folder):
    """Places where the paper reads files that lie outside its folder: the guard cannot protect them."""
    return [f'{p.name}: {m[0]}' for p in sorted(folder.rglob('*.tex')) for m in OUTSIDE.finditer(strip_comments(read_text(p)))]


def twins(before, now):
    """A new picture beside one of the same name and another type: LaTeX may print the new one."""
    stem = lambda n: n.rsplit('.', 1)[0].lower()
    old = Counter(stem(n) for n in before if n.lower().endswith(PICTURES))
    return [f'FILE ADDED: {n} (another picture has this name)' for n in now if n not in before and n.lower().endswith(PICTURES) and old[stem(n)]]
