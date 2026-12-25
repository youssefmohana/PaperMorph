# Making Word

## 1. Find the style names

With a Word template:
```bash
python SKILL/scripts/write_docx.py WORK/paper.json -o x.docx --template TEMPLATE.dotx --list-styles
```
This prints the guessed map from roles (title, h1, body, caption_figure, reference, ...) to the template's style names, and all its styles. Compare with the sample text in `WORK/template/report.md` and put corrections in `WORK/styles.json`, e.g. `{"title": "MDPI_1.2_title", "body": "MDPI_3.1_text", "h1": "MDPI_2.1_heading1"}`. The guess is often wrong for `body`, `caption_table` and `reference`, and wrong styles are the most visible fault of all.

Without a Word template (PDF or LaTeX class only) use `--spec WORK/template/spec.json`; see [template-from-pdf.md](template-from-pdf.md). For a LaTeX class, build its sample file with `render.py` and run `inspect_template.py` on that PDF.

## 2. Write it

```bash
python SKILL/scripts/write_docx.py WORK/paper.json -o OUT.docx --template TEMPLATE.dotx --styles WORK/styles.json --refs numeric --numbers arabic
```

| Option | Choose |
|---|---|
| `--refs numeric` / `author-year` | how the template cites |
| `--numbers ieee` | sections I, A, 1 and tables in Roman numerals |
| `--cite-form joined` / `separate` | `[1, 3]` or `[1], [3]` |
| `--ref-order cited` / `listed` | numbers in the order of citation, or as the list stands. Default: a Word paper with typed names and years is numbered in the order of citation, all others keep their order. Choose what the template says |
| `--ref-text refs.json` | `{"key": "exact text"}`, `*words between stars*` become italic; `--list-refs` prints the keys. Needed when the journal's reference style is neither IEEE-like nor APA-like. Best source: the reference list of a LaTeX build with the journal's `.bst`; otherwise write each from the `.bib` fields, nothing from memory |

**References of a Word paper are printed exactly as typed**; `--refs` then changes only the citations in the text. If the template wants another reference style, make `--ref-text` from the typed references and compare each one. Only references from a `.bib` file are set in one of the two built-in styles.

What the file contains: real Word styles, editable equations, live figure/table numbers and cross-references, real footnotes, the template's headers, footers and page setup, and one-column front matter where the template has it. The template's sample text is removed.

## 3. Things to look at one by one

- **Settings in paper.json you may change**: `"wide": true/false` on a table or figure (across both columns or not), table `widths`, `header_rows`.
- **Front matter**: authors and addresses often need the template's own layout (a table, superscript numbers, footnote marks). Do this in a small python-docx script of its own (`WORK/finish.py`: open the output, change, save under a new name), so that you can run it again after every new conversion. Keep every name and address. A note on the title or an author is written as a line under the authors, because a real footnote above columns pushes the text to page 2; the writer says so.
- **Unknown LaTeX commands** are printed under CHECK BY HAND with their text kept. TikZ and other drawn figures must be turned into pictures: build them alone with `\documentclass{standalone}`, convert to PNG at 300 dpi, and enter the file in `images`.
- **Parts of a figure** (a), (b) become a small grid without lines: pictures above, their captions under them, the figure caption below.
- **PDF figures**: Word cannot show them; they are turned into PNG. Check that small text is still readable.
- **Lists**: every numbered list has its own numbering, nested ones count (a), (b). If the template numbers lists in another way, set it in `WORK/finish.py`.
- **Numbers such as "Table A1"** are fixed text, because Word would count them wrongly; Table 1, 2, 3 count themselves.
- **Equations**: compare each with the LaTeX. Matrices, cases, and stacked signs are where faults hide.
- **Algorithms and code**: check line breaks and indents.
- **Headers** of the template may hold sample text (short title, author names): replace only what is a placeholder.
- When opened, Word may ask to update fields; "Yes" is safe. The numbers are correct without it.

## 4. Look at it

`render.py OUT.docx -o WORK/pages-1` uses Word itself on Windows, otherwise LibreOffice, whose line and page breaks differ a little from Word. Without both, the look is unchecked: say so.
