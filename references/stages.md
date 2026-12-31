# The stages in detail

`h2.py` runs these steps for you. Open this file only at the heading you need: when a report prints a line you do not understand, when you work without `h2.py` (Word results, a thesis), or when a role is not clear.

### Stage 3 - Checks by script (`round` has run them already)

```bash
python SKILL/scripts/morph.py check WORK RESULT/main.tex --allow WORK/allow.txt     # leave out --allow while there is no such file
```
Every run builds the pages new (`WORK/pages-1`, `pages-2`, ...), compares every word, reference, citation, number and count with the locked paper, and writes `WORK/check-N.md`. If the paper cites with raised numbers, add `--superscript-cites`. It reads the files themselves, so it also catches faults of the converter. Exit code 0 means no difference.

Every reported line is either fixed or explained by the template (for example the word "Abstract" that the class prints itself). Put explained lines in `WORK/allow.txt`; `check_parts.py` has no such list: explain its lines in the answer.
```
Abstract # the class prints this word itself
Acknowledgment => Acknowledgments # the acks environment prints the plural
(2020) => [cite] # copy the marks [cite] and | from the report
```
A line accepts only that text, not the rest of its paragraph. Never add one only to make the check quiet.

- `CITATION` = another reference is cited at that place; `COUNT` = fewer pictures, tables, formulas or equation numbers; `TABLE` = a cell stands in another column; `LINK LOST` = a web address is gone; for a reference it names the field that differs.
- `NOT CHECKED` = a LaTeX command the checker does not know: look at each place in the PDF, then add the command (`\name`) to the `--allow` file.
- **Second witness**: a separate Rust program in `engine/` that reads the words in its own way. Its lines are hints. `NOT RUN` means that only one program compared the words; say so, and never work around a computer that refuses to start it.
- A LaTeX paper without its `.bib` is read from the `.bbl` (a note says so): compare the references with the paper's PDF.

### Repairs of the layout

Wide tables, algorithms, boxes and drawings that the scripts could not fit go to the **Layout Fixer** ([agents/layout-fixer.md](../agents/layout-fixer.md)), one agent for all of them. It always works behind the guard:

```bash
python SKILL/scripts/guard.py save RESULT -o WORK/guard-1      # before the agent starts
python SKILL/scripts/guard.py check WORK/guard-1               # after it has finished
```
`SAME TEXT` means that only layout commands changed. Exit code 2: close the program that holds a file open, then run `check` again. After `REFUSED` every change was put back: start again with a new folder and tell the agent which line was refused. Use the guard for **every** repair of a finished result, also your own. The author block is written before that point; stage 3 compares it with the original. Never save again to get a refused change through.

### Stage 4 - Council

`check` ends with a list `REVIEWERS`: one small task file in `WORK/packets-N/` for each, and whether to call it.

- **Eagle Eye** (layout): measured page faults with crops, then the page sheets. Always called.
- **Gatekeeper** (format): the facts of the result against `rules.md`.
- **Detail Hunter** (tables, maths, references): every table, compared cell by cell.
- **Word Guardian** (words): only the lines a script could not decide.

Launch those marked CALL in one message, with the briefs of [references/council.md](council.md). They only read and report. Give them the task file, not the whole paper. You are the chair: check each finding (reviewers are sometimes wrong), fix the true ones together, run `check` once, and call again only those with something new. After three rounds, stop and tell the user honestly what is left. Without an agent tool you need no briefs: read the task files marked CALL, look at the sheets, and judge.

Do not skip this stage because the scripts are green: a script cannot see an ugly page or a missed journal rule.

**Critic (writing reviewer)**: only if the user wants to know how well the paper is written, because it has to read all of it. Offer it in the final answer. The brief is in [agents/writing-reviewer.md](../agents/writing-reviewer.md); its findings change nothing in the paper. Save its answer as `writing-report.md` beside the deliverable.

**Reference Finder**: only if the user asks to check the references or to find related papers. It looks them up in Crossref, OpenAlex and arXiv, so something leaves the computer. First run `python SKILL/scripts/find_references.py WORK/paper.json`, which sends nothing, show the user what it prints, and wait for a yes; mention that the search words can tell others the topic of an unpublished paper. After the yes, start one agent with the brief in [agents/reference-finder.md](../agents/reference-finder.md) and tell it what was allowed: everything, `--check-only`, or other `--words`. Save its answer as `suggested-references.md` beside the deliverable. Never put a suggestion or a correction into the paper yourself: the author chooses. When the author names the entries to add, that is a change of the paper by the author: put them in the author's own file and convert again.

### Stage 5 - Audit

When the council is done, the **Seal (change auditor)**, a fresh agent that made and reviewed nothing, gets `WORK/packets-N/text.md` and the brief in [agents/change-auditor.md](../agents/change-auditor.md). It runs `scripts/audit.py check`, judges every accepted difference, and looks for new text, applied writing advice and reviewers who skipped work. Nothing is delivered before it says PASS. After a FAIL: fix, rebuild, and audit again with a fresh agent; after three FAILs stop and tell the user what is left.

### Stage 6 - Deliver

For LaTeX, `python SKILL/scripts/morph.py deliver WORK RESULT/main.tex` puts the PDF and `.bbl` of the last check into the folder and lists it; that check built a fresh copy, so no further build is needed. Give a clean folder: LaTeX → main file, sections, `.bib`, figures, the template's class files, the built PDF (from `WORK/pages-N/build`), and none of `.aux .log .out .blg .bcf .run.xml .toc .synctex.gz .fls .fdb_latexmk` (keep `.bbl`, arXiv and some journals want it). Remove template files nobody uses, such as its sample `.bib` and pictures. Word → the `.docx` (and a PDF if one could be made). Test it once from a fresh copy, so nothing depends on the work folder.

Final answer, short and in plain words:
- where the files are, and which file to open first;
- the check results in numbers (words changed/missing/added, references, citations, pages, council verdict, audit verdict);
- choices you made that the user may want to reverse;
- what the user must fill in or decide;
- if the Reference Finder was asked: how many references need a look and how many papers it suggests; nothing was added to the paper;
- if the Critic was asked: its report in two or three lines; and possible mistakes seen in the text, listed and **not** changed;
- what could not be checked here.

## Only checking a paper that is already converted

The user has the original and a finished version and asks what differs. Convert nothing; the original stays as it is.
```bash
python SKILL/scripts/check_text.py ORIGINAL RESULT/main.tex --with-refs --max 999
python SKILL/scripts/check_parts.py ORIGINAL RESULT/main.tex
```
Judge every line they print: a real change of the content, or only the new form (author block, reference style, broken formulas). Open the two files only at those places, never the whole papers. For a line about a formula, a table or a list of citations, find the exact sign, cell or key. Then report each real change with file, line, old and new; name what the scripts could not read (`NOT CHECKED`).
