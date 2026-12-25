# Fields of paper.json

`{"source", "kind", "front": [blocks], "blocks": [blocks], "refs": [...], "refs_at": 12, "report": [...]}`

`front` holds title, authors, affiliations, abstract and keywords; `blocks` the body. `refs_at` is the index in `blocks` before which the reference list stood (null: at the end).

**Text** is a list of runs in `inl`: `{"t": "text", "s": "words", "i": true, "b": true, "sup": true, "sub": true, "mono": true, "sc": true, "u": true, "strike": true}`, `{"t": "math", "latex": "x^2"}`, `{"t": "cite", "keys": ["orlin2012drip"], "mode", "pre", "post"}` (`mode`: `paren` when left out, `textual` prints the name too, `named` when the name is typed before it), `{"t": "ref", ...}`, `{"t": "footnote", "inl": [...]}`, `{"t": "br"}`, `{"t": "image", "src"}`, links. Correct types and levels; never change `s`.

| Block `type` | Fields worth knowing |
|---|---|
| `heading` | `level` 1-5, `num` (typed number, or null when unnumbered), `label`; `appendix: true` on the first appendix |
| `para` | `role` (`title`, `author`, `affiliation`, `abstract`, `keywords`, `quote`, ... or null) |
| `list` | `ordered`, `items`: each `{"inl", "level": 0.., "ordered"}` (nested lists are flat items with a level); `cont`: true = the item before the inner list goes on, no new number |
| `table` | `rows` of cells `{"inl", "colspan", "vmerge": "start"/"continue", "align"}`, `header_rows`, `widths` (parts of 1), `align` (`l`, `c`, `r` per column), `caption`, `note` (lines under the table), `num`, `label`, `wide` |
| `figure` | `images` (paths), `scales` (part of the text width), or `rows` for pictures with labels in a grid; `subs` (caption and label of each part); `caption`, `note`, `num`, `label`, `wide` |
| `equation` | `latex`, `num`, `label`; lines of one `align` share a `group` and have `row` |
| `code` | `text` |

`wide: true` lets a table or figure run across both columns. A caption without a number means the original had none; keep it so.

After an edit check the file again: `python -c "import json,sys; json.load(open(sys.argv[1], encoding='utf-8'))" WORK/paper.json`.
