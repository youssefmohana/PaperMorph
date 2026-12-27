"""Write paper.json as LaTeX: one body file per section, front.tex, references.bib and figures/.

usage: python write_latex.py paper.json -o OUT_DIR [--cite natbib|cite|biblatex] [--columns 1|2] [--bib bib|verbatim] [--spec template_spec.json]
The result is a faithful draft. The template's own main file still has to \\input the parts (see references/word-to-latex.md)."""
import argparse
import re
import unicodedata
import shutil
from pathlib import Path

from common import load_json, plain, printed, save_json, slug, walk_inlines
from mathconv import CHAR_TO_TEX, TEXT_SPECIAL as SPECIAL, tex_chars
from tex_keep import written
from refs import MONTHS, cite_text, draft_entry, flat, link_document

MATHS_PACKAGES = {r'\color': 'xcolor', r'\textcolor': 'xcolor', r'\begin{subfigure}': 'subcaption', r'\mathbbm': 'bbm', r'\mathds': 'dsfont', r'\mathscr': 'mathrsfs', r'\bm': 'bm', r'\llbracket': 'stmaryrd', r'\coloneqq': 'mathtools', r'\prescript': 'mathtools', r'\cancel': 'cancel', r'\slashed': 'slashed',
                  r'\dv': 'physics', r'\pdv': 'physics', r'\ket': 'braket', r'\braket': 'braket', r'\nicefrac': 'nicefrac', r'\sfrac': 'xfrac', r'\mathfrak': 'amssymb', r'\eur': 'eurosym'}
LINE_LETTERS = 90  # letters in a line over the full page width
LONGEST_WORD = 24  # letters; anything longer, such as a web address, breaks anyway

CHARS = {'\u2003': r'\quad ', '\u2002': r'\enspace ', '“': '``', '”': "''", '„': r'\quotedblbase{}', '‘': '`', '’': "'", '–': '--', '—': '---', '‑': '-', '\xa0': '~', '\u2009': r'\,', '\u202f': r'\,', '\u200b': '', '\xad': r'\-', '…': r'\ldots{}', '\t': ' ', '•': r'\textbullet{}',
         '✓': r'\ding{51}', '✔': r'\ding{52}', '✗': r'\ding{55}', '✘': r'\ding{56}', '×': r'$\times$', '†': r'\dag{}', '‡': r'\ddag{}', '§': r'\S{}', '¶': r'\P{}', '©': r'\textcopyright{}', '®': r'\textregistered{}',
         '™': r'\texttrademark{}', '°': r'\textdegree{}', '€': r'\texteuro{}', '£': r'\pounds{}', '<': r'$<$', '>': r'$>$', '|': r'$|$', '−': '$-$', '½': r'$\frac{1}{2}$', '¼': r'$\frac{1}{4}$', '¾': r'$\frac{3}{4}$', '\u2011': '-'}
SUPER = dict(zip('⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻', [*'0123456789+', '$-$']))
LOWER = dict(zip('₀₁₂₃₄₅₆₇₈₉₊₋', [*'0123456789+', '$-$']))
WRAP = (('mono', 'texttt'), ('sc', 'textsc'), ('u', 'underline'), ('strike', 'sout'), ('sup', 'textsuperscript'), ('sub', 'textsubscript'), ('i', 'emph'), ('b', 'textbf'))
CITE = {'natbib': {'paren': 'citep', 'textual': 'citet'}, 'biblatex': {'paren': 'autocite', 'textual': 'textcite'}, 'cite': {'paren': 'cite', 'textual': 'cite'}}
KNOWN_CITES = {'natbib': {'citep', 'citet', 'Citet', 'Citep', 'citealt', 'citealp', 'citeauthor', 'citeyear', 'citeyearpar'}, 'biblatex': {'parencite', 'Parencite', 'textcite', 'Textcite', 'autocite', 'Autocite', 'footcite', 'citeauthor', 'citeyear', 'fullcite'}, 'cite': set()}
LEVELS = ['section', 'subsection', 'subsubsection', 'paragraph', 'subparagraph']


def straight_quotes(inl):
    """Turn "typewriter" quotes into opening/closing ones; the character before decides, also across formatting changes."""
    out, before = [], ' '
    for r in inl or []:
        if r['t'] == 'text':
            s = ''
            for c in r['s']:
                s += c if c != '"' else '“' if before in ' \t\n\xa0([{–—-/' else '”'
                before = c
            r = {**r, 's': s}
        else:
            before = 'x' if r['t'] != 'br' else ' '
        out.append(r)
    return out


def safe_url(url):
    """Characters that could end the argument or start a command are percent-encoded."""
    return re.sub(r'[{}\\^`\s<>"|]', lambda m: '%%%02X' % ord(m[0]), url.strip())


def esc(s):
    out = ''
    for c in s.replace('"', '”'):
        if c in CHARS or c in SPECIAL:
            out += CHARS.get(c) if c in CHARS else SPECIAL[c]
        elif c in SUPER:
            out += r'\textsuperscript{%s}' % SUPER[c]
        elif c in LOWER:
            out += r'\textsubscript{%s}' % LOWER[c]
        elif c in CHAR_TO_TEX and ord(c) > 126 and c not in 'µ':
            out += '$%s$' % tex_chars(c).strip()
        else:
            out += c
    out = re.sub(r'(?<!\\)\$\$', '', out)
    return re.sub(r'(\\text(?:super|sub)script)\{([^{}]*)\}(?=\1\{)', lambda m: m[1] + '{' + m[2] + '\x00', out).replace('\x00\\textsuperscript{', '').replace('\x00\\textsubscript{', '')  # 10⁻³ is one raised group


def next_to(before, text):
    """Two formulas side by side must not become $$, which starts a display."""
    return before + ('{}' if text.startswith('$') and re.search(r'(?<!\\)\$$', before) else '') + text


class LatexWriter:
    def __init__(self, doc, cite='natbib', columns=1):
        self.doc, self.cite, self.columns, self.report = doc, cite, columns, []
        self.files, self.in_appendix = {}, False
        self.packages = {'graphicx', 'booktabs', 'array'}

    # ---- inline
    def formatted(self, run):
        s = run['s']
        body = s.strip()
        if not body:
            return s.replace('\xa0', '~').replace('\u2009', r'\,')
        tex = esc(body)
        for flag, cmd in WRAP:
            if run.get(flag):
                tex = '\\%s{%s}' % (cmd, tex)
        edge = lambda x: x.replace('\xa0', '~').replace('\u2009', r'\,')
        return edge(s[:len(s) - len(s.lstrip())]) + tex + edge(s[len(s.rstrip()):])

    def citation(self, r, out):
        mode, keys = r['mode'], ','.join(r['keys'])
        cmd = CITE[self.cite]
        pre, post = esc(r.get('pre') or ''), esc(r.get('post') or '')
        extra = f'[{pre}][{post}]' if pre else f'[{post}]' if post else ''
        if r.get('cmd') in KNOWN_CITES[self.cite]:
            return out + '\\%s%s{%s}' % (r['cmd'], extra, keys)
        if mode in ('author', 'year', 'yearpar', 'alt', 'alp') and self.cite != 'cite':
            name = {'author': 'citeauthor', 'year': 'citeyear', 'yearpar': 'citeyearpar', 'alt': 'citealt', 'alp': 'citealp'}[mode]
            name = {'citeyearpar': 'parencite*', 'citealt': 'cite', 'citealp': 'cite'}.get(name, name) if self.cite == 'biblatex' else name
            return out + '\\%s%s{%s}' % (name, extra, keys)
        if mode in ('author', 'year', 'yearpar', 'alt', 'textual') and self.cite == 'cite':
            entries = {x['key']: x for x in self.doc['refs']}
            found = [cite_text(entries[k], lambda v: re.sub(r'[{}]', '', v)) for k in r['keys'] if k in entries] or [('', '')]
            who, year = (', '.join(x) for x in zip(*found))
            shown = {'author': who, 'year': year, 'yearpar': f'({year})'}.get(mode, who + '~')
            return out + esc(shown).replace(r'\textasciitilde{}', '~') + ('\\cite%s{%s}' % (extra, keys) if mode in ('alt', 'textual') else '~\\cite{%s}' % keys if mode in ('year', 'yearpar') else '')  # a year alone would lose its link
        if self.cite == 'cite' and r.get('joined'):  # the same typed bracket goes on: (see [4, p. 14], [6])
            before, close = (out.rstrip()[:-1], ')') if out.rstrip().endswith(')') else (out.rstrip(), '')
            return before + ', ' + (pre + '~' if pre else '') + '\\cite%s{%s}' % (f'[{post}]' if post else '', keys) + close
        if self.cite == 'cite' and pre:
            return out + '(%s~\\cite%s{%s})' % (pre, f'[{post}]' if post else '', keys)  # this package has no place for 'see' inside the brackets
        if mode == 'named' and self.cite != 'cite':
            entry = next(x for x in self.doc['refs'] if x['key'] == r['keys'][0])
            for form in self.typed_names(entry):
                if out.endswith(form):
                    return out[:-len(form)] + '\\%s%s{%s}' % (cmd['textual'], extra, keys)
            return out + ('\\parencite*%s{%s}' if self.cite == 'biblatex' else '\\citeyearpar%s{%s}') % (extra, keys)  # the names are typed in another way: only the year is added
        noun = re.search(r'\b(of|in|by|from|see|with|to|than)[ ~]$', out) if mode == 'paren' and self.cite != 'cite' else None
        if noun:
            self.report.append(f'citation used as a noun: "{out[-40:].strip()} [{keys}]": with an author-year style \\{cmd["textual"]} reads better')
        text = '\\%s%s{%s}' % (cmd['textual' if mode == 'textual' else 'paren'], extra, keys)
        if out.endswith('\\\\ '):  # a line break before it: nothing to tie it to
            return out + text
        if out and out[-1] in ' ~' and mode != 'textual':
            return out.rstrip(' ~') + '~' + text
        return out + ('~' if out and re.search(r'[\w}]$', out) else '') + text

    @staticmethod
    def typed_names(entry):
        n = [esc(x) for x in entry['names']]
        forms = [f'{n[0]} et al.', f'{n[0]} et al'] if n else []
        forms = ([f'{n[0]} and {n[1]}', rf'{n[0]} \& {n[1]}'] if len(n) == 2 else [n[0]] if len(n) == 1 else []) + forms
        return [f + gap for f in forms for gap in (' ', '~', '')]

    def inline(self, inl):
        out = ''
        for r in straight_quotes(inl):
            kind = r['t']
            if kind == 'text':
                out = next_to(out, self.formatted(r))
            elif kind == 'image':
                out += '\\includegraphics[width=\\linewidth]{figures/%s}' % self.graphic(r['src'])
            elif kind == 'math':
                if not r['latex'].strip():
                    continue  # an empty $ $ would start a display
                out = next_to(out, '$%s$' % r['latex'])
            elif kind == 'cite':
                out = self.citation(r, out)
            elif kind == 'ref':
                paren = r['raw'].startswith('(')
                if r.get('mode') in ('nameref', 'pageref'):
                    out += '\\%s{%s}' % (r['mode'], r['label'])
                    continue
                if r.get('mode') in ('autoref', 'cref', 'Cref'):
                    out += r['raw'].split(' ')[0] + '~'
                out = out[:-1] + '~' if out.endswith(' ') and not out.endswith(('and ', 'to ', ', ')) else out
                out += ('(\\ref{%s})' if paren else '\\ref{%s}') % r['label']
            elif kind == 'footnote':
                out += '\\footnote{%s}' % self.inline(r['inl'])
            elif kind == 'link':
                self.packages.add('hyperref')
                shown, url = plain(r['inl']), safe_url(r['url'])
                out += '\\url{%s}' % url if shown.strip() == r['url'] == url else '\\href{%s}{%s}' % (re.sub(r'([%#])', r'\\\1', url), self.inline(r['inl']))
            elif kind == 'br':
                out += r'\\ '
        self.packages |= {'[normalem]ulem'} if '\\sout{' in out else set()
        out = re.sub(r'\\\\ (?=\s*[*\[])', r'\\\\{} ', out)  # LaTeX would take the sign for an option of the line break
        return re.sub(r'(?<!\\) {2,}', ' ', out).strip()

    # ---- blocks
    def heading(self, b):
        if b.get('appendix'):
            self.report.append('\\appendix was written before the first appendix: use what the template wants instead (\\appendices, an environment)')
        return ('\\appendix\n' + self.appendix_numbers() if b.get('appendix') else '') + '\\%s%s{%s}\n\\label{%s}\n' % (LEVELS[min(b['level'], 5) - 1], '*' if re.match('acknowledg', plain(b['inl']), re.I) else '', self.inline(b['inl']), b['label'])

    def list(self, b):
        out, open_ = [], []
        for at, item in enumerate(b['items']):
            depth = min(item.get('level', 0), len(open_), 3) + 1
            env = 'enumerate' if item.get('ordered', b['ordered']) else 'itemize'
            while len(open_) > depth or (len(open_) == depth and open_[-1] != env and depth > 1):
                out.append('  ' * (len(open_) - 1) + '\\end{%s}' % open_.pop())
            if len(open_) < depth:
                open_.append(env)
                out.append('  ' * (depth - 1) + '\\begin{%s}' % env)
                if b.get('start') and depth == 1 and env == 'enumerate' and len(out) == 1:
                    out.append('  \\setcounter{enumi}{%d}' % (b['start'] - 1))
            if item.get('cont'):  # the item goes on after a list inside it
                out += self.inside_item(b['items'], at, '  ' * depth)
                continue
            out.append('  ' * depth + '\\item ' + re.sub(r'^\[', '{[}', self.inline(item['inl'])))
        while open_:
            out.append('  ' * (len(open_) - 1) + '\\end{%s}' % open_.pop())
        return '\n'.join(out) + '\n'

    def inside_item(self, items, at, indent):
        """What follows the first text of a list item: an equation, an algorithm, or more text."""
        block, before = items[at].get('block'), items[at - 1].get('block')
        if not block:
            text = self.inline(items[at]['inl'])
            return [('' if before and before['type'] == 'equation' and text[:1].islower() else '\n') + indent + text]
        if not block.get('group'):
            return [self.block(block).rstrip('\n')]
        if before and before.get('group') == block['group']:
            return []  # written with the first line of its group
        return [self.equation_group([i['block'] for i in items[at:] if (i.get('block') or {}).get('group') == block['group']]).rstrip('\n')]

    def equation(self, b):
        label = '\n  \\label{%s}' % b['label'] if b.get('label') else ''
        env = 'equation' if b.get('num') else 'equation*'
        label = self.tag(b) + label
        self.packages.add('amsmath')
        return '\\begin{%s}\n  %s%s\n\\end{%s}\n' % (env, b['latex'], label, env)

    @staticmethod
    def tag(b):
        """Numbers with a letter, such as (A) or (3a), are not counted by LaTeX."""
        return '\\tag{%s}' % b['num'] if re.search('[A-Za-z]', b.get('num') or '') else ''

    def equation_group(self, group):
        self.packages.add('amsmath')
        if len(group) == 1:
            return self.equation(group[0])
        rows = [b['row'] + self.tag(b) + ('\\label{%s}' % b['label'] if b.get('num') and b.get('label') else '' if b.get('num') else r'\notag') for b in group]
        return '\\begin{align}\n  %s\n\\end{align}\n' % ' \\\\\n  '.join(rows)

    def note_line(self, b):
        return ['  \\par\\smallskip{\\footnotesize ' + self.inline(b['note']) + '}'] if b.get('note') else []

    def figure(self, b):
        if b.get('tex'):
            return written(b, self.inline, self.columns)
        count = len(b['images']) or max((len(r) for r in b.get('rows') or []), default=1)
        wide = self.columns == 2 and b.get('wide', count > 1)
        env, width = 'figure*' if wide else 'figure', '\\linewidth' if count == 1 else '%.2f\\linewidth' % (0.96 / self.per_row(count, wide))
        own = b.get('scales') or [None] * len(b['images'])
        lines = ['  \\includegraphics[width=%s]{figures/%s}' % ('%.2f\\linewidth' % s if s and s < 0.98 and (len(own) == 1 or sum(x or 1 for x in own) <= 1) else width, self.graphic(i)) for i, s in zip(b['images'], own)] if not b.get('rows') else self.grid(b, rules=False)
        if not b.get('caption') and not b.get('num'):
            return '\n'.join(['\\begin{center}', *lines, *self.note_line(b), '\\end{center}', ''])
        sizes = [sub.get('pictures', 1) for sub in b.get('subs') or []]
        if len(b['images']) > 1 and sizes and all(sizes) and sum(sizes) == len(b['images']):
            self.packages.add('subcaption')
            starts = [sum(sizes[:k]) for k in range(len(sizes))]
            per_row = self.per_row(len(sizes), wide)
            lines = [self.subfigure(b['images'][i:i + n], sub, '%.2f' % (0.96 / per_row)) for i, n, sub in zip(starts, sizes, b['subs'])]
            b = {**b, 'note': b.get('rest')}
        lines = [*lines[:-1], '\n'.join([*lines[-1:], *self.note_line(b)])]
        return '\\begin{%s}%s\n  \\centering\n%s\n  \\caption{%s}\n  \\label{%s}\n\\end{%s}\n' % (env, self.place(env), self.in_rows(lines, wide) if len(b['images']) > 1 and not b.get('rows') else '%\n'.join(lines), self.inline(b['caption']), b['label'], env)

    def place(self, env):
        """In the appendix a float stays where it is named: at the top of a page it would stand before its own appendix."""
        return '[!ht]' if self.in_appendix and not env.endswith('*') else '[tb]'

    def appendix_numbers(self):
        """Tables and figures typed as A1, A2 keep these numbers; without this they would count on as 4, 5."""
        out = ''
        for kind in ('table', 'figure'):
            typed_as = next((m for b in self.doc['blocks'] if b['type'] == kind and (m := re.match(r'[A-Z](\.?)\d+$', b.get('num') or ''))), None)
            if typed_as:
                out += '\\counterwithin{%s}{section}\\renewcommand{\\the%s}{\\Alph{section}%s\\arabic{%s}}\\providecommand{\\theH%s}{}\\renewcommand{\\theH%s}{\\the%s}\n' % (kind, kind, typed_as[1], kind, kind, kind, kind)
                self.report.append(f'{kind}s of the appendix keep their numbers (A1, ...) through a line after \\appendix; remove it if the template has a rule of its own')
        return out

    @staticmethod
    def per_row(count, wide):
        return count if count <= 3 else 4 if count == 4 and wide else 2 if count == 4 else 3

    def in_rows(self, parts, wide):
        """Without a line break between the rows, pictures side by side would run off the page."""
        n = self.per_row(len(parts), wide)
        return '\\par\\smallskip\n'.join('%\n'.join(parts[i:i + n]) for i in range(0, len(parts), n))

    def subfigure(self, names, sub, share):
        label = '\\label{%s}' % sub['label'] if sub.get('label') else ''
        width = '\\linewidth' if len(names) == 1 else '%.2f\\linewidth' % (0.98 / len(names))
        pictures = '%\n'.join('    \\includegraphics[width=%s]{figures/%s}' % (width, self.graphic(n)) for n in names)
        return '  \\begin{subfigure}[t]{%s\\linewidth}\\centering\n%s\n    \\caption{%s}%s\n  \\end{subfigure}' % (share, pictures, self.inline(sub['inl']), label)

    def graphic(self, path):
        """File name inside figures/; two different pictures with the same name stay apart."""
        name = re.sub(r'[^\w.-]', '_', Path(path).name)
        while self.files.setdefault(name, path) != path:
            name = 'x-' + name
        if Path(name).suffix.lower() not in ('.png', '.jpg', '.jpeg', '.pdf', '.eps'):
            self.report.append(f'image {name}: LaTeX cannot use this format, convert it to PDF or PNG')
        return name

    def table_row(self, row, spans, ncols):
        cells, col = [], 0
        for c in row:
            width = c.get('colspan', 1)
            tex = self.inline(c['inl']).replace(r'\\ ', r'\newline ')
            if c.get('vmerge') == 'start':
                self.packages.add('multirow')
                tex = '\\multirow[t]{%d}{=}{%s}' % (spans.get((id(row), col), 1), tex)
            elif c.get('vmerge') == 'continue':
                tex = ''
            side = c.get('align') or 'l'
            cells.append('\\multicolumn{%d}{%s}{%s}' % (width, side, tex) if width > 1 else tex)
            col += width
        cells[:1] = [re.sub(r'^(?=[*\[])', '{}', c) for c in cells[:1]]
        return ' & '.join(cells + [''] * (ncols - col)) + r' \\'

    @staticmethod
    def row_spans(rows):
        spans, open_at = {}, {}
        for row in rows:
            col = 0
            for c in row:
                if c.get('vmerge') == 'start':
                    open_at[col] = (id(row), col)
                    spans[open_at[col]] = 1
                elif c.get('vmerge') == 'continue' and col in open_at:
                    spans[open_at[col]] += 1
                col += c.get('colspan', 1)
        return spans

    @staticmethod
    def longest_words(rows, ncols):
        """Letters of the longest word of each column."""
        longest = [1] * ncols
        for row in rows:
            col = 0
            for c in row:
                words = printed(c['inl']).split()
                if c.get('colspan', 1) == 1 and col < ncols:
                    longest[col] = max([longest[col], *(min(len(w), LONGEST_WORD) for w in words)])
                col += c.get('colspan', 1)
        return longest

    @classmethod
    def shares(cls, rows, ncols):
        """Column shares when the paper gives none: equal, but a column whose longest word is above the average gets more, or that word would run into the next column."""
        longest = cls.longest_words(rows, ncols)
        average = sum(longest) / ncols
        return [max(n, average) for n in longest]

    def tight(self, b, ncols, wide):
        """Smaller letters and gaps for a table whose words would not fit side by side."""
        room = LINE_LETTERS if self.columns == 1 or wide else LINE_LETTERS // 2
        need = sum(self.shares(b['rows'], ncols)) + 2 * ncols
        return ['  \\%s\\setlength{\\tabcolsep}{2pt}' % ('footnotesize' if need < 1.2 * room else 'scriptsize')] if need > 0.85 * room else []

    def grid(self, b, rules=True):
        ncols = max((sum(c.get('colspan', 1) for c in r) for r in b['rows']), default=1) or 1
        widths = b.get('widths') if len(b.get('widths') or []) == ncols and all(b['widths']) else self.shares(b['rows'], ncols)
        total = sum(widths)
        side = {'r': 'raggedleft', 'c': 'centering'}
        cols = ''.join('\n    >{\\%s\\arraybackslash}p{\\dimexpr %.3f\\linewidth-2\\tabcolsep\\relax}' % (side.get(k, 'raggedright'), w / total) for w, k in zip(widths, (b.get('align') or []) + ['l'] * ncols))
        spans, head = self.row_spans(b['rows']), b.get('header_rows', 1)
        rows = ['    ' + self.table_row(r, spans, ncols) + (self.span_rules(r) if rules and k < head - 1 else '') for k, r in enumerate(b['rows'])]
        if not rules:
            return ['  \\begin{tabular}{@{}%s@{}}' % cols, *rows, '  \\end{tabular}']
        return ['  \\begin{tabular}{@{}%s@{}}' % cols, '    \\toprule', *rows[:head], *(['    \\midrule'] if rows[head:] else []), *rows[head:], '    \\bottomrule', '  \\end{tabular}']

    @staticmethod
    def span_rules(row):
        """Thin lines under the headings that span several columns."""
        out, col = '', 1
        for c in row:
            n = c.get('colspan', 1)
            out += '\n    \\cmidrule(lr){%d-%d}' % (col, col + n - 1) if n > 1 else ''
            col += n
        return out

    def table(self, b):
        ncols = max((sum(c.get('colspan', 1) for c in r) for r in b['rows']), default=1)
        env = 'table*' if self.columns == 2 and ncols > 3 else 'table'
        note = ['  \\par\\smallskip\\raggedright ' + self.inline(b['note'])] if b.get('note') else []
        if not b.get('caption') and not b.get('num'):  # a table without a caption must not take a number
            return '\n'.join(['\\begin{center}', *self.tight(b, ncols, False), *self.grid(b), *note, '\\end{center}', ''])
        return '\n'.join(['\\begin{%s}%s' % (env, self.place(env)), *(['  \\ContinuedFloat'] if b.get('continued') else []), '  \\caption{%s}' % self.inline(b['caption']), '  \\label{%s}' % b['label'], *self.tight(b, ncols, env == 'table*'), *self.grid(b), *note, '\\end{%s}' % env, ''])

    def para(self, b):
        if b.get('role') == 'code':
            return self.code(b)
        body = self.inline(b['inl'])
        return '\\begin{quote}\n%s\n\\end{quote}\n' % body if b.get('role') == 'quote' else body + '\n'

    def code(self, b):
        if b.get('tex'):
            return written(b, self.inline, self.columns)
        text = b.get('text') or plain(b['inl'])
        if r'\end{verbatim' in text.replace(' ', ''):  # would end the environment early
            return '\\begin{flushleft}\\ttfamily\n%s\n\\end{flushleft}\n' % '\\\\\n'.join(re.sub(r' (?= )|^ ', '~', esc(line)) or '~' for line in text.split('\n'))
        return '\\begin{verbatim}\n%s\n\\end{verbatim}\n' % text

    def block(self, b):
        self.in_appendix = self.in_appendix or bool(b.get('appendix'))
        return getattr(self, b['type'])(b)

    # ---- files
    def write(self, out):
        out = Path(out)
        (out / 'sections').mkdir(parents=True, exist_ok=True)
        parts, name, skip = [], None, 0
        for k, b in enumerate(self.doc['blocks']):
            if skip:
                skip -= 1
                continue
            if b['type'] == 'heading' and b['level'] == 1 or name is None:
                name = '%02d-%s' % (len(parts) + 1, slug(plain(b.get('inl')) or 'body', 30))
                parts.append((name, []))
            if b.get('group'):
                group = [x for x in self.doc['blocks'][k:k + 60] if x.get('group') == b['group']]
                skip = len(group) - 1
                parts[-1][1].append(self.equation_group(group))
                continue
            parts[-1][1].append(self.block(b))
        cited = {k for _, inl in walk_everything(self.doc) for r in flat(inl) if r['t'] == 'cite' for k in r['keys']}
        uncited = [r['key'] for r in self.doc['refs'] if r['key'] not in cited]
        if uncited and parts:
            parts[-1][1].append('\\nocite{%s}\n' % ','.join(uncited))  # listed in the paper without being cited
            self.report.append('listed but never cited, kept with \\nocite at the end of the last section: ' + ', '.join(uncited))
        for name, chunks in parts:
            text = '\n'.join(chunks)
            text = re.sub(r'\n\n(?=\\begin\{(?:equation|align)\*?\})', '\n', text)  # an empty line would start a new paragraph at the equation
            text = re.sub(r'(\\end\{(?:equation|align)\*?\}\n)\n(?=[a-z])', r'\1', text)
            (out / 'sections' / f'{name}.tex').write_text(text, encoding='utf-8', newline='\n')
        front = ['%% %s\n%s\n' % (b.get('role') or b['type'], self.block(b)) for b in self.doc['front']]
        (out / 'front.tex').write_text('%% Front matter from the paper: move each part into the template command for it.\n' + '\n'.join(front), encoding='utf-8', newline='\n')
        self.copy_figures(out)
        return [n for n, _ in parts]

    def copy_figures(self, out):
        media = Path(self.doc.get('media', ''))
        for name, source in self.files.items():
            (out / 'figures').mkdir(exist_ok=True)
            if (media / source).is_file():
                shutil.copy(media / source, out / 'figures' / name)
            else:
                self.report.append(f'image file not found: {source}')


# ---------------------------------------------------------------- references and preamble
def walk_everything(doc):
    return [(o, o[key]) for o, key in walk_inlines(doc['front'] + doc['blocks'])]


ACCENTS = {0x300: '`', 0x301: "'", 0x302: '^', 0x303: '~', 0x304: '=', 0x306: 'u', 0x307: '.', 0x308: '"', 0x30a: 'r', 0x30b: 'H', 0x30c: 'v', 0x323: 'd', 0x327: 'c', 0x328: 'k'}
LETTERS = {'Ø': 'O', 'ø': 'o', 'Ł': 'L', 'ł': 'l', 'Æ': 'AE', 'æ': 'ae', 'Œ': 'OE', 'œ': 'oe', 'Ð': 'DH', 'ð': 'dh', 'Đ': 'DJ', 'đ': 'dj', 'Þ': 'TH', 'þ': 'th'}


def first_letter(c):
    """BibTeX counts bytes: from a plain 'Åse' it would cut half a letter as the initial."""
    if c in LETTERS:
        return '{\\%s}' % LETTERS[c]
    base, *marks = unicodedata.normalize('NFD', c)
    if len(marks) == 1 and ord(marks[0]) in ACCENTS and base.isascii():
        return '{\\%s{%s}}' % (ACCENTS[ord(marks[0])], base)
    return c


def field_text(name, value, done, biblatex=False):
    """The value of a .bib field. What comes from Word must not be able to close the field or start a command."""
    if done:
        return value
    if name in ('url', 'doi', 'eprint'):
        return safe_url(value)
    if name in ('title', 'note'):  # the inner braces keep styles from writing 'Pid tuning' for 'PID tuning'
        return '{%s}' % esc(value)
    if name not in ('author', 'editor'):
        return esc(value)
    value = value if value.count('{') == value.count('}') else re.sub(r'[{}]', '', value)
    value = esc(value).replace(r'\&', 'and').replace(r'\{', '{').replace(r'\}', '}')
    return value if biblatex else re.sub(r'(?<!\w)[^\W\d_a-zA-Z]', lambda m: first_letter(m[0]), value)


def online(r):
    """biblatex has its own type and date for web pages."""
    f = r['fields']
    seen = re.match(r'(?:Accessed|Retrieved):?\s*(?:on\s*)?([A-Z][a-z]{2})[a-z]*\.?\s*(\d{1,2}),?\s*(\d{4})\.?$', f.get('note', ''))
    if r['type'] != 'misc' or not ('url' in f or 'eprint' in f):
        return r
    if not seen:
        return {**r, 'type': 'online'}
    date = '%s-%02d-%02d' % (seen[3], [m[:3] for m in MONTHS].index(seen[1]) + 1, int(seen[2]))
    return {**r, 'type': 'online', 'fields': {**{k: v for k, v in f.items() if k != 'note'}, 'urldate': date}}


def bib_text(refs, biblatex=False):
    out = []
    for r in map(online, refs) if biblatex else refs:
        done = r.get('source') == 'bib'
        fields = '\n'.join('  %s = {%s},' % (k, field_text(k, v, done, biblatex)) for k, v in r['fields'].items())
        note = f"% [{r['n']}] AS TYPED: {typed(r['raw'])}\n" if r.get('raw') else ''
        out.append('%s@%s{%s,\n%s\n}\n' % (note, r['type'], r['key'], fields))
    return '\n'.join(out)


def typed(raw):
    """One line without @, which BibTeX would take for the start of an entry."""
    return re.sub(r'\s+', ' ', raw).replace('@', '(at)')


def draft_refs(refs):
    """References typed in a thebibliography have no fields yet."""
    return [{**draft_entry(r['n'], r['inl'], set()), **{k: r[k] for k in ('key', 'inl', 'cited_as') if k in r}} if not r['fields'] and r.get('inl') else r for r in refs]


def natbib_label(r):
    return '[%s(%s)]' % tuple(map(esc, r['cited_as'])) if r.get('cited_as') else ''


def verbatim_bibliography(writer, refs):
    if any(not (r.get('raw') or r.get('inl')) for r in refs):
        raise SystemExit('--bib verbatim needs references that were typed in the paper; these come from a .bib file: use --bib bib')
    items = ['\\bibitem%s{%s} %s' % (natbib_label(r) if writer.cite == 'natbib' else '', r['key'], writer.inline(r['inl']) if r.get('inl') and writer.doc.get('kind') == 'tex' else esc(r['raw'])) for r in refs]
    return '\\begin{thebibliography}{%d}\n%s\n\\end{thebibliography}\n' % (len(refs), '\n'.join(items))


def preamble_from_spec(spec):
    """An article preamble that copies the page geometry, columns and base size measured from a template PDF."""
    page, m, body = spec['page_mm'], spec['margins_mm'], spec['body']
    size = min((10, 11, 12), key=lambda s: abs(s - body['size']))
    family = 'helvet' if body.get('sans') else 'mathptmx'
    return '\n'.join([
        '\\documentclass[%dpt%s]{article}' % (size, ',twocolumn' if spec['columns'] == 2 else ''),
        '\\usepackage[T1]{fontenc}', '\\usepackage[utf8]{inputenc}', '\\usepackage{%s}' % family, *(['\\renewcommand{\\familydefault}{\\sfdefault}'] if body.get('sans') else []),
        '\\usepackage[paperwidth=%.1fmm,paperheight=%.1fmm,left=%.1fmm,right=%.1fmm,top=%.1fmm,bottom=%.1fmm%s]{geometry}' % (page[0], page[1], m['left'], m['right'], m['top'], m['bottom'],
                                                                                                                      ',columnsep=%.1fmm' % spec['column_gap_mm'] if spec['columns'] == 2 else '')])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('paper')
    ap.add_argument('-o', '--out', required=True)
    ap.add_argument('--cite', choices=CITE, default='natbib')
    ap.add_argument('--columns', type=int, default=1, choices=(1, 2))
    ap.add_argument('--bib', choices=('bib', 'verbatim'), help='default: verbatim for a LaTeX paper whose list is typed or compiled (.bbl), else bib')
    ap.add_argument('--spec', help='spec JSON from inspect_template.py: also write preamble.tex')
    a = ap.parse_args()
    if Path(a.out).exists() and any(Path(a.out).iterdir()):
        raise SystemExit(f'{a.out} is not empty; choose a new folder so nothing is overwritten (copy the template files in afterwards)')
    doc = load_json(a.paper)
    doc = link_document(doc) if doc['kind'] == 'docx' else doc
    printed = doc['kind'] == 'tex' and any(r.get('inl') for r in doc['refs'])
    a.bib = a.bib or ('verbatim' if printed else 'bib')
    doc = {**doc, 'refs': draft_refs(doc['refs'])}
    writer = LatexWriter(doc, a.cite, a.columns)
    parts, out = writer.write(a.out), Path(a.out)
    if a.bib == 'bib':
        (out / 'references.bib').write_text(bib_text(doc['refs'], a.cite == 'biblatex'), encoding='utf-8', newline='\n')
    else:
        (out / 'references.tex').write_text(verbatim_bibliography(writer, doc['refs']), encoding='utf-8', newline='\n')
    if a.spec:
        (out / 'preamble.tex').write_text(preamble_from_spec(load_json(a.spec)), encoding='utf-8', newline='\n')
    if doc.get('setup'):
        (out / 'paper-setup.tex').write_text('\n'.join(doc['setup']) + '\n', encoding='utf-8', newline='\n')
        writer.report.append('paper-setup.tex holds what the algorithms of the paper need: \\input it before \\begin{document}')
    used = ''.join(p.read_text(encoding='utf-8') for p in out.glob('**/*.tex'))
    if re.search(r'[^\x00-\x7f]', used + bib_text(doc['refs'])):
        writer.packages.add('[T1]fontenc')  # letters such as ð, þ and đ do not exist in LaTeX's old default encoding
    writer.packages |= {package for command, package in MATHS_PACKAGES.items() if re.search(re.escape(command) + '(?![A-Za-z])', used)}
    packages = sorted(writer.packages | ({'pifont'} if r'\ding' in used else set()) | ({'amssymb', 'amsmath'} if '$' in used else set()))
    save_json(out / 'write_report.json', {'sections': parts, 'packages': packages, 'report': doc['report'] + writer.report})
    print('sections:', *parts, sep='\n  ')
    print('packages needed:', ', '.join(packages), '\nreferences:', len(doc['refs']))
    print('CHECK BY HAND:', *(doc['report'] + writer.report or ['nothing reported']), sep='\n  ')


if __name__ == '__main__':
    main()
