"""Set-up of the Word file: open the template, or build styles from a measured PDF, and guess which style plays which role."""
import copy
import re
import zipfile
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt

# Best pattern first; the first one that matches a paragraph style of the template wins.
GUESSES = {
    'title': [r'^(paper ?title|article ?title|title)$', r'title$'], 'subtitle': [r'subtitle'], 'author': [r'^authors?$', r'^author'], 'abstract': [r'^abstract$', r'^abstract'],
    'keywords': [r'^key ?words?$|^index ?terms$', r'key ?words|index ?terms'], 'body': [r'^(body ?text|text body|main ?text|body|text|para|els-body-text|mdpi_3\.1_text|paragraph)$', r'^normal$'],
    'bullet': [r'^(bullet ?list|list bullet|bullets?)$', r'bullet'], 'number': [r'^(list number|numbered ?list)$', r'number(ed)? ?(list|item)'], 'quote': [r'^(block ?)?quote$', r'quot'],
    'code': [r'^(code|program ?code|listing)$', r'listing|preformatted|program'], 'caption_figure': [r'^fig(ure)?[ _-]?(caption|title|legend)$', r'figure.*caption', r'^caption$'],
    'caption_table': [r'^table[ _-]?(caption|title|head)$', r'table.*(caption|title)', r'^caption$'], 'table_text': [r'^table[ _-]?(copy|text|body|cell|contents?)$', r'table.*(body|text|copy)'],
    'table_head': [r'^table[ _-]?(col(umn)?[ _-]?)?(sub)?(head|header|heading)$'], 'table_note': [r'table[ _-]?foot ?note', r'table[ _-]?note'],
    'reference': [r'^(references?|bibliography|reference[ _-]?(item|text|list))$', r'reference|bibliograph'], 'reference_head': [r'^(references?|bibliography)[ _-]?(head|heading|title)$'],
    'equation': [r'^(equation|display ?equation|formula)$', r'equation']}


def open_template(path, workdir):
    """python-docx refuses .dotx files; give it a copy marked as a document."""
    path = Path(path)
    if path.suffix.lower() == '.docx':
        return docx.Document(str(path))
    if path.suffix.lower() not in ('.dotx', '.dotm', '.docm'):
        raise SystemExit(f'{path.name}: the template must be .docx or .dotx (open an old .dot/.doc in Word and save it as .docx)')
    copy_path = Path(workdir) / 'template.docx'
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(copy_path, 'w', zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item)
            if item.filename == '[Content_Types].xml':
                data = re.sub(rb'application/vnd\.(?:openxmlformats-officedocument\.wordprocessingml\.template|ms-word\.(?:template|document)\.macroEnabled(?:Template)?)\.main\+xml|application/vnd\.ms-word\.(?:template|document)\.macroEnabled(?:Template)?\.main\+xml',
                              b'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml', data)
            dst.writestr(item.filename, data)
    return docx.Document(str(copy_path))


def document_from_spec(spec):
    """A plain document whose styles copy the measurements in a template spec made from a PDF."""
    doc = docx.Document()
    sec, m = doc.sections[0], spec['margins_mm']
    sec.page_width, sec.page_height = Mm(spec['page_mm'][0]), Mm(spec['page_mm'][1])
    sec.left_margin, sec.right_margin, sec.top_margin, sec.bottom_margin = Mm(m['left']), Mm(m['right']), Mm(m['top']), Mm(m['bottom'])
    if spec['columns'] > 1:
        first = copy.deepcopy(sec._sectPr)
        cols = sec._sectPr.find(qn('w:cols'))
        cols.set(qn('w:num'), str(spec['columns']))
        cols.set(qn('w:space'), str(int(spec['column_gap_mm'] * 56.7)))
        doc.add_paragraph()._p.get_or_add_pPr().append(first)
    body = spec['body']
    size, small = body['size'], (spec.get('caption') or {}).get('size') or max(body['size'] - 1, 7)
    head = lambda k: {'bold': True, 'space_before': size, 'space_after': size * 0.4, 'align': 'left', **(spec.get(k) or {})}
    looks = {
        'Normal': {**body, 'first_indent': 0}, 'Body Text': {'first_indent': size, **body, 'align': body.get('align') or 'justify'},
        'Title': {'size': size * 1.8, 'align': 'center', 'space_after': size, **(spec.get('title') or {})}, 'Author': {'size': size + 1, 'align': 'center', **(spec.get('author') or {})},
        'Abstract': {'size': small, 'align': 'justify', 'space_after': size * 0.5, **(spec.get('abstract') or {})}, 'Keywords': {'size': small, 'align': 'justify', 'space_after': size * 0.5, **(spec.get('keywords') or spec.get('abstract') or {})},
        **{f'Heading {k}': head(f'h{k}') for k in range(1, 6)}, 'List Bullet': {'align': 'justify'}, 'List Number': {'align': 'justify'},
        'Caption': {'size': small, 'space_before': 4, 'space_after': size * 0.6, **(spec.get('caption') or {})}, 'Table Title': {'size': small, 'space_before': size * 0.6, 'space_after': 4, **(spec.get('table_caption') or spec.get('caption') or {})},
        'Table Text': {'size': small, 'align': 'left', **(spec.get('table_text') or {})}, 'Table Note': {'size': small, 'align': 'left', 'space_after': size * 0.6, **(spec.get('table_note') or {})},
        'Reference Item': {'size': small, 'space_after': 1, 'align': 'justify', **(spec.get('reference') or {})}}
    for name, own in looks.items():
        if name not in [s.name for s in doc.styles]:
            doc.styles.add_style(name, 1).base_style = doc.styles['Normal']
        set_style(doc.styles[name], own, body)
    entry = doc.styles['Reference Item'].paragraph_format
    entry.left_indent, entry.first_line_indent = Mm(7), Mm(-7)
    doc.styles['Table Title'].paragraph_format.keep_with_next = True
    return doc


def set_style(style, look, body):
    """Fields of a look: font size(pt) bold italic small_caps align(left|center|justify|right) space_before space_after first_indent leading (all pt)."""
    font, form = style.font, style.paragraph_format
    font.name, font.size = look.get('font') or body['font'], Pt(round(look.get('size') or body['size'], 1))
    font.bold, font.italic, font.small_caps = bool(look.get('bold')), bool(look.get('italic')), bool(look.get('small_caps'))
    font.color.rgb = docx.shared.RGBColor(0, 0, 0)
    fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for a in ('asciiTheme', 'hAnsiTheme', 'eastAsiaTheme', 'cstheme'):
        fonts.attrib.pop(qn('w:' + a), None)
    for a in ('ascii', 'hAnsi', 'cs'):
        fonts.set(qn('w:' + a), font.name)
    for tag in ('w:spacing', 'w:kern'):
        for node in style.element.rPr.findall(qn(tag)):
            style.element.rPr.remove(node)
    border = style.element.pPr.find(qn('w:pBdr')) if style.element.pPr is not None else None
    if border is not None:
        style.element.pPr.remove(border)
    if look.get('align'):
        form.alignment = {'center': WD_ALIGN_PARAGRAPH.CENTER, 'justify': WD_ALIGN_PARAGRAPH.JUSTIFY, 'left': WD_ALIGN_PARAGRAPH.LEFT, 'right': WD_ALIGN_PARAGRAPH.RIGHT}[look['align']]
    form.space_before, form.space_after = Pt(look.get('space_before') or 0), Pt(look.get('space_after') or 0)
    if 'first_indent' in look:
        form.first_line_indent = Pt(look['first_indent'] or 0)
    if look.get('leading') and style.name != 'Normal':
        form.line_spacing = Pt(look['leading'])
        form.line_spacing_rule = WD_LINE_SPACING.AT_LEAST  # an exact distance would cut equations and pictures
    else:
        form.line_spacing = 1.0


def guess_styles(doc):
    names = [s.name for s in doc.styles if s.type == 1]
    used = {}
    for p in doc.paragraphs:
        used[p.style.name] = used.get(p.style.name, 0) + bool(p.text.strip())
    out = {}
    for role, patterns in GUESSES.items():
        hits = [(not used.get(n), rank, -used.get(n, 0), n) for rank, part in enumerate(patterns) for n in names if re.search(part, n, re.I) or re.search(part, re.sub(r'^[A-Za-z\d.]{1,12}[_-]', '', n), re.I)]  # 'ZZ_Title' is a title too
        out[role] = min(hits)[3] if hits else None
    for k in range(1, 6):
        own = [n for n in names if re.fullmatch(rf'(?:.*[^a-z\d])?(?:head(?:ing)?|section|titre|h)[ _-]?{k}\b.*', n, re.I) and 'char' not in n.lower()]
        out[f'h{k}'] = min(own, key=lambda n: (not used.get(n), not re.fullmatch(rf'heading {k}', n, re.I)), default=None)
    family = re.sub(r'1$', '', out['h1'] or '')
    for k in range(2, 6):  # keep one family: heading1 goes with heading2, not with Word's own Heading 2
        out[f'h{k}'] = f'{family}{k}' if f'{family}{k}' in names else out[f'h{k}']
    out['body'] = out['body'] or 'Normal'
    return out


def sample_labels(doc):
    """How the template's sample text writes the words Abstract and Keywords: 'Abstract—' in the line, or as a line of its own. Also whether the abstract stands before the first section break."""
    out, before_break = {}, True
    for p in doc.paragraphs:
        for role, words in (('abstract', r'abstract|summary'), ('keywords', r'key\s?words(?: and phrases)?|index terms')):
            m = re.match(rf'\s*(?:{words})\s*(?:[-—–:.]+\s*|$)', p.text, re.I)
            if m and role not in out:
                out[role] = {'text': m[0].strip(), 'own_line': m.end() >= len(p.text.rstrip()), 'style': p.style.name}
                if role == 'abstract':
                    out['abstract_in_front'] = before_break
        before_break = before_break and p._p.find(f"{qn('w:pPr')}/{qn('w:sectPr')}") is None
    return out


def new_numbering(doc, style_name, start=1):
    """Id of a fresh numbering 1. (a) (i): each list needs its own, because lists of one numbering count on through the paper."""
    style = doc.styles[style_name]
    while style.element.pPr is None or style.element.pPr.numPr is None:
        style = style.base_style
    root, own = doc.part.numbering_part.element, style.element.pPr.numPr.numId
    old = next((n for n in root.num_lst if own is not None and n.numId == own.val), None)
    source = next((x for x in root.findall(qn('w:abstractNum')) if old is not None and x.get(qn('w:abstractNumId')) == str(old.abstractNumId.val)), None)
    first = source.find(qn('w:lvl')) if source is not None else None
    fresh = OxmlElement('w:abstractNum')
    number = max([int(x.get(qn('w:abstractNumId'))) for x in root.findall(qn('w:abstractNum'))], default=0) + 1
    fresh.set(qn('w:abstractNumId'), str(number))
    kind = OxmlElement('w:multiLevelType')
    kind.set(qn('w:val'), 'multilevel')
    fresh.append(kind)
    for level in range(9):
        if level == 0 and first is not None:
            lvl = copy.deepcopy(first)
            for link in lvl.findall(qn('w:pStyle')):  # the style stays with the numbering of the template
                lvl.remove(link)
        else:
            lvl = OxmlElement('w:lvl')
            lvl.set(qn('w:ilvl'), str(level))
            for tag, value in (('start', '1'), ('numFmt', ('decimal', 'lowerLetter', 'lowerRoman')[level % 3]), ('lvlText', f'%{level + 1}.' if level % 3 == 0 else f'(%{level + 1})'), ('lvlJc', 'left')):
                node = OxmlElement('w:' + tag)
                node.set(qn('w:val'), value)
                lvl.append(node)
        fresh.append(lvl)
    last = root.findall(qn('w:abstractNum'))
    last[-1].addnext(fresh) if last else root.insert(0, fresh)
    made = root.add_num(number)
    if start > 1:
        made.add_lvlOverride(ilvl=0).add_startOverride(start)
    return made.numId
