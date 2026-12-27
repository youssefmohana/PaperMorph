"""Parts of a LaTeX paper that are kept as LaTeX, because they would lose their form as plain text:
algorithms, and figures that are drawn or typed in LaTeX instead of coming from an image file.

keep(reader, env, body) makes the block; setup(preamble, used) finds the packages and definitions it needs; written(block, inline) gives the LaTeX back."""
import re

from tex_source import balanced

ALGORITHMS = ('algorithm', 'algorithmic', 'algorithm2e', 'procedure', 'function')
DRAWINGS = ('tikzpicture', 'forest', 'pgfpicture', 'tikzcd', 'circuitikz')
FIGURES = ('figure', 'wrapfigure', 'sidewaysfigure', 'teaserfigure', 'SCfigure')
FOR_ALGORITHMS = {'algorithm', 'algorithmic', 'algorithmicx', 'algpseudocode', 'algpseudocodex', 'algcompatible', 'algorithm2e', 'algpascal', 'algc'}
FOR_DRAWINGS = {'tikz', 'pgfplots', 'pgfplotstable', 'pgf', 'forest', 'tikz-cd', 'circuitikz', 'tcolorbox', 'xcolor', 'color', 'colortbl', 'listings', 'fancyvrb', 'mdframed', 'framed', 'soul', 'fontawesome', 'fontawesome5', 'multicol', 'tabularx', 'makecell', 'enumitem'}
SETTING = re.compile(r'\\(?:alg[A-Za-z]+|SetK[A-Za-z]*|SetAlg[A-Za-z]*|SetArg[A-Za-z]*|SetFunc[A-Za-z]*|SetCommentSty|SetNl[A-Za-z]*|SetInd|SetVlineSty|SetAlFnt|DontPrintSemicolon|PrintSemicolon|LinesNumbered|LinesNotNumbered|RestyleAlgo|SetStartEndCondition|IncMargin|DecMargin'
                     r'|(?:re)?newcommand\*?\s*\{?\s*\\(?:alg[A-Za-z]*|listalgorithm[A-Za-z]*|Comment)\s*\}?|floatname\s*\{algorithm\})(?![A-Za-z])')
DRAW_SETTING = re.compile(r'\\(?:usetikzlibrary|usepgfplotslibrary|pgfplotsset|tikzset|tikzstyle|pgfdeclarelayer|pgfsetlayers|tcbset|tcbuselibrary|newtcolorbox|renewtcolorbox|newtcblisting|newtcbox|DeclareTCBListing|DeclareTColorBox|definecolor|colorlet|lstset|lstdefinestyle|lstdefinelanguage|newmdenv|mdfsetup|newsavebox)(?![A-Za-z])')
ENVIRONMENT = re.compile(r'\\(?:re)?newenvironment\*?\s*\{(\w+)\*?\}')
CALL = re.compile(r'\\(?:[a-zA-Z]*[cC]ite[a-zA-Z]*|ref|eqref|autoref|cref|Cref|pageref|nameref)\*?\s*(?:\[[^\]]*\]\s*){0,2}\{[^{}]*\}')
OPEN, CLOSE = '\ue140', '\ue141'  # the place of a citation or cross-reference; the template decides how it is written


def with_places(reader, tex):
    """The LaTeX with a mark for each citation and cross-reference, and these as runs, read like those of the text."""
    runs = []

    def store(m):
        found = [r for r in reader.inlines(m[0]) if r['t'] in ('cite', 'ref')]
        if len(found) != 1:
            return m[0]
        runs.append(found[0])
        return f'{OPEN}{len(runs) - 1}{CLOSE}'
    return CALL.sub(store, tex), runs


def keep(reader, env, body):
    """The block of an algorithm or of a drawing outside a figure."""
    tex, runs = with_places(reader, '\\begin{%s}%s\\end{%s}' % (env, body, env))
    captioned = env.rstrip('*') in ALGORITHMS and '\\caption' in body
    label = re.search(r'\\label\{([^}]*)\}', body[body.find('\\caption'):]) if captioned else None
    return {'type': 'code', 'text': body.strip('\n'), 'tex': tex, 'inl': runs, 'algorithm': captioned, 'label': label[1] if label else None}


def keep_figure(reader, env, body, block):
    """A figure without an image file keeps its LaTeX next to what was read of it."""
    if block['images'] or '\\includegraphics' in body:
        return block
    body = re.sub(r'^(?:\s*\[[^\]]*\])?\s*\{[^{}]*\}(?:\s*\{[^{}]*\})?', '', body) if env.startswith('wrap') else body
    name = 'figure*' if env.endswith('*') or env.startswith('teaser') else 'figure'
    tex, runs = with_places(reader, '\\begin{%s}%s\\end{%s}' % (name, body, name))
    return {**block, 'tex': tex, 'inl': runs}


def written(block, inline, columns=1):
    """In a template with two columns, a figure that was measured with the whole text width gets that width again."""
    tex = re.sub(f'{OPEN}(\\d+){CLOSE}', lambda m: inline([block['inl'][int(m[1])]]), block['tex'])
    if columns == 2 and re.search(r'\\textwidth|\\begin\{(?:tcolorbox|tikzpicture|tabular|longtable)|\d\s*cm\}', tex):
        tex = re.sub(r'(\\(?:begin|end)\{figure)\}', r'\1*}', tex)
    return tex + '\n'


def arguments_end(s, i):
    """Index after the arguments of a setting: groups, options, names such as \\algorithmicfor, and '=[..]' of \\tikzstyle."""
    while m := re.compile(r'[ \t]*=?[ \t]*(?:\n[ \t]*)?(?=[\[{])|[ \t]*\\alg[A-Za-z]+').match(s, i):
        i = m.end()
        if s[i:i + 1] in ('{', '['):
            i = balanced(s, i, '{}' if s[i] == '{' else '[]')
    return i


def setup(preamble, kept):
    """Lines the new main file needs for the kept blocks, in the order of the paper."""
    tex = ' '.join(b['tex'] for b in kept)
    drawn = any(b['type'] == 'figure' or not re.match(r'\\begin\{(?:%s)\*?\}' % '|'.join(ALGORITHMS), b['tex']) for b in kept)
    packages = FOR_ALGORITHMS | (FOR_DRAWINGS if drawn else set())
    found = [(m.start(), m.end()) for pattern in (SETTING, *([DRAW_SETTING] if drawn else [])) for m in pattern.finditer(preamble)]
    found += [(m.start(), m.end()) for m in ENVIRONMENT.finditer(preamble) if '\\begin{%s}' % m[1] in tex]
    lines, last = [(a, preamble[a:arguments_end(preamble, b)]) for a, b in found], 0
    for m in re.finditer(r'\\(?:usepackage|RequirePackage)\s*(\[[^\]]*\])?\s*\{([^}]*)\}', preamble):
        names = [n.strip() for n in m[2].split(',') if n.strip() in packages]
        lines += [(m.start(), '\\usepackage%s{%s}' % (m[1] or '', ','.join(names)))] if names else []
    out = []
    for at, text in sorted(lines):
        if at >= last:  # not a setting inside the arguments of another one
            out.append(text)
            last = at + len(text) if not text.startswith('\\usepackage') else last
    return out
