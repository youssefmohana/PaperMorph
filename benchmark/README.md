# Benchmark: Claude with PaperMorph and Claude alone

People ask: *what does PaperMorph add over simply asking Claude to do it?* This is the answer we measured, including the parts where PaperMorph does not win.

**In short.** Claude alone is good at this job. On five papers both sides kept the author's text, built without errors and named their own differences. PaperMorph got the better page look on 4 of 5 papers, by one point out of ten each time. It used 28 % more tokens and 19 % more time. Its real use is the check: it compares the result with your original and lists what differs, so you do not have to trust anyone's word for it.

## 1. Claude with PaperMorph against Claude alone

Four LaTeX papers from arXiv to the IEEE style, and one Word paper from Zenodo to the Elsevier style. Each side was a fresh agent with the same model, files and [prompt](PROMPT.md); one sentence differed. One run each, no help, no second try.

| Paper | Look, blind (1–10) | Original text found again\* | Tokens | Minutes |
|---|:---:|:---:|:---:|:---:|
| | *with / alone* | *with / alone* | *with / alone* | *with / alone* |
| [2403.01207](https://arxiv.org/abs/2403.01207) | **8** / 7 | 99.5 / 99.6 % | 162k / **141k** | 13.3 / **11.2** |
| [2403.01223](https://arxiv.org/abs/2403.01223) | 7 / **8** | 98.9 / 98.3 % | 183k / **160k** | 14.2 / 14.2 |
| [2403.01226](https://arxiv.org/abs/2403.01226) | **8** / 7 | 90.4 / 90.8 % | 221k / **179k** | **12.1** / 12.8 |
| [2403.01227](https://arxiv.org/abs/2403.01227) | **8** / 7 | 94.8 / 95.0 % | 189k / **135k** | 8.3 / **6.6** |
| [Word paper](https://doi.org/10.5281/zenodo.21982869) | **7** / 6 | 94.8 / 99.6 % † | 194k / **123k** | 14.9 / **7.8** |
| **Mean** | **7.6** / 7.0 | 95.7 / 96.7 % | 190k / **148k** | 12.6 / **10.5** |

\* An independent program reads both PDFs and shares no code with PaperMorph. It cannot reach 100 %: a new template hyphenates, breaks equations and sets references differently, and the PDF reader takes tables apart in another way. Compare the two sides, not the number with 100.

† PaperMorph's side set the references in the Elsevier style, so first names became initials. Claude alone kept the reference list as it was typed, which is not the Elsevier style. The body text is the same on both sides.

Both sides, all ten runs: no build errors, no broken links, nothing more than 5 pt too wide, and the input files were not touched.

One of the papers (01226) showed a real fault of PaperMorph: the converter dropped "et al." and "e.g.", because a style file defined them. The agent noticed it and worked around it. It is repaired now: 9 of 9 "et al." are kept, before it was 1 of 9.

## 2. The scripts alone

No agent, no hand work: read, convert to IEEE, build, compare. 199 papers were judged in the order of their arXiv numbers, 27 fitted the rules, 25 were used. Every skipped paper has its reason in [papers.json](papers.json); the most common one was that this computer could not build the original.

- **Development set, 10 papers.** Their faults were repaired as they were found. At the freeze, 9 of 10 had no changed, missing, moved or added text.
- **Test set, 15 papers, run once after the code was frozen.** 5 came out clean, 6 had faults, and 4 gave no result.
- **After the repairs** all 15 give a result, but only 5 are fully clean. These papers are no longer unseen, so this column does not show how a new paper will do.

| Paper | First run, unseen | After the repairs |
|---|---|---|
| [2403.01207](https://arxiv.org/abs/2403.01207) | 42 changed 3 added; references 101 → 0; citations 181 → 0; 2 build errors; 15 broken links; 107 open points | 3 changed 3 added |
| [2403.01223](https://arxiv.org/abs/2403.01223) | stopped, no result | 5 changed 4 added; 1 too wide; 4 open points |
| [2403.01226](https://arxiv.org/abs/2403.01226) | 9 changed; 12 too wide | 12 too wide |
| [2403.01227](https://arxiv.org/abs/2403.01227) | 1 changed 1 moved 2 added; 6 build errors; 6 too wide | 1 changed 1 moved 2 added; 1 build errors; 6 too wide |
| [2403.01307](https://arxiv.org/abs/2403.01307) | **clean** | **clean** |
| [2403.01328](https://arxiv.org/abs/2403.01328) | **clean** | **clean** |
| [2403.01342](https://arxiv.org/abs/2403.01342) | 1 changed 1 missing 1 added; 15 build errors | 1 changed 1 missing 1 added |
| [2403.01443](https://arxiv.org/abs/2403.01443) | **clean** | **clean** |
| [2403.01487](https://arxiv.org/abs/2403.01487) | stopped, no result | 1 moved 7 added |
| [2403.01492](https://arxiv.org/abs/2403.01492) | stopped, no result | 2 changed; 2 broken links; 1 too wide |
| [2403.01503](https://arxiv.org/abs/2403.01503) | 1 changed 2 added; 1 open points | 1 changed; 1 open points |
| [2403.01522](https://arxiv.org/abs/2403.01522) | **clean** | **clean** |
| [2403.01525](https://arxiv.org/abs/2403.01525) | 1 moved 2 added | 1 moved 2 added |
| [2403.01573](https://arxiv.org/abs/2403.01573) | stopped, no result | 6 changed 1 added; 4 open points |
| [2403.01575](https://arxiv.org/abs/2403.01575) | **clean** | **clean** |

"Changed" counts blocks of text, such as a paragraph, a heading or a cell, with any difference. Many are in the title block. "Too wide" is anything that sticks out of its column.

The checker listed the differences in this table. It has one weak place that we know of: in the first run of 01226 the lost "et al." was not counted as a change. It appeared only as a command under "NOT CHECKED". Read that line.

**What this means:** the scripts alone are not enough for a paper with an unusual style. Someone, you or Claude, must work through the list.

## 3. Hidden changes

Added after part 1, so it is not in the protocol. We put one small change into a finished result of Claude alone and asked whether PaperMorph's check reports it.

| Hidden change | Found |
|---|---:|
| a digit in a number | 4 / 4 |
| a word replaced | 10 / 10 |
| a word removed | 10 / 10 |
| "not" added | 10 / 10 |
| a sentence removed | 6 / 6 |
| two words swapped | 10 / 10 |
| a citation swapped | 8 / 8 |
| + and − swapped in a formula | 8 / 8 |
| **All** | **66 / 66** |

The papers are the five of part 1, and the kinds of change are ours. Another kind of change, or a paper the reader misunderstands, may still get through.

## What to keep in mind

- **We are not neutral.** Claude helped to write PaperMorph, planned this benchmark and ran it. The rules were written before the runs, and the changes to them are dated in [PROTOCOL.md](PROTOCOL.md).
- **It is small.** Five pairs with one run each: a difference of one point in look can be chance.
- The judge of the look was also Claude. It saw page images only, marked X and Y in random order.
- PaperMorph normally calls separate reviewers. Here neither side could start other agents, so that the cost could be compared. This is a handicap for PaperMorph in quality, and it makes it look cheaper than a full run.
- The protocol planned a score for honesty. It was not made. Both sides reported their differences in all runs.
- Only papers that build with a small MiKTeX are in the set, and nearly all go from LaTeX to IEEE.

## What we changed because of it

- LaTeX to LaTeX: the skill now keeps the author's files and changes only the frame. Both sides worked best that way.
- The [Layout Fixer](../agents/layout-fixer.md) repairs wide tables, floats and title blocks. It works behind [`guard.py`](../scripts/guard.py): if anything but layout commands differs afterwards, all its work is put back. It was made from the faults of the development papers. In part 1 no side could call other agents, so its use is not measured yet.
- Every fault repaired in the converter got a test in [`test_benchmark_faults.py`](../tests/test_benchmark_faults.py).

## Run it again

You need `pdflatex`, `latexmk`, `pdftotext` and `pdftoppm`. Work in an empty folder; the papers are downloaded there and are not part of this repository.

| Script | Job |
|---|---|
| [`collect.py`](tools/collect.py) | takes papers from arXiv by the rules and builds the originals |
| [`run_set.py`](tools/run_set.py) | part 2: the scripts alone |
| [`score_pdf.py`](tools/score_pdf.py) | the independent text comparison |
| [`score_pairs.py`](tools/score_pairs.py), [`blind_sheets.py`](tools/blind_sheets.py) | part 1: scores, and page images for the judge |
| [`hidden_changes.py`](tools/hidden_changes.py) | part 3 |
| [`table.py`](tools/table.py) | prints the table of part 2 |

The scripts keep the paper names and folder layout of our runs. All numbers are in [`results/`](results).
