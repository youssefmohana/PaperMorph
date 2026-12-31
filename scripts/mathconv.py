"""Convert equations between Word (OMML) and LaTeX. Anything not understood is listed in `unknown`, never dropped."""
import re
try:
    from lxml import etree
except ImportError:  # only Word files need it: LaTeX to LaTeX runs with plain Python
    etree = None
from common import M, W, XML_SPACE

GREEK = dict(zip(
    'alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi varpi rho varrho sigma varsigma tau upsilon phi varphi chi psi omega '
    'Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega'.split(),
    'ϵ'.join(['αβγδ', 'εζηθϑικλμνξπϖρϱσςτυϕφχψωΓΔΘΛΞΠΣΥΦΨΩ'])))
SYMBOLS = {**GREEK, **dict(p.split(':') for p in (
    'times:× cdot:⋅ div:÷ pm:± mp:∓ leq:≤ geq:≥ neq:≠ approx:≈ equiv:≡ sim:∼ simeq:≃ cong:≅ propto:∝ ll:≪ gg:≫ '
    'infty:∞ partial:∂ nabla:∇ in:∈ notin:∉ ni:∋ subset:⊂ subseteq:⊆ supset:⊃ supseteq:⊇ cup:∪ cap:∩ setminus:∖ emptyset:∅ varnothing:∅ '
    'forall:∀ exists:∃ neg:¬ land:∧ lor:∨ wedge:∧ vee:∨ to:→ rightarrow:→ leftarrow:← leftrightarrow:↔ Rightarrow:⇒ Leftarrow:⇐ '
    'Leftrightarrow:⇔ mapsto:↦ uparrow:↑ downarrow:↓ implies:⟹ iff:⟺ longrightarrow:⟶ ldots:… cdots:⋯ vdots:⋮ ddots:⋱ dots:… '
    'prime:′ circ:∘ bullet:∙ star:⋆ ast:∗ oplus:⊕ otimes:⊗ odot:⊙ mid:∣ parallel:∥ perp:⊥ angle:∠ ell:ℓ hbar:ℏ Re:ℜ Im:ℑ aleph:ℵ '
    'langle:⟨ rangle:⟩ lfloor:⌊ rfloor:⌋ lceil:⌈ rceil:⌉ lvert:| rvert:| lVert:‖ rVert:‖ Vert:‖ vert:| top:⊤ bot:⊥ vdash:⊢ models:⊨ '
    'checkmark:✓ dagger:† ddagger:‡ triangle:△ square:□ prec:≺ succ:≻ preceq:⪯ succeq:⪰ asymp:≍ doteq:≐ triangleq:≜ coloneqq:≔ '
    'S:§ P:¶ degree:°').split())}
SYMBOLS = {**SYMBOLS, 'leqslant': '⩽', 'geqslant': '⩾', 'blacksquare': '■', 'square': '□', 'Box': '□', 'qedsymbol': '□', 'triangleq': '≜', 'lesssim': '≲', 'gtrsim': '≳', 'le': '≤', 'ge': '≥', 'ne': '≠', 'gets': '←', 'colon': ':', 'lbrace': '{', 'rbrace': '}', '{': '{', '}': '}',
           '%': '%', '&': '&', '#': '#', '_': '_', '$': '$', '|': '‖', 'dotsc': '…', 'dotsb': '⋯', 'backslash': '\\', 'lbrack': '[', 'rbrack': ']'}
BIGOPS = dict(p.split(':') for p in 'sum:∑ prod:∏ coprod:∐ int:∫ iint:∬ iiint:∭ oint:∮ bigcup:⋃ bigcap:⋂ bigoplus:⨁ bigotimes:⨂ bigvee:⋁ bigwedge:⋀'.split())
ACCENTS = {'hat': '\u0302', 'widehat': '\u0302', 'tilde': '\u0303', 'widetilde': '\u0303', 'bar': '\u0304', 'vec': '\u20d7', 'dot': '\u0307',
           'ddot': '\u0308', 'check': '\u030c', 'breve': '\u0306', 'acute': '\u0301', 'grave': '\u0300', 'mathring': '\u030a'}
ACCENTS.update({k.capitalize(): ACCENTS[k] for k in ('hat', 'check', 'tilde', 'acute', 'grave', 'dot', 'ddot', 'breve', 'bar', 'vec') if k in ACCENTS})  # \Bar and its family of amsmath
FUNCS = set('sin cos tan cot sec csc sinh cosh tanh arcsin arccos arctan log ln exp lim max min sup inf arg det dim ker gcd Pr deg liminf limsup argmax argmin'.split())
NATIVE_FUNCS = FUNCS - {'argmax', 'argmin'}
LIMIT_FUNCS = set('lim max min sup inf det gcd Pr liminf limsup argmax argmin'.split())
FONTS = {'mathrm': ('sty', 'p'), 'mathbf': ('sty', 'b'), 'boldsymbol': ('sty', 'bi'), 'bm': ('sty', 'bi'), 'mathit': ('sty', 'i'), 'mathcal': ('scr', 'script'),
         'mathscr': ('scr', 'script'), 'mathbb': ('scr', 'double-struck'), 'mathfrak': ('scr', 'fraktur'), 'mathsf': ('scr', 'sans-serif'), 'mathtt': ('scr', 'monospace')}
SPACES = {',': '\u2009', ':': '\u2005', ';': '\u2004', ' ': ' ', 'quad': '\u2003', 'qquad': '\u2003\u2003', '!': '', '>': '\u2005', 'enspace': '\u2002', 'thinspace': '\u2009'}
IGNORED = {'displaystyle', 'textstyle', 'scriptstyle', 'limits', 'nolimits', 'nonumber', 'notag', 'big', 'Big', 'bigg', 'Bigg', 'bigl', 'bigr', 'Bigl', 'Bigr',
           'biggl', 'biggr', 'Biggl', 'Biggr', 'bigm', 'Bigm', 'centering', 'hfill', 'allowbreak', 'nobreak', 'relax'}
MATRICES = {'matrix': ('', ''), 'pmatrix': '()', 'bmatrix': '[]', 'Bmatrix': '{}', 'vmatrix': '||', 'Vmatrix': '‖‖', 'array': ('', ''), 'smallmatrix': ('', '')}
ROWS = {'aligned', 'align', 'align*', 'split', 'gather', 'gather*', 'gathered', 'eqnarray', 'eqnarray*', 'multline', 'multline*', 'alignat', 'alignat*'}

CHAR_TO_TEX = {}
for _name, _char in {**SYMBOLS, **BIGOPS}.items():
    if len(_char) == 1 and ord(_char) > 126 and _name.isalpha():
        CHAR_TO_TEX.setdefault(_char, '\\' + _name)
CHAR_TO_TEX.update({'·': r'\cdot', '−': '-', '∗': '*', '′': "'", '\u2061': '', '\u200b': '', 'µ': r'\mu', '∅': r'\emptyset', '→': r'\to', '∧': r'\wedge', '∨': r'\vee',
                    '…': r'\ldots', '\u2009': r'\,', '\u2003': r'\quad', '\u2005': r'\:', '\u2004': r'\;', '\u2002': r'\ ', '\xa0': r'\ ', '⊥': r'\perp', '|': '|',
                    'ε': r'\varepsilon', 'ϵ': r'\epsilon', 'φ': r'\varphi', 'ϕ': r'\phi', '~': r'\sim', '%': r'\%', '#': r'\#', '$': r'\$', '_': r'\_', '{': r'\{', '}': r'\}', '&': r'\&'})
TEXT_SPECIAL = {'&': r'\&', '%': r'\%', '$': r'\$', '#': r'\#', '_': r'\_', '{': r'\{', '}': r'\}', '~': r'\textasciitilde{}', '^': r'\textasciicircum{}', '\\': r'\textbackslash{}'}
CHAR_TO_TEX.update({'\\': r'\backslash', '^': r'\text{\textasciicircum{}}'})  # typed signs are printed, they never become commands
FRACTIONS = {'½': r'\frac{1}{2}', '¼': r'\frac{1}{4}', '¾': r'\frac{3}{4}'}


# ---------------------------------------------------------------- Word -> LaTeX
def _val(el, path, default=None):
    node = el.find(path.replace('m:', M))
    return default if node is None else node.get(M + 'val', default if default is not None else '1')


def _on(el, path):
    node = el.find(path.replace('m:', M))
    return node is not None and node.get(M + 'val', '1') not in ('0', 'off', 'false')


def tex_chars(s):
    out = ''
    for c in s:
        t = FRACTIONS.get(c) or CHAR_TO_TEX.get(c, c)
        out += t + (' ' if re.fullmatch(r'\\[A-Za-z]+', t) else '')
    return out


def _kids(el):
    return ''.join(omml_to_latex(c) for c in el if not c.tag.endswith('Pr'))


def _part(el, name):
    node = el.find(M + name)
    return '' if node is None else _kids(node).strip()


def _run_tex(el):
    s = ''.join(t.text or '' for t in el if t.tag in (M + 't', W + 't'))
    if _on(el, 'm:rPr/m:nor'):
        return r'\text{%s}' % ''.join(TEXT_SPECIAL.get(c, c) for c in s) if s.strip() else ('\\ ' if s else '')
    sty, scr = _val(el, 'm:rPr/m:sty'), _val(el, 'm:rPr/m:scr')
    body = tex_chars(s)
    if s.strip() in NATIVE_FUNCS and sty == 'p':
        return '\\' + s.strip() + ' '
    if scr and scr != 'roman':
        name = next((k for k, v in FONTS.items() if v == ('scr', scr)), 'mathrm')
        return '\\%s{%s}' % (name, body.strip())
    if sty in ('b', 'bi') and s.strip():
        return ('\\mathbf{%s}' if sty == 'b' else '\\boldsymbol{%s}') % body.strip()
    if sty == 'p' and re.search('[A-Za-z]', s):
        return '\\mathrm{%s}' % body.strip()
    if re.fullmatch('[A-Za-z]{2,}', s) and sty is None and s in FUNCS:
        return '\\operatorname{%s}' % s
    return body


def _base(s):
    return s if len(s) == 1 or re.fullmatch(r'\\[A-Za-z]+|\\(?:mathbf|mathrm|mathcal|mathbb|text)\{[^{}]*\}', s) else '{%s}' % s


def _delims(el):
    beg, end = _val(el, 'm:dPr/m:begChr', '('), _val(el, 'm:dPr/m:endChr', ')')
    sep = _val(el, 'm:dPr/m:sepChr', '|')
    fix = lambda c: {'': '.', '{': r'\{', '}': r'\}', '‖': r'\|'}.get(c) or tex_chars(c).strip()
    inner = (' ' + tex_chars(sep) + ' ').join(_kids(e).strip() for e in el.findall(M + 'e'))
    cases = re.fullmatch(r'\\begin\{aligned\}(.*)\\end\{aligned\}', inner, re.S)
    if beg == '{' and end == '' and cases:
        return r'\begin{cases}%s\end{cases}' % cases[1]
    return r'\left%s %s \right%s ' % (fix(beg), inner, fix(end))


def _nary(el):
    char = _val(el, 'm:naryPr/m:chr', '∫')
    op = next(('\\' + k for k, v in BIGOPS.items() if v == char), tex_chars(char))
    sub, sup = _part(el, 'sub'), _part(el, 'sup')
    return op + ('_{%s}' % sub if sub else '') + ('^{%s}' % sup if sup else '') + ' ' + _part(el, 'e') + ' '


def _function(el):
    name = _part(el, 'fName')
    plain_name = re.fullmatch(r'(?:\\mathrm\{(\w+)\}|(\w+))', name)
    if plain_name:
        word = plain_name[1] or plain_name[2]
        name = '\\' + word if word in NATIVE_FUNCS else r'\operatorname{%s}' % word
    return name + ' ' + _part(el, 'e') + ' '


def _limit(el, low):
    base, lim = _part(el, 'e'), _part(el, 'lim')
    word = re.fullmatch(r'\\(?:mathrm|operatorname)\{(\w+)\}|\\(\w+)|(\w+)', base)
    word = word and (word[1] or word[2] or word[3])
    if word in FUNCS:
        return (('\\' + word) if word in NATIVE_FUNCS else r'\operatorname*{%s}' % word) + ('_' if low else '^') + '{%s} ' % lim
    if re.match(r'\\(under|over)brace', base):
        return base + ('_' if low else '^') + '{%s} ' % lim
    return (r'\underset{%s}{%s}' if low else r'\overset{%s}{%s}') % (lim, base)


def _group_char(el):
    char, pos = _val(el, 'm:groupChrPr/m:chr', '⏟'), _val(el, 'm:groupChrPr/m:pos', 'bot')
    name = {'⏟': 'underbrace', '⏞': 'overbrace'}.get(char)
    if name:
        return '\\%s{%s}' % (name, _part(el, 'e'))
    return (r'\overset{%s}{%s}' if pos == 'top' else r'\underset{%s}{%s}') % (tex_chars(char).strip(), _part(el, 'e'))


def _accent(el):
    char = _val(el, 'm:accPr/m:chr', '\u0302')
    name = next((k for k, v in ACCENTS.items() if v == char), {'¯': 'bar', '^': 'hat', '~': 'tilde', '→': 'vec', '˙': 'dot'}.get(char, 'hat'))
    inner = _part(el, 'e')
    wide = {'hat': 'widehat', 'tilde': 'widetilde', 'bar': 'overline'}
    return '\\%s{%s}' % (wide.get(name, name) if len(re.sub(r'\\[a-z]+', 'x', inner).strip()) > 1 else name, inner)


def _fraction(el):
    kind = _val(el, 'm:fPr/m:type', 'bar')
    num, den = _part(el, 'num'), _part(el, 'den')
    if kind == 'noBar':
        return r'\genfrac{}{}{0pt}{}{%s}{%s}' % (num, den)
    return '%s/%s' % (_base(num), _base(den)) if kind in ('lin', 'skw') else r'\frac{%s}{%s}' % (num, den)


def _matrix(el):
    rows = [' & '.join(_kids(e).strip() for e in r.findall(M + 'e')) for r in el.findall(M + 'mr')]
    return r'\begin{matrix}%s\end{matrix}' % r' \\ '.join(rows)


def _eq_array(el):
    rows = [_kids(e).strip().replace(r'\&', '&') for e in el.findall(M + 'e')]
    return r'\begin{aligned}%s\end{aligned}' % r' \\ '.join(rows)


def _radical(el):
    deg = '' if _on(el, 'm:radPr/m:degHide') else _part(el, 'deg')
    return r'\sqrt%s{%s}' % ('[%s]' % deg if deg else '', _part(el, 'e'))


OMML = {
    'f': _fraction, 'nary': _nary, 'd': _delims, 'func': _function, 'acc': _accent, 'groupChr': _group_char, 'm': _matrix, 'eqArr': _eq_array, 'rad': _radical, 'r': _run_tex,
    'sSup': lambda e: _base(_part(e, 'e')) + ("%s" if set(_part(e, 'sup')) == {"'"} else '^{%s}') % _part(e, 'sup'),
    'sSub': lambda e: '%s_{%s}' % (_base(_part(e, 'e')), _part(e, 'sub')),
    'sSubSup': lambda e: '%s_{%s}^{%s}' % (_base(_part(e, 'e')), _part(e, 'sub'), _part(e, 'sup')),
    'sPre': lambda e: '{}_{%s}^{%s}%s' % (_part(e, 'sub'), _part(e, 'sup'), _part(e, 'e')),
    'limLow': lambda e: _limit(e, True), 'limUpp': lambda e: _limit(e, False),
    'bar': lambda e: (r'\overline{%s}' if _val(e, 'm:barPr/m:pos', 'bot') == 'top' else r'\underline{%s}') % _part(e, 'e'),
    'borderBox': lambda e: r'\boxed{%s}' % _part(e, 'e'),
}


def omml_to_latex(el):
    if not isinstance(el.tag, str):
        return ''
    if el.tag.startswith(W):
        return ''.join(t.text or '' for t in el.iter(W + 't'))
    name = el.tag.split('}')[1]
    return OMML[name](el) if name in OMML else '' if name.endswith('Pr') else _kids(el)


# ---------------------------------------------------------------- LaTeX -> Word
def E(name, *kids, **props):
    """Build <m:name>; props become <m:namePr><m:key m:val=.../></m:namePr>."""
    el = etree.Element(M + name)
    if props:
        pr = etree.SubElement(el, M + name + 'Pr')
        for k, v in props.items():
            etree.SubElement(pr, M + k).set(M + 'val', v)
    for kid in kids:
        el.append(kid)
    return el


def arg(name, atoms):
    return E(name, *[a for a in atoms])


def run(s, normal=False, sty=None, scr=None):
    el = etree.Element(M + 'r')
    if normal or sty or scr:
        pr = etree.SubElement(el, M + 'rPr')
        if normal:
            etree.SubElement(pr, M + 'nor')
        if scr:
            etree.SubElement(pr, M + 'scr').set(M + 'val', scr)
        if sty:
            etree.SubElement(pr, M + 'sty').set(M + 'val', sty)
    fonts = etree.SubElement(etree.SubElement(el, W + 'rPr'), W + 'rFonts')
    for a in ('ascii', 'hAnsi'):
        fonts.set(W + a, 'Cambria Math')
    t = etree.SubElement(el, M + 't')
    t.text = s
    t.set(XML_SPACE, 'preserve')
    return el


class MathParser:
    TOKEN = re.compile(r'\\(?:operatorname|[hv]space|tag)\*|\\[A-Za-z]+|\\.|[{}^_&]|\s+|.', re.S)

    def __init__(self, tex, unknown=None):
        tex = re.sub(r'(?<!\\)%.*', '', tex)
        self.toks = [t for t in self.TOKEN.findall(tex)]
        self.pos, self.unknown = 0, unknown if unknown is not None else []

    def peek(self, skip=True):
        while skip and self.pos < len(self.toks) and self.toks[self.pos].isspace():
            self.pos += 1
        return self.toks[self.pos] if self.pos < len(self.toks) else None

    def next(self, skip=True):
        tok = self.peek(skip)
        self.pos += 1
        return tok

    def raw_group(self):
        """Text of the next {...} without interpreting it."""
        if self.peek() != '{':
            return self.next() or ''
        self.next()
        depth, out = 1, ''
        while self.pos < len(self.toks):
            tok = self.next(skip=False)
            depth += (tok == '{') - (tok == '}')
            if not depth:
                break
            out += tok
        return out

    def group(self):
        """Atoms of the next argument: {...} or one token."""
        if self.peek() == '{':
            self.next()
            atoms = self.atoms({'}'})
            self.next()
            return atoms
        tok = self.peek()
        return [] if tok is None else self.atom()

    def optional(self):
        if self.peek() != '[':
            return None
        self.next()
        atoms = self.atoms({']'})
        self.next()
        return atoms

    def atoms(self, stop=frozenset()):
        out = []
        while True:
            tok = self.peek()
            if tok is None or tok in stop:
                return out
            out.extend(self.scripted())

    def scripts(self):
        sub = sup = None
        while self.peek() in ('^', '_', "'", r'\limits', r'\nolimits'):
            tok = self.next()
            if tok == '_':
                sub = self.group()
            elif tok == '^':
                sup = (sup or []) + self.group()
            elif tok == "'":
                sup = (sup or []) + [run('′')]
        return sub, sup

    def scripted(self):
        tok = self.peek()
        if tok[1:] in BIGOPS and tok[0] == '\\':
            return self.big_operator(self.next()[1:])
        if (tok[1:] in FUNCS and tok[0] == '\\') or tok in (r'\operatorname', r'\operatorname*'):
            return self.function(self.next())
        base = [run('')] if tok in ('^', '_') else self.atom()
        sub, sup = self.scripts()
        if sub is None and sup is None:
            return base
        braces = base and base[-1].tag == M + 'groupChr'
        if braces:
            return [E('limLow', arg('e', base), arg('lim', sub)) if sub is not None else E('limUpp', arg('e', base), arg('lim', sup))]
        head, last = base[:-1], base[-1:]
        if len(base) > 1:
            head, last = [], base
        if sub is not None and sup is not None:
            return head + [E('sSubSup', arg('e', last), arg('sub', sub), arg('sup', sup))]
        return head + [E('sSub', arg('e', last), arg('sub', sub)) if sup is None else E('sSup', arg('e', last), arg('sup', sup))]

    def next_operand(self):
        tok = self.peek()
        stop = {'}', ']', ')', '&', r'\\', r'\right', r'\end', '=', '+', '-', ',', None}
        return [] if tok in stop else self.scripted()

    def big_operator(self, name):
        sub, sup = self.scripts()
        side = 'subSup' if 'int' in name else 'undOvr'
        props = {'chr': BIGOPS[name], 'limLoc': side, **({} if sub else {'subHide': '1'}), **({} if sup else {'supHide': '1'})}
        return [E('nary', arg('sub', sub or []), arg('sup', sup or []), arg('e', self.next_operand()), **props)]

    def function(self, tok):
        name = self.raw_group() if tok.startswith(r'\operatorname') else tok[1:]
        name = re.sub(r'\\[,;: ]', '\u2009', name)
        base = [run(name, sty='p')]
        sub, sup = self.scripts()
        if sub is not None:
            under = tok == r'\operatorname*' or name in LIMIT_FUNCS
            base = [E('limLow' if under else 'sSub', arg('e', base), arg('lim' if under else 'sub', sub))]
        if sup is not None:
            base = [E('sSup', arg('e', base), arg('sup', sup))]
        operand = self.next_operand()
        return [E('func', arg('fName', base), arg('e', operand))] if operand else base

    def atom(self):
        tok = self.next()
        if tok == '{':
            atoms = self.atoms({'}'})
            self.next()
            return atoms
        if tok[0] != '\\':
            return [run({'-': '−', '*': '∗', '~': ' ', '&': ''}.get(tok, tok))]
        return self.command(tok[1:])

    def command(self, name):
        if name in SYMBOLS:
            return [run(SYMBOLS[name])]
        if name in SPACES:
            return [run(SPACES[name])] if SPACES[name] else []
        if name in IGNORED:
            return []
        if name in FONTS:
            return self.font(name)
        if name in ACCENTS:
            return [E('acc', arg('e', self.group()), chr=ACCENTS[name])]
        method = getattr(self, 'c_' + name, None)
        if method:
            return method()
        if name in BIGOPS or name in FUNCS or name.startswith('operatorname'):
            self.pos -= 1
            return self.scripted()
        self.unknown.append('\\' + name)
        return [run('\\' + name, normal=True)]

    def font(self, name):
        kind, value = FONTS[name]
        atoms = self.group()
        if len(atoms) > 1 and all(a.tag == M + 'r' and a.find(M + 'rPr') is None for a in atoms):
            atoms = [run(''.join(a.find(M + 't').text for a in atoms))]
        for a in [r for x in atoms for r in x.iter(M + 'r')]:
            pr = a.find(M + 'rPr')
            if pr is None:
                pr = etree.Element(M + 'rPr')
                a.insert(0, pr)
            if pr.find(M + 'nor') is None and pr.find(M + kind) is None:
                node = etree.Element(M + kind)
                node.set(M + 'val', value)
                pr.insert(0 if kind == 'scr' else len(pr), node)
        return atoms

    def c_frac(self):
        num, den = self.group(), self.group()
        return [E('f', arg('num', num), arg('den', den))]
    c_dfrac = c_tfrac = c_cfrac = c_frac

    def c_binom(self):
        num, den = self.group(), self.group()
        return [E('d', arg('e', [E('f', arg('num', num), arg('den', den), type='noBar')]))]

    def c_genfrac(self):
        for _ in range(4):
            self.raw_group()
        num, den = self.group(), self.group()
        return [E('f', arg('num', num), arg('den', den), type='noBar')]

    def c_sqrt(self):
        deg = self.optional()
        return [E('rad', arg('deg', deg or []), arg('e', self.group()), **({} if deg else {'degHide': '1'}))]

    def c_text(self):
        s = self.raw_group()
        s = re.sub(r'\$(.*?)\$', lambda m: ''.join(t.text for a in MathParser(m[1], self.unknown).atoms() for t in a.iter(M + 't')), s)
        s = s.replace('``', '“').replace("''", '”')
        return [run(re.sub(r'\\([%&#_$ ])', r'\1', s), normal=True)]
    c_textrm = c_textit = c_textbf = c_mbox = c_textnormal = c_hbox = c_texttt = c_textsc = c_text

    def c_ensuremath(self):
        return self.group()

    def c_overline(self):
        return [E('bar', arg('e', self.group()), pos='top')]

    def c_underline(self):
        return [E('bar', arg('e', self.group()), pos='bot')]

    def c_underbrace(self):
        return [E('groupChr', arg('e', self.group()), chr='⏟', pos='bot', vertJc='top')]

    def c_overbrace(self):
        return [E('groupChr', arg('e', self.group()), chr='⏞', pos='top', vertJc='bot')]

    def c_overset(self):
        lim, base = self.group(), self.group()
        return [E('limUpp', arg('e', base), arg('lim', lim))]
    c_stackrel = c_overset

    def c_underset(self):
        lim, base = self.group(), self.group()
        return [E('limLow', arg('e', base), arg('lim', lim))]

    def c_boxed(self):
        return [E('borderBox', arg('e', self.group()))]

    def c_phantom(self):
        self.group()
        return []
    c_vphantom = c_hphantom = c_phantom

    def c_label(self):
        self.raw_group()
        return []
    c_hspace = c_vspace = c_label

    def c_tag(self):
        return [run('(%s)' % self.raw_group(), normal=True)]

    def c_not(self):
        return [run({'=': '≠', r'\in': '∉'}.get(self.next(), '¬'))]

    def c_pmod(self):
        return [run('(mod ', sty='p'), *self.group(), run(')')]

    def delimiter(self):
        tok = self.next()
        return '' if tok == '.' else SYMBOLS.get(tok[1:], tok) if tok[0] == '\\' else tok

    def c_left(self):
        beg, parts = self.delimiter(), [[]]
        while self.peek() not in (r'\right', None):
            if self.peek() == r'\middle':
                self.next()
                parts[-1].append(run(self.delimiter()))
            else:
                parts[-1].extend(self.scripted())
        self.next()
        return [E('d', arg('e', parts[0]), begChr=beg, endChr=self.delimiter() if self.peek() else '')]

    def rows(self, env):
        rows = [[[]]]
        while self.peek() not in (r'\end', None):
            tok = self.peek()
            if tok == '&':
                self.next()
                rows[-1].append([])
            elif tok == r'\\':
                self.next()
                if self.peek() == '[':
                    self.optional()
                rows.append([[]])
            elif tok in (r'\hline', r'\toprule', r'\midrule', r'\bottomrule'):
                self.next()
            else:
                rows[-1][-1].extend(self.scripted())
        self.next()
        self.raw_group()
        return rows if any(rows[-1]) else rows[:-1]

    def c_begin(self):
        env = self.raw_group()
        if env == 'array' or env.startswith('alignat'):
            self.raw_group()
        rows = self.rows(env)
        if env in MATRICES:
            beg, end = MATRICES[env]
            width = max(map(len, rows), default=0)
            grid = E('m', *[E('mr', *[arg('e', c) for c in r + [[]] * (width - len(r))]) for r in rows])
            return [E('d', arg('e', [grid]), begChr=beg, endChr=end)] if beg else [grid]
        gap = '&\u2003' if env in ('cases', 'dcases') else '&'  # Word shows no space at & by itself
        lines = [arg('e', [a for i, cell in enumerate(r) for a in ([run(gap)] if i else []) + cell]) for r in rows]
        array = E('eqArr', *lines)
        if env in ('cases', 'dcases'):
            return [E('d', arg('e', [array]), begChr='{', endChr='')]
        if env not in ROWS:
            self.unknown.append('environment ' + env)
        return [array]


def latex_to_omml(tex, unknown=None, display=False):
    """Return an <m:oMath> (or <m:oMathPara> when display) for a LaTeX formula without its $ or environment."""
    parser = MathParser(tex, unknown)
    atoms = []
    while parser.peek() is not None:
        if parser.peek() in ('}', '&', r'\\'):
            parser.next()
            continue
        atoms.extend(parser.scripted())
    math = E('oMath', *atoms)
    return E('oMathPara', math) if display else math
