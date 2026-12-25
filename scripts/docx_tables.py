"""Tables of the Word writer: grid, merged cells, column widths and rules."""
import re

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Emu, Pt

from common import plain, printed


class TableWriter:
    """Part of DocxWriter; uses its styles, add_inline, cite and text_width."""

    def grid(self, b, rules=True):
        rows = b['rows']
        ncols = max((sum(c.get('colspan', 1) for c in r) for r in rows), default=1)
        t = self.doc.add_table(rows=len(rows), cols=ncols)
        t.alignment, t.autofit = docx.enum.table.WD_TABLE_ALIGNMENT.CENTER, False
        widths = self.widths(b, ncols)
        for i, row in enumerate(rows):
            col = 0
            for c in row:
                span = c.get('colspan', 1)
                cell = t.cell(i, col)
                if span > 1:
                    cell = cell.merge(t.cell(i, min(col + span, ncols) - 1))
                if c.get('vmerge') == 'start':
                    last = next((k for k in range(i + 1, len(rows)) if not self.continues(rows[k], col)), len(rows)) - 1
                    cell = cell.merge(t.cell(last, col + span - 1))
                self.cell_width = sum(widths[col:col + span])
                if c.get('vmerge') != 'continue' or plain(c['inl']).strip():
                    self.fill(cell, c['inl'], i < b.get('header_rows', 1))
                col += span
        for i, row in enumerate(t.rows):
            k = 0
            row._tr.get_or_add_trPr().insert(0, OxmlElement('w:cantSplit'))
            for tc in row._tr.findall(qn('w:tc')):
                cell = docx.table._Cell(tc, t)
                cell.width = Emu(sum(widths[k:k + tc.grid_span]))
                for p in cell.paragraphs:
                    side = 'c' if tc.grid_span > 1 else ''.join((b.get('align') or [])[k:k + 1])
                    if side in ('c', 'r'):
                        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if side == 'c' else WD_ALIGN_PARAGRAPH.RIGHT
                    if i < len(rows) - 1 and len(rows) <= 15:
                        p.paragraph_format.keep_with_next = True  # a short table stays on one page
                k += tc.grid_span
        for k, col in enumerate(t.columns):
            col.width = Emu(widths[k])
        self.cell_width = None
        if rules:
            self.rules(t, b.get('header_rows', 1))

    def spacer(self):
        p = self.paragraph('body')
        p.paragraph_format.space_before = p.paragraph_format.space_after = 0
        p.paragraph_format.line_spacing = Pt(6)

    @staticmethod
    def continues(row, at):
        col = 0
        for c in row:
            if col == at:
                return c.get('vmerge') == 'continue'
            col += c.get('colspan', 1)
        return False

    def widths(self, b, ncols):
        """Column widths from the source, else in proportion to the amount of text."""
        shares = b.get('widths') if len(b.get('widths') or []) == ncols and all(b['widths']) else None
        if not shares:
            least = self.smallest_widths(b, ncols)
            natural = [int(Pt(4.6 * max((len(x) for x in col), default=1) + 14)) for col in self.column_texts(b, ncols)]
            if sum(natural) <= self.text_width():
                return natural
            spare = max(self.text_width() - sum(least), 0)
            load = [sum(min(len(t), 90) for t in col) + 1 for col in self.column_texts(b, ncols)]
            shares = [w + spare * x / sum(load) for w, x in zip(least, load)]
        return [int(self.text_width() * s / sum(shares)) for s in shares]

    def column_texts(self, b, ncols):
        out = [[] for _ in range(ncols)]
        for r in b['rows']:
            col = 0
            for c in r:
                if c.get('colspan', 1) == 1 and col < ncols:
                    out[col].append(''.join(self.cite(x) if x['t'] == 'cite' else printed([x]) for x in c['inl']))
                col += c.get('colspan', 1)
        return out

    def smallest_widths(self, b, ncols):
        """Width of the longest word of each column at about 8 pt, plus the cell margins."""
        return [int(Pt(4.6 * min(max((len(w) for t in col for w in re.split(r'[\s/–-]', t)), default=1), 18) + 12)) for col in self.column_texts(b, ncols)]

    def fill(self, cell, inl, head):
        p = cell.paragraphs[0]
        role = 'table_head' if head and self.styles.get('table_head') else 'table_text'
        if self.styles.get(role):
            p.style = self.doc.styles[self.styles[role]]
        else:
            p.paragraph_format.first_line_indent, p.paragraph_format.space_after = 0, 0
            p.paragraph_format.line_spacing, p.alignment = 1.0, WD_ALIGN_PARAGRAPH.LEFT
        self.add_inline(p, inl)
        if not self.styles.get(role):
            for r in p.runs:
                r.font.size = Pt(8)

    @staticmethod
    def rules(t, head_rows):
        """Rules above, under the heading and below, as journals use; no vertical lines."""
        def edge(cell, side):
            pr = cell._tc.get_or_add_tcPr()
            box = pr.find(qn('w:tcBorders'))
            if box is None:
                box = OxmlElement('w:tcBorders')
                before = [pr.find(qn('w:' + x)) for x in ('shd', 'noWrap', 'tcMar', 'textDirection', 'tcFitText', 'vAlign', 'hideMark')]
                spot = next((x for x in before if x is not None), None)
                spot.addprevious(box) if spot is not None else pr.append(box)
            line = OxmlElement('w:' + side)
            for k, v in (('val', 'single'), ('sz', '6'), ('space', '0'), ('color', 'auto')):
                line.set(qn('w:' + k), v)
            box.insert(0, line) if side == 'top' else box.append(line)
        for c in dict.fromkeys(t.rows[0].cells):
            edge(c, 'top')
        for row in t.rows[:head_rows - 1]:  # a line under a heading that spans several columns
            for tc in row._tr.findall(qn('w:tc')):
                if tc.grid_span > 1:
                    edge(docx.table._Cell(tc, t), 'bottom')
        for tc in t.rows[min(head_rows, len(t.rows)) - 1]._tr.findall(qn('w:tc')):
            edge(docx.table._Cell(tc, t), 'bottom')
        for c in dict.fromkeys(t.rows[-1].cells):
            if len(t.rows) > head_rows:
                edge(c, 'bottom')
        for tr in t.rows[:head_rows]:
            node = OxmlElement('w:tblHeader')
            tr._tr.get_or_add_trPr().append(node)
