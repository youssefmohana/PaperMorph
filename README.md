<p align="center"><img src="assets/banner.svg" alt="PaperMorph: new shape, same words" width="100%"></p>

<p align="center">
  <img alt="Skill for Claude" src="https://img.shields.io/badge/Claude-skill-6b5fc7">
  <img alt="Skill for Codex" src="https://img.shields.io/badge/Codex-skill-2b2640">
  <img alt="Word and LaTeX" src="https://img.shields.io/badge/Word%20%E2%87%84%20LaTeX-both%20ways-2f9f8f">
  <img alt="Python 3.10 or newer" src="https://img.shields.io/badge/Python-3.10%2B-f0a92e">
  <a href="LICENSE"><img alt="MIT licence" src="https://img.shields.io/badge/licence-MIT-6f6a85"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> &nbsp;•&nbsp;
  <a href="#features">Features</a> &nbsp;•&nbsp;
  <a href="#with-and-without-papermorph">Benchmark</a> &nbsp;•&nbsp;
  <a href="#how-it-works">How it works</a> &nbsp;•&nbsp;
  <a href="#guides">Guides</a> &nbsp;•&nbsp;
  <a href="#limits">Limits</a>
</p>

<p align="center">
  <b>Put your finished paper into a journal or conference template.<br>No word is added, removed or rewritten, and scripts compare every word to check it.<br>PaperMorph never writes text for your paper: no AI sentences, no "improved" wording.</b>
</p>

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
    <td><img src="assets/feature-references.svg" alt="References checked: wrong ones are marked, related papers go into a separate file" width="100%"></td>
    <td><img src="assets/feature-tokens.svg" alt="Scripts first: scripts do the exact work, each agent reads one small file" width="100%"></td>
  </tr>
  <tr>
    <td valign="top">Finds wrong years and DOIs, and suggests related papers. It adds nothing to your paper.<br><b>Say:</b> <i>"Check my references and find related papers."</i></td>
    <td valign="top">Scripts use no tokens. After a fix, only the reviewers with something new to judge are called again.</td>
  </tr>
</table>

## With and without PaperMorph

*Can Claude not simply do this alone?* Yes, and it does it well. We gave published papers to Claude twice, once with PaperMorph and once without. This is the last round of conversions: ten papers that neither side had seen, with the rules and the code fixed before the first run.

| Mean of ten papers | Claude with PaperMorph | Claude alone | Difference |
|---|:---:|:---:|---|
| Text of the author | kept on all 10 | kept on all 10 | none |
| Errors in the built PDF | 0 | 0 | none |
| Look of the pages, two blind judges | 7.3 / 10 | 7.3 / 10 | none shown (p = 1.0) |
| Tokens \* | 106,000 | 103,000 | none shown (p = 0.65) |
| Tokens weighted by price | 423,000 | **363,000** | Claude alone is cheaper (p = 0.01) |
| Time | 11.1 min | 9.8 min | none shown (p = 0.20) |

\* Without the 59,000 that every agent holds before it starts. In the round before, PaperMorph used 15 % fewer tokens, but its pages looked worse (6.7 against 7.7). We repaired the faults and tested again on new papers. Then we hid 59 small changes in these ten papers and let both sides search: both found all 59. [All rounds, papers and statistics](benchmark/README.md).

**Pros and cons**

| | With PaperMorph | Claude alone |
|---|---|---|
| Finds changed text in LaTeX | ➖ equal: 59 of 59 hidden changes | ➖ equal: 59 of 59, when asked to look |
| The check itself | ✅ part of every run, with the same scripts, which you can run yourself | ➖ Claude makes a new one each time |
| Agents that repair the layout | ✅ work behind a guard: only layout commands may change, or their work is put back | ➖ no guard |
| Look of the pages | ➖ equal | ➖ equal |
| Reference list without a `.bib` file | ❌ stays as it was printed | ✅ rebuilt it in the new style |
| References | ✅ checked online if you ask, suggestions in a separate file | ➖ you have to ask and check yourself |
| Cost | ❌ 16 % more, weighted by price | ✅ cheaper |
| Setup | ❌ install it, Python needed | ✅ nothing to install |
| Unusual paper styles | ❌ the scripts can stumble; the check lists what to repair | ✅ flexible |

**Which one is best for you?**

| You want | Take |
|---|---|
| a quick draft, or the lowest price | **Claude alone** |
| good-looking pages | either one |
| a paper with only a `.bbl` or a typed reference list, in the style of the new journal | **Claude alone** |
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

## How it works

<p align="center"><img src="assets/how-it-works.svg" alt="Understand, build, check, council and seal. Faults go back to the build step; nothing is delivered before the Seal says PASS" width="100%"></p>

Scripts do what must be exact. Agents judge only what a script cannot.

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

The animations are drawings of the steps, not recordings. The buttons in your version may look different.

## For developers

<details>
<summary><b>Run the scripts yourself</b></summary>
<br>

```bash
python scripts/morph.py short main.tex ieee-kit -o work --result result --class IEEEtran   # LaTeX to LaTeX in one step
python scripts/morph.py start my.docx template.pdf -o work   # lock and read the paper, read the template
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
| [`agents/`](agents) | briefs of the Token Manager, the Seal, the Layout Fixer, the Critic and the Reference Finder |
| [`references/`](references) | detailed guides, and the [council of reviewers](references/council.md) |
| [`engine/`](engine) | the second witness in Rust |
| [`tests/`](tests) | tests with invented papers |
| [`benchmark/`](benchmark/README.md) | the comparison with Claude alone: rules, scripts, all results |
| [`assets/art/`](assets/art) | draws the animations: `python assets/art/features.py`, and `guides.py`, `diagrams.py`, `logo.py` |

</details>

## Limits

- Tested on Windows with Word and MiKTeX. Not yet tested: converting papers in Codex, with LibreOffice, on macOS or on Linux.
- LaTeX papers with an unusual style can come out of the converter with faults. The check lists most of them, also under `NOT CHECKED`. Nothing is finished before that list is empty or explained.
- The IEEE reference style prints no arXiv numbers. If an entry has only that, the link is missing in the list.
- Wide equations are broken in LaTeX results only, not in Word files.
- **Always read the final PDF before you submit it.**

---

<p align="center">
  <img src="assets/logo.svg" alt="" width="44"><br>
  <b>PaperMorph</b> by Youssef A. Mehanna<br>
  <sub>New shape. Same words. Free to use under the <a href="LICENSE">MIT licence</a>.</sub>
</p>
