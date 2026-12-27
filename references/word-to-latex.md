# Making LaTeX

## 1. Write the parts

```bash
python SKILL/scripts/write_latex.py WORK/paper.json -o OUT --cite natbib --columns 1
```

| Option | Choose |
|---|---|
| `--cite` | `natbib` (`\citep/\citet`), `biblatex` (`\autocite/\textcite`) or `cite` (`\cite` only) - which commands the template defines, not only which package it loads: search its class, `.cbx` and sample for `\citet`/`\textcite`. A biblatex style may offer the natbib commands (`acmauthoryear`, used by JAIR, does): then take `natbib` and let the template's own preamble load biblatex. `biblatex` also writes web pages as `@online` with `urldate` |
| `--columns 2` | for two-column templates: wide tables become `table*` |
| `--bib` | leave it out to let the paper decide: a typed list or one read from a `.bbl` is written as `verbatim`, everything else as `references.bib`. `--bib verbatim` writes `thebibliography` with the references exactly as typed; for templates that allow it or when the author wants no change of style. Only for papers whose references were typed; a paper with a `.bib` keeps it |
| `--spec spec.json` | template is only a PDF: also writes `preamble.tex` with the measured page |

OUT must be new or empty; nothing is overwritten. You get `front.tex` (title, authors, abstract, keywords as plain text), `sections/*.tex`, `references.bib`, `figures/` and a list of packages.

**Algorithms and drawn figures** (`algorithm`, `lstlisting`, `tikzpicture`, boxes) of a LaTeX paper are kept as they are, because there is no other way to write them that keeps every sign. What they need (packages, colours, the author's own commands) is written to `paper-setup.tex`: put `\input{paper-setup}` before `\begin{document}` when that file exists. If one of its packages clashes with the class, take out that line and use what the class offers.

## 2. Build the main file from the template's sample file

Copy the template's files into OUT, then make `main.tex` from its sample file. Keep its preamble; replace its content.

- Move each part of `front.tex` into the template's own command (`\title`, `\author`, `\affiliation`, `\IEEEauthorblockN`, `abstract`, `keywords`, ...). Many classes print "Abstract" and "Keywords" themselves; then drop the typed word and note it in `allow.txt`.
- `\input` the sections in order. Remove all sample text, sample figures and sample macros.
- Add only packages the class does not load already (`report.md` lists what it loads; `kpsewhich NAME.sty` tells whether a package is installed; "File not found" in the log names a missing one, and installing needs the user's OK). Look out for pairs that clash: `natbib`/`cite`/`biblatex`, `subfig`/`subcaption`, `amssymb`/`newtxmath`, `hyperref` loaded by the class.
- `[T1]fontenc` in the list means letters such as ð, ş or ł are used. With XeLaTeX/LuaLaTeX it is not needed. For Arabic, Chinese, Greek text etc. use `render.py --engine xelatex` with a fitting font, if the template allows it.
- `Acknowledgments` often has its own environment (`acks`, `\section*`). The writer puts `\appendix` before the first appendix section: move that file before or after the references as the template says, and use the template's own command if it has another (`\appendices`, an `appendices` environment). Tables and figures typed as A1, A2 keep these numbers through a line after `\appendix`; remove it if the template numbers them itself; `refs_at` in `paper.json` tells where the references stood in the paper.
- A note on the title or an author becomes `\thanks`, `\authornote` or what the template offers.

## 3. Things to look at one by one

**Citations.** Typed `[12]` and `(Smith, 2020)` are linked already. In author-year templates "Smith et al. [12]" becomes `\citet{..}`; a mere name without number stays text. "in [12]" as a noun reads badly in author-year style: the writer lists such places; change them to `\citet`. It also reports a name in the sentence that does not fit the cited reference: ask the author, do not repair. A bracket with notes for two works, `(see A, p. 4; B)`, becomes two brackets, because LaTeX allows one note each; with biblatex you may join them with `\parencites`. Look at typed ranges such as `[3]–[5]`, and at citations in the abstract, which some journals forbid: tell the author, do not delete them.

**References that are never cited** are kept with `\nocite` at the end of the last section, so the list stays complete. Tell the user: some journals want them out, and that is the author's choice.

**References.** Entries are drafts made from the typed text, which stands above each entry as `% [n] AS TYPED`. Compare every entry: type, names (family names of two words), title, venue, pages. Protect capitals in titles with braces (`{DNA}`, `{WiFi}`, `{Nile}`), because many styles lower them. Do not complete missing data from memory; tell the user what is missing. An entry without a year stays without one; many styles then print "n.d.", which is right. Entries from Zotero/Mendeley/EndNote fields in the Word file are more reliable than drafts.

**Tables.** Column widths and alignment come from Word. Use the template's rules (usually `booktabs`, caption above). For a table too wide: smaller type down to `\footnotesize`, then `table*`, then a rotated page (`sidewaystable`), then `longtable` for more than one page (not inside two columns; there split the table with "(continued)"). Do not scale tables with `\resizebox`: letter sizes then differ from table to table.

**Equations.** Compare each with the original by eye. Number only what is numbered in the paper. Use `align` for several lines. Wide ones: `fit_equations.py RESULT/main.tex` measures them with the fonts of the template and breaks them before `=`, `+` and `-`; it lists what it could not read. Never shrink an equation to make it fit.

**Figures.** Parts (a), (b) with their own captions become `subfigure`s of the package `subcaption`; if the class clashes with it, use `subfig` or what the template offers. Formats: PDF, PNG, JPG. EMF/WMF/TIFF need conversion (Word can export; ask before installing a tool). Give `\label` after `\caption`. If the class wants `\Description` (ACM, JAIR), write a short neutral one and tell the user, as it is new text.

**Cross-references.** "Section A" or "the next section" typed by hand cannot be linked safely; keep the words.

**Unsafe characters.** `~`, `_`, `%`, `<`, `>` and dashes are handled. Look at URLs and code by eye.

## 4. Build and look

`render.py` runs LaTeX with BibTeX or biber. All of ERROR, UNDEFINED, MISSING CHARACTER and TOO LARGE must be gone. TOO WIDE under about 5 pt is normally invisible; look at the page for larger ones. `render.py` builds in a copy (`WORK/pages-N/build`), so your folder stays clean; copy the PDF from there. If no LaTeX is installed, deliver the project, tell the user it was not compiled, and say how to open it on Overleaf.

## Last look at the printed references and appendix
- `check_parts.py --aux` notes fields that the style of the template leaves out (`eid`, `doi`) and titles whose capitals it changes. If a lost field matters, for example an article number, put it in `note = {{Art. no. 1180}}`; protect names and short forms with braces.
- IEEEtran prints no title for `\appendix` + `\section`: use `\appendices` there.
- Theorems arrive as fixed text ("Theorem 1 (Bound).") and so do the references to them. Put the environment of the template around them and check that the numbers stay the same.
