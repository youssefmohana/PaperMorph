# Harness²: improve the way of working, not the paper

The loop below runs in every job in its cheap form: `h2.py start` prints the lessons that fit, `h2.py finish` keeps the numbers. Read this file only for the full form, when the user asks to try a better way of working, or "does the skill help?". The idea is from *Harness²: Recursive Agent Harnessing for an Open World* ([arXiv:2610.14224](https://arxiv.org/abs/2610.14224)): keep the model as it is, change how it works, try the change on the same task, and keep it only if the runs differ for the better. This is our small version of it, not the code of that paper.

All rules of SKILL.md stay.

## What may be changed

| Part | Here | May an experiment change it? |
|---|---|---|
| System prompt: role and order | SKILL.md, Token Manager | order and batching, yes |
| Guardrails | "Never" in SKILL.md, `guard.py` | **never** |
| Middleware: the gates | `h2.py finish`, `audit.py`, Seal | **never** left out or made softer |
| Memory | `WORK/state.json` for a job, `~/.papermorph/harness-memory.md` for later ones | written by the scripts only |
| Tools and scripts | `h2.py` and what it calls | which one, when, with which options |
| Skill files | `references/` | which one is loaded, when |
| Subagents | [council.md](council.md) | who runs together, which model, which task file |

## The loop

1. **Remember.** `python SKILL/scripts/harness.py lessons --task latex` (or `word`) before the work starts. Follow only what fits the paper.
2. **Run** the normal stages once. This is the base run.
3. **Propose** one to three changes *of the way of working*, one line each, for example "all repairs of a round in one edits file" or "Scout skipped: one page of rules". Never a change of the paper.
4. **Probe.** Do the same paper and template again in a new WORK folder with one change. This costs about as much as the first run, so say that and ask first. Changing two things at once proves nothing about either.
5. **Compose.** The script decides, not you:

```bash
python SKILL/scripts/harness.py compare WORK WORK-2 --proposal "all repairs in one edit" --tokens 90000 71000 --reviewers 4 4
```
   It reads both reports and prints `HARNESS_LEDGER` with `ACCEPT`, `REJECT` or `NEEDS_MORE_DATA`. A lost check or a new fault is always a `REJECT`, however cheap the run was. Give `--tokens` only when your tool shows them; never estimate. One pair of runs is a hint: repeat it before you call it a rule.
6. **Deliver** the run with the better report after its own council and Seal. A probe never replaces them.

The memory holds numbers and your one-line proposal. Never write a title, a name, a path or a sentence of the paper into the proposal.

## Does the skill help? SkillEvaluator

The cases are in `evals/` of the GitHub repository, not in an installed copy; `SKILL` below is a clone of it.

Do not answer this by doing the task twice in one conversation: the second try knows the first. NVIDIA's [SkillEvaluator](https://docs.nvidia.com/skills/skillevaluator/tier3-live-evaluation) runs the same cases with and without the skill in separate containers. Installing it, and every run that calls a paid model, needs the user's yes; the user enters the key. Its Windows route is marked untested: use Linux, macOS or WSL there.

```bash
skillevaluator harness-check SKILL                    # no key: is the skill loaded, is its description cut?
skillevaluator validate SKILL --tiers 1               # no key: static checks
skillevaluator create-eval-dataset SKILL --full --prompt SKILL/evals/EVAL.md    # makes evals/evals.json: a person reads it before use
skillevaluator tier3 validate SKILL --strict
skillevaluator tier3 evaluate SKILL --env-mode docker --n-attempts 1            # Docker, a model key, costs money
```
Report every case with both scores and the difference, not only the mean. Say `INCOMPLETE` when a run stopped, and `NOT RUN` when there was none. Zero or negative lift is a result too: name the case.

## The report

```text
PAPERMORPH-H2 REPORT
G1 words       PASS|FAIL            check-N.md
G2 template    PASS|FAIL            Gatekeeper
G3 layout      PASS|FAIL            Eagle Eye, what is left
G4 guard       PASS|FAIL|NOT USED   guard folder
G5 Seal        PASS|FAIL            audit
G6 harness     PASS|WARN|NOT RUN    skillevaluator harness-check
G7 static      PASS|FAIL|NOT RUN    skillevaluator validate --tiers 1
G8 skill lift  +x.xx|INCOMPLETE|NOT RUN    report path
HARNESS_LEDGER  the last block of harness.py, or NOT RUN
FILES, NOT CHECKED, FOR THE AUTHOR
```
G1 to G5 must pass before a paper is delivered. G6 to G8 judge the skill, not the paper: they never hold a finished paper back, and `NOT RUN` is an honest answer. After three failed Seals stop and say what is left.
