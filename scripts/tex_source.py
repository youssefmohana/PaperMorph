"""LaTeX source before it is read: comments, \\input files and the author's own macros."""
import re
from pathlib import Path

from common import INPUTENC, inside, read_text
from tex_lists import one_form

DROP0 = set('FloatBarrier centering raggedright raggedleft noindent indent maketitle newpage clearpage cleardoublepage pagebreak nopagebreak bigskip medskip smallskip par hfill vfill tiny scriptsize footnotesize small normalsize large Large LARGE huge Huge normalfont rmfamily sffamily mdseries upshape selectfont '
            'toprule midrule bottomrule hline appendix appendices balance flushbottom raggedbottom sloppy fussy frenchspacing protect relax break nobreak allowbreak leavevmode null strut ignorespaces unskip and AND And IEEEpeerreviewmaketitle endfirsthead endhead endfoot endlastfoot '
            'printbibliography tableofcontents listoffigures listoftables onecolumn twocolumn linenumbers doublespacing singlespacing frontmatter mainmatter backmatter arraybackslash xspace bf it em hrulefill dotfill ttfamily itshape bfseries scshape columnbreak qed qedhere affiliations emails name addr center makeatletter makeatother begingroup endgroup bgroup egroup'.split())


def verb_text(m):
    return r'\texttt{%s}' % re.sub(r'[\\{}$&#%_~^]', lambda c: {'\\': r'\textbackslash{}', '~': r'\textasciitilde{}', '^': r'\textasciicircum{}'}.get(c[0], '\\' + c[0]), m[3])


CODE = r'\\begin\s*\{((?:verbatim|Verbatim|BVerbatim|LVerbatim|alltt|lstlisting|minted)\*?)\}.*?\\end\s*\{\%d\}'  # printed letter for letter
LITERAL = re.compile(r'(?P<skip>(?<!\\)(?:\\\\)*%[^\n]*|\\(?:url|href|path|nolinkurl)\s*\{[^{}\n]*\})|\\(?:verb|lstinline)\*?([^A-Za-z\s{*])(.*?)\2|' + CODE % 4, re.S)
CONDITION = re.compile(r'\\(if[A-Za-z@]*|else|fi)(?![A-Za-z@])')
NO_CONDITION = re.compile(r'if(?:f|thenelse|blank|notblank|toggle|bool|str\w+|def\w+|cs\w+|num\w+|dim\w+|boolexpr)')  # these need no \\fi


def without_switched_off(s):
    r"""\iffalse .. \else .. \fi as LaTeX prints it: only the part behind \else."""
    at = 0
    while m := re.compile(r'\\iffalse(?![A-Za-z@])').search(s, at):
        depth, other, end = 0, None, None
        for t in CONDITION.finditer(s, m.start()):
            if t[1].startswith('if'):
                depth += not NO_CONDITION.fullmatch(t[1]) or t[1] == 'ifdefined'
            elif t[1] == 'else':
                other = t if depth == 1 and not other else other
            else:
                depth -= 1
                if not depth:
                    end = t
                    break
        if not end:
            at = m.end()  # its \fi stands in another file
            continue
        s = s[:m.start()] + (s[other.end():end.start()] if other else '') + s[end.end():]
        at = m.start()
    return s


def strip_comments(s):
    verb = []

    def literal(m):
        if m['skip'] is not None:
            return m[0]
        if m[4]:
            verb.append(m[0])
            return '\x00%d\x00' % (len(verb) - 1)
        return verb_text(m) if '\n' not in m[3] else m[0]
    s = LITERAL.sub(literal, s)
    s = re.sub(r'\\(?:url|href|path|nolinkurl)\s*\{[^{}\n]*\}', lambda m: m[0].replace('%', '\x01'), s)  # % is a normal character there
    s = re.sub(r'(?m)^[ \t]*%.*\n?', '', s)
    s = re.sub(r'(?<!\\)((?:\\\\)*)%.*\n[ \t]*(?=\n)', r'\1\n', s)  # an empty line after a comment still ends the paragraph
    s = re.sub(r'(?<!\\)((?:\\\\)*)%.*\n?[ \t]*', r'\1', s).replace('\x01', '%')
    s = without_switched_off(re.sub(r'\\begin\{comment\}.*?\\end\{comment\}', '', s, flags=re.S))
    return re.sub(r'\x00(\d+)\x00', lambda m: verb[int(m[1])], s)


def balanced(s, i, pair='{}'):
    """Index just after the group that opens at s[i]."""
    depth, k = 0, i
    while k < len(s):
        if s[k] == '\\':
            k += 2
            continue
        depth += (s[k] == pair[0]) - (s[k] == pair[1])
        k += 1
        if not depth:
            return k
    return len(s)


def expand_inputs(path, report, root=None, depth=0, encoding=None, top=None):
    path = Path(path)
    root = root or path.parent
    raw = read_text(path, encoding)
    declared = re.search(r'\\usepackage\[([\w-]+)\]\{inputenc\}', raw)
    encoding, top = declared[1] if declared and declared[1] in INPUTENC else encoding, top or root
    text = strip_comments(raw)

    def include(m):
        name = m[1].strip()
        found = next((p for p in (root / name, root / (name + '.tex'), path.parent / name, path.parent / (name + '.tex')) if p.is_file() and inside(top, p)), None)
        if found is None or depth > 8:
            report.append(f'\\input file not found: {name}')
            return ''
        return expand_inputs(found, report, root, depth + 1, encoding, top)
    return re.sub(r'\\(?:input|include|subfile)\s*\{([^}]+)\}', include, text)


LENGTH = re.compile(r'\\(?:lineskiplimit|lineskip|emergencystretch|hangindent|hangafter|parindent|parskip|baselineskip|leftskip|rightskip|tabcolsep|arraycolsep|abovedisplayskip|belowdisplayskip|textfloatsep|floatsep|intextsep|hsize|itemsep|topsep|vskip|hskip|kern)(?![A-Za-z])[ \t]*=?[ \t]*-?(?:[\d.]+[ \t]*(?:pt|em|ex|cm|mm|in|bp|pc|sp)?|[\d.]*\\[A-Za-z]+)(?:[ \t]*(?:plus|minus)[ \t]*-?[\d.]+[ \t]*(?:pt|em|ex|cm|mm|in|fill?))*')


def without_lengths(s):
    """Plain TeX that prints nothing: distances such as \\hangindent=1em. A row that ends with \\cr ends like any other, and \\if.. is settled."""
    s = re.sub(r'(?<!\\)\\cr(?![A-Za-z])', r'\\\\', LENGTH.sub('', closed_groups(common_forms(s))))
    return settle_counters(re.sub(r'\\let\s*\\(?:thefootnote|\w*footnote)\s*=?\s*\\\w+', '', settle_ifs(s)))


def common_forms(s):
    """Other ways to write the same command: \\begin {abstract}, \\multirow{2}*{..}, and the title commands of some journals."""
    s = one_form(s)
    s = re.sub(r'\\(begin|end)[ \t]+\{', r'\\\1{', re.sub(r'\\suppressfloats(?![A-Za-z])\s*(?:\[\w\])?|\\balance(?![A-Za-z])|\\IEEEtrigger(?:atref|cmd)\s*\{(?:[^{}]|\{[^{}]*\})*\}|\\bstctlcite\s*(?:\[[^\]]*\])?\{[^}]*\}', '', s))
    s = re.sub(r'(\\multirow\s*\{[^{}]*\})\s*\*\s*\{', r'\1{*}{', s)
    s = apart(re.sub(r'(&\s*)\$\$(?=\s*(?:&|\\\\))', r'\1', s))  # an empty formula in a cell
    theorems = '|'.join({'theorem', 'lemma', 'corollary', 'proposition', 'definition', *re.findall(r'\\newtheorem\*?\s*\{(\w+)\}', s)})
    s = re.sub(r'(\\begin\{(?:%s)\}\s*(?:\[[^\]]*\])?)(?!\s*(?:\[|\\label))((?:(?!\\begin|\\end|\\label).){1,2000}?)(\\label\s*\{[^{}]*\})' % theorems, r'\1\3\2', s, flags=re.S)  # the label of a theorem may stand behind its text
    s = re.sub(r'\\icmltitle\s*(?=\{)', r'\\title', re.sub(r'\\KeyWords\s*(?=\{)', r'\\keywords', s))
    return re.sub(r'\\altaffilmark\s*(?=\{)', r'\\textsuperscript', re.sub(r'\\altaffiltext\s*\{([^{}]*)\}\s*\{', r'\\affiliation{\\textsuperscript{\1}', s))


def apart(s):
    """$a$$b$ is two formulas in a line, not the start of a display: a {} goes between them."""
    head, found, body = s.partition(r'\begin{document}')
    if not found:
        return s
    state = {'inline': False}

    def sign(m):
        if m[0][0] == '\\':
            return m[0]
        if m[0] == '$':
            state['inline'] = not state['inline']
        elif m[0] == '$$' and state['inline']:
            return '${}$'
        elif m[0][0] == '\n':  # a formula in a line never holds an empty line
            state['inline'] = False
        return m[0]
    return head + found + re.sub(r'\\.|\$\$|\$|\n[ \t]*\n', sign, body, flags=re.S)


def closed_groups(s):
    """A brace that is opened and never closed does not trouble LaTeX, but it would hide the rest of the paper from a reader that matches braces."""
    head, found, body = s.partition(r'\begin{document}')
    if not found:
        return s
    waiting = []
    for m in re.finditer(r'\\.|[{}]', body, re.S):
        if m[0] == '{':
            waiting.append(m.start())
        elif m[0] == '}' and waiting:
            waiting.pop()
    for i in reversed(waiting):
        body = body[:i] + body[i + 1:]
    return head + found + body


def settle_counters(s):
    """Counters that the author made and counts by hand: \\newcounter{Aff} \\stepcounter{Aff} \\affil[\\theAff]{..}. Each \\theAff becomes its number."""
    values = {n: 0 for n in re.findall(r'\\newcounter\s*\{(\w+)\}(?!\s*\[)', s)}
    inside = ' '.join(re.findall(r'\\(?:(?:re)?newcommand|def|(?:re)?newenvironment|providecommand|newtheorem|NewDocumentCommand)\b.*', s) + re.findall(r'\\refstepcounter\s*\{\w+\}|\\usecounter\s*\{\w+\}', s))
    values = {n: 0 for n in values if n.isalpha() and not re.search(r'(?<![A-Za-z])(?:the)?%s(?![A-Za-z])' % n, inside)}
    if not values:
        return s
    names = '|'.join(sorted(values, key=len, reverse=True))
    number = r'\{\s*(-?\d+|\\(?:the|value\s*\{)\s*(?:%s)\}?)\s*\}' % names

    def step(m):
        if m['new']:
            return ''
        if m['shown']:
            return str(values[m['shown']])
        name = m['step'] or m['name']
        given = re.sub(r'\\the|\\value\s*\{|[\s}]', '', m['by'] or '1')
        given = values[given] if given in values else int(given)
        values[name] = given if m['what'] == 'set' else values[name] + given
        return ''
    return re.sub(r'\\newcounter\s*\{(?P<new>%s)\}|\\stepcounter\s*\{(?P<step>%s)\}|\\(?P<what>set|addto)counter\s*\{(?P<name>%s)\}\s*%s|\\the(?P<shown>%s)(?![A-Za-z])' % (names, names, names, number.replace('(-?', '(?P<by>-?', 1), names), step, s)


NO_FI = ('iff', 'ifthenelse', 'iftoggle', 'ifbool', 'ifblank', 'ifstrequal', 'ifstrempty', 'ifdefstring', 'ifdefempty')  # they have no \fi


def end_of_if(s, start):
    r"""(its \else or None, its \fi or None) for the condition that begins before `start`."""
    depth, middle = 1, None
    for t in re.compile(r'\\(if[A-Za-z@]*|else|fi)(?![A-Za-z@])[ \t]*').finditer(s, start):
        if t[1] in NO_FI:
            continue
        depth += t[1].startswith('if') - (t[1] == 'fi')
        middle = t if t[1] == 'else' and depth == 1 and not middle else middle
        if not depth:
            return middle, t
    return middle, None


def settle_ifs(s):
    r"""The author's own switches, in the order of the text: \newif\ifdraft, \drafttrue, \ifdraft A \else B \fi.
    \ificcvfinal and the like come from the class: the final version."""
    on = {n: n.endswith('final') for n in re.findall(r'\\if(\w+final)\b', s)} | {n: False for n in re.findall(r'\\newif\s*\\if([A-Za-z]+)', s)}
    if not on:
        return s
    names = '|'.join(map(re.escape, on))
    step = re.compile(r'\\newif\s*\\if[A-Za-z]+|\\(?P<name>%s)(?P<value>true|false)(?![A-Za-z])|\\if(?P<asked>%s)(?![A-Za-z])[ \t]*' % (names, names))
    pos = 0
    while m := step.search(s, pos):
        pos, keep, after = m.start(), '', m.end()
        if m['name']:
            on[m['name']] = m['value'] == 'true'
        elif m['asked']:
            middle, end = end_of_if(s, m.end())
            if not end:
                pos = m.end()
                continue
            yes, no = s[m.end():(middle or end).start()], s[middle.end():end.start()] if middle else ''
            keep, after = yes if on[m['asked']] else no, end.end()
        s = s[:pos] + keep + s[after:]
    return s


UNIT = dict(x.split(':') for x in ('metre:m meter:m gram:g second:s ampere:A kelvin:K mole:mol candela:cd hertz:Hz newton:N pascal:Pa joule:J watt:W coulomb:C volt:V farad:F ohm:Ω siemens:S weber:Wb tesla:T henry:H '
    'lumen:lm lux:lx becquerel:Bq gray:Gy sievert:Sv katal:kat litre:L liter:L hour:h minute:min day:d tonne:t hectare:ha bar:bar bit:bit byte:B decibel:dB electronvolt:eV dalton:Da percent:% degree:° celsius:°C degreeCelsius:°C '
    'arcminute:′ arcsecond:″ angstrom:Å radian:rad steradian:sr neper:Np mmHg:mmHg kg:kg km:km cm:cm mm:mm um:µm nm:nm ms:ms us:µs ns:ns kHz:kHz MHz:MHz GHz:GHz Hz:Hz kW:kW MW:MW kWh:kWh mL:mL ml:ml mol:mol kPa:kPa MPa:MPa mV:mV kV:kV mA:mA dB:dB').split())
PREFIX = dict(x.split(':') for x in 'yocto:y zepto:z atto:a femto:f pico:p nano:n micro:µ milli:m centi:c deci:d deca:da hecto:h kilo:k mega:M giga:G tera:T peta:P exa:E zetta:Z yotta:Y'.split())
POWER = {'squared': '2', 'cubed': '3'}


def unit_text(tex, own):
    """'\\metre\\per\\second\\squared' -> 'm s' with raised numbers, as the package siunitx prints it by default."""
    if '\\' not in tex:
        return re.sub(r'\^\{?(-?\d+)\}?', r'\\textsuperscript{\1}', tex.replace('.', '~').replace('~~', '~'))
    out, prefix, sign, ahead = [], '', '', ''
    for name, power, other in re.findall(r'\\(?!tothe|raiseto)([A-Za-z]+)|\\(?:tothe|raiseto)\s*\{(-?\d+)\}|([^\\\s{}]+)', tex):
        if name == 'per':
            sign = '-'
        elif name in PREFIX:
            prefix = PREFIX[name]
        elif name in ('square', 'cubic'):
            ahead = '2' if name == 'square' else '3'
        elif (name in POWER or power) and out:
            out[-1] = (out[-1][0], out[-1][1].rstrip('1') + (POWER.get(name) or power))
        else:
            found = own.get(name) or UNIT.get(name) or other
            if not found:
                return None
            out.append((prefix + found.replace('%', r'\%'), sign + (ahead or ('1' if sign else ''))))
            prefix, sign, ahead = '', '', ''
    return '~'.join(u + (r'\textsuperscript{%s}' % p if p else '') for u, p in out)


def expand_units(s, report):
    """Numbers and units of the package siunitx as plain text."""
    own = {m[1]: unit_text(m[2], {}) or m[2] for m in re.finditer(r'\\DeclareSIUnit\s*(?:\[[^\]]*\])?\s*\{?\\([A-Za-z]+)\}?\s*\{([^{}]*)\}', s)}
    s = re.sub(r'\\DeclareSIUnit\s*(?:\[[^\]]*\])?\s*\{?\\[A-Za-z]+\}?\s*\{[^{}]*\}|\\sisetup\s*\{(?:[^{}]|\{[^{}]*\})*\}', '', s)
    group = r'\s*\{((?:[^{}]|\{[^{}]*\})*)\}'
    number = lambda x: re.sub(r'\s*(?:\\pm|\+-)\s*', '~±~', re.sub(r'[eE](-?\d+)$', r'~×~10\\textsuperscript{\1}', x.strip()))

    def build(m):
        name, args = m[1], [x for x in m.groups()[1:] if x is not None]
        unit = unit_text(args[-1], own) if name not in ('num', 'numrange', 'ang') else ''
        if unit is None:
            report.append(f'unit not known, look at it: {m[0]}')
            return m[0]
        gap = lambda v: v + ('' if not unit or unit.startswith('°') and not unit.startswith('°C') else '~') + unit
        if name in ('si', 'unit'):
            text = unit
        elif name == 'ang':
            text = ''.join(v + sign for v, sign in zip(args[0].split(';'), '°′″') if v)
        elif 'range' in name:
            text = gap(number(args[0])) + ' to ' + gap(number(args[1]))
        else:
            text = gap(number(args[0]))
        return r'\mbox{%s}' % text if 'range' not in name else text
    for names, n in (('SIrange|qtyrange', 3), ('numrange|SI|qty', 2), ('num|ang|si|unit', 1)):
        s = re.sub(r'\\(%s)(?![A-Za-z])\s*(?:\[[^\]]*\])?' % names + group * n, build, s)
    return s


DEFINITION = re.compile(r'\\(?:(?:re)?newcommand|providecommand|DeclareRobustCommand|DeclareMathOperator)\*?\s*(?:\{\s*\\[A-Za-z@]+\s*\}|\\[A-Za-z@]+)\s*(?:\[\d\]\s*)?(?:\[[^\]]*\]\s*)?(?=\{)|\\def\s*\\[A-Za-z@]+\s*(?:#\d\s*)*(?=\{)')


def without_definitions(s):
    """The text without its \\newcommand and \\def lines, which print nothing: some papers load their macros after \\begin{document}."""
    while m := re.search(r'\\(?:re)?newenvironment\*?\s*\{\w+\*?\}\s*(?:\[[^\]]*\]\s*){0,2}(?=\{)', s):
        rest = re.compile(r'\s*').match(s, balanced(s, m.end())).end()  # the beginning, then the end of the environment
        s = s[:m.start()] + s[balanced(s, rest) if s[rest:rest + 1] == '{' else rest:]
    out, pos = [], 0
    while m := DEFINITION.search(s, pos):
        out.append(s[pos:m.start()])
        pos = balanced(s, m.end())
    return re.sub(r'\\let\s*\\[A-Za-z@]+\s*=?\s*\\[A-Za-z@]+', '', ''.join(out) + s[pos:])


def read_macros(s):
    macros = {}
    for m in re.finditer(r'\\(?:re)?(?:newcommand|providecommand|DeclareRobustCommand)\*?\s*(?:\{\s*)?\\([A-Za-z]+)\s*\}?\s*(?:\[(\d)\])?(\[[^\]]*\])?\s*(?=\{)', s):
        end = balanced(s, m.end())
        macros[m[1]] = (int(m[2] or 0), m[3][1:-1] if m[3] else None, s[m.end() + 1:end - 1])
    for m in re.finditer(r'\\def\s*\\([A-Za-z]+)\s*(?=\{)', s):
        macros[m[1]] = (0, None, s[m.end() + 1:balanced(s, m.end()) - 1])
    for m in re.finditer(r'\\DeclareMathOperator(\*?)\s*\{?\\([A-Za-z]+)\}?\s*(?=\{)', s):
        macros[m[2]] = (0, None, r'\operatorname%s{%s}' % (m[1], s[m.end() + 1:balanced(s, m.end()) - 1]))
    macros = {k: (n, d, '' if not n else '#1') if '@setfontsize' in body else (n, d, body) for k, (n, d, body) in macros.items()}  # a letter size of the author
    macros = {k: v for k, v in macros.items() if not re.search(r'\\%s(?![A-Za-z@])' % re.escape(k), v[2])}  # it wraps the command of the same name
    return {k: v for k, v in macros.items() if k not in DROP0 and k not in ('section', 'subsection', 'subsubsection', 'paragraph', 'subparagraph') and not k.startswith('the')}


def settle_choices(s):
    r"""\ifthenelse{\isempty{x}}{A}{B} of a macro: A or B, now that the argument is known."""
    choice = re.compile(r'\\ifthenelse\s*\{\s*\\(?:isempty|equal\s*\{\s*\})\s*(?=\{)')
    pos = 0
    while m := choice.search(s, pos):
        tested = balanced(s, m.end())
        ends = [balanced(s, m.start() + s[m.start():].index('{'))]
        for _ in range(2):
            start = re.compile(r'\s*').match(s, ends[-1]).end()
            if s[start:start + 1] != '{':
                break
            ends.append(balanced(s, start))
        if len(ends) < 3 or '#' in s[m.end():tested]:
            pos = m.end()
            continue
        yes, no = (s[a:b].strip()[1:-1] for a, b in zip(ends, ends[1:]))
        s = s[:m.start()] + (no if s[m.end() + 1:tested - 1].strip() else yes) + s[ends[-1]:]
        pos = m.start()
    return s


def expand_macros(s, macros):
    if not macros:
        return s
    pattern = re.compile(r'\\(%s)(?![A-Za-z@])' % '|'.join(sorted(map(re.escape, macros), key=len, reverse=True)))
    for _ in range(12):
        out, pos, hit = '', 0, False
        for m in iter(lambda: pattern.search(s, pos), None):
            n, default, body = macros[m[1]]
            out, i, args, hit = out + s[pos:m.start()], m.end(), [], True
            if default is not None:
                opt = re.compile(r'\s*\[').match(s, i)
                args.append(s[opt.end():balanced(s, opt.end() - 1, '[]') - 1] if opt else default)
                i = balanced(s, opt.end() - 1, '[]') if opt else i
            while len(args) < n:
                i = re.compile(r'\s*').match(s, i).end()
                end = balanced(s, i) if s[i:i + 1] == '{' else i + 1
                args.append(s[i + 1:end - 1] if s[i:i + 1] == '{' else s[i:end])
                i = end
            text = re.sub(r'#(\d)', lambda q: args[int(q[1]) - 1] if int(q[1]) <= len(args) else '', body)
            glue = re.match(r'\s', s[i:i + 1]) and not n and re.search(r'\\[A-Za-z]+$', text)
            out += text + (' ' if glue else '')
            pos = i if n or glue else re.compile(r'[ \t]*').match(s, i).end() if not re.search(r'\\xspace$', text) else i
        s = settle_choices(out + s[pos:])
        if not hit:
            break
    return s.replace(r'\xspace', '')
