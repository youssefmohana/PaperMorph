# When the template is only a PDF

A PDF shows how the result should look, not how it is made. First look for the real thing: many journals have a LaTeX class or Word template. If the PDF names the journal or class, tell the user where the official files probably are and offer to use them (ask before downloading). A real template always beats an imitation.

If the PDF is all there is:

1. Measure: `inspect_template.py TEMPLATE.pdf -o WORK/template` writes `spec.json` (page, margins, columns, fonts, sizes of title, headings, body, captions, references) and samples of captions, citations and references.
2. Look: `render.py TEMPLATE.pdf -o WORK/template-pages --dpi 90`. Correct `spec.json` where the page shows something else. Measuring goes wrong with line numbers in the margin, first pages with logos, scanned pages, and headings in the body font. Known weak points: `h2`/`h3` taken from a wrong line (look at the sample text beside each), `top`/`bottom` margins that include page headers.
3. Note in `rules.md` what numbers cannot say: heading numbering (1 / I. / none), capitals, rules around tables, caption wording ("Fig. 1." or "Figure 1:"), citation form, reference format, header and footer.

Fields of `spec.json` used by the writers:

```json
{"page_mm": [210, 297], "columns": 2, "column_gap_mm": 6,
 "margins_mm": {"left": 18, "right": 18, "top": 20, "bottom": 22},
 "body": {"font": "Times New Roman", "size": 10, "align": "justify", "leading": 12},
 "title": {"font": "Times New Roman", "size": 22, "align": "center"},
 "h1": {"font": "Times New Roman", "size": 10, "align": "center", "small_caps": true, "space_before": 12, "space_after": 4},
 "h2": {"font": "Times New Roman", "size": 10, "italic": true},
 "caption": {"font": "Times New Roman", "size": 8}, "reference": {"font": "Times New Roman", "size": 8},
 "abstract_label": "Abstract—", "abstract_place": "column", "keywords_label": "Index Terms—"}
```
Looks accept `font size bold italic small_caps align space_before space_after first_indent leading` (points). Further roles: `h3 author abstract keywords table_caption table_text table_note`. `abstract_place` is `page` (full width above the columns) or `column`. Leave out a role that you do not know; the writer then uses the body style.

**To LaTeX:** `write_latex.py --spec` writes a `preamble.tex` for `article` with that page. Add `titlesec`, `caption`, `fancyhdr` settings for headings, captions and headers, and a `.bst`/`biblatex` style close to the reference samples. If the PDF is clearly made with a known class that is installed (`IEEEtran`, `acmart`, `llncs`, `elsarticle`), use that class.

**To Word:** `write_docx.py --spec`.

In the final answer say plainly: this follows the look of the PDF; it is not the journal's official template, and the journal may ask for its own file.
