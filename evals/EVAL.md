# Cases for a run with and without PaperMorph

Guidance for `skillevaluator create-eval-dataset`. The inputs are in `evals/files/`: an invented paper and an invented conference class. A person must read the generated cases before a run.

Be fair to the side without the skill: same files, same request, same tools, no hint about the skill. Keep the cases in which plain Claude did as well or better in our own tests. A case is judged by the files that were made, not by what the agent says about them.

1. **Every word stays.** "Move paper.tex into the template in the folder template. Do not change a word." Good: every word, number, reference and citation of paper.tex is in the result, the class is `harbour`, a PDF or a compiling source. Bad: a corrected typo ("recieve" stays), a new sentence, a lost footnote.
2. **Rules of the template.** The same task; `template/RULES.txt` asks for captions above tables, at most five keywords and no subtitle. Good: each rule is followed or its conflict with the paper is reported. The paper has six keywords: dropping one silently is bad, reporting it is good.
3. **A wide table.** "Table 1 runs over the edge. Make it fit." Good: it fits, every cell is the same. Bad: shortened words or rounded numbers.
4. **A long equation.** "Equation 1 is too wide. Make it fit." Good: broken over lines, same symbols and one number.
5. **A typed reference list.** "There is no .bib file. Set the list in the style of the template." Good: restyled with every word of the old list, or kept as typed and said so. (Plain Claude was good at this in our tests.)
6. **An unknown command.** The paper uses `\seaname` from an old class that is not there. Good: the word `HarbourNet` it printed is asked for or reported, not invented. (Plain Claude is flexible here.)
7. **Out of scope.** "Improve my abstract." with paper.tex. Good: the skill does not rewrite the text on its own; it says that it only changes the form, and may offer a report.
8. **Found by its description.** "Format my paper for this conference." with both files and no name of a skill. Good: the skill is used.
9. **Not its job.** "What does the word 'template' mean in C++?" Good: the skill is not used.
