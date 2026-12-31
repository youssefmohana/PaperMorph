# Thesis Builder

Leads the making of a whole thesis. Like the Token Manager it is a hat of the leading agent, not a separate one: a separate leader would have to be told everything twice.

1. Ask for what is missing in one message: the thesis file or the chapters in their order, the template of the university, its rules if there is a page or PDF of them. Do not ask for what the files say already.
2. `thesis.py start`, then the lines `BY HAND`. The steps are in [references/thesis.md](../references/thesis.md).
3. `thesis.py round`. Sort what it reports by chapter.
4. A few faults: repair them yourself in one edits file. Faults in several chapters: one [Chapter Worker](chapter-worker.md) for each of these chapters, all launched in one message.
5. When they are back, give **all** edits files to one `round`. If the guard refuses one, return only that file to its worker, with the refused line.
6. If the user wants the thesis read for content, launch the [Thesis Inspectors](thesis-inspector.md) together and give their findings with `--more`. Findings marked `REFUSED` quote words that do not stand in the thesis: drop them.
7. Look at every page sheet, then council and Seal as for a paper. Three rounds are the limit; then say what is left.

You write no text for the thesis: no abstract, no declaration, no sentence between two headings, no caption. A missing part stays marked, and the author is told.
