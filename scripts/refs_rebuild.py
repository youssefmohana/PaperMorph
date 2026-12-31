"""A typed reference list that the scripts could not take apart: an agent does it, and this script proves every entry.

usage: python refs_rebuild.py open RESULT/main.tex -o WORK [--style NAME.bst]
       python refs_rebuild.py apply RESULT/main.tex WORK DRAFT.bib [DRAFT2.bib ...] [--leave KEY,KEY]

open:  writes WORK/references-open.txt: only the references that need an agent, one block "== KEY" and the author's line.
apply: reads the .bib drafts of the agents (Reference Builder), lets the style of the template print every entry, and accepts an entry only when
       - every field is a piece of the author's line, word after word (names may be turned round), and
       - the printed line has every word and number of the author's line, as often as before, and no other.
       When all are accepted, the typed list in RESULT gives way to references.bib. --leave: these stay as typed; at most one in five.
       Exit code 1: some entries were refused; nothing was changed, the reasons are printed.
Nothing is looked up, completed or corrected. The script cannot see a journal put into the field "title": a reviewer looks at the list."""
import argparse
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Optional

from common import load_json, read_text, save_json
from frame_bib import CONTROL, CONTROL_FILE, control_entry
from frame_refs import COMMAND, ENOUGH, FILE, FONTS, LIST, as_typed, entry, listed, printed, same, with_bib, word_list, written
from refs import parse_bib
from tex_source import balanced

TYPES = {'article', 'inproceedings', 'incollection', 'book', 'inbook', 'phdthesis', 'mastersthesis', 'techreport', 'manual', 'proceedings', 'unpublished', 'misc'}
FIELDS = {'author', 'title', 'journal', 'booktitle', 'editor', 'volume', 'number', 'pages', 'year', 'month', 'publisher', 'address', 'edition', 'series', 'institution', 'school', 'organization', 'howpublished', 'note', 'eprint', 'type', 'chapter', 'url', 'doi'}
FORM = {'emph', 'textit', 'textbf', 'textsc', 'textsl', 'textrm', 'textup', 'texttt', 'newblock', 'url', 'href', 'doi', 'path', 'itshape', 'bfseries', 'scshape', 'sc', 'enspace', 'quad', 'natexlab', 'mbox', 'textquotedblleft', 'textquotedblright', 'penalty', 'relax', 'hskip', *FONTS}
OPEN, KEPT = 'references-open.txt', 'references-typed.json'


def unwrapped(item: str) -> str:
    """Without the wrappers of REVTeX lists (\\bibinfo {author} {..}); what they print stays."""
    item = re.sub(r'\\(?:BibitemOpen|BibitemShut\s*\{\w*\}|bibAnnoteFile\s*\{[^{}]*\}\s*\{[^{}]*\}|Eprint\w*\s*(?=\{\}))|\\(?=\s)', ' ', item)
    item = re.sub(r'\\href@noop\s*\{[^{}]*\}\s*', '', item).replace(r'{\doibase ', '{https://doi.org/')
    for name, skip in (('bibinfo', 1), ('bibfield', 1), ('bibfnamefont', 0), ('bibnamefont', 0), ('bibnamefont', 0), ('citenamefont', 0), ('enquote', 0)):
        pattern = re.compile(r'\\%s\s*%s\{' % (name, r'\{[^{}]*\}\s*' * skip))
        while m := pattern.search(item):
            end = balanced(item, m.end() - 1)
            inner = item[m.end():end - 1]
            item = item[:m.start()] + (f"``{inner}''" if name == 'enquote' else inner) + item[end:]
    item = re.sub(r'(?<![\\\w}])\{((?:[^{}\\]|\\text\w+\s*\{[^{}]*\})*)\}', r'\1', item)  # groups that only held a wrapper
    return re.sub(r'\s+([,.;])', r'\1', re.sub(r'\s+', ' ', item)).strip()


def stands_in(piece: list[str], line: list[str]) -> bool:
    return any(line[i:i + len(piece)] == piece for i in range(len(line) - len(piece) + 1))


def fault(item: str, kind: str, fields: dict[str, str], line: Optional[str]) -> str:
    """Why this entry is refused, or ''."""
    if kind not in TYPES or set(fields) - FIELDS:
        return f'unknown type or field: {kind} {", ".join(sorted(set(fields) - FIELDS))}'
    typed = word_list(item)
    dropped = list((Counter(word_list(item, True)) - Counter(w for v in fields.values() for w in word_list(v, True))) & Counter(['no', 'not', 'number', 'in', 'and', 'page', 'pages', 'edition', 'others']))
    before_title = re.search(r'(?i)[.,"“:]\s*(no|in|and|number|pages?)\s+\W*%s' % re.escape((word_list(fields.get('title', ''), True) or ['\0'])[0]), item)
    if before_title and before_title[1].lower() in dropped:
        return f'title: the author writes "{before_title[0].strip(" .,:")}", the word "{before_title[1]}" is lost'
    for name, value in fields.items():
        parts = [p for n in re.split(r'\s+and\s+', value) for p in n.split(',')] if name in ('author', 'editor') else re.split(r'[.;,]\s', value) if name in ('note', 'howpublished') else [value]
        for part in parts:
            if part.strip() != 'others' and not stands_in(word_list(part), typed):
                return f'{name}: "{part.strip()[:70]}" does not stand like this in the line of the author'
    everything = ' '.join(fields.values())
    for command in {m[1:] for m in re.findall(COMMAND, item) if m[1:].isalpha() and len(m) > 3} - FORM:
        if not re.search(r'\\%s(?![A-Za-z])' % command, everything):
            return f'the command \\{command} is lost (it may print a name, such as a journal)'
    if line is None:
        return 'the new style prints nothing for it'
    if not same(item, {'author': '', **fields}, line):
        lost, extra = word_list(item), word_list(line)
        return f'printed by the new style without: {" ".join(w for w in dict.fromkeys(lost) if lost.count(w) > extra.count(w)) or "-"}; with too much: {" ".join(w for w in dict.fromkeys(extra) if extra.count(w) > lost.count(w)) or "-"}'
    return ''


def find_style(main: Path, wanted: str) -> Path:
    if wanted and Path(wanted).is_file():
        return Path(wanted)
    here = sorted(main.parent.glob('*.bst'))
    named = [p for p in here if p.name == wanted or (not wanted and p.stem == 'IEEEtran')] or (here if len(here) == 1 else [])
    if named:
        return named[0]
    name = wanted or ('IEEEtran.bst' if re.search(r'\\documentclass[^{]*\{IEEEtran\}', read_text(main)) else '')
    found = subprocess.run(['kpsewhich', name], capture_output=True, text=True).stdout.strip() if name else ''
    if not found:
        raise SystemExit(f'Which style does the template want? Give --style NAME.bst. Here: {", ".join(p.name for p in here) or "none"}')
    return Path(found)


def open_(args: argparse.Namespace) -> int:
    main, work = Path(args.result).resolve(), Path(args.out)
    items = {k: unwrapped(v) for k, v in listed(read_text(main)).items()}
    if not items:
        raise SystemExit('No typed reference list in this file: nothing to do')
    style = find_style(main, args.style)
    parsed = {k: e for k, v in items.items() if (e := entry(v))}
    lines = printed({k: written(k, *e) for k, e in parsed.items()}, style)
    good = {k: list(e) for k, e in parsed.items() if k in lines and same(items[k], e[1], lines[k])}
    left = [k for k in items if k not in good]
    work.mkdir(parents=True, exist_ok=True)
    save_json(work / KEPT, {'style': str(style), 'items': items, 'good': good})
    (work / OPEN).write_text('\n\n'.join(f'== {k}\n{items[k]}' for k in left) + '\n', encoding='utf-8')
    print(f'{len(items)} references, {len(good)} taken apart by the script, {len(left)} for the Reference Builder: {work / OPEN}')
    return 0


def apply(args: argparse.Namespace) -> int:
    main, work = Path(args.result).resolve(), Path(args.work)
    kept = load_json(work / KEPT)
    items, style, source = kept['items'], Path(kept['style']), read_text(main)
    if {k: unwrapped(v) for k, v in listed(source).items()} != items:
        raise SystemExit('The typed list in the result is not the one that was opened: run "open" again')
    entries = {k: tuple(e) for k, e in kept['good'].items()}
    for path in args.drafts:
        entries.update({k: (e['type'], {n: v for n, v in e['fields'].items() if v.strip()}) for k, e in parse_bib(read_text(Path(path))).items() if k in items and k not in kept['good']})
    leave = [k for k in args.leave.split(',') if k]
    entries = {k: e for k, e in entries.items() if k not in leave}
    lines = printed({k: written(k, *e) for k, e in entries.items()}, style)
    faults = {k: fault(items[k], *entries[k], lines.get(k)) if k in entries else 'no entry in the drafts' for k in items if k not in leave and k not in kept['good']}
    refused = {k: why for k, why in faults.items() if why}
    for k, why in refused.items():
        print(f'REFUSED {k}: {why}\n   the author: {items[k][:300]}')
    if refused or len(leave) > (1 - ENOUGH) * len(items):
        print(f'\n{len(refused)} refused, {len(leave)} left as typed, of {len(items)}. Nothing was changed.' + ('' if refused else ' Too many stay as typed: a mixed list looks worse than the old one.'))
        return 1
    text = with_bib(source, items)
    call, names = f'\\bibliography{{{FILE}}}', FILE
    if style.stem == 'IEEEtran':
        names = f'{CONTROL_FILE},{FILE}'
        (main.parent / f'{CONTROL_FILE}.bib').write_text(control_entry(LIST.search(source)[0]), encoding='utf-8', newline='\n')
        if r'\bstctlcite' not in text:
            text = text.replace(r'\begin{document}', '\\begin{document}\n\\bstctlcite{%s}' % CONTROL, 1)
    text = re.sub(r'\\bibliographystyle\s*\{[^}]*\}', '', text).replace(call, f'\\bibliographystyle{{{style.stem}}}\n\\bibliography{{{names}}}', 1)
    (main.parent / f'{FILE}.bib').write_text('\n'.join(written(k, *entries[k]) if k in entries else as_typed(k, v) for k, v in items.items()), encoding='utf-8', newline='\n')
    main.write_text(text, encoding='utf-8', newline='\n')
    print(f'{len(items) - len(leave)} of {len(items)} references are in the style {style.stem} now, each compared word by word with the line of the author' + (f'; as typed: {", ".join(leave)}' if leave else ''))
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)
    a, b = sub.add_parser('open'), sub.add_parser('apply')
    a.add_argument('result')
    a.add_argument('-o', '--out', required=True)
    a.add_argument('--style', default='')
    b.add_argument('result')
    b.add_argument('work')
    b.add_argument('drafts', nargs='*')
    b.add_argument('--leave', default='')
    args = ap.parse_args()
    sys.exit({'open': open_, 'apply': apply}[args.command](args))


if __name__ == '__main__':
    main()
