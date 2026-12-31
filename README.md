<p align="center"><img src="assets/banner.svg" alt="PaperMorph: new shape, same words" width="100%"></p>

<p align="center">
  <img alt="Skill for Claude" src="https://img.shields.io/badge/Claude-skill-6b5fc7">
  <img alt="Skill for Codex" src="https://img.shields.io/badge/Codex-skill-2b2640">
  <img alt="Word and LaTeX" src="https://img.shields.io/badge/Word%20%E2%87%84%20LaTeX-both%20ways-2f9f8f">
  <img alt="Python 3.10 or newer" src="https://img.shields.io/badge/Python-3.10%2B-f0a92e">
  <img alt="Version 1.5" src="https://img.shields.io/badge/version-1.5-e0526a">
  <a href="LICENSE"><img alt="MIT licence" src="https://img.shields.io/badge/licence-MIT-6f6a85"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> &nbsp;•&nbsp;
  <a href="#features">Features</a> &nbsp;•&nbsp;
  <a href="#how-it-works">How it works</a> &nbsp;•&nbsp;
  <a href="#with-and-without-papermorph">Benchmark</a> &nbsp;•&nbsp;
  <a href="#guides">Guides</a> &nbsp;•&nbsp;
  <a href="#limits">Limits</a>
</p>

<p align="center">
  <b>Put your finished paper or thesis into the template of a journal, conference or university.<br>No word is added, removed or rewritten, and scripts compare every word to check it.<br>PaperMorph never writes text for your paper: no AI sentences, no "improved" wording.</b>
</p>

| 🔒 Your words stay | 🚦 Five gates | 🔁 Both ways | ⚖️ Honest numbers |
|:---:|:---:|:---:|:---:|
| scripts compare every word, number and citation | nothing is called finished while one is shut | Word or LaTeX in, Word or LaTeX out | tested against Claude alone, [losses included](#with-and-without-papermorph) |

> [!NOTE]
> **New in 1.5:** one script now leads the whole job, with five gates before delivery. Wide tables, second reference lists and author notes are handled by scripts. [See how it works](#how-it-works).

## Quick start

<p align="center"><img src="assets/guide-start.svg" alt="Install PaperMorph with one line, ask for it, get your paper in the new template" width="100%"></p>

**1. Install it.** A small menu asks which apps you want. You need Python 3.10 or newer.

Linux and macOS:

```bash
curl -fsSL https://raw.githubusercontent.com/youssefmohana/PaperMorph/main/install.sh | sh
```

Windows, or any computer with git:

```bash
git clone https://github.com/youssefmohana/PaperMorph.git
python PaperMorph/install.py
```

**2. Ask for it** with your paper and a template:

```text
/papermorph Put my paper my.docx in this template: https://...          (Claude Code)
$papermorph Put my paper main.tex in the Word style of template.pdf     (Codex)
```

A master or PhD thesis works the same way, from one Word file or from single chapters:

```text
/papermorph Put my thesis.docx in the template of my university: template.zip. Show me what needs an update.
```

**3. Get** the finished paper, its PDF, and a list of what was checked.

> **Claude Desktop:** the installer makes `papermorph.zip`. [Upload it once](#claude-desktop).
> **Update:** run the installer again. With git: `git pull`, then `python install.py all --update`.

## Features

<table>
  <tr>
    <td width="50%"><img src="assets/feature-words.svg" alt="Same words: every line of the old page is found again on the new page" width="100%"></td>
    <td width="50%"><img src="assets/feature-template.svg" alt="Any template, both ways: Word or LaTeX in, Word or LaTeX out" width="100%"></td>
  </tr>
  <tr>
    <td valign="top">Words, numbers, citations, tables and references are compared with your original. Anything that could not be checked is listed, never hidden.</td>
    <td valign="top">Give a link, a PDF, a zip, a <code>.cls</code> or a Word file.<br><b>Say:</b> <i>"Put my paper in this template, as LaTeX."</i></td>
  </tr>
  <tr>
    <td><img src="assets/feature-equation.svg" alt="Wide equations fit: they are broken at = and +, no sign is changed" width="100%"></td>
    <td><img src="assets/feature-look.svg" alt="Four reviewers look at the pages: a picture that covers text is found and moved" width="100%"></td>
  </tr>
  <tr>
    <td valign="top">Equations wider than the column are broken in LaTeX results, and crowded tables get smaller type.</td>
    <td valign="top">Overlaps are measured in the PDF. Then separate agents judge layout, format, tables and open lines.</td>
  </tr>
  <tr>
    <td><img src="assets/feature-thesis.svg" alt="A whole thesis: Word file and university template in, one book out, and a marked copy that shows the sections to update" width="100%"></td>
    <td><img src="assets/feature-repair.svg" alt="Hard papers get two agents: the Reference Builder and the Style Medic propose, a script proves every word" width="100%"></td>
  </tr>
  <tr>
    <td valign="top">Joins chapters or papers into one book, or converts one Word file. A second copy highlights open places, empty sections and missing figures. Nobody writes them for you.<br><b>Say:</b> <i>"Make my thesis and show what needs an update."</i></td>
    <td valign="top">For a paper without a <code>.bib</code>, or with commands from an unusual style. An agent proposes the repair, and a script refuses it if one word differs.</td>
  </tr>
  <tr>
    <td><img src="assets/feature-references.svg" alt="References checked: wrong ones are marked, related papers go into a separate file" width="100%"></td>
    <td><img src="assets/feature-tokens.svg" alt="Scripts first: scripts do the exact work, each agent reads one small file" width="100%"></td>
  </tr>
  <tr>
    <td valign="top">Finds wrong years and DOIs, and suggests related papers. It adds nothing to your paper.<br><b>Say:</b> <i>"Check my references and find related papers."</i></td>
    <td valign="top">Scripts use no tokens. After a fix, only the reviewers with something new to judge are called again.</td>
  </tr>
</table>

## How it works

<p align="center"><img src="assets/how-it-works.svg" alt="Start, repair, judge, finish. Faults go back to the repair step. The paper is delivered when five gates are open: same text, template, layout, guard and Seal" width="100%"></p>

**Scripts do what must be exact. Agents judge only what a script cannot.** One script, `h2.py`, leads the job. It converts, builds, compares, and calls only the reviewers that have something to judge.

| Gate | Opens when |
|---|---|
| **1. Same text** | no word, number, citation or table cell differs, or the template explains the difference |
| **2. Template** | every rule of the template is followed |
| **3. Layout** | the pages were looked at, and LaTeX reports no error |
| **4. Guard** | no refused repair is left open |
| **5. Seal** | a fresh agent has audited the result and says PASS |

After three rounds with a shut gate you get the result marked `NOT DELIVERED`, with the reason. In our last test this happened to one of five papers, through a false alarm.

<details>
<summary><b>See one round of the council</b></summary>
<br>

<p align="center"><img src="assets/council.svg" alt="The check writes a small task file for each of the four reviewers. The chair checks their findings and fixes the true ones. When all is clear, the Seal audits the result" width="100%"></p>

The reviewers run at the same time. After three rounds the skill stops and tells you honestly what is left.

</details>

<details>
<summary><b>Meet the agents</b></summary>
<br>

| Agent | Job | Called |
|---|---|---|
| [**Token Manager**](agents/token-manager.md) | a role of the leading agent: decides what is read, who is called and when to stop, and never drops a check | always |
| **Scout** | reads the template and writes down its rules | once |
| **Librarian** | settles parts of the paper that could not be read | only if there are some |
| **Builder** | fits long papers to the template, part by part | long papers |
| [**Reference Builder**](agents/reference-builder.md) | takes a typed reference list apart; a script refuses every entry with another word | only if there is no `.bib` and the script alone was not enough |
| [**Style Medic**](agents/style-medic.md) | gives the commands of an unusual old style their meaning back; definitions only | only if some are unknown |
| [**Thesis Builder**](agents/thesis-builder.md) | a role of the leading agent for a whole thesis | theses |
| [**Chapter Workers**](agents/chapter-worker.md) | a swarm: one for each chapter with a layout fault, all at the same time; the guard checks their edits | theses |
| [**Thesis Inspectors**](agents/thesis-inspector.md) | read chapters like an examiner and mark open questions with exact quotes; no wording | theses, only if you ask |
| [**Layout Fixer**](agents/layout-fixer.md) | repairs wide tables, floats and title blocks; if anything but the layout changes, its work is put back | only if something does not fit |
| **Eagle Eye** | layout: overlaps, wide text, pictures, empty areas | every round |
| **Gatekeeper** | format: checks the template rules one by one | if there is something new |
| **Detail Hunter** | tables, maths and references | if there is something new |
| **Word Guardian** | judges lines the scripts cannot decide | only if there are some |
| [**Seal**](agents/change-auditor.md) | last gate: proves that the text is the same | once |
| [**Critic**](agents/writing-reviewer.md) | says which sections are written well; edits nothing | only if you ask |
| [**Reference Finder**](agents/reference-finder.md) | checks your references online and suggests related papers in a separate file | only if you ask |

The template may print words of its own, such as "Abstract", and sets the references in its own style. The skill lists such differences for you.

</details>

<details>
<summary><b>Harness²: let it improve its own way of working</b></summary>
<br>

The design follows the idea of the paper [Harness²](https://arxiv.org/abs/2610.14224): the model stays, the way of working changes.

Say: *"Use PaperMorph in harness2 mode and try a better way of working."*

1. PaperMorph proposes one change of its own work, for example "all repairs in one edit".
2. It does the same paper again with that change. This costs about one more run, so it asks you first.
3. A script compares both reports and says `ACCEPT`, `REJECT` or `NEEDS_MORE_DATA`. A lost check or a new fault is always a `REJECT`, however cheap the run was.
4. The lesson is kept in a small file on your computer for the next paper: numbers only, no title and no text.

The words, the guard and the checks can never be part of an experiment. To measure the skill against Claude alone from outside, [`evals/`](evals) holds cases and invented files for NVIDIA's [SkillEvaluator](https://github.com/NVIDIA/SkillEvaluator). **We have not run it yet**: it needs Docker and a paid model key. So there is no Skill Lift number here.

</details>

## With and without PaperMorph

*Can Claude not simply do this alone?* Yes, and it does it well. We gave published papers to Claude twice, with PaperMorph and without, and a judge who did not know which was which marked the pages.

<p align="center"><img src="assets/benchmark.svg" alt="Three rounds against Claude alone. Round 3: same look, Claude alone cheaper. Round 5: PaperMorph lost. Round 6: no difference shown" width="100%"></p>

**PaperMorph does not beat Claude alone on price or time.** On look, round 6 leans to PaperMorph, but five papers are too few to prove it, and they are the same papers on which we had found the faults. Version 1.5 has a few small repairs made after round 6 and was not compared again. In every round both sides kept the text of the author.

**So why use it?** The same check runs on every paper, you can run it again yourself, and a guard undoes any layout repair that changes a word.

<details>
<summary><b>The exact numbers</b></summary>
<br>

| Claude with PaperMorph / Claude alone | Round 3: older version, 10 new papers | Round 5: new architecture, first try, 5 papers | Round 6: new architecture, repaired, 5 papers \* |
|---|:---:|:---:|:---:|
| Text of the author | kept / kept | kept / kept | kept / kept |
| Errors in the built PDF | 0 / 0 | 0 / 0 | 0 / 0 |
| Look of the pages, blind | 7.3 / 7.3 | 6.8 / **7.6** | **7.8** / 7.2 |
| Tokens weighted by price | 423,000 / **363,000** | 955,000 / **460,000** | 523,000 / **469,000** |
| Time | 11.1 / **9.8** min | 10.6 / **6.0** min | 6.8 / **6.3** min |
| What it shows | Claude alone is cheaper (p = 0.01), the rest is even | **PaperMorph lost** | no difference shown (every p is 0.5 or more) |

\* The faults of round 5 were repaired on these same five papers. For round 6 each paper went to a template that nobody had tried with it, but this is still weaker than new papers. With five papers no result can be significant. In rounds 5 and 6 one judge marked the pages, in round 3 two did. A few small faults were repaired after round 6; that version has not been compared again. In [round 4](benchmark/README.md) both sides found all 59 changes that we had hidden.

</details>

<details>
<summary><b>Pros and cons</b></summary>
<br>

(The two rows marked **new** are repairs that were measured with the scripts, not in a comparison of their own.)

| | With PaperMorph | Claude alone |
|---|---|---|
| Finds changed text in LaTeX | ➖ equal: 59 of 59 hidden changes | ➖ equal: 59 of 59, when asked to look |
| The check itself | ✅ part of every run, with the same scripts, which you can run yourself | ➖ Claude makes a new one each time |
| Agents that repair the layout | ✅ work behind a guard: only layout commands may change, or their work is put back | ➖ no guard |
| Look of the pages | ➖ no difference proved | ➖ no difference proved |
| Reference list without a `.bib` file (**new**) | ✅ rebuilt in the new style, and a script proves every word; what it cannot prove stays as you typed it | ✅ rebuilt it in the new style, no proof |
| References | ✅ checked online if you ask, suggestions in a separate file | ➖ you have to ask and check yourself |
| Cost | ❌ 12 % more in round 6, 16 % more in round 3, weighted by price | ✅ cheaper |
| Setup | ❌ install it, Python needed | ✅ nothing to install |
| Unusual paper styles (**new**) | ➖ much better: LaTeX errors on 38 papers fell from 111 to 39 with scripts alone, and the Style Medic repairs more; some hand work can remain | ✅ flexible |
| A whole thesis | ✅ one route: join, compare every chapter, mark what needs an update | ➖ possible, step by step; not compared |

</details>

**Which one is best for you?**

| You want | Take |
|---|---|
| a quick draft, or the lowest price | **Claude alone** |
| good-looking pages | either one |
| a paper with only a `.bbl` or a typed reference list, in the style of the new journal | either one; **PaperMorph** if you want each word proved |
| a thesis from several chapters or papers, with a check of every chapter | **PaperMorph** |
| to find out whether a LaTeX paper was changed | either one |
| the same check on every paper, without asking for it | **PaperMorph** |
| agents that cannot change your words while they repair tables and figures | **PaperMorph** |

<details>
<summary><b>The larger test: the scripts alone on 25 papers, with their failures</b></summary>
<br>

Here the scripts worked with no agent and no hand work. On 15 papers they had never seen, 5 came out clean, 6 had faults and 4 gave no result. After repairs all 15 give a result, 5 of them fully clean. So the scripts are a start, not the whole job: Claude, or you, must work through the list they print.

All papers, numbers, rules and weak points are in the [benchmark](benchmark/README.md). Claude helped to build PaperMorph and also ran this test, so please run it yourself and tell us what you find.

</details>

<details>
<summary><b>Three earlier papers</b></summary>
<br>

Moved from their own LaTeX style to the IEEE style:

| Paper | Text blocks compared | Changed | References | Citations |
|---|---:|---:|---:|---:|
| [2401.14846](https://arxiv.org/abs/2401.14846) (ICLR) | 1,293 | **0** | 67 → 67 | 132 → 132 |
| [2401.13555](https://arxiv.org/abs/2401.13555) (FAccT) | 506 | **0** | 71 → 71 | 110 → 110 |
| [2401.18054](https://arxiv.org/abs/2401.18054) (VISAPP) | 298 | **0** \* | 38 → 38 | 78 → 78 |

\* Four author commands of that style need a look by a person.

</details>

## Guides

| App | Command | Then |
|---|---|---|
| **Claude Code** | `python install.py claude` | `/papermorph` |
| **Codex** | `python install.py codex` | `$papermorph` |
| **Claude Desktop** or claude.ai | `python install.py desktop` | upload `papermorph.zip` |

You can name several: `python install.py claude codex`. The Python packages are installed too.

**You need** Python 3.10+. For LaTeX results: TeX Live or MiKTeX. To see Word pages: Microsoft Word or LibreOffice. `python scripts/doctor.py` shows what works on your computer.

### Claude Desktop

<details>
<summary><b>Show the steps</b></summary>
<br>

<p align="center"><img src="assets/guide-claude-desktop.svg" alt="Make the zip, allow Claude to create files, upload the zip, then ask in a new chat" width="100%"></p>

1. Turn on **Settings > Capabilities > Code execution and file creation**.
2. Run `python install.py desktop`. It makes `papermorph.zip`.
3. Open **Customize > Skills**, click **+**, then **Create skill > Upload a skill**, and choose the zip. If your sidebar shows **Plugins** instead, use **Plugins > Add > Upload plugin**.
4. Start a new chat, attach your paper and the template, and ask for PaperMorph.

An uploaded skill runs in Claude's own workspace, where LaTeX or Word may be missing. Then the pages cannot be checked there, and the skill says so. For the full check, use Claude Code or Codex on your computer.

</details>

### Codex

<details>
<summary><b>Show the steps</b></summary>
<br>

<p align="center"><img src="assets/guide-codex.svg" alt="Download PaperMorph, run the installer, then type $papermorph in Codex" width="100%"></p>

1. Run `python install.py codex`. It copies the skill to `~/.agents/skills/papermorph`.
2. Start Codex and type `$papermorph`, or `/skills` to see the list. If it is not there, restart Codex.

</details>

### Reference Finder

<details>
<summary><b>Show the steps</b></summary>
<br>

<p align="center"><img src="assets/guide-references.svg" alt="Ask for the check, see what would be sent, say yes, then read suggested-references.md" width="100%"></p>

1. Ask: `/papermorph Check the references in my paper.docx and find related papers`.
2. It shows what it would send to Crossref, OpenAlex and arXiv. Nothing is sent before you say yes. For an unpublished paper, note that the search words can tell others your topic.
3. Open `suggested-references.md`. It lists references to look at, and related papers with links. You read them, and you choose.

"Not found" does not mean that a reference is wrong: books, websites and some conference papers are missing in these databases. OpenAlex allows about 100 free searches a day.

</details>

### Master or PhD thesis

<details>
<summary><b>Show the steps</b></summary>
<br>

1. Give your thesis (one Word file, or a Word or LaTeX file for each chapter) and the template of your university (LaTeX folder, `.docx` or `.dotx`). A PDF of the thesis is not enough.
2. PaperMorph puts it into the template and compares every word with your files. Pages that only you can write, such as a declaration, stay marked.
3. Open `review/updates.md` and the marked copies of your Word file and PDF. Pink or red: open or missing. Yellow: an examiner will ask. Blue: look once.
4. Update your own file, then ask again. The clean thesis carries no marks.

The marks are hints from rules, for example "Figure 7 is mentioned, but there is no such figure". They can be wrong, and they do not say that the content is good. Tested with two books made from eight published papers and with an invented Word thesis; not yet with the template of a real university.

</details>

The animations are drawings of the steps, not recordings. The buttons in your version may look different.

## For developers

<details>
<summary><b>Run the scripts yourself</b></summary>
<br>

```bash
python scripts/h2.py start main.tex ieee-kit -o work          # the whole job: convert, build, compare; then: h2.py round, h2.py finish
python scripts/morph.py short main.tex ieee-kit -o work --result result --class IEEEtran   # LaTeX to LaTeX in one step
python scripts/morph.py start my.docx template.pdf -o work   # lock and read the paper, read the template
python scripts/morph.py round work result/main.tex --author author.tex --edits edits.txt   # one whole round, behind the guard
python scripts/thesis.py start thesis.docx -o work --result book --template uni-kit      # a whole thesis, then: thesis.py round work
python scripts/thesis_review.py thesis.docx -o review         # only the marks: what needs an update
python scripts/refs_rebuild.py open result/main.tex -o work   # a typed reference list, for the Reference Builder
python scripts/style_fix.py look result/main.tex --paper main.tex   # unknown commands of an old style
python scripts/harness.py compare work work-2 --proposal "one edit for all repairs"   # did a new way of working help?
python scripts/fit_equations.py result/main.tex              # break equations that are too wide
python scripts/morph.py check work result/main.tex           # build the pages, compare every word, write a report
                                                             # and a task file for each reviewer
```

**Second witness (optional).** `engine/` is a small Rust program that compares the words again with its own reader. Build it once with `cargo build --release --manifest-path engine/Cargo.toml`. Without it, or if Windows refuses to start a program built on your computer, the report says `NOT RUN` and the other checks go on.

**arXiv sources** often come with a `.bbl` file and no `.bib`. The references are then read from the `.bbl`, as they were printed.

</details>

<details>
<summary><b>Run the tests</b></summary>
<br>

```bash
for t in tests/test_*.py; do python "$t" || echo "FAILED $t" & done; wait
cargo test --manifest-path engine/Cargo.toml   # only if you use the second witness
```

All test papers are invented. Please never add a real manuscript.

</details>

<details>
<summary><b>Find your way around</b></summary>
<br>

| Folder | What is inside |
|---|---|
| [`SKILL.md`](SKILL.md) | the instructions Claude and Codex follow |
| [`scripts/`](scripts) | reading, converting, checking |
| [`evals/`](evals) | cases for SkillEvaluator, with and without the skill |
| [`agents/`](agents) | one brief for each agent named above |
| [`references/`](references) | detailed guides, and the [council of reviewers](references/council.md) |
| [`engine/`](engine) | the second witness in Rust |
| [`tests/`](tests) | tests with invented papers |
| [`benchmark/`](benchmark/README.md) | the comparison with Claude alone: rules, scripts, all results |
| [`assets/art/`](assets/art) | draws the animations: `python assets/art/features.py`, and `guides.py`, `diagrams.py`, `logo.py` |

</details>

## Limits

- Tested on Windows with Word and MiKTeX. Not yet tested: converting papers in Codex, with LibreOffice, on macOS or on Linux.
- LaTeX papers with an unusual style can come out of the converter with faults. The check lists most of them, also under `NOT CHECKED`. Nothing is finished before that list is empty or explained.
- A reference in the wrong field (a journal as title) passes the word check. Look once over a rebuilt list.
- The IEEE reference style prints no arXiv numbers. If an entry has only that, the link is missing in the list.
- Wide equations are broken in LaTeX results only, not in Word files.
- **Always read the final PDF before you submit it.**

---

<p align="center">
  <img src="assets/logo.svg" alt="" width="44"><br>
  <b>PaperMorph</b> by Youssef A. Mehanna<br>
  <sub>New shape. Same words. Free to use under the <a href="LICENSE">MIT licence</a>.</sub>
</p>
