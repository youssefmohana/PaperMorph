"""Repairs of a finished result in one go: morph.py round uses this file.

An edits file holds any number of blocks. The old text must stand exactly once in the file; spaces at line ends and the kind of line end do not matter.

@@ main.tex
<<<
\\begin{table}[t]
===
\\begin{table}[b]
>>>

All blocks are applied, or none. guard.py then compares every word with the version before; a change of the text puts everything back."""
import argparse
import re
from pathlib import Path

import guard
from common import read_text

BLOCK = re.compile(r'^@@ *(\S.*?) *\n<<<\n(.*?)\n?===\n(.*?)\n?>>> *$', re.S | re.M)
AUTHORS = '\\author{AUTHORS}'


def parse(text: str) -> list[tuple[str, str, str]]:
    text = text.replace('\r\n', '\n')
    blocks = [(m[1], m[2], m[3]) for m in BLOCK.finditer(text)]
    if len(blocks) != len(re.findall(r'(?m)^@@ ', text)) or not blocks:
        raise SystemExit('EDITS: a block is not complete. Form: "@@ FILE", "<<<", old text, "===", new text, ">>>", each mark on its own line')
    return blocks


def replaced(text: str, old: str, new: str, name: str) -> str:
    lines = [re.escape(x.rstrip()) for x in old.split('\n')]
    found = list(re.finditer(r'[ \t]*\n'.join(lines), text)) if old.strip() else []
    if len(found) != 1:
        raise SystemExit(f'EDITS: this text stands {len(found)} times in {name}, it must stand once; nothing was changed:\n{old[:300]}')
    return text[:found[0].start()] + new + text[found[0].end():]


def apply(folder: Path, blocks: list[tuple[str, str, str]]) -> list[str]:
    """Write all blocks, or none when one does not fit."""
    texts: dict[str, str] = {}
    for name, old, new in blocks:
        path = (folder / name).resolve()
        if not path.is_relative_to(folder.resolve()) or path.suffix not in ('.tex', '.bib') or not path.is_file():
            raise SystemExit(f'EDITS: {name} is no .tex or .bib file of the result; nothing was changed')
        texts[name] = replaced(texts.get(name) or read_text(path).replace('\r\n', '\n'), old, new, name)
    for name, text in texts.items():
        (folder / name).write_text(text, encoding='utf-8', newline='\n')
    return list(texts)


def write_authors(result: Path, block: str, before: Path) -> None:
    """The author block stands in no guard: it is new form for the author's own names, and the check compares it with the original.
    `before` keeps the block that was written, so that a later round can write a better one in its place."""
    text, new = read_text(result).replace('\r\n', '\n'), block.replace('\r\n', '\n').strip()
    place = AUTHORS if AUTHORS in text else read_text(before) if before.is_file() else 'AUTHORS'
    if text.count(place) != 1:
        raise SystemExit('the author block of the last round stands no longer in the main file as it was written: use --edits for this change')
    result.write_text(text.replace(place, new), encoding='utf-8', newline='\n')
    before.write_text(new, encoding='utf-8', newline='\n')


def guarded(work: Path, result: Path, blocks: list[tuple[str, str, str]]) -> int:
    """Save, apply, compare. 0: only the layout changed. Anything else: the saved version is back."""
    n = next(i for i in range(1, 1000) if not (work / f'guard-{i}').exists())
    folder = work / f'guard-{n}'
    guard.save(argparse.Namespace(result=result, out=folder))
    apply(result.parent, blocks)
    return guard.check(argparse.Namespace(guard=folder))
