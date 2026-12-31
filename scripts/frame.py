"""LaTeX to LaTeX without reading the body: keep the author's text, change only its frame.

usage: python frame.py PAPER.tex TEMPLATE -o RESULT [--class IEEEtran] [--options conference] [--columns 1|2] [--root FOLDER]

TEMPLATE is the folder with the class (and the .bst). RESULT must be new or empty. The script
- takes the new class and drops what set the page, the fonts and the old venue,
- keeps the author's packages, commands and every word of the body in one main.tex,
- fits citations, floats, tables and wide equations, and builds to see what is left.
It prints what an agent has to do: write the author block, and the lines BY HAND. Nothing else needs reading."""
import argparse
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import fit_equations
from bbl import BIB_COMMAND, bib_file, bib_names, compiled_list, with_compiled_list
from common import read_text
from frame_body import keep_listed, PAGE_BREAKS, fit_floats, names_of, numeric_cites, shrink, without_labels, FLOAT
from frame_bib import CONTROL, CONTROL_FILE, control_entry, names_in, protect
from frame_front import split_front
from frame_look import CITE_MARKS, level_columns, FLOAT_ROOM, class_theorems, headings, plain_displays, ruled_tables, without_forced_breaks
from frame_refs import FILE, restyle
from frame_fit import appendix_letters, class_theorems as llncs_theorems, fit_tables, ieee_proofs, without_natbib_code
from frame_place import late, marked, pull
from frame_rules import AUTHOR_FORM, OTHER, PACKAGE, PROFILES, out_of_ieee, packages, without_settings
from frame_tables import BOX, boxes, next_step, tidy
from render import pictures_for_pdflatex, run
from tex_lists import IEEE_CONTROL, commas, naming_cite, second_bibs, second_lists, with_sign
from tex_source import CODE, balanced, expand_inputs, without_switched_off

CODE_MARK = '\\begin{verbatim}PAPERMORPH%d\\end{verbatim}'
ALWAYS = ('array', 'graphicx', 'amsmath', 'amssymb', 'url')
FROM_OLD_STYLE = ('amsthm', 'amsfonts', 'booktabs', 'xcolor', 'color', 'hyperref', 'enumitem', 'multirow', 'algorithm', 'algorithmic', 'xspace', 'bm', 'mathtools', 'subfigure', 'array')
SETS_THE_PAGE = re.compile(r'\\(?:@maketitle|maketitle|textwidth|topmargin|oddsidemargin|ps@\w+)')
ENVIRONMENTS = {**{n: ('\\section*{Acknowledgments}', '') for n in ('acknowledgments', 'acknowledgements', 'acks', 'ack', 'acknowledgment', 'acknowledgement')}, 'widetext': ('', ''), 'keywords': ('', ''), 'ruledtabular': ('', ''), 'tabnote': ('\\par\\smallskip\\footnotesize ', '\\par')}
JOURNALS = {'aj': 'AJ', 'apj': 'ApJ', 'apjl': 'ApJL', 'apjs': 'ApJS', 'aap': 'A\\&A', 'aapr': 'A\\&AR', 'aaps': 'A\\&AS', 'araa': 'ARA\\&A', 'mnras': 'MNRAS', 'pasp': 'PASP', 'pasj': 'PASJ', 'apss': 'Ap\\&SS', 'nat': 'Nature', 'prd': 'Phys.~Rev.~D', 'prl': 'Phys.~Rev.~Lett.', 'jcap': 'J. Cosmology Astropart. Phys.', 'ssr': 'Space~Sci.~Rev.'}  # the short names that AAS styles define
PACKAGE_OF = {'theoremstyle': 'amsthm', 'captionof': 'capt-of', 'setstretch': 'setspace', 'textcolor': 'xcolor', 'color': 'xcolor', 'toprule': 'booktabs', 'multirow': 'multirow', 'mathbbm': 'bbm', 'bm': 'bm', 'xspace': 'xspace', 'href': 'hyperref', 'cref': 'cleveref', 'Cref': 'cleveref', 'includegraphics': 'graphicx', 'soul': 'soul', 'thanksmarkwidth': 'titling', 'predate': 'titling', 'postdate': 'titling'}
LOOK_CALLS = ('sectionfont', 'subsectionfont', 'subsubsectionfont', 'paragraphfont', 'allsectionsfont', 'chapterfont')  # fonts of headings: the template sets them
SHORT_FORMS = {'etal': 'et al.', 'eg': 'e.g.', 'ie': 'i.e.', 'etc': 'etc.', 'cf': 'cf.', 'vs': 'vs.', 'wrt': 'w.r.t.'}  # what the classes of CVPR, ECCV and others print for them
NO_TEXT = ('iclrfinalcopy', 'neuripsfinalcopy', 'icmlfinalcopy', 'maketitleabstract', 'printAffiliationsAndNotice', 'aclfinalcopy', 'cvprfinalcopy')  # switches of the old venue
THEOREMS = ('theorem', 'lemma', 'definition', 'corollary', 'proposition', 'remark', 'example', 'conjecture', 'claim', 'assumption')
MARK, ROUNDS, MOVES = 'PMFLOAT', 6, 4
MEASURE = r'\newsavebox\PMbox\newdimen\PMwd\newcommand\PMresize[3]{\sbox\PMbox{#3}\PMwd=#1\relax\typeout{PMSCALE<\the\PMwd><\the\wd\PMbox>}\resizebox{#1}{#2}{#3}}'


def old_style(source, folder):
    """(files of the old venue beside the paper, own packages of the author that stay)"""
    names = [n.strip() for m in re.finditer(r'\\(?:usepackage|RequirePackage|documentclass)\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}', source) for n in m[1].split(',')]
    files = [p for n in dict.fromkeys(names) for p in (folder / f'{n}.cls', folder / f'{n}.sty') if p.is_file()]
    venue = [p for p in files if p.suffix == '.cls' or SETS_THE_PAGE.search(re.sub(r'(?<!\\)%.*', '', read_text(p)))]
    return venue, [p for p in files if p not in venue]


def definition(name, files, hiding=False):
    """The line of an old style file that defines \\name, so that its text is not lost. One that hides an argument is only given with `hiding`."""
    pattern = re.compile(r'\\(?:def\s*\\%s(?![A-Za-z@])\s*(?:#\d)*|(?:(?:re)?newcommand|providecommand|DeclareRobustCommand)\*?\s*\{?\s*\\%s(?![A-Za-z@])\s*\}?\s*(?:\[\d\])?\s*(?:\[[^\]]*\])?)\s*(?=\{)' % (name, name))
    for file in files:
        text = re.sub(r'(?<!\\)%.*', '', read_text(file))
        lines = [text[m.start():balanced(text, m.end())] for m in pattern.finditer(text)]
        if whole := [x for x in lines if hiding or not swallows(x)]:
            return f'\\makeatletter {re.sub(r"^.renewcommand", lambda m: chr(92) + "newcommand", whole[-1])}\\makeatother % from {file.name}'
    return None


def swallows(line):
    """True for a definition that never prints one of its arguments (an old class hides the acknowledgments of an anonymous paper so)."""
    if line.startswith('\\def'):
        head, _, body = line.partition('{')
        count = max(map(int, re.findall(r'#(\d)', head)), default=0)
    else:
        given = re.match(r'\\\w+\*?\s*(?:\{\s*\\[A-Za-z@]+\s*\}|\\[A-Za-z@]+)\s*(?:\[(\d)\])?', line)
        count, body = int(given[1] or 0) if given else 0, line[given.end():] if given else line
    return any(f'#{n}' not in body for n in range(1, count + 1))


def environment_definition(name, files):
    """The \\newenvironment of an old style file, as it stands there."""
    pattern = re.compile(r'\\(?:re)?newenvironment\*?\s*\{%s\}\s*(?:\[\d\]\s*(?:\[[^\]]*\])?)?\s*(?=\{)' % re.escape(name))
    for file in files:
        text = re.sub(r'(?<!\\)%.*', '', read_text(file))
        if found := list(pattern.finditer(text)):
            first = balanced(text, found[-1].end())
            second = re.compile(r'\s*').match(text, first).end()
            inner = re.findall(r'\\begin\s*\{(\w+)\*?\}', text[found[-1].start():first])
            if text[second:second + 1] == '{' and set(inner) <= {'center', 'quote', 'quotation', 'itemize', 'enumerate', 'description', 'list', 'trivlist', 'flushleft', 'flushright', 'minipage'}:  # others are again the old class's own
                return f'\\makeatletter {text[found[-1].start():balanced(text, second)]}\\makeatother % from {file.name}'
    return None


def system_style(source):
    """The old class, when it is one that LaTeX itself has installed."""
    name = re.search(r'\\documentclass\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}', source)
    if not name or not shutil.which('kpsewhich'):
        return []
    found = subprocess.run(['kpsewhich', name[1].strip() + '.cls'], capture_output=True, text=True).stdout.strip()
    return [Path(found)] if found else []


def build_log(main):
    """What LaTeX says about the result, built once in a copy, with a mark at every float."""
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / 'p'
        shutil.copytree(main.parent, copy)
        pictures_for_pdflatex(copy)
        text, count = read_text(copy / main.name), iter(range(10 ** 6))
        text = text.replace('%% END OF PREAMBLE', MEASURE, 1)
        text = FLOAT.sub(lambda m: (lambda n: f'\\typeout{{{MARK}<{n}>}}{BOX.sub(lambda b: chr(92) + 'PMresize{' + b[1] + '}{' + b[2] + '}', m[0])}\\typeout{{{MARK}<end>}}')(next(count)), text)
        (copy / main.name).write_text(text, encoding='utf-8')
        run(['pdflatex', '-interaction=nonstopmode', '-no-shell-escape', '-draftmode', main.name], copy)
        log_file = (copy / main.name).with_suffix('.log')
        return log_file.read_text(encoding='utf-8', errors='replace') if log_file.is_file() else '! LaTeX did not start'


def probe(main, log=None):
    """Read the log of a build. Returns ({float: (width asked for, natural width) of each box around a table}, {float: points too wide}, {line: points} outside of floats, undefined commands, undefined environments, other errors, missing files)."""
    log = log or build_log(main)
    wide, lines, now, scales = {}, {}, None, {}
    for m in re.finditer(MARK + r'<(\w+)>|PMSCALE<([\d.]+)pt>\s*<([\d.]+)pt>|Overfull \\hbox \(([\d.]+)pt too wide\)[^\n]*?(?:lines? (\d+))?(?:--\d+)?\n', log):
        if m[1]:
            now = None if m[1] == 'end' else int(m[1])
        elif m[2]:
            scales.setdefault(now, []).append((float(m[2]), float(m[3])))
        elif now is not None and float(m[4]) > 5:
            wide[now] = max(wide.get(now, 0), float(m[4]))
        elif m[5] and float(m[4]) > 5:
            lines[int(m[5])] = float(m[4])
    commands = list(dict.fromkeys(re.findall(r'^! Undefined control sequence\.\n[^\n]*?\\([A-Za-z@]+)[ \t]*$', log, re.M)))  # the first line of the place ends with it, also inside a macro
    environments = list(dict.fromkeys(re.findall(r'Environment (\w+\*?) undefined', log)))
    errors = list(dict.fromkeys(e[:140] for e in re.findall(r'^! (?!Undefined control|LaTeX Error: Environment|Emergency|==>).*', log, re.M)))
    return scales, wide, lines, commands, environments, errors, re.findall(r"File `([^']+)' not found", log)


def old_bst(source, folder):
    """The text of the reference style the paper used, '' when it is not found."""
    name = re.search(r'\\bibliographystyle\s*\{([^}]*)\}', source)
    venue = [p for p in folder.glob('*.bst')]
    file = next((p for p in venue if name and p.stem == name[1].strip()), venue[0] if len(venue) == 1 else None)
    if not file and name and shutil.which('kpsewhich'):
        found = subprocess.run(['kpsewhich', name[1].strip() + '.bst'], capture_output=True, text=True).stdout.strip()
        file = Path(found) if found else None
    return re.sub(r'%.*', '', read_text(file)) if file and file.is_file() else ''


def names_style(template, result):
    """elsarticle-num-names prints numbers like elsarticle-num and also knows the names: from the template, else from the TeX of this computer."""
    style = 'elsarticle-num-names'
    file = template / f'{style}.bst'
    if not file.is_file() and shutil.which('kpsewhich'):
        found = subprocess.run(['kpsewhich', f'{style}.bst'], capture_output=True, text=True).stdout.strip()
        file = Path(found) if found else file
    if not file.is_file():
        return None
    shutil.copy(file, result)
    return style


def own_list(source, path, target):
    """One .bib in the result: the author's entries, the capitals of names safe."""
    text = read_text(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(protect(text, names_in(source)), encoding='utf-8', newline='\n')


def bibliography(source, path, top, profile, style, result, say):
    """The body with the reference list in the form of the template; the author's .bib files are copied unchanged."""
    source = with_compiled_list(source, path, top)
    if r'\begin{thebibliography}' in source:
        made = restyle(source, style)
        if not made:
            return without_labels(source) if profile['cite'] == 'cite' else source
        source, bib, line = made
        (result / f'{FILE}.bib').write_text(bib, encoding='utf-8', newline='\n')
        say.append(line)
    copied, second = [], second_bibs(source)
    for n, only_second in [(n, False) for n in bib_names(source)] + [(n, True) for n in second]:
        file = bib_file(path.parent, n)
        if file.is_file() and set(re.findall(r'(?m)^\s*@(\w+)', read_text(file))) == {'IEEEtranBSTCTL'}:
            continue  # settings of the old style, no reference
        if file.is_file():
            inside_paper = file.resolve().is_relative_to(path.parent.resolve())
            place = file.resolve().relative_to(path.parent.resolve()) if inside_paper else Path(file.name)  # never a way out of the result
            own_list(source, file, result / place)
            n = place.as_posix()
        copied += [] if only_second else [n.removesuffix('.bib')]
    names, bst = copied, style.stem
    if bst == 'IEEEtran':
        (result / f'{CONTROL_FILE}.bib').write_text(control_entry(compiled_list(path, top), old_bst(source, path.parent)), encoding='utf-8', newline='\n')
        names = [CONTROL_FILE, *names]
    line = '\\bibliographystyle{%s}\n\\bibliography{%s}' % (bst, ','.join(names))
    source = re.sub(r'\\bibliographystyle\s*\{[^}]*\}', '', source)
    if r'\printbibliography' in source:
        return re.sub(r'\\printbibliography\b\s*(?:\[[^\]]*\])?', lambda m: line, BIB_COMMAND.sub('', source), count=1)
    done = iter([line])
    return BIB_COMMAND.sub(lambda m: next(done, ''), source)


def copy_pictures(source, folder, result):
    """Every file the text names, at the same place."""
    for p in folder.rglob('*'):
        if p.is_file() and p.suffix.lower() in ('.pdf', '.png', '.jpg', '.jpeg', '.eps', '.ps', '.tikz', '.csv', '.dat', '.txt') and re.search(r'(?<![\w-])' + re.escape(p.stem) + r'(?![\w-])', source):
            target = result / p.relative_to(folder)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(p, target)


def textual_cite(source, venue):
    r"""natbib with author and year prints \cite{x} as 'Smith (2020)', like \citet."""
    text = re.sub(r'(?<!\\)%.*', '', source + ''.join(read_text(p) for p in venue))
    if re.search(r'\\documentclass[^{]*\{revtex', text):
        return 'author-year' in text
    if re.search(r'\\(?:let\s*\\cite\s*=?\s*\\citep|renewcommand\*?\s*\{?\\cite\}?\s*\{\s*\\citep)', text):
        return False
    if re.search(r'\\let\s*\\cite\s*=?\s*\\citet', text):
        return True
    return bool(re.search(r'\{[^}]*\bnatbib\b[^}]*\}', text)) and not re.search(r'\[[^\]]*\b(?:numbers|super)\b[^\]]*\]\s*\{natbib\}|PassOptionsToPackage\s*\{[^}]*numbers|setcitestyle\s*\{[^}]*(?:numbers|super)|bibpunct\s*(?:\[[^\]]*\])?\s*\{[^}]*\}\s*\{[^}]*\}\s*\{[^}]*\}\s*\{n\}|NAT@numbers', text)


def assemble(args, path, template, result):
    """Write RESULT/main.tex. Returns (parts of the title block, dropped lines, notes, files of the old venue)."""
    name = args.cls
    profile = {**PROFILES.get(name, OTHER), **({'columns': args.columns} if args.columns else {})}
    say, dropped, top = [], [], Path(args.root).resolve() if args.root else path.parent
    source = expand_inputs(path, say, top=top)
    code = []  # code is printed letter for letter: no rule below may see it
    source = without_switched_off(re.sub(CODE % 1, lambda m: code.append(m[0]) or CODE_MARK % (len(code) - 1), source, flags=re.S))
    source = re.sub(r'\\setcounter\s*\{secnumdepth\}\s*\{[^}]*\}', '', source)
    source = re.sub(r'\\usepackage\s*\{ulem\}', r'\\usepackage[normalem]{ulem}', source)  # else the journals in the list are underlined
    source = re.sub(r'\\newcommand(\*?\s*\{?\\theH)', r'\\providecommand\1', source)
    source = naming_cite(IEEE_CONTROL.sub('', source))
    more_lists = second_lists(source)
    source = re.sub(r'(\\bibliographystyle(?:%s)\s*)\{[^{}]*\}' % '|'.join(more_lists), lambda m: m[1] + '{' + profile['bst'] + '}', source) if more_lists else source
    pre, found, body = source.partition(r'\begin{document}')
    if not found:
        raise SystemExit(f'{path}: no \\begin{{document}}; give the main file')
    body = body.split(r'\end{document}')[0]
    venue, own = old_style(source, path.parent)
    for p in own:
        shutil.copy(p, result)
    old_class = re.search(r'\\documentclass\s*(\[[^\]]*\])?\s*\{([^}]*)\}', pre)
    one_column = not (re.search(r'twocolumn|sigconf|reprint|\bprl\b|conference', (old_class[1] or '') + ' '.join(p.name for p in venue)) or old_class[2] in ('IEEEtran', 'ieeeconf') or re.search(r'\\begin\s*\{(?:figure|table)\*\}|\\twocolumn', body))
    lists = sorted(p.stem for p in template.glob('*.bst'))
    bst = profile['bst'] if profile['bst'] in lists or not lists else lists[0]
    if name == 'elsarticle' and re.search(r'\\cite(?:t|author)\*?\s*[\[{]', body) and (more := names_style(template, result)):
        bst = more
        say.append(f'the text prints names of authors (\\citet), which {profile["bst"]} cannot: {more}, the second style of Elsevier, is used')
    body = bibliography(BIB_COMMAND.search(pre)[0] + body if BIB_COMMAND.search(pre) else body, path, top, profile, next(p for p in (result / f'{bst}.bst', template / f'{bst}.bst') if p.is_file() or p.parent == template), result, say)
    if (result / f'{FILE}.bib').is_file():  # LaTeX sees the commands of these entries only after BibTeX
        entries = read_text(result / f'{FILE}.bib')
        for c in dict.fromkeys(re.findall(r'\\([A-Za-z]{2,})', entries)):
            line = definition(c, venue) or ('\\newcommand{\\doi}[1]{\\url{https://doi.org/#1}}' if c == 'doi' else None)
            if line and not re.search(r'\\(?:new|provide)command\*?\s*\{?\\%s(?![A-Za-z])' % c, pre):
                pre += '\n' + line
    names, textual = names_of(source, path, top), textual_cite(source, venue)
    pre = re.sub(r'\\let\s*\\cite\s*=?\s*\\cite[pt](?![A-Za-z])', '', pre)
    pre = without_settings(pre.replace(old_class[0], ''), dropped)
    pre, body, parts = split_front(pre, body)
    venue_names = [p.stem for p in venue] + list(profile.get('without', ()))
    pre, seen = packages(BIB_COMMAND.sub('', pre), profile, venue_names, dropped)
    if more_lists:
        pre = '\\usepackage{multibib}\n' + pre
    if profile.get('plain_fonts') and 'fontenc' in seen and 'times' not in args.options:  # else a computer without cm-super prints rough bitmap letters
        pre += '\n\\usepackage{lmodern}'
    needed = ({'booktabs'} if 'ruledtabular' in body else set()) | set(re.findall(r'[\w-]+', ' '.join(m[2] for p in venue for m in PACKAGE.finditer(re.sub(r'(?<!\\)%.*', '', read_text(p))))))
    first = [n for n in (*ALWAYS, *(x for x in FROM_OLD_STYLE if x in needed)) if n not in seen and n not in profile.get('has', ())]
    if profile['cite'] == 'cite':
        first.append('cite')
        body = keep_listed(body, numeric_cites(body, names, textual, say))
        parts['abstract'] = numeric_cites(parts['abstract'], names, textual, say)
        if textual and re.search(r'\\cite\s*[\[{]', source):
            say.append(r'\cite printed the names in the old style, so they are typed before the number: check_text lists these names as added, that is right')
    elif 'natbib' not in profile.get('has', ()):
        first.append('natbib')
    body = fit_floats(ruled_tables(plain_displays(body)), path.parent, profile['columns'], one_column, profile['table_caption'] == 'above')
    body = FLOAT.sub(lambda m: f'\\begin{{{m[1]}{m[2]}}}[t]{tidy(m[3].removeprefix("[!t]"))}\\end{{{m[1]}{m[2]}}}', without_forced_breaks(PAGE_BREAKS.sub('', body)))
    if name == 'IEEEtran':
        body = headings(body)
        body = re.sub(r'\\appendix(?![A-Za-z])', r'\\appendices', body)
    else:
        body = out_of_ieee(body)
        pre, own_proof = ieee_proofs(without_natbib_code(pre))
        if own_proof and 'amsthm' not in seen | set(first) | set(profile.get('has', ())):
            first.append('amsthm')
        if name == 'acmart' and 'nonacm' not in args.options and not re.search(r'\\acm(?:Conference|Journal|DOI)', source):
            args.options = ','.join(x for x in (args.options, 'nonacm') if x)
            say.append('the paper has no ACM data (conference, DOI, rights): the option nonacm keeps the empty fields off the page until the author has them; name it in the answer')
        if name == 'llncs':
            pre, counted = llncs_theorems(pre)
            args.options = ','.join(x for x in (args.options, counted) if x)
        if r'\begin{proof}' in body and not {'amsthm'} & (seen | set(first) | set(profile.get('has', ()))) and r'\begin{proof}' not in source:
            first.append('amsthm')
    front, parts['keywords'] = profile['front'], commas(parts['keywords'])
    if 'sign' in profile:
        parts['keywords'] = with_sign(parts['keywords'], profile['sign'])
    if r'\keywords{' in front:  # its argument may hold no empty line
        parts['keywords'] = re.sub(r'\n\s*\n', lambda _: '\\endgraf\n', parts['keywords'].strip())
    if 'amsthm' in profile.get('has', ()):  # the class has loaded it: the paper may not take its proof away
        pre = re.sub(r'\\let\s*\\(?:end)?proof\s*=?\s*\\(?:relax|undefined|@undefined)(?![A-Za-z@])', '', pre)
    if not parts['keywords']:
        front = re.sub(r'\\begin\{(\w*keywords?)\}\nKEYWORDS\n\\end\{\1\}\n|\\keywords\{KEYWORDS\}\n|\\noindent.*KEYWORDS\n', '', front)
    if (result / f'{CONTROL_FILE}.bib').is_file():
        front = f'\\bstctlcite{{{CONTROL}}}\n' + front  # the style obeys it only as the first citation
    front = re.sub('TITLE|ABSTRACT|KEYWORDS', lambda m: parts[m[0].lower()], front)
    relax = ''.join(f'\\let\\{c}\\relax' for c in profile.get('relax', ()) if 'amsthm' in seen or 'amsthm' in first)
    if name == 'IEEEtran' and not re.search(r'\\twocolumn\s*\[|\\begin\s*\{strip\}', body):  # columns of the last page end at the same height
        first.append('balance')
        pre, body = CITE_MARKS.sub('', pre), level_columns(body)
    proofs = ''
    if name == 'IEEEtran':
        pre, own_style = class_theorems(pre, body)
        if own_style:
            relax, first = '', [n for n in first if n != 'amsthm']
            proofs = '\\let\\proof\\IEEEproof\\let\\endproof\\endIEEEproof\n' if re.search(r'\\begin\s*\{proof\}', body) else ''
    if name == 'elsarticle':  # its \ref prints "Appendix A", and the paper has typed that word already
        body = appendix_letters(body)
    head = f'\\documentclass{f"[{args.options}]" if args.options else ""}{{{name}}}\n' + (relax + '\n' if relax else '') + proofs + ''.join(f'\\usepackage{{{n}}}\n' for n in first)
    if re.search(r'\\bibitem\s*\{', body) and not re.search(r'\\bibitem\s*\[', body):  # a typed list without names can only be cited by number
        head = head.replace('\\usepackage{natbib}', '\\usepackage[numbers]{natbib}')
    captions = profile.get('captions', '') if 'subcaption' in seen | set(first) else ''  # that package replaces the captions of the class
    early = '\\suppressfloats[t]\n' if profile['columns'] == 2 else ''  # no figure above the abstract
    captions += profile.get('spaces', '')
    pre = re.sub(r'\\if\w+\s*\\fi(?![A-Za-z])', '', pre)
    captions += '\n' + FLOAT_ROOM if profile['columns'] == 2 else ''
    parts['rest'] = re.sub(r'\\if\w+\s*\\fi(?![A-Za-z])', '', parts['rest']).strip()
    if name == 'IEEEtran' and 'hyperref' in seen | set(first):
        captions += '\n\\hypersetup{hidelinks}'  # no coloured boxes around the links
    text = head + re.sub(r'\n\s*\n+', '\n', pre).strip() + '\n' + captions + '\n%% END OF PREAMBLE\n\\begin{document}\n' + front + early + re.sub(r'\n{3,}', '\n\n', body).rstrip() + '\n\\end{document}\n'
    text = re.sub(re.escape(CODE_MARK).replace('%d', r'(\d+)'), lambda m: code[int(m[1])], text)
    copy_pictures(source, path.parent, result)
    for p in template.iterdir():
        if p.suffix in ('.cls', '.bst', '.sty') and (p.suffix != '.bst' or p.stem == bst):
            shutil.copy(p, result)
    (result / 'main.tex').write_text(text, encoding='utf-8', newline='\n')
    return parts, dropped, say, venue


def add_to_preamble(main, line):
    main.write_text(read_text(main).replace('%% END OF PREAMBLE', line + '\n%% END OF PREAMBLE', 1), encoding='utf-8', newline='\n')


def resized(text, scales, columns):
    """One better step for every table that was squeezed or blown up."""
    count = iter(range(10 ** 6))

    def one(m):
        n = next(count)
        step = next_step(m[1] + m[2], m[3], scales[n], columns, 'IEEEtran}' in text[:400]) if n in scales else None
        return f'\\begin{{{step[0]}}}{step[1]}\\end{{{step[0]}}}' if step else m[0]
    return FLOAT.sub(one, text)


def place(main):
    """Build for the page numbers and move late floats forward; a move that does not help is taken back."""
    def pages():
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / 'p'
            shutil.copytree(main.parent, copy)
            pictures_for_pdflatex(copy)
            (copy / main.name).write_text(marked(read_text(copy / main.name))[0], encoding='utf-8')
            run(['pdflatex', '-interaction=nonstopmode', '-no-shell-escape', '-draftmode', main.name], copy)
            log = (copy / main.name).with_suffix('.log')
            return late(log.read_text(encoding='utf-8', errors='replace')) if log.is_file() else []
    now, stuck, moved = pages(), set(), 0
    for _ in range(MOVES):
        number = next((n for n in now if n not in stuck), None)
        if number is None:
            break
        before = read_text(main)
        text = pull(before, number)
        if text:
            main.write_text(text, encoding='utf-8', newline='\n')
            then = pages()
            if len(then) < len(now):
                now, moved = then, moved + 1
                continue
            main.write_text(before, encoding='utf-8', newline='\n')
        stuck.add(number)
    return moved


def without_call(text, name):
    """The text without \\name{..}{..}: a command that only set the running head of the old venue."""
    m = re.search(r'\\%s(?![A-Za-z@])\s*' % re.escape(name), text)
    if not m:
        return text
    end = m.end()
    while (more := re.compile(r'\s*[{\[]').match(text, end)):
        opening = more.end() - 1
        end = balanced(text, opening) if text[opening] == '{' else text.index(']', opening) + 1
    return text[:m.start()] + text[end:]


def repair(main, venue, say, columns):
    """Build, take lost definitions from the old style, make wide floats fit; what cannot be done is named."""
    tried, old = set(), {}
    for _ in range(ROUNDS):
        scales, wide, _, commands, environments, errors, missing = probe(main)
        changed = False
        for c in commands:
            if c in tried:
                continue
            line = definition(c, venue) if c not in NO_TEXT else None
            tried.add(c)
            head = read_text(main).split('%% END OF PREAMBLE')[0]
            if c in LOOK_CALLS and f'\\{c}' in head:
                main.write_text(without_call(read_text(main), c), encoding='utf-8', newline='\n')
                changed = True
                continue
            if re.search(r'\\ps@|@(?:odd|even)(?:head|foot)|\\(?:pagestyle|markboth)', definition(c, venue, hiding=True) or '') and f'\\{c}' in head:
                main.write_text(without_call(read_text(main), c), encoding='utf-8', newline='\n')
                say.append(f'\\{c} set the running head of the old venue: dropped')
                changed = True
                continue
            if not line and c.startswith('if') and c not in ('if', 'ifx'):
                line = f'\\newif\\{c} \\{c[2:]}true % a switch of the old class'
                say.append(f'\\{c} was a switch of the old class: taken as true')
            if not line and c in PACKAGE_OF and PACKAGE_OF[c] not in head:
                line = f'\\usepackage{{{PACKAGE_OF[c]}}}'
            if not line and c in SHORT_FORMS:
                line = f'\\newcommand{{\\{c}}}{{\\emph{{{SHORT_FORMS[c]}}}\\@ifnextchar.{{\\@gobble}}{{}}}}'.join(('\\makeatletter ', '\\makeatother'))
                say.append(f'\\{c} came from the old class: it prints "{SHORT_FORMS[c]}", compare it with the original page')
            if not line and c == 'citep':
                line = '\\providecommand{\\citep}{\\cite}'
            if not line and c in NO_TEXT:
                line = f'\\providecommand{{\\{c}}}{{}}'
            if not line and c in JOURNALS:
                line = f'\\newcommand{{\\{c}}}{{{JOURNALS[c]}}}'
            if line and (line.startswith('\\newif') or re.search(r'\\%s(?![A-Za-z@])' % re.escape(c), head)):  # the preamble itself may use it
                main.write_text(re.sub(r'(\\documentclass.*\n)', lambda m: m[1] + line + '\n', read_text(main), count=1), encoding='utf-8', newline='\n')
            elif line:
                add_to_preamble(main, line)
            changed |= bool(line)
        for colour in re.findall(r"Undefined color [`']([\w-]+)'", ' '.join(errors)):
            line = next((m[0] for p in venue for m in re.finditer(r'\\definecolor\s*\{%s\}\s*\{\w+\}\s*\{[^}]*\}' % re.escape(colour), read_text(p))), None)
            if line and colour not in tried:
                add_to_preamble(main, line)
                changed = True
            tried.add(colour)
        for c in re.findall(r'LaTeX Error: Command \\(\w+) undefined', ' '.join(errors)):  # the paper changes a command that only the old class had
            if c not in tried:
                main.write_text(re.sub(r'(\\documentclass.*\n)', lambda m: m[1] + f'\\providecommand{{\\{c}}}{{}}\n', read_text(main), count=1), encoding='utf-8', newline='\n')
                changed = True
            tried.add(c)
        for c in re.findall(r"LaTeX Error: Command [`']\\([A-Za-z]+)' already defined", ' '.join(errors)):  # a symbol package of the paper after the fonts of the class
            if f'let {c}' not in tried:
                main.write_text(re.sub(r'(\\documentclass.*\n)', lambda m: m[1] + f'\\let\\{c}\\relax\n', read_text(main), count=1), encoding='utf-8', newline='\n')
                changed = True
            tried.add(f'let {c}')
        for e in environments:
            if e not in tried and e in ENVIRONMENTS:
                add_to_preamble(main, '\\newenvironment{%s}{%s}{%s}' % (e, *ENVIRONMENTS[e]))
                changed = True
            elif e not in tried and e in THEOREMS:
                add_to_preamble(main, '\\newtheorem{%s}{%s}' % (e, e.capitalize()))
                say.append(f'the old class defined the environment {e}: compare its numbers with the original')
                changed = True
            elif e not in tried and e == 'proof' and 'amsthm' not in read_text(main).split('%% END OF PREAMBLE')[0]:
                add_to_preamble(main, '\\let\\proof\\relax\\let\\endproof\\relax\\usepackage{amsthm}')
                changed = True
            elif e not in tried and (line := environment_definition(e, venue)):
                add_to_preamble(main, line)
                say.append(f'the environment {e} came from the old style: look at it on the page')
                changed = True
            tried.add(e)
        text = resized(read_text(main), scales, columns)
        changed |= text != read_text(main)
        main.write_text(text, encoding='utf-8', newline='\n')
        if wide and wide != old:
            text = shrink(read_text(main), wide)
            changed |= text != read_text(main)
            main.write_text(text, encoding='utf-8', newline='\n')
            old = wide
        if not changed:
            break
    if columns == 1 and (tables := fit_tables(read_text(main), wide, 390 if '{elsarticle}' in read_text(main) else 347)) != read_text(main):
        if '{sidewaystable}' in tables and '{rotating}' not in tables:
            tables = tables.replace('%% END OF PREAMBLE', '\\usepackage{rotating}\n%% END OF PREAMBLE', 1)
        main.write_text(tables, encoding='utf-8', newline='\n')
        scales, wide, _, commands, environments, errors, missing = probe(main)
        say.append('tables that were too wide for the line were fitted to it, or turned on a page of their own where the letters would be too small: look at them')
    text = read_text(main)
    say += [f'BY HAND: \\{c} is not defined: the old class made it' for c in commands] + [f'BY HAND: environment {e} is not defined' for e in environments]
    say += [f'BY HAND: package or file {f} is not on this computer' for f in dict.fromkeys(missing)] + [f'BY HAND: LaTeX says {e}' for e in errors if 'not found' not in e][:8]
    floats = [text.count('\n', 0, m.start()) + 1 for m in FLOAT.finditer(text)]
    say += [f'BY HAND: float at main.tex line {floats[n]} is {pt:.0f}pt too wide' for n, pt in wide.items()]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('paper')
    ap.add_argument('template')
    ap.add_argument('-o', '--out', required=True)
    ap.add_argument('--class', dest='cls')
    ap.add_argument('--options', default='')
    ap.add_argument('--columns', type=int, choices=(1, 2))
    ap.add_argument('--root')
    a = ap.parse_args()
    path, template, result = Path(a.paper).resolve(), Path(a.template).resolve(), Path(a.out).resolve()
    if path.suffix != '.tex' or not path.is_file() or not template.is_dir():
        raise SystemExit('give the main .tex file and the folder of the template')
    if result.exists() and any(result.iterdir()):
        raise SystemExit(f'{result} is not empty: choose a new folder')
    classes = sorted(p.stem for p in template.glob('*.cls'))
    if not a.cls and len(classes) != 1:
        raise SystemExit(f'name the class with --class: {", ".join(classes) or "no .cls in the template folder"}')
    a.cls = a.cls or classes[0]
    result.mkdir(parents=True, exist_ok=True)
    columns = a.columns or PROFILES.get(a.cls, OTHER)['columns']
    parts, dropped, say, venue = assemble(a, path, template, result)
    target = result / 'main.tex'
    if shutil.which('pdflatex'):
        repair(target, venue, say, columns)
        fit_equations.fit_files(target)
        if a.cls != 'IEEEtran' and probe(target)[2] and 'emergencystretch' not in read_text(target):
            add_to_preamble(target, '\\setlength{\\emergencystretch}{1em} % a line that cannot be broken well may stretch a little')
        if moved := place(target):
            say.append(f'{moved} float(s) moved forward in the source to print near their first mention: MOVED lines of check_text about them are right')
        say += [f'BY HAND: main.tex line {n} is {pt:.0f}pt too wide' for n, pt in probe(target)[2].items()]
    else:
        say.append('pdflatex is not installed: nothing was built or fitted')
    print(f'WROTE {target}: class {a.cls}, {len(read_text(target)) // 1000}k letters, body word for word from the paper')
    print('\nWRITE THE AUTHOR BLOCK: replace AUTHORS in main.tex with the class\'s own commands, from this source (addresses, marks, notes; nothing left out):\n' + parts['rest'])
    if a.cls in AUTHOR_FORM:
        print(f'\nform for {a.cls}: {AUTHOR_FORM[a.cls]}')
    print('\ntitle:', parts['title'][:200] or 'NOT FOUND, by hand', '\nabstract:', f'{len(parts["abstract"].split())} words' if parts['abstract'] else 'NOT FOUND, by hand', '| keywords:', parts['keywords'][:150] or 'none in the paper')
    print('preamble that stays (no need to read main.tex):\n' + re.sub(r'(?s)%% END OF PREAMBLE.*', '', read_text(target))[:1200])
    print('dropped with the old layout:', '; '.join(dict.fromkeys(dropped))[:900] or 'nothing')
    print('\nLEFT:', *(dict.fromkeys(say) if say else ['nothing: only the author block']), sep='\n- ')
    if any('is not defined' in x or 'LaTeX says' in x for x in say):
        print('CALL the Style Medic (agents/style-medic.md): the old style defined commands that the new class does not know')
    if r'\begin{thebibliography}' in read_text(target):
        print('CALL the Reference Builder (agents/reference-builder.md): the list of references is typed and still in its old form')


if __name__ == '__main__':
    main()
