# The long way: Word papers, new templates, and LaTeX that `short` could not take

Read this when the paper or the result is Word, when the template must first be understood, or when `morph.py short` stopped.

## Stage 1 - Understand
```bash
python SKILL/scripts/morph.py start PAPER TEMPLATE -o WORK     # add --root FOLDER for a LaTeX project whose main file uses ../
```
It locks the author's files, reads the paper and reads the template at the same time.

**Scout (template analyst)** works from `WORK/template/`. For a link this saves the page text and *lists* the files behind it. Read the whole page text, then ask the user before running `inspect_template.py` again on the chosen file with `--download` and a new `-o` folder. For a PDF-only template read [template-from-pdf.md](template-from-pdf.md). `report.md` ends with the sentences of the template that sound like rules: a first draft, to be checked and completed. The Scout writes `WORK/rules.md`: every rule the template gives (class and options, sections required and their order, abstract length, caption position, citation and reference style, page limit, anonymity, declarations), each with where it was found.

**Librarian (paper cataloguer)** settles the lines under `CHECK BY HAND`. Compare the printed inventory (headings, figures, tables, equations, references) with the paper yourself; call the agent only when there are real gaps. A wrong inventory spoils everything after it. Small faults (a heading taken for text, a missed caption) are corrected in `paper.json` ([paper-json.md](paper-json.md) explains its fields); never change wording there.

## Stage 2 - Convert
- To LaTeX: [word-to-latex.md](word-to-latex.md) (`write_latex.py`, then assemble the template's main file). As soon as it builds, run `python SKILL/scripts/fit_equations.py RESULT/main.tex` once: it breaks equations that are wider than the column, without changing the maths.
- To Word: [latex-to-word.md](latex-to-word.md) (`write_docx.py` with the template's styles or the measured spec). Word to Word uses the same scripts: the reader follows the paper, the writer follows the output.
- LaTeX to LaTeX that `short` could not take: use the converter (`write_latex.py`). If its draft garbles one part, such as the title block, copy that part from the author's file instead of repairing the draft. Never retype a passage.

For a long paper (more than about 12 pages or 6 tables) give the finishing work to several Builders at once, each owning its own files (`sections/03-*.tex` belongs to one agent only). The main file, bibliography and shared settings stay with you.

Then go on with step 2 of SKILL.md: `h2.py round WORK`.
