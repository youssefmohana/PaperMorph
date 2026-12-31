# Benchmark: Claude with PaperMorph and Claude alone

People ask: *what does PaperMorph add over simply asking Claude to do it?* This is the answer we measured, including the parts where PaperMorph does not win.

**In short.** Claude alone is good at this job, and PaperMorph does not beat it. In round 3, on ten papers nobody had touched, both got the same mark for the look of the pages (7.3 of 10) and used about the same tokens. With tokens weighted by their price, PaperMorph cost **16 % more**. Neither side lost or changed any words of an author, in any round. The check does not find more either: in round 4 both sides found all 59 changes that we had hidden. What PaperMorph adds is a fixed way of working: the check is part of every run and is made by the same scripts, which you can run yourself, and layout repairs work behind a guard.

| Round | Papers | Look, with / alone | Cost | Verdict |
|---|---|:---:|---|---|
| 1 | 5 | **7.6** / 7.0 | 28 % more tokens with PaperMorph | too small to say |
| 2 | 10 | 6.7 / **7.7** | 15 % fewer tokens with PaperMorph, same price | Claude alone looked better |
| 3 | 10 new ones | 7.3 / 7.3 | same tokens, 16 % higher price with PaperMorph | look even, Claude alone cheaper |
| 4, hidden changes | the 10 of round 3 | – | no difference shown | **a tie: both found 59 of 59** |
| 5, new architecture | 5 known ones, new templates | 6.8 / **7.6** | 108 % higher price with PaperMorph | **PaperMorph lost** |
| 6, the same after repairs | the 5 of round 5, other templates | **7.8** / 7.2 | 12 % higher price with PaperMorph | too small to say |

## Rounds 5 and 6: the new architecture

The skill was rebuilt around one leading script (`h2.py`) with five gates. Round 5 asked whether that beats Claude alone. It did not. We repaired what the logs showed and asked again in round 6. The [rules](PROTOCOL.md) of each round were written before its first run, and both are published.

Both rounds: five LaTeX papers in IEEE form, one fresh agent for each paper and side, same model (Sonnet), same prompt except for the line about the skill, all ten started together, one blind judge, no second try, no other agents.

### Round 6, after the repairs

| Paper | New template | Look, blind (1–10) | Tokens without the start | Priced tokens | Minutes |
|---|---|:---:|:---:|:---:|:---:|
| | | *with / alone* | *with / alone* | *with / alone* | *with / alone* |
| [2403.01817](https://arxiv.org/abs/2403.01817) | llncs | **8** / 7 | **111k** / 115k | 628k / **529k** | 7.8 / **6.5** |
| [2403.01832](https://arxiv.org/abs/2403.01832) | acmart | 8 / **9** | 73k / **63k** | 368k / **311k** | 5.2 / **4.6** |
| [2403.01876](https://arxiv.org/abs/2403.01876) | elsarticle | 7 / 7 | 142k / **91k** | 647k / **389k** | 8.0 / **6.7** |
| [2403.01892](https://arxiv.org/abs/2403.01892) | elsarticle | **8** / 7 | 123k / **110k** | 599k / **561k** | 7.5 / **6.1** |
| [2403.01897](https://arxiv.org/abs/2403.01897) | acmart | **8** / 6 | **73k** / 111k | **375k** / 554k | **5.4** / 7.5 |
| **Mean** |  | **7.8** / 7.2 | 104k / **98k** | 523k / **469k** | 6.8 / **6.3** |

| Measure | Mean difference (with − alone) | 95 % interval | Wins / ties / losses of PaperMorph | p | Result |
|---|---:|:---:|:---:|---:|---|
| Look | +0.6 | −0.4 to +1.4 | 3 / 1 / 1 | 0.50 | no difference shown |
| Tokens without the start | +6,192 | −18,570 to +31,994 | 2 / 0 / 3 | 0.63 | no difference shown |
| Priced tokens | +54,501 | −80,020 to +177,401 | 1 / 0 / 4 | 0.50 | no difference shown |
| Minutes | +0.5 | −0.9 to +1.3 | 1 / 0 / 4 | 0.56 | no difference shown |

Text and build: no lost or changed words of an author on either side, no build errors, no broken links, nothing more than 5 pt too wide. Four of the five PaperMorph runs opened all gates. 01876 ended as `NOT DELIVERED`: the author's affiliation, now set as a note, was counted as added text, a false alarm that was still open after three rounds. The finished files were scored like all others.

### Round 5, the first try: a loss

| Paper | New template | Look, blind (1–10) | Tokens without the start | Priced tokens | Minutes |
|---|---|:---:|:---:|:---:|:---:|
| | | *with / alone* | *with / alone* | *with / alone* | *with / alone* |
| [2403.01817](https://arxiv.org/abs/2403.01817) | elsarticle | 6 / **7** | 158k / **123k** | 1046k / **651k** | 10.8 / **6.8** |
| [2403.01832](https://arxiv.org/abs/2403.01832) | llncs | 7 / **9** | 100k / **52k** | 709k / **302k** | 7.8 / **3.6** |
| [2403.01876](https://arxiv.org/abs/2403.01876) | acmart | 6 / **8** | 162k / **91k** | 893k / **490k** | 13.1 / **10.3** |
| [2403.01892](https://arxiv.org/abs/2403.01892) | llncs | **8** / 6 | 201k / **93k** | 1497k / **491k** | 14.4 / **5.3** |
| [2403.01897](https://arxiv.org/abs/2403.01897) | elsarticle | 7 / **8** | 116k / **92k** | 629k / **364k** | 6.8 / **3.8** |
| **Mean** |  | 6.8 / **7.6** | 148k / **90k** | 955k / **460k** | 10.6 / **6.0** |

| Measure | Mean difference (with − alone) | 95 % interval | Wins / ties / losses of PaperMorph | p | Result |
|---|---:|:---:|:---:|---:|---|
| Look | −0.8 | −1.8 to +0.6 | 1 / 0 / 4 | 0.44 | no difference shown |
| Tokens without the start | +57,260 | +33,212 to +84,509 | 0 / 0 / 5 | 0.063 | Claude alone cheaper on all five |
| Priced tokens | +495,047 | +320,213 to +762,891 | 0 / 0 / 5 | 0.063 | Claude alone cheaper on all five |
| Minutes | +4.6 | +3.1 to +6.9 | 0 / 0 / 5 | 0.063 | Claude alone faster on all five |

Text kept and no build errors on both sides; one PaperMorph result had a part more than 5 pt too wide. Only one of five PaperMorph runs opened all gates. Most of the cost came from our own false alarms: the guard refused harmless layout commands, the first gate could not open once a line needed an explanation, and agents repaired by hand what a script can do.

### How to read them

- **These are pilots.** With five pairs the smallest possible p is 0.063, so neither round can prove a difference.
- **Round 6 is not a test on unseen papers.** The repairs were found on these same five papers. Each went to a template that nobody had tried with it, but new papers may do worse.
- The two rounds had different templates, so do not compare their numbers with each other line by line. Claude alone also changed between them, from 7.6 to 7.2 in look.
- After round 6 small faults were repaired: the number in the hint for shared author notes in acmart, a second reference list that was loaded twice, running heads counted as new text, `\FloatBarrier`, and the reference style for papers that print names of authors. This last version passed our tests and converts the five papers again, but it was **not** compared with Claude alone.

## After round 4: two weak points repaired

Rounds 3 and 4 showed two things that Claude alone did better: lists of references without a `.bib`, and unusual styles. This is a measurement of the repairs, **not** a new comparison with Claude alone, and the papers were used to find the faults, so new papers will do worse. Of the 40 papers, 38 finished in both versions inside the time limit; one failed on time before (2403.01443), another one now (2403.01599).

| Measure | Before | Now |
|---|---:|---:|
| LaTeX errors on 38 papers moved to the IEEE class, scripts alone | 111 | 39 |
| Of these papers, built without an error | 23 | 31 |
| Typed lists set in the new style by script alone, each word proved | 0 of 93 | 45 of 93 |

Two agents take what is left; both were tried on papers that the scripts could not finish:

| Agent | Paper | Result |
|---|---|---|
| Reference Builder | [2403.01720](https://arxiv.org/abs/2403.01720), [2403.01612](https://arxiv.org/abs/2403.01612) | 43 of 43 references in the new style, every word proved |
| Style Medic | [2403.01892](https://arxiv.org/abs/2403.01892) | errors 27 → 0 |
| Style Medic | [2403.01897](https://arxiv.org/abs/2403.01897) | errors 5 → 0; its second reference list still needs a hand |
| Style Medic | [2403.01963](https://arxiv.org/abs/2403.01963) | errors 9 → 7; the rest came from one line of the body, repaired in a script afterwards |

After this run two small faults were repaired. The run after them was cut off: on the 29 papers it finished, errors fell from 53 to 15 against the old version, and none got worse. The table keeps the last complete run.

The Medic also found a fault of ours: a script had copied a definition that hides the acknowledgments. Such definitions are never copied now.

## Round 4: who finds hidden changes?

PaperMorph's scripts had found 66 of 66 hidden changes (below), but nobody had tested whether Claude alone finds them too. So we hid 59 small changes in the ten finished papers of round 3, always in the result of Claude alone, and gave the same files to both sides. The agents were told that there may be changes, not how many. The [rules](PROTOCOL.md), the files and the hidden places were fixed before the first run. The [prompt](PROMPT-find.md) differs in its last sentence only.

**Result: a complete tie.** Both sides found 59 of 59, with no false alarm.

| Paper | Hidden | Found | Tokens without the start | Priced tokens | Minutes |
|---|:---:|:---:|:---:|:---:|:---:|
| | | *with / alone* | *with / alone* | *with / alone* | *with / alone* |
| [2403.01615](https://arxiv.org/abs/2403.01615) | 4 | 4 / 4 | 24k / 24k | 109k / **107k** | 0.8 / **0.7** |
| [2403.01674](https://arxiv.org/abs/2403.01674) | 4 | 4 / 4 | **28k** / 30k | **113k** / 119k | **0.7** / 0.9 |
| [2403.01724](https://arxiv.org/abs/2403.01724) | 5 | 5 / 5 | 38k / **34k** | 129k / **124k** | **0.9** / 1.3 |
| [2403.01734](https://arxiv.org/abs/2403.01734) | 7 | 7 / 7 | 50k / **39k** | 156k / **135k** | 1.0 / **0.9** |
| [2403.01809](https://arxiv.org/abs/2403.01809) | 5 | 5 / 5 | 39k / **35k** | 140k / **134k** | 1.1 / **0.9** |
| [2403.01817](https://arxiv.org/abs/2403.01817) | 7 | 7 / 7 | 71k / **39k** | 220k / **149k** | 1.5 / **1.3** |
| [2403.01832](https://arxiv.org/abs/2403.01832) | 6 | 6 / 6 | **26k** / 32k | **112k** / 120k | 0.7 / **0.6** |
| [2403.01876](https://arxiv.org/abs/2403.01876) | 7 | 7 / 7 | 39k / **38k** | **128k** / 140k | 0.8 / 0.8 |
| [2403.01892](https://arxiv.org/abs/2403.01892) | 8 | 8 / 8 | 58k / **43k** | 178k / **140k** | **1.3** / 1.6 |
| [2403.01897](https://arxiv.org/abs/2403.01897) | 6 | 6 / 6 | 38k / **34k** | 147k / **126k** | 0.9 / **0.8** |
| **All / mean** | 59 | 59 / 59 | 41k / **35k** | 143k / **129k** | 1.0 / 1.0 |

| Measure | Mean difference (with − alone) | 95 % interval | Wins / ties / losses of PaperMorph | p | p, corrected | Result |
|---|---:|:---:|:---:|---:|---:|---|
| Share found | 0 | 0 to 0 | 0 / 10 / 0 | 1.00 | 1.00 | no difference shown |
| False alarms | 0 | 0 to 0 | 0 / 10 / 0 | 1.00 | 1.00 | no difference shown |
| Tokens without the start | +6,246 | +658 to +13,498 | 3 / 0 / 7 | 0.082 | 0.41 | no difference shown |
| Priced tokens | +13,880 | +696 to +30,481 | 3 / 0 / 7 | 0.100 | 0.41 | no difference shown |
| Minutes | 0.0 | −0.1 to +0.1 | 3 / 1 / 6 | 1.00 | 1.00 | no difference shown |

What was hidden: citation swapped (7), digit in the text (7), year of a reference (6), "not" added (6), plural made singular (6), word removed (6), sign in a formula (5), two words swapped (5), opposite word (4), cross-reference swapped (3), sentence removed (3), digit in a table (1). The [full list](results/hidden-round4.json) has every place.

**What this means.** Asked to compare two LaTeX files, Claude alone made its own comparison each time and missed nothing. PaperMorph's check is just as good, not better. Its agents also ran a comparison of their own beside the scripts, so the runs show what both together find.

**What it does not show.** The test was too easy to separate the two: both reached the top. It covers LaTeX against LaTeX only. Word against LaTeX, where the two files cannot be compared line by line, was not tested. And here Claude was *asked* to look for changes.

## Round 3: ten new papers

After round 2 we repaired the faults the judges had named. A repair may not be judged on the papers that showed the fault, so ten new ones were taken by the same rule. The [rules](PROTOCOL.md) and the code were fixed before any of them was opened, and we wrote down beforehand that this round is the last and is published whatever it shows.

One fresh agent for each paper and side, same model, files and [prompt](PROMPT.md); one sentence differed. Target: IEEE conference style.

| Paper | Look, blind (1–10) | Tokens without the start | Priced tokens | Minutes |
|---|:---:|:---:|:---:|:---:|
| | *with / alone* | *with / alone* | *with / alone* | *with / alone* |
| [2403.01615](https://arxiv.org/abs/2403.01615) | 7 / **8** | **89k** / 91k | 396k / **289k** | 11.4 / **7.0** |
| [2403.01674](https://arxiv.org/abs/2403.01674) | 7 / **8** | 85k / **76k** | 390k / **277k** | 12.0 / **6.5** |
| [2403.01724](https://arxiv.org/abs/2403.01724) | 6.5 / **8** | **134k** / 165k | 565k / **551k** | **13.6** / 15.4 |
| [2403.01734](https://arxiv.org/abs/2403.01734) | 7.5 / 7.5 | **74k** / 77k | **288k** / 297k | 7.6 / **4.9** |
| [2403.01809](https://arxiv.org/abs/2403.01809) | 7 / **8** | **72k** / 85k | 329k / **314k** | **8.5** / 9.7 |
| [2403.01817](https://arxiv.org/abs/2403.01817) | **7.5** / 6.5 | 141k / **117k** | 493k / **346k** | 13.7 / **8.9** |
| [2403.01832](https://arxiv.org/abs/2403.01832) | **9** / 6.5 | 80k / **57k** | 292k / **204k** | 8.8 / **8.1** |
| [2403.01876](https://arxiv.org/abs/2403.01876) | 6.5 / 6.5 | **107k** / 110k | 395k / **389k** | **10.9** / 12.4 |
| [2403.01892](https://arxiv.org/abs/2403.01892) | **8** / 6.5 | 170k / **164k** | 657k / **655k** | **13.6** / 15.8 |
| [2403.01897](https://arxiv.org/abs/2403.01897) | 7.5 / **8** | 105k / **91k** | 423k / **306k** | 11.1 / **9.4** |
| **Mean** | 7.3 / 7.3 | 106k / **103k** | 423k / **363k** | 11.1 / **9.8** |

| Measure | Mean difference (with − alone) | 95 % interval | Wins / ties / losses of PaperMorph | p | p, corrected | Result |
|---|---:|:---:|:---:|---:|---:|---|
| Look | 0.0 | −0.7 to +0.8 | 3 / 2 / 5 | 1.00 | 1.00 | no difference shown |
| Tokens without the start | +2,509 | −7,964 to +12,010 | 5 / 0 / 5 | 0.65 | 1.00 | no difference shown |
| Priced tokens | +59,717 | +25,531 to +95,328 | 1 / 0 / 9 | 0.010 | 0.039 | **Claude alone cheaper** |
| Minutes | +1.3 | −0.4 to +3.1 | 4 / 0 / 6 | 0.20 | 0.59 | no difference shown |

- *Tokens without the start*: the context at the end, minus what every agent holds before its first step (about 59,000). *Priced tokens*: new input × 1.25, input from the cache × 0.1, output × 5.
- *Interval*: bootstrap with 10,000 draws. *p*: exact sign-flip test on the pairs. *Corrected*: Holm, for four tests.
- **Build:** all 20 results had no errors, no broken links and nothing more than 5 pt too wide.
- **Text:** no side lost or changed words of an author. We went through all differences that the checker listed. They were author blocks set in the new form, broken equations, spacing and the style of the references.

**Where PaperMorph was better:** 01832 fits three full pages (Claude alone: four, the last nearly empty), and the reference list of 01892 has the right letter size.

**Where it was worse:** the references of 01724 and 01809 came without a `.bib` file, and PaperMorph kept them as they were printed, while Claude alone rebuilt them in IEEE style. Tables in 01674 were cramped, and its citations printed as [4,5] instead of [4], [5]. In 01817, seven references lost their arXiv links, because the IEEE style prints none; Claude alone kept them.

**A fault the check caught:** in 01817 the script that levels the last columns made a whole table vanish. The check reported it and the agent repaired it before delivery. After the round we repaired this and the [4,5] fault.

**The released version is not exactly the tested one.** Besides these two repairs, a code review after the round found rare cases that no test paper had: code listings with a `%` or `$$`, text behind `\else`, a `.bib` file outside the paper's folder, and a guard that was too generous with braces and spaces in a `.bib`. They are repaired and have tests. The numbers above belong to the version before these repairs.

## Round 2: ten papers

The skill had just been changed to use fewer tokens. It did, and its pages looked worse to both judges.

| Paper | Look, blind (1–10) | Tokens without the start | Priced tokens | Minutes |
|---|:---:|:---:|:---:|:---:|
| | *with / alone* | *with / alone* | *with / alone* | *with / alone* |
| [2403.01307](https://arxiv.org/abs/2403.01307) | 7 / **8** | **56k** / 67k | 230k / **213k** | 6.8 / **6.2** |
| [2403.01328](https://arxiv.org/abs/2403.01328) | 6 / **7** | **79k** / 96k | **304k** / 321k | 9.3 / **8.6** |
| [2403.01342](https://arxiv.org/abs/2403.01342) | 5 / **8** | **69k** / 88k | **263k** / 301k | **8.7** / 9.1 |
| [2403.01443](https://arxiv.org/abs/2403.01443) | 7 / **8** | **77k** / 86k | **285k** / 324k | 12.3 / **11.4** |
| [2403.01487](https://arxiv.org/abs/2403.01487) | 6 / **7** | 96k / 96k | 396k / **312k** | 12.3 / **11.7** |
| [2403.01492](https://arxiv.org/abs/2403.01492) | 7 / **8** | 80k / **77k** | 304k / **258k** | 11.8 / **8.6** |
| [2403.01503](https://arxiv.org/abs/2403.01503) | 7 / **8** | **74k** / 79k | 329k / 329k | **10.5** / 12.4 |
| [2403.01522](https://arxiv.org/abs/2403.01522) | 8 / 8 | **51k** / 87k | **217k** / 305k | **8.0** / 11.8 |
| [2403.01525](https://arxiv.org/abs/2403.01525) | **8** / 7 | **67k** / 81k | **227k** / 255k | **7.2** / 8.6 |
| [2403.01573](https://arxiv.org/abs/2403.01573) | 6 / **8** | **78k** / 102k | **341k** / 370k | **14.5** / 15.1 |
| **Mean** | 6.7 / **7.7** | **73k** / 86k | **289k** / 299k | **10.1** / 10.3 |

| Measure | Mean difference (with − alone) | 95 % interval | Wins / ties / losses of PaperMorph | p | p, corrected | Result |
|---|---:|:---:|:---:|---:|---:|---|
| Look | −1.0 | −1.6 to −0.4 | 1 / 1 / 8 | 0.031 | 0.094 | **Claude alone better** (not after the correction) |
| Tokens without the start | −13,205 | −20,220 to −6,427 | 9 / 0 / 1 | 0.006 | 0.023 | **PaperMorph better** |
| Priced tokens | −9,376 | −36,502 to +20,356 | 6 / 0 / 4 | 0.55 | 1.00 | no difference shown |
| Minutes | −0.2 | −1.4 to +0.9 | 5 / 0 / 5 | 0.74 | 1.00 | no difference shown |

The scripts, not the agents, had seen these papers before, in the test of the scripts below. The judges named small figures and tables, floats far from their text, unnumbered headings and lower-case names in references. Those are the faults repaired before round 3.

## Round 1: five papers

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

## The scripts alone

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

## The first test with hidden changes

The scripts alone. Added after round 1, so it is not in the protocol. For the comparison with Claude alone see round 4. We put one small change into a finished result of Claude alone and asked whether PaperMorph's check reports it.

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

The papers are the five of round 1, and the kinds of change are ours. Another kind of change, or a paper the reader misunderstands, may still get through.

## What to keep in mind

- **We are not neutral.** Claude helped to write PaperMorph, planned this benchmark and ran it. The rules were written before the runs, and the changes to them are dated in [PROTOCOL.md](PROTOCOL.md).
- **It is small.** Ten pairs with one run each find large differences only. "No difference shown" does not prove that both are equal.
- The judges of the look were also Claude, one in rounds 1, 5 and 6 and two in rounds 2 and 3; in round 4 a script counted. The judges saw page images only, marked X and Y in random order.
- PaperMorph normally calls separate reviewers. Here neither side could start other agents, so that the cost could be compared. This is a handicap for PaperMorph in quality, and it makes it look cheaper than a full run.
- In round 1 "tokens" is the whole context at the end, with the 59,000 that every agent holds before it starts.
- The 66 hidden changes tested the scripts only. Round 4 is the comparison with Claude alone, and it ended in a tie.
- The protocol of round 1 planned a score for honesty. It was not made. Both sides reported their differences in all runs.
- Only papers that build with a small MiKTeX are in the set, and nearly all go from LaTeX to IEEE.

## What we changed because of it

- LaTeX to LaTeX: the skill now keeps the author's files and changes only the frame. Both sides worked best that way.
- The [Layout Fixer](../agents/layout-fixer.md) repairs wide tables, floats and title blocks. It works behind [`guard.py`](../scripts/guard.py): if anything but layout commands differs afterwards, all its work is put back. It was made from the faults of the development papers. No side could call other agents in these rounds, so its use is not measured yet.
- The [Token Manager](../agents/token-manager.md): rules for what is read, who is called and when to stop. It saved tokens in round 2 and not in round 3.
- `morph.py short` puts a LaTeX paper into the new class with one command, and the `frame_*.py` scripts set sizes, floats, headings and references.
- Every fault repaired in the converter got a test in [`test_benchmark_faults.py`](../tests/test_benchmark_faults.py).

## Run it again

You need `pdflatex`, `latexmk`, `pdftotext` and `pdftoppm`. Work in an empty folder; the papers are downloaded there and are not part of this repository.

| Script | Job |
|---|---|
| [`collect.py`](tools/collect.py) | takes papers from arXiv by the rules and builds the originals |
| [`run_set.py`](tools/run_set.py) | the scripts alone |
| [`score_pdf.py`](tools/score_pdf.py) | the independent text comparison |
| [`score_pairs.py`](tools/score_pairs.py), [`blind_sheets.py`](tools/blind_sheets.py) | with and without: scores, and page images for the judge |
| [`cost.py`](tools/cost.py), [`stats.py`](tools/stats.py) | rounds 2 to 6: tokens and minutes from the logs, and the statistics |
| [`hidden_changes.py`](tools/hidden_changes.py) | the 66 hidden changes, scripts only |
| [`hide.py`](tools/hide.py), [`find_score.py`](tools/find_score.py) | round 4: hides the changes, and counts what each side found |
| [`table.py`](tools/table.py) | prints the table of the scripts |

The scripts keep the paper names and folder layout of our runs. All numbers are in [`results/`](results).
