# PaperMorph

**New shape. Same words.**

![How PaperMorph works](assets/diagram.svg)

A skill for **Claude** and **Codex** that puts a finished paper into a journal or conference template. **The text stays the same: no word is added, removed or rewritten.**

| Paper | Template | Result |
|---|---|---|
| Word or LaTeX | link, PDF, zip, Word file or folder | LaTeX or Word |

## Install


```bash
# Claude Code
git clone https://github.com/youssefmohana/PaperMorph-.git ~/.claude/skills/papermorph
# Codex
git clone https://github.com/youssefmohana/PaperMorph-.git ~/.agents/skills/papermorph

pip install -r requirements.txt
```

Needs Python 3.10+. For LaTeX results: TeX Live or MiKTeX. To see Word pages: Microsoft Word or LibreOffice. `python scripts/doctor.py` shows what works on your computer.

## Use

- Claude: `/papermorph Put my paper my.docx in this template: https://...`
- Codex: `$papermorph Put my LaTeX paper main.tex in the Word style of template.pdf`

## Agents

| Agent | Job |
|---|---|
| **Scout** and **Librarian** | read the template rules and the paper |
| **Builder** | fits long papers to the template, section by section |
| **Word Guardian** | looks for lost or changed words |
| **Gatekeeper** | checks every rule of the template |
| **Eagle Eye** | looks at every page |
| **Detail Hunter** | checks tables, maths, figures and references |
| [**Critic**](agents/writing-reviewer.md) | says which sections are written well or not; edits nothing |
| [**Seal**](agents/change-auditor.md) | last gate: proves that the text is the same |

The template may print words of its own, such as "Abstract", and sets the references in its own style. The skill lists such differences for you.

## Commands

The skill runs these for you. You can also run them yourself:

```bash
python scripts/morph.py start my.docx template.pdf -o work   # lock and read the paper, read the template
python scripts/morph.py check work result/main.tex           # build the pages, compare every word, write a report
```

`check` builds the pages and compares the words at the same time.

**Second witness (optional).** `engine/` is a small Rust program that compares the words again with its own reader. Build it once with `cargo build --release --manifest-path engine/Cargo.toml`. Without it, or if Windows refuses to start a program built on your computer, the report says `NOT RUN` and the other checks go on.

**arXiv sources** often come with a `.bbl` file and no `.bib`. The references are then read from the `.bbl`, as they were printed.

## Tests

```bash
for t in tests/test_*.py; do python "$t" || echo "FAILED $t" & done; wait
cargo test --manifest-path engine/Cargo.toml   # only if you use the second witness
```

All test papers are invented. Please never add a real manuscript.

## Limits

Tested on Windows with Word and MiKTeX. Not yet tested: Codex, LibreOffice, macOS and Linux. Always read the final PDF before you submit it.
