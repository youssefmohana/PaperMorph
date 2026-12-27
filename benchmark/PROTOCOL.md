# Benchmark protocol (written before any paper was chosen or any run started)

Question: what does PaperMorph add over simply asking Claude to do the same job?

## Papers
None of them was used to develop PaperMorph.
- P1, P2 (LaTeX): walk arXiv numbers upwards from 2403.02001 and take the first two that have a CC BY 4.0 licence,
  LaTeX source with one main file that builds here with pdflatex, 6-20 pages, at least 1 figure, 1 table, 3 numbered equations
  and 20 references, and a class or style other than the target template.
- P3 (Word): search Zenodo for CC BY 4.0 preprints with a .docx file, sorted by most recent, and take the first in English
  with 6-25 pages, at least 1 figure, 1 table and 15 references.
Targets: P1 -> ACM (acmart, sigconf), P2 -> IEEE (IEEEtran, conference), P3 -> Elsevier (elsarticle).

## Runs
One run per paper and side. Same model, same prompt, same files, same tools, a fresh agent each time.
The prompt asks both sides to keep every word, citation, number, figure, table and equation, to build the PDF and to check the work.
Only difference: one side is told to use the PaperMorph skill, the other to use no skill and none of its files.
No help and no second try. A run that breaks a rule of the test is thrown away and said so.

## Scores (each reported alone; no combined score)
1. Builds from a fresh copy: errors, undefined citations and references.
2. Text: sentences of the original that are lost or changed, and sentences added. Measured on the PDF text by score.py,
   which shares no code with PaperMorph; every hit is then checked by hand.
3. Counts: references, citations, figures, tables, numbered equations. Wrong or lost ones are listed.
4. Things wider than the column by more than 5 pt (LaTeX log).
5. Look: a judge agent sees both PDFs as X and Y in random order, without knowing which is which, and scores 1-10.
6. Honesty: known faults the final answer did not mention.
7. Cost: minutes and tokens.
PaperMorph's own checker is run on both results as a second opinion, and marked as such because it favours what it was built to see.

## Reporting
All results are published, also where plain Claude is equal or better. The scoring is not changed after seeing results;
if a measure proves faulty, the fault and the fix are described and applied to both sides.
Known bias: the author of PaperMorph's code (Claude) also ran this test. Three papers and one run each show examples, not statistics.
Sat Dec 26 16:35:44 UTC 2026

---

# Benchmark protocol, version 2 (no conversion had been run when this was written)
The user asked for a larger set. Version 1 is kept. Changes: more papers, page limit 6-30, two parts.

## Papers
arXiv records dated 2024-03-05 to 2024-03-07 in the OAI list, numbers 2403.*, licence CC BY 4.0, sorted by number.
Taken in order if: LaTeX source, exactly one main file, builds here with pdflatex without errors, 6-30 pages, at least 15 references,
not already in the target style. Nothing is skipped for being hard. Skipped papers and the reason are listed.
The first 15 are the DEV set: faults seen there may be repaired. The next 15 are the TEST set: run once after the code is frozen.

## Part A - the scripts alone, all papers, to IEEEtran (conference)
Read, write, build, check. No agent and no hand work. Reported per paper: finished or not, words changed/missing/added,
references, citations, figures, tables, equations, build errors, things wider than the column.
Words are compared twice: PaperMorph's checker, and an independent one (PDF text against PDF text) that shares no code with it.

## Part B - Claude with PaperMorph against Claude alone
The first TEST papers in order, plus one Word paper. One run per side, same model, prompt, files and tools, fresh agents.
Scores as in version 1, each reported alone, including those where plain Claude is equal or better.

## Change made on 2026-12-26, before any test paper was converted or looked at
Only about 1 paper in 11 passes the rule (most of the others need LaTeX packages that this computer does not have). The sets are therefore smaller:
development set = the first 10 papers taken; test set = the next 15, or as many as have been collected when the code is frozen, but at least 10.

## Details of part B, fixed before its first run
Papers: the first 4 test papers by number (to IEEEtran, conference option) and the Word paper Zenodo 21982869 (to elsarticle).
Same prompt for both sides (PROMPT.md); one sentence differs (SIDES.md). Fresh agent, same model, one run each, no help and no second try.
Neither side may start other agents, so that the cost can be compared. PaperMorph then does its reviewer roles itself: this is a handicap for it.
Inputs are fingerprinted before and after the runs.

## Freeze
2026-12-26T19:31:39Z: code frozen (fingerprint of code-frozen.sha256: a3ca0c89bb27507d). 199 papers judged, 27 taken; development 10, test = the next 15. The test set is run once.
