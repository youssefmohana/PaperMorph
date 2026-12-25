# PaperMorph

**New shape. Same words.**

![How PaperMorph works](assets/diagram.svg)

A skill for **Claude** and **Codex** that puts a finished paper into a journal or conference template. **The text stays the same: no word is added, removed or rewritten.**

| Paper | Template | Result |
|---|---|---|
| Word or LaTeX | link, PDF, zip, Word file or folder | LaTeX or Word |

## Install

**Fast way, for all apps at once:**

```bash
git clone https://github.com/youssefmohana/PaperMorph.git
cd PaperMorph
python install.py all
```

This adds PaperMorph to Claude Code and Codex, installs the Python packages, and makes `papermorph.zip` for Claude Desktop, which you upload once (see below). To update later: `git pull`, then `python install.py all --update`.

Or choose one app:

| App | Command | Then |
|---|---|---|
| **Claude Desktop** or claude.ai | `python install.py desktop` | upload `papermorph.zip`, see below |
| **Claude Code** | `python install.py claude` | `/papermorph` |
| **Codex** | `python install.py codex` | `$papermorph` |

For one app, also run `pip install -r requirements.txt`.

### Claude Desktop

![Steps to add PaperMorph to Claude Desktop](assets/install-claude.gif)

1. Turn on **Settings > Capabilities > Code execution and file creation**.
2. Run `python install.py desktop`. It makes `papermorph.zip`.
3. Open **Customize > Skills**, click **+**, then **Create skill > Upload a skill**, and choose the zip. If your sidebar shows **Plugins** instead, use **Plugins > Add > Upload plugin**.
4. Start a new chat, attach your paper and the template, and ask for PaperMorph.

An uploaded skill runs in Claude's own workspace, where LaTeX or Word may be missing. Then the pages cannot be checked there, and the skill says so. For the full check, use Claude Code or Codex on your computer.

### Codex

![Steps to add PaperMorph to Codex](assets/install-codex.gif)

1. Run `python install.py codex`. It copies the skill to `~/.agents/skills/papermorph`.
2. Run `pip install -r requirements.txt`.
3. Start Codex and type `$papermorph`, or `/skills` to see the list. If it is not there, restart Codex.

The pictures are drawings of the steps; the buttons in your version may look different.

### What it needs

Python 3.10+. For LaTeX results: TeX Live or MiKTeX. To see Word pages: Microsoft Word or LibreOffice. `python scripts/doctor.py` shows what works on your computer.

## Use

- Claude Code: `/papermorph Put my paper my.docx in this template: https://...`
- Codex: `$papermorph Put my LaTeX paper main.tex in the Word style of template.pdf`

## Agents

Scripts do the exact work: reading, converting, comparing every word and measuring every page. They use no tokens. Agents only judge what a script cannot, and each one gets a small task file instead of the whole paper.

| Agent | Job | Called |
|---|---|---|
| **Scout** | reads the template and writes down its rules | once |
| **Librarian** | settles parts of the paper that could not be read | only if there are some |
| **Builder** | fits long papers to the template, part by part | long papers |
| **Eagle Eye** | layout: overlaps, wide text, pictures, empty areas | every round |
| **Gatekeeper** | format: checks the template rules one by one | if there is something new |
| **Detail Hunter** | tables, maths and references | if there is something new |
| **Word Guardian** | judges lines the scripts cannot decide | only if there are some |
| [**Seal**](agents/change-auditor.md) | last gate: proves that the text is the same | once |
| [**Critic**](agents/writing-reviewer.md) | says which sections are written well; edits nothing | only if you ask |

The reviewers run at the same time. After a fix, only those with something new to judge are called again.

The template may print words of its own, such as "Abstract", and sets the references in its own style. The skill lists such differences for you.

## Commands

The skill runs these for you. You can also run them yourself:

```bash
python scripts/morph.py start my.docx template.pdf -o work   # lock and read the paper, read the template
python scripts/morph.py check work result/main.tex           # build the pages, compare every word, write a report
                                                             # and a task file for each reviewer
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
