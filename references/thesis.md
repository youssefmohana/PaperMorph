# A whole thesis (master or PhD)

For a thesis that is written already: one Word file, or one file for each chapter (Word, LaTeX, papers of the author). The result has one look, one contents list, one reference list. The words stay as they are. A PDF is not accepted as the thesis: ask for the Word or LaTeX source.

## 1. Start
```bash
python SKILL/scripts/thesis.py start THESIS.docx -o WORK --result RESULT --template TEMPLATE
python SKILL/scripts/thesis.py start intro.docx paper1/main.tex paper2/main.tex end.docx -o WORK --result RESULT --template TEMPLATE
```
- `TEMPLATE`: the unpacked LaTeX folder of the university, or its `.docx`/`.dotx`. Without `--template` a plain `report` layout is used; say so, because most universities want their own.
- With a Word template the job ends here: the command writes the Word file, its PDF and the review, and compares every word.
- `--fields FILE` (lines `name: value`: title, author, degree, department, university, supervisor, date), `--front abstract=FILE` (also declaration, dedication, acknowledgements, abbreviations), `--appendix FILE`, `--title 2=TEXT`. Take these only from the user. Never guess them.
- `THE AUTHOR WRITES: ...` in the result marks a page that nobody has given yet. Leave it and tell the user.

Do what the lines `BY HAND` ask: put the title page and the front pages of the author into the pages of the template, with the words that the command printed or saved in `WORK/front/`.

## 2. Round
```bash
python SKILL/scripts/thesis.py round WORK [--edits FILE ...] [--allow FILE] [--more FINDINGS ...]
```
It applies the edits behind the guard, compares every chapter with its own original, checks the order, builds the PDF, and marks what needs an update. It delivers only when no word differs. Exit code 0 = delivered.

## 3. The swarm
Launch in one message, in parallel. A chapter without a fault gets no worker.

| Agent | How many | Gets | Writes |
|---|---|---|---|
| [Chapter Worker](../agents/chapter-worker.md) | one for each chapter that has a fault | its chapter file, its lines of the report, its pages | `WORK/edits-N.txt` |
| [Thesis Inspector](../agents/thesis-inspector.md) | one for each 2 or 3 chapters, only if the user wants the thesis read | the chapters, `facts.md`, the rules of the university | `WORK/findings-N.txt` |

No agent writes into the thesis. You ([Thesis Builder](../agents/thesis-builder.md)) give all the edits to one `round`; the guard puts back whatever is not layout. For one Word file join the findings into one file; for several files give one `--more` for each file, in their order.

Reading a whole thesis costs many tokens. The marks of the script alone cost none: offer the Inspector, do not start it unasked. Then call the council and the Seal as for a paper (SKILL.md, stages 4 and 5), with `WORK/round-N/pages`.

## 4. What the author gets
- `RESULT/main.pdf` and its source, or the Word file: clean, without marks.
- `RESULT/review/updates.md`: each section that needs work, why, and where.
- `RESULT/review/...-review.docx` and `...-review.pdf`: copies with highlights. Red/pink = MUST, yellow = SHOULD, blue = LOOK. The reason is the comment on the mark.

Tell the user the number of marks of each kind and the most important ones. **Propose no wording for them, also not as an example.** When the author has updated the Word file, run `start` again with a new WORK and RESULT.
