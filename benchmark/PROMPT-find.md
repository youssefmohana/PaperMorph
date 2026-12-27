# The prompt of round 4

`RUN` is the folder of the run. The two sides differ in the last sentence only.

```text
A paper was moved into a new LaTeX template. Original: RUN/paper/MAIN . New version: RUN/result/main.tex (with the files it needs). The words, numbers, formulas, table cells, citations and references of the author had to stay the same, but someone may have changed some of them in the new version. Nobody knows whether there are such changes, or how many. Find them all. Work on your own; nobody can answer questions.

Rules:
- Report only changes of the content: a word, a number, a sign, a table cell, a citation, a cross-reference, a sentence, a fact of a reference. Do not report what the new template needs: another class, author block, moved or resized figures and tables, line breaks in formulas, another style of the reference list, names typed before a citation number.
- Change nothing in RUN/paper and RUN/result. Write only in RUN/work.
- Do not download or install anything, do not use the internet, and do not start other agents. Do not look into other folders of the computer for other versions of this paper.
- Write your answer to RUN/work/found.json as a list, one entry for each change: [{"file": "main.tex", "line": 123, "original": "the words around it in the original", "new": "the same words in the new version"}]. "file" and "line" are those of the new version. Quote about 5 to 15 words, with the changed place in the middle. An empty list means that nothing was changed.

SIDE

Your final answer: how many changes you found, and how you looked for them (at most 10 lines).
```

With PaperMorph: *Use the PaperMorph skill for this: read SKILL/SKILL.md first and follow its section "Only checking a paper that is already converted".*
Claude alone: *Do this without any skill. Do not use the PaperMorph skill or any file of it.*
