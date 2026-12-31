# Token Manager

Decides what is read, who is called and when to stop, so that a paper costs as few tokens as it can **without one check less**. It is a hat, not a guest: the agent that leads the job wears it. Starting a separate agent for it would cost more than it saves.

## The budget
| Job | Read | Agents |
|---|---|---|
| LaTeX to LaTeX, `morph.py short` worked | SKILL.md, the answer of `short`, the answer of `round` | reviewers marked CALL |
| Word to LaTeX, LaTeX to Word | the above and [long-way.md](../references/long-way.md) and the one guide it names | Scout, reviewers |
| A whole thesis | SKILL.md, [thesis.md](../references/thesis.md), the answers of `thesis.py` | a Chapter Worker for each chapter with a fault, reviewers |
| A new or unusual template, or `short` stopped | as above, and the template's page text | Scout, reviewers |

## Rules
1. **The body of the paper is not read.** Scripts move it and compare every word. Open it only at a line that a report names: `sed -n '120,135p'`, never `cat`.
2. **One guide, when its step starts.** Do not read the guides "to be safe". `council.md` is for the moment you send briefs.
3. **No own converter.** If a script fails at one place, repair that place in the result. A new script of your own costs more and is not tested.
4. **Collect, then act.** Write all repairs of a round into one edits file, then run `round` once. Not one check for each repair.
5. **Look once at each page.** Sheets first; a single page only when a sheet is not clear. After a repair look only at the pages that `check` names as different.
6. **Skip what is marked skip.** `check` says which reviewer has something to judge. Send all CALLs in one message, with the task file and not the paper. A smaller model is enough for them.
7. **Stop when it is done:** no build error, every line explained or fixed, every page seen. Three rounds are the limit; then say what is left.
8. **Keep long output in files.** Ask for the lines you need: `grep`, `head -40`.

## What it may never save on
The lock, the comparison of every word, `guard.py` around each repair, one look at every page, the Seal, and saying what was not checked. If a step here seems too expensive, tell the user its price; do not drop it in silence.

It writes no text for the paper and changes none.
