"""Draw how-it-works.svg (the way of a paper) and council.svg (one round of the reviewers)."""
from kit import AGENT, DARK, FAINT, FILE, GREEN, INK, PURPLE, RED, SCRIPT, SOFT, Scene, line, rect, sheet, text, tick


def chip(x, y, w, title, note, kind, h=50):
    return rect(x, y, w, h, kind[0], 10, kind[1]) + text(x + w / 2, y + 21, title, 16, INK, 700, 'middle') + text(x + w / 2, y + 40, note, 13.5, SOFT, 400, 'middle')


def legend(x, y):
    out = ''
    for name, kind, step in (('script: exact, no tokens', SCRIPT, 200), ('agent: judges', AGENT, 130), ('file', FILE, 0)):
        out += rect(x, y - 12, 16, 16, kind[0], 4, kind[1]) + text(x + 23, y + 1, name, 14, SOFT)
        x += step
    return out


STAGES = [('Understand', [('Read and lock', 'text, tables, maths', SCRIPT), ('Scout', 'reads the template rules', AGENT), ('Librarian', 'only if parts are unclear', AGENT)]),
          ('Build', [('Convert', 'to LaTeX or Word', SCRIPT), ('Fit equations', 'break, never change', SCRIPT), ('Builder', 'for long papers', AGENT)]),
          ('Check', [('Every word', 'both ways', SCRIPT), ('Every part', 'citations, tables, links', SCRIPT), ('Every page', 'measured in the PDF', SCRIPT)]),
          ('Council', [('Eagle Eye', 'layout', AGENT), ('Gatekeeper', 'template rules', AGENT), ('Detail Hunter', 'tables, maths', AGENT), ('Word Guardian', 'open lines', AGENT)]),
          ('Seal', [('Audit', 'is the text the same?', SCRIPT), ('Seal', 'a fresh agent says PASS or FAIL', AGENT)])]


def pipeline():
    s = Scene('how-it-works.svg', 900, 790, 12, 'How PaperMorph works: understand, build, check, council and seal. Faults go back to the build step; nothing is delivered before the Seal says PASS.')
    s.add(text(36, 46, 'The way of your paper', 25, INK, 800), legend(440, 45))
    s.add(chip(170, 72, 250, 'Your paper', 'Word or LaTeX', FILE), chip(480, 72, 250, 'Your template', 'link, PDF, zip, .cls or Word file', FILE))
    top, step, tall = 156, 108, 84
    for k, (name, chips) in enumerate(STAGES):
        y, start = top + k * step, 1.2 + 1.7 * k
        s.add(line(f'M450 {y - 24 if k else 126}V{y - 4}', FAINT, 4), rect(70, y, 794, tall, 'white', 16, FAINT))
        s.add(s.pulse(rect(70, y, 794, tall, 'none', 16, PURPLE, 'style="stroke-width:3"'), start, start + 1.6))
        s.add(f'<circle cx="100" cy="{y + 28}" r="15" fill="{PURPLE}"/>', text(100, y + 33.5, str(k + 1), 16, 'white', 700, 'middle'), text(88, y + 66, name, 16, INK, 700))
        w = (660 - 10 * (len(chips) - 1)) / len(chips)
        s.add(*(chip(192 + n * (w + 10), y + 17, w, *c) for n, c in enumerate(chips)))
        s.add(s.show(tick(864, y, 13), start + 1.4, dy=0))
    s.add(line(f'M70 {top + 3 * step + 42}H48a14 14 0 0 1-14-14V{top + step + 56}a14 14 0 0 1 14-14H62', RED, 2.6, 'stroke-dasharray="7 6"'), line(f'M56 {top + step + 35}l8 7-8 7', RED, 2.6))
    s.add(f'<text transform="translate(24 {top + 2 * step + 42}) rotate(-90)" font-size="14" font-weight="600" fill="{RED}" text-anchor="middle">faults go back</text>')
    y = top + 5 * step
    s.add(line(f'M450 {y - 24}V{y - 4}', FAINT, 4), rect(250, y, 400, 62, 'url(#g)', 16), text(450, y + 27, 'Your paper, in the new template', 18, 'white', 700, 'middle'), text(450, y + 48, 'with its PDF and a list of what was checked', 14.5, '#e6e1ff', 400, 'middle'))
    ball = f'<circle cx="450" cy="{y - 14}" r="7" fill="{PURPLE}"/>'
    stops = [(.3, 0, 140 - y + 14)] + [m for k in range(5) for m in ((1.2 + 1.7 * k, 0, (k - 5) * step), (2.7 + 1.7 * k, 0, (k - 5) * step))] + [(9.7, 0, 0), (12, 0, 0)]
    s.add(s.show(s.move(ball, *stops), .2, 10.2, dy=0))
    s.save()


REVIEWERS = [('Eagle Eye', 'layout', 'layout.md'), ('Gatekeeper', 'template rules', 'format.md'), ('Detail Hunter', 'tables, maths', 'tables.md'), ('Word Guardian', 'open lines', 'text.md')]


def council():
    s = Scene('council.svg', 900, 500, 10, 'One round of the council: the check writes one small task file for each reviewer; they judge at the same time; faults are fixed and checked again; when all is clear the Seal is called.')
    s.add(text(36, 46, 'One round of the council', 25, INK, 800), legend(440, 45))
    s.add(rect(200, 74, 500, 56, SCRIPT[0], 12, SCRIPT[1]), text(450, 98, 'Check by script', 17, INK, 700, 'middle'), text(450, 118, 'writes a small task file for each reviewer, not the whole paper', 14, SOFT, 400, 'middle'))
    for k, (name, job, packet) in enumerate(REVIEWERS):
        x = 92 + k * 184
        s.add(line(f'M{x + 82} 134V230', FAINT, 3), line(f'M{x + 82} 312V348', FAINT, 3))
        s.add(rect(x, 234, 164, 76, *(AGENT[0], 14, AGENT[1])), text(x + 82, 265, name, 18, INK, 700, 'middle'), text(x + 82, 289, job, 15, SOFT, 400, 'middle'))
        doc = sheet(x + 26, 152, 112, 46, text(50, 29, packet, 14.5, INK, 600, 'middle'), FILE[0])
        s.add(s.show(s.move(doc, (1 + .15 * k, 0, -40), (2 + .15 * k, 0, 0)), 1 + .15 * k, dy=0))
        s.add(s.pulse(rect(x - 3, 231, 170, 82, 'none', 16, PURPLE, 'style="stroke-width:3.5"'), 2.6, 4.8))
        s.add(s.show(tick(x + 164, 234, 13), 4.6 + .25 * k, dy=0))
    s.add(rect(92, 352, 716, 52, 'white', 12, FAINT), text(450, 384, 'The chair checks every finding, and fixes the true ones together', 17, INK, 600, 'middle'))
    s.add(line('M92 378H62a14 14 0 0 1-14-14V116a14 14 0 0 1 14-14H190', RED, 2.6, 'stroke-dasharray="7 6"'), line('M184 95l8 7-8 7', RED, 2.6), text(60, 92, 'fixed: check again', 14.5, RED, 600))
    s.add(line('M450 406V432', FAINT, 3), rect(290, 434, 320, 44, 'url(#g)', 12), text(450, 462, 'All clear: the Seal audits it', 17, 'white', 700, 'middle'))
    s.add(s.pulse(rect(287, 431, 326, 50, 'none', 14, GREEN, 'style="stroke-width:4"'), 7.2, 9.2))
    s.save()


if __name__ == '__main__':
    pipeline()
    council()
