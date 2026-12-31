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

---

# Round 2: ten papers, after the token work

Written 2026-12-27T00:10:15Z, before the token-saving code was written and before any run of this round.

**Question.** Does Claude with PaperMorph give a result at least as good as Claude alone, and for fewer or more tokens?

**Papers.** The ten test papers that follow the four of round 1 by number: 2403.01307, 01328, 01342, 01443, 01487, 01492, 01503, 01522, 01525, 01573.
No agent has worked on them. The converter saw them in part A of version 2 and was repaired after it; the new code of this round may be tried on the ten development papers only.
Target: IEEEtran, conference option.

**Runs.** As in round 1: one run per paper and side, same model, prompt and files, a fresh agent, no help, no second try, no other agents. A run that breaks a rule or dies from a fault of the computer is reported, not hidden.

**Measures, each with one winner rule fixed now**
1. Text (gate): the independent PDF comparison and the list of the checker, every hit looked at. A side that lost or changed author text on a paper loses that paper, whatever its other scores.
2. Build (gate): errors, undefined links, things more than 5 pt too wide.
3. Look: two blind judges, each sees both results as X and Y in its own random order and gives 1-10. The mean counts.
4. Cost: (a) tokens in the context at the end, as in round 1; (b) the same without what every agent holds before its first step; (c) priced tokens: new input 1.25, cache reads 0.1, output 5, in units of one input token; (d) minutes.

**Statistics.** Differences are paired by paper. For look, (b), (c) and minutes: mean difference, 95 % bootstrap interval (10,000 draws, seed 1), and the exact two-sided sign-flip test. p < 0.05 is called a difference, anything else "no difference shown". Four tests are made, so the Holm-corrected p is given too.

**Verdict.** PaperMorph "wins" a measure only when the test says so in its favour. All papers and numbers are published, also the losses.

**Freeze.** 2026-12-27T00:27:37Z: code frozen (fingerprint 0e433cf7a0245ab4) after one trial run on the development paper 2403.01053. None of the ten papers had been opened by an agent or by the new code.

**Result of round 2 and what followed.** PaperMorph used fewer tokens, and its pages looked worse to both judges. That result stands and is published. The faults the judges named were then repaired in the scripts; the ten papers of round 2 became development papers.

---

# Round 3: ten new papers, the last round of this version

Written after round 2 was scored, before any paper below was opened, converted or looked at.

**Why a new round.** A repair may not be judged on the papers that showed the fault. So the same test is run again on papers that no script and no agent has seen. It is the last round for this version, and it is published whatever it says. Round 2 stays in the report beside it.

**Papers.** The collection of part A goes on in the same list by the same rule, from the place where it had stopped. The first ten new ones by number are taken: 2403.01615, 01674, 01724, 01734, 01809, 01817, 01832, 01876, 01892, 01897. Reserve, used only if an archive is broken: 01914, 01959, 01963.

**Everything else as in round 2:** target, prompt, one run for each side, same model, no help, no second try, gates, two blind judges with their own random orders, cost, statistics (the same script), and the rule for a verdict.
Runs of both sides start together, five papers at a time.
Known limits, fixed here: one target template, one model, ten papers, and the judges are the same kind of model as the workers.

**Freeze.** 2026-12-27T02:04:20Z: code frozen (fingerprint 74a2e865066b2630) after one trial run on the development paper 2403.01342. None of the ten papers had been opened by an agent or by the new code.

**Result of round 3.** Look: no difference shown. Tokens without the start and minutes: no difference shown. Priced tokens: Claude alone better. No other round follows for this version. After scoring, two faults seen in the runs were repaired: level columns could hide a waiting table, and the paper's own form of citation marks was kept. A code review then led to repairs for rare input (code listings, `\iffalse` with `\else`, `.bib` files outside the paper's folder, a stricter guard for `.bib` files).

---

# Round 4: who finds hidden changes?

Written after round 3 was published, before any change was hidden in the papers below. It answers one question that rounds 1 to 3 left open: is PaperMorph's check better than what Claude does alone when someone asks "is the text still the same?"

**Papers.** The ten papers of round 3. The new version is always the finished result of **Claude alone**, never PaperMorph's own, because PaperMorph's result has already passed its own check. Known and accepted: both sides' results of these papers have been through PaperMorph's check once, for the scores of round 3.

**Hidden changes.** `tools/hide.py`, seed `round4`. Twelve kinds; five of them (table digit, opposite word, cross-reference, plural, year of a reference) were not in the older test. For each paper a random number from 4 to 8, each of another kind, at random places of the printed text or the .bib. Both sides get byte-identical files. Built PDFs and `.bbl` files are taken out, since they still hold the right text. All files get the same date.

**Runs.** One fresh agent for each paper and side, same model, the prompt in `PROMPT-find.md`; the last sentence differs. No help, no second try, no other agents. The number of changes is not told. Both sides start together, five papers at a time. A run in which the agent reads the list of hidden changes or the untouched result is void and reported as such.

**Score.** By script (`tools/find_score.py`). A change is found when an entry names its place and shows the changed words. Entries that the script cannot match are read by hand, for both sides by the same measure: a hidden change that was described in another way counts as found; any other entry is a false alarm, unless it names a true difference that was in the result before.

**Measures.** (1) share of the hidden changes found, for each paper; (2) false alarms; (3) tokens without the start; (4) priced tokens; (5) minutes. Paired by paper, with the same statistics as in rounds 2 and 3 (bootstrap interval, exact sign-flip test, Holm for five tests). p < 0.05 is called a difference, anything else "no difference shown".

**Published whatever it says.** No further round follows for this version.
**Limits, known before:** the changes are ours; nearly all changes can be seen by comparing the two LaTeX files, which is easier than comparing Word with LaTeX; one model.

**Freeze.** 2026-12-27T14:46:17Z: rules, code and hidden changes frozen (code 221842e888653555, inputs ef3144c439e98594) after one trial pair on the development paper 2403.01503, in which both sides found 8 of 8.

**Result of round 4.** Both sides found 59 of 59 with no false alarm. No difference shown in tokens, priced tokens or minutes. All 20 runs are valid: same model, inputs unchanged, and no agent opened the list of hidden changes or the folder of another run. No entry had to be judged by hand.

---

# Round 5, written before the first run (2026-12-31)

Question: does the new architecture (h2.py, shorter SKILL.md, gates) change the result of round 3, where Claude alone was cheaper?

Papers: the five of round 3 in IEEE form that the new route was not developed with. The other five were used to find its faults. New targets for both sides: elsarticle, llncs, acmart. No paper was moved to these classes before.

Runs: one per side and paper, same prompt but one line, fresh agents, same model (Sonnet), no other agents, all ten started together.

Scores, by script: build errors, undefined links, parts wider than 5 pt; words lost or changed, references and citations; look of the pages by one blind judge (1-10, X/Y in random order); priced tokens, tokens without the start, minutes, steps.

Statistics: mean difference, bootstrap interval, exact sign-flip test. With five pairs the smallest two-sided p is 0.0625, so this round can show no significance: it is a pilot. All results are published, also losses. No second try, no code change between runs and scoring.

Known limits: papers are known from earlier rounds in another direction; the maker of the skill runs the test.

**Result of round 5.** Loss for PaperMorph: look 6.8 against 7.6, priced tokens about twice as many, slower on all five papers. No significance is possible with five pairs.

---

# Round 6, written before the first run (2026-12-31)

Round 5 was a loss for PaperMorph: about twice the priced tokens and a lower mark for the look. Its traces showed false alarms of the guard and of gate G1, repairs that a script can make, and checks done twice. These were repaired. Round 5 stays published as it is.

Question: is the repaired version better than Claude alone?

Papers: the same five as in round 5, because no other sources are at hand. The repairs were found on them, so each paper goes to a target that nobody has tried with it: neither side, nor the maker while repairing. This is weaker than new papers, and it is said wherever the result stands.

01817 llncs, 01832 acmart, 01876 elsarticle, 01892 elsarticle, 01897 acmart.

Runs: both sides fresh, same prompt but one line, same model (Sonnet), no other agents, all ten started together.

Scores: as in round 5, same scripts, the checkers of the repaired version for both sides; one blind judge, X/Y in random order.

All results are published, also losses. No second try, no code change between runs and scoring. Five pairs: a pilot, no claim of significance.

**Result of round 6.** Look 7.8 against 7.2, priced tokens 12 % higher with PaperMorph, 6.8 against 6.3 minutes; no difference shown in any measure. One of five runs with PaperMorph ended as NOT DELIVERED and was scored like the others.
