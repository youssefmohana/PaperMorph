# Claude, Codex and other tools

The skill is the same folder everywhere; only the place and the way to start agents differ.

| | Claude Code | Codex |
|---|---|---|
| Folder (one user) | `~/.claude/skills/papermorph/` | `~/.agents/skills/papermorph/` |
| Folder (one project) | `.claude/skills/...` | `.agents/skills/...` |
| Start by name | `/papermorph` | `$papermorph` |
| Agents | the Agent tool; several calls in one message run in parallel; type `general-purpose` for makers and reviewers | ask for subagents: one `worker` per maker task, one `explorer` or `default` per reviewer; wait for all, then collect |
| Looking at pages | Read tool on the `.png` files | the image viewing tool on the `.png` files |

- **The agent files** in `agents/` work as they are: paste the text below the header, with the paths, into the brief. In Claude Code you can also copy them (`writing-reviewer.md`, `change-auditor.md`, `reference-finder.md`) to `~/.claude/agents/` and start them by name.
- **Agents see nothing of the conversation.** Give full paths and the complete brief from council.md.
- **Collect before you go on.** Your turn is not over while a reviewer is still working. If an agent does not come back or answers without a verdict, do that role yourself.
- **Sandbox.** Codex may block the network or writing outside the project. Put the work folder inside the project, and if a link cannot be read, ask the user to save the template file there. Driving Microsoft Word from a sandbox can fail too; then the look of the `.docx` is unchecked unless LibreOffice works.
- **No agents at all** (or switched off): do the four reviews yourself one after another, writing each verdict down before starting the next, and say in the final answer that the council was one reader in four roles.
- **No image viewing:** use the numbers from `render.py` (too wide, too large, undefined) and say that nobody looked at the pages.
