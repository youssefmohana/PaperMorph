"""Commands of an unusual old style that the new class does not know: show them to the Style Medic, and take its definitions only when they are proved safe.

usage: python style_fix.py look RESULT/main.tex --paper ORIGINAL.tex
       python style_fix.py apply RESULT/main.tex FIXES.tex --paper ORIGINAL.tex [--drops NAME,NAME]

look:  builds the result and prints, for every unknown command or environment, its first place in the text and its definition in the old style.
apply: FIXES.tex holds definitions only (\\newcommand, \\newenvironment, \\newtheorem, \\usepackage, \\definecolor ...), nothing else. Each is refused when
       - it prints a word that stands neither in the old style nor in the paper: nobody writes text into the paper through a definition;
       - it loses an argument (#1 is never used): then the words of the author would vanish. --drops NAME allows it, and the answer names it;
       - it reads or writes files or runs programs.
       Lines after "%% EARLY" come before the packages of the paper, for commands that its preamble uses; all others at the end of the preamble.
       Then the result is built. When LaTeX does not report fewer faults than before, everything is put back (exit code 1)."""
import argparse
import re
import shutil
import sys
from pathlib import Path

from common import read_text
from frame import add_to_preamble, build_log, definition, environment_definition, old_style, probe, system_style
from tex_source import balanced, expand_inputs, strip_comments

ALLOWED = re.compile(r'\\(newcommand|renewcommand|providecommand|DeclareRobustCommand|DeclareMathOperator|newenvironment|renewenvironment|newtheorem|theoremstyle|usepackage|definecolor|colorlet|newcounter|newlength|setlength|newif|let|def|makeatletter|makeatother|newcites)(?![A-Za-z@])\*?')
DANGER = re.compile(r'\\(?:input|include|openin|openout|read|write|immediate|special|catcode|directlua|ShellEscape|csname|scantokens|pdfobj|AtEndDocument|AtBeginDocument|everypar)(?![A-Za-z])|\\write18')
NAMES_ONLY = {'usepackage', 'theoremstyle', 'definecolor', 'colorlet', 'newcounter', 'newlength', 'setlength', 'newif', 'let', 'makeatletter', 'makeatother'}
LENGTH = re.compile(r'\b\d*\.?\d+\s*(?:pt|em|ex|cm|mm|in|bp|pc)\b|\b(?:plus|minus|fil+)\b')
EARLY = '%% EARLY'


def statements(text: str) -> list[str]:
    """One definition each; anything else stops the run."""
    text, out, pos = strip_comments(text), [], 0
    while True:
        pos += len(text[pos:]) - len(text[pos:].lstrip())
        if pos >= len(text):
            return out
        m = ALLOWED.match(text, pos)
        if not m:
            raise SystemExit(f'REFUSED: only definitions may stand in this file, not: {text[pos:pos + 80].strip()!r}')
        end = m.end()
        if m[1] == 'def':
            end = balanced(text, text.index('{', end))
        elif m[1] == 'newif':
            end = re.compile(r'\s*\\if\w+(?:\s*\\\w+(?:true|false))?').match(text, end).end()
        elif m[1] == 'let':
            end = re.compile(r'\s*\\[A-Za-z@]+\s*=?\s*(?:\\[A-Za-z@]+|\S)').match(text, end).end()
        elif not m[1].startswith('makeat'):
            while part := re.compile(r'\s*(?:(\{)|(\[)|\\[A-Za-z@]+)').match(text, end):
                if text[part.start():part.end()].strip().startswith('\\') and (ALLOWED.match(text, part.end() - len(part[0].strip())) or end != m.end()):
                    break  # the next definition begins
                end = balanced(text, part.end() - 1, '[]' if part[2] else '{}') if part[1] or part[2] else part.end()
        out.append(text[pos:end].strip())
        pos = end


def bodies(statement: str) -> list[str]:
    """The groups of a definition that can print something."""
    name = ALLOWED.match(statement)[1]
    if name in NAMES_ONLY:
        return []
    groups, pos = [], ALLOWED.match(statement).end()
    while (at := statement.find('{', pos)) >= 0:
        pos = balanced(statement, at)
        groups.append(statement[at + 1:pos - 1])
    keep = 2 if 'environment' in name else 1
    default = re.match(r'\\\w+\*?\s*(?:\{[^{}]*\}|\\[A-Za-z@]+)\s*\[\d\]\s*\[([^\]]*)\]', statement)  # printed when the paper gives no value
    return groups[-keep:] + ([default[1]] if default else [])


def shown_words(body: str) -> list[str]:
    body = re.sub(r'\\(?:setlength|addtolength|setcounter|addtocounter)\s*\{[^{}]*\}\s*\{[^{}]*\}', ' ', body)
    body = re.sub(r'\\(?:begin|end|vspace|hspace|stepcounter|refstepcounter|color|pagestyle|label|ref|value|usecounter)\*?\s*\{[^{}]*\}', ' ', body)
    body = LENGTH.sub(' ', re.sub(r'\\(?:[A-Za-z@]+|.)', ' ', body))
    return [w for w in re.findall(r'[^\W\d_]{2,}', body)]


def fault(statement: str, known: str, drops: set[str], paper: str = '') -> str:
    named = re.match(r'\\(?:let|def|(?:re)?new\w+|provide\w+|Declare\w+)\*?\s*\{?\s*\\?([A-Za-z@]+)', statement)
    if named and re.search(r'\\(?:def\s*|(?:re)?newcommand\*?\s*\{?\s*|DeclareMathOperator\*?\s*\{?\s*|let\s*)\\%s(?![A-Za-z@])' % re.escape(named[1]), paper):
        return f'the author defines {named[1]} in the paper: it keeps that meaning'
    if m := DANGER.search(statement):
        return f'{m[0]} is not allowed in a definition'
    if new := [w for w in dict.fromkeys(w for b in bodies(statement) for w in shown_words(b)) if not re.search(rf'(?i)(?<![^\W\d_]){re.escape(w)}(?![^\W\d_])', known)]:
        return f'prints words that stand neither in the old style nor in the paper: {" ".join(new)}'
    head = re.match(r'\\\w+\*?\s*\{?\s*\\?([A-Za-z@]+)\s*\}?\s*(?:\[(\d)\])?', statement)
    count = int(head[2]) if head and head[2] else max(map(int, re.findall(r'#(\d)', statement[:statement.find('{')])), default=0) if statement.startswith('\\def') else 0
    printed = ' '.join(bodies(statement))
    lost = [f'#{n}' for n in range(1, count + 1) if f'#{n}' not in printed]
    return f'the argument {", ".join(lost)} of {head[1]} would vanish; show it, or use --drops {head[1]} and tell the author' if lost and head[1] not in drops else ''


def old_files(paper: Path) -> tuple[str, list[Path]]:
    source = expand_inputs(paper, [])
    beside, _ = old_style(source, paper.parent)
    every = [*beside, *(p for p in paper.parent.glob('*.sty') if p not in beside), *system_style(source)]
    for p in list(every):  # colt2024.cls is made from jmlr.cls: its words are words of the old style too
        for name in re.findall(r'\\LoadClass(?:WithOptions)?\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}', read_text(p)):
            here = p.parent / f'{name.strip()}.cls'
            every += [f for f in ([here] if here.is_file() else system_style(f'\\documentclass{{{name.strip()}}}')) if f not in every]
    return source, every


def look(args: argparse.Namespace) -> int:
    main, paper = Path(args.result).resolve(), Path(args.paper).resolve()
    source, files = old_files(paper)
    log = build_log(main)
    _, _, _, commands, environments, errors, missing = probe(main, log)
    lines = read_text(main).splitlines()
    print(f'old style: {", ".join(p.name for p in files) or "no file found"}')
    for name, is_command in [*((c, True) for c in commands), *((e, False) for e in environments)]:
        pattern = re.compile(r'\\%s(?![A-Za-z@])' % re.escape(name) if is_command else r'\\begin\s*\{%s\}' % re.escape(name))
        places = [n for n, line in enumerate(lines, 1) if pattern.search(line)]
        print(f'\n== {chr(92) if is_command else "environment "}{name}: {len(places)} times' + (f', first in main.tex line {places[0]}: {lines[places[0] - 1].strip()[:200]}' if places else ', only inside other commands'))
        print('   old definition:', ((definition if is_command else environment_definition)(name, files) or 'not found')[:700])
    where = {e[:140]: f'{e[:140]} (line {n})' for e, n in reversed(re.findall(r'(?m)^! (.*)(?:\n(?!!).*){0,12}?\nl\.(\d+)', log)) for e in ['! ' + e, e]}
    hidden = [c for c in re.findall(r'\\(?:renew|provide|new)command\*?\s*\{?\\(\w+)\}?\s*\[\d\]\s*\{\s*\}', read_text(main).split('%% END OF PREAMBLE')[0])]
    print(*(f'\nCAREFUL: \\{c} is defined so that it prints nothing: the words of the author in it are lost' for c in hidden), sep='')
    print('\nLaTeX says:', *([where.get(e, e) for e in errors] or ['nothing else']), *(f'file {f} is missing' for f in missing), sep='\n- ')
    return int(bool(commands or environments or errors))


def faults_of(main: Path) -> int:
    _, _, _, commands, environments, errors, missing = probe(main)
    return len(commands) + len(environments) + len(errors) + len(missing)


def apply(args: argparse.Namespace) -> int:
    main, paper = Path(args.result).resolve(), Path(args.paper).resolve()
    source, files = old_files(paper)
    known = source + ' '.join(read_text(p) for p in files)
    first, _, rest = read_text(Path(args.fixes)).partition(EARLY)
    drops = {d.strip('\\') for d in args.drops.split(',') if d}
    late, early = statements(first), statements(rest)
    refused = [(s, why) for s in late + early if (why := fault(s, known, drops, source))]
    if refused:
        print(*(f'REFUSED {s[:120]}\n   {why}' for s, why in refused), 'Nothing was changed.', sep='\n')
        return 1
    before, old = faults_of(main), read_text(main)
    if early:
        main.write_text(re.sub(r'(\\documentclass.*\n)', lambda m: m[1] + '\n'.join(early) + '\n', old, count=1), encoding='utf-8', newline='\n')
    if late:
        add_to_preamble(main, '\n'.join(late))
    after = faults_of(main)
    if after >= before > 0 or after > before:
        main.write_text(old, encoding='utf-8', newline='\n')
        print(f'PUT BACK: LaTeX reported {before} faults before and {after} after these definitions')
        return 1
    print(f'TAKEN: {len(late) + len(early)} definitions; faults of LaTeX {before} -> {after}' + (f'\nLOST ON PURPOSE, tell the author: what stands in {", ".join(sorted(drops))}' if drops else ''))
    with (Path(args.fixes).parent / 'fixes-taken.tex').open('a', encoding='utf-8') as record:
        record.write('\n'.join(late + ([EARLY, *early] if early else [])) + '\n\n')
    print('Compare the pages with the original where these commands stand: the script cannot see how they look.')
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)
    a, b = sub.add_parser('look'), sub.add_parser('apply')
    a.add_argument('result')
    b.add_argument('result')
    b.add_argument('fixes')
    b.add_argument('--drops', default='')
    for one in (a, b):
        one.add_argument('--paper', required=True)
    args = ap.parse_args()
    if not shutil.which('pdflatex'):
        raise SystemExit('pdflatex is needed: a repair that nobody built is not taken')
    sys.exit({'look': look, 'apply': apply}[args.command](args))


if __name__ == '__main__':
    main()
