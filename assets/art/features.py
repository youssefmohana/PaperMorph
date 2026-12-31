"""Draw one short animation for each feature. Two stand side by side in the README, so the letters are large."""
from kit import AGENT, AMBER, FAINT, FILE, GREEN, INK, PINK, PURPLE, RED, SCRIPT, SOFT, Scene, bar, cross, line, rect, sheet, text, tick

WIDTH, HEIGHT = 560, 400


def scene(name, seconds, title, note, label):
    s = Scene(f'feature-{name}.svg', WIDTH, HEIGHT, seconds, f'{title}: {label}')
    s.add(text(30, 46, title, 27, INK, 800), text(30, 74, note, 18, SOFT))
    return s


def pill(x, y, w, s, kind=('white', FAINT), size=18, h=38, fill=INK):
    return rect(x, y, w, h, kind[0], h / 2, kind[1]) + text(x + w / 2, y + h / 2 + size * .35, s, size, fill, 600, 'middle')


def frame(x, y, w, h, colour=PURPLE, r=10, width=3):
    return rect(x, y, w, h, 'none', r, more=f'stroke="{colour}" stroke-width="{width}"')


def words():
    s = scene('words', 9, 'Same words', 'Every line is compared, in both directions', 'each line of the old page is found again on the new page')
    colours, lines = (AMBER, PURPLE, GREEN, PINK), (0, 1, 1, 1, 2, 2, 3, 3, 3)
    places = [(22, 26, 90)] + [(22 + 70 * (n > 3), 66 + 34 * (n % 4), 60) for n in range(8)]
    s.add(sheet(52, 96, 176, 214, ''.join(bar(22, 60 + 36 * k, 132, c, 13) for k, c in enumerate(colours))))
    s.add(sheet(332, 96, 176, 214, ''.join(bar(x, y, w, colours[c], 13) for (x, y, w), c in zip(places, lines))))
    for k in range(4):
        start = .8 + 1.4 * k
        boxes = frame(66, 148 + 36 * k, 148, 29) + ''.join(frame(332 + x - 6, 96 + y - 7, w + 12, 27) for (x, y, w), c in zip(places, lines) if c == k)
        s.add(s.pulse(boxes, start, start + 1.1), s.show(tick(280, 162 + 36 * k, 13), start + .7, dy=0))
    s.add(s.show(pill(105, 336, 350, 'nothing added, lost or changed', SCRIPT), 6.6))
    s.save()


def template():
    s = scene('template', 10, 'Any template, both ways', 'Word or LaTeX in, Word or LaTeX out', 'a Word paper becomes LaTeX, and a LaTeX paper becomes Word')
    ends = {'.docx': 128, '.tex': 206}
    for x, head in ((40, 'your paper'), (400, 'you get')):
        s.add(text(x + 60, 112, head, 17, SOFT, 600, 'middle'), *(pill(x, y, 120, name, size=20, h=48) for name, y in ends.items()))
    s.add(rect(228, 134, 104, 104, 'url(#g)', 24), sheet(255, 154, 50, 64, bar(8, 12, 22, AMBER, 5) + ''.join(bar(x, 24 + 9 * k, 15, PURPLE, 4) for x in (8, 27) for k in range(4))))
    page = lambda c: sheet(265, 167, 30, 38, ''.join(bar(6, 10 + 7 * k, 18, c, 3.5) for k in range(4)))
    for name, start in (('.docx', .6), ('.tex', 5.2)):
        other = '.tex' if name == '.docx' else '.docx'
        s.add(line(f'M164 {ends[name] + 24}H222', FAINT, 3), line(f'M338 {ends[name] + 24}H396', FAINT, 3))
        s.add(s.pulse(s.move(page(AMBER), (start, -110, ends[name] - 162), (start + 1.3, 0, 0)), start, start + 1.4))
        s.add(s.pulse(s.move(page(GREEN), (start + 2, 0, 0), (start + 3.3, 110, ends[other] - 162)), start + 1.9, start + 3.8))
        s.add(s.pulse(frame(40, ends[name], 120, 48, AMBER, 24, 4), start, start + 4), s.pulse(frame(400, ends[other], 120, 48, GREEN, 24, 4), start + 3, start + 4.2))
    s.add(text(280, 300, 'the template can be', 17, SOFT, 600, 'middle'))
    x = 26
    for k, (name, w) in enumerate((('a link', 84), ('a PDF', 84), ('.zip', 72), ('.cls', 72), ('a Word file', 140))):
        s.add(pill(x, 322, w, name, FILE), *(s.pulse(frame(x, 322, w, 38, FILE[1], 19, 3.5), t + .5 * k, t + .6 + .5 * k) for t in (1.6, 6.2)))
        x += w + 14
    s.save()


def equation():
    s = scene('equation', 8, 'Wide equations fit', 'Broken at = and +, no sign is changed', 'an equation that is wider than the column is broken into two lines')
    maths = lambda x, y, t, w: text(x, y, t, 25, INK, more=f'''font-family="Cambria Math,Cambria,'Times New Roman',serif" textLength="{w}" lengthAdjust="spacingAndGlyphs"''')
    s.add(rect(60, 98, 300, 226, 'white', 6, FAINT), *(bar(78, 116 + 19 * k, w, '#dcd8f0', 9) for k, w in enumerate((264, 264, 190))), *(bar(78, 270 + 19 * k, w, '#dcd8f0', 9) for k, w in enumerate((264, 220))))
    s.add(line('M360 92V330', PURPLE, 2, 'stroke-dasharray="5 6"'), text(360, 350, 'edge of the column', 16, PURPLE, 600, 'middle'))
    s.add(s.pulse(rect(361, 178, 150, 46, '#fbdfe4', 4), .2, 3), s.pulse(text(436, 170, 'too wide', 18, RED, 700, 'middle'), .8, 3))
    s.add(maths(82, 208, 'L(θ) = Σ log p(y | x)', 236), s.move(maths(142, 248, '+ λ‖θ‖² + μ R(θ)', 176), (2.6, 184, -40), (3.8, 0, 0), (7.4, 0, 0), (8, 184, -40)))
    s.add(s.show(pill(392, 206, 136, 'it fits', SCRIPT, 20, 44), 4.2), s.show(tick(392, 206, 13), 4.4, dy=0))
    s.save()


def look():
    s = scene('look', 9, 'Four reviewers look at it', 'They work at the same time', 'a picture that covers text is found and moved, then all four reviewers agree')
    s.add(sheet(44, 96, 206, 272, bar(24, 26, 120, AMBER, 12) + ''.join(bar(24, 56 + 18 * k, 158, '#cfc8ee', 8) for k in range(6))))
    picture = rect(68, 268, 158, 78, SCRIPT[0], 6, GREEN) + line('M82 332l32-34 24 20 28-32 46 46', GREEN, 3)
    s.add(s.move(picture, (0, 0, -52), (3.4, 0, -52), (4.4, 0, 0), (8.5, 0, 0), (9, 0, -52)))
    s.add(s.pulse(frame(60, 210, 174, 48, RED, 8, 4) + cross(234, 210, 14), 1.8, 3.6))
    glass = '<circle cx="110" cy="150" r="30" fill="#ffffff" fill-opacity=".35" stroke="#4a3da8" stroke-width="6"/>' + line('M132 172l24 24', '#4a3da8', 9)
    s.add(s.pulse(s.move(glass, (.3, -20, -20), (1.7, 40, 84), (3.2, 40, 84), (4.6, 40, 150), (5.6, -20, 60)), .3, 5.8))
    for k, (name, job) in enumerate((('Eagle Eye', 'layout'), ('Gatekeeper', 'template rules'), ('Detail Hunter', 'tables, maths'), ('Word Guardian', 'words'))):
        y = 98 + 69 * k
        s.add(rect(290, y, 234, 58, AGENT[0], 14, AGENT[1]), text(308, y + 25, name, 19, INK, 700), text(308, y + 47, job, 16, SOFT), s.show(tick(496, y + 29, 14), 5.6 + .4 * k, dy=0))
    s.save()


def references():
    s = scene('references', 10, 'References checked', 'Only if you ask, and only after your yes', 'wrong references are marked and related papers are written into a separate file')
    for k, (w, note) in enumerate(((150, None), (120, 'wrong year'), (168, None), (136, 'DOI of another paper'))):
        y, start = 98 + 56 * k, 1 + .9 * k
        s.add(rect(30, y, 300, 46, 'white', 10, FAINT), text(46, y + 29, f'[{k + 1}]', 17, SOFT, 600), bar(84, y + 11, w, '#cfc8ee', 8))
        s.add(s.show(text(84, y + 38, note, 16, RED, 700), start + .5, dy=0) if note else bar(84, y + 27, w * .6, '#e4e0f6', 8), s.show((cross if note else tick)(306, y + 23, 13), start + .4, dy=0))
        s.add(s.pulse(frame(27, y - 3, 306, 52, r=12), start, start + .8))
    papers = ''.join(line(f'M{376} {182 + 44 * k}h16m-8-8v16', GREEN, 3.6) + bar(404, 172 + 44 * k, w, '#d9bd84', 8) + bar(404, 186 + 44 * k, w * .7, '#ecd9b0', 8) for k, w in enumerate((104, 84, 110)))
    s.add(s.show(rect(354, 98, 180, 214, FILE[0], 12, FILE[1]) + text(444, 126, 'suggested-', 17, INK, 700, 'middle') + text(444, 147, 'references.md', 17, INK, 700, 'middle') + papers, 5.2, dx=30, dy=0))
    s.add(s.show(pill(130, 340, 300, 'your paper stays as it is', SCRIPT), 6.6))
    s.save()


def tokens():
    s = scene('tokens', 9, 'Scripts first', 'Scripts do the exact work, agents judge', 'scripts read, convert, compare and measure; each agent reads one small file')
    s.add(rect(30, 98, 226, 236, SCRIPT[0], 16, SCRIPT[1]), text(143, 130, 'Scripts', 21, INK, 700, 'middle'))
    for k, job in enumerate(('read', 'convert', 'compare', 'measure')):
        y = 152 + 43 * k
        s.add(rect(50, y, 186, 34, 'white', 9), text(66, y + 23, job, 18, INK, 600), s.show(tick(216, y + 17, 11), .8 + .6 * k, dy=0))
    s.add(text(143, 366, 'no tokens', 19, GREEN, 700, 'middle'), text(430, 366, 'one small file each', 19, PURPLE, 700, 'middle'))
    for k, name in enumerate(('Eagle Eye', 'Gatekeeper', 'Hunter', 'Guardian')):
        y, start = 98 + 62 * k, 3.4 + .3 * k
        page = sheet(328, y + 3, 36, 42, ''.join(bar(7, 14 + 8 * n, 21, FILE[1], 3.5) for n in range(3)), FILE[0])
        s.add(rect(388, y, 142, 50, AGENT[0], 14, AGENT[1]), text(459, y + 31, name, 18, INK, 700, 'middle'))
        s.add(s.show(s.move(page, (start, -90, 93 - 62 * k), (start + 1, 0, 0)), start, dy=0), s.show(tick(530, y, 11), 5.4 + .3 * k, dy=0))
    s.save()


def thesis():
    s = scene('thesis', 10, 'A whole thesis', 'Word file and university template in, book out', 'a thesis gets the template of the university, and a marked copy shows the sections that need an update')
    lines = lambda c, w=74: ''.join(bar(14, 26 + 17 * k, w - 14 * (k % 3 == 2), c, 7) for k in range(6))
    s.add(sheet(34, 112, 104, 140, lines(AMBER)), text(86, 280, 'thesis.docx', 17, SOFT, 600, 'middle'))
    s.add(rect(184, 140, 84, 84, 'url(#g)', 20), sheet(206, 156, 40, 52, ''.join(bar(8, 14 + 9 * k, 24, PURPLE, 4) for k in range(4))), text(226, 280, 'template', 17, SOFT, 600, 'middle'))
    s.add(line('M144 182H178', FAINT, 3), line('M274 182H302', FAINT, 3))
    for x, name, colour in ((310, 'the book', GREEN), (426, 'your review copy', GREEN)):
        s.add(s.show(sheet(x, 112, 104, 140, lines(colour)) + text(x + 52, 280, name, 17 if x < 400 else 16, SOFT, 600, 'middle'), 1.4 if x < 400 else 2.6))
    for k, (colour, w) in enumerate((('#ff9696', 74), ('#ffe15a', 74), ('#96d7ff', 60))):
        s.add(s.show(f'<g opacity=".7">{rect(436, 133 + 34 * k, w + 8, 15, colour, 3)}</g>', 3.6 + .7 * k, dy=0))
    x = 30
    for name, colour, w in (('missing', '#ff9696', 128), ('will be asked', '#ffe15a', 176), ('look once', '#96d7ff', 142)):
        s.add(rect(x, 312, w, 38, 'white', 19, FAINT), f'<circle cx="{x + 21}" cy="331" r="8" fill="{colour}"/>', text(x + 37, 337, name, 17, INK, 600))
        x += w + 12
    s.add(text(280, 380, 'marks only: the words stay yours', 17, GREEN, 700, 'middle'))
    s.save()


def repair():
    s = scene('repair', 10, 'Hard papers get two agents', 'Every proposal has to pass a script', 'an agent proposes a repair, a script proves it word by word, and refuses it when a word differs')
    for k, (name, job, sample) in enumerate((('Reference Builder', 'a typed reference list', 'Roe, Sea J. 3, 7 (2015)'), ('Style Medic', 'commands of an old style', r'\floatconts is unknown'))):
        y = 98 + 104 * k
        s.add(rect(30, y, 214, 86, AGENT[0], 14, AGENT[1]), text(46, y + 28, name, 19, INK, 700), text(46, y + 50, job, 15, SOFT), text(46, y + 72, sample, 14, PURPLE, 600))
        s.add(line(f'M250 {y + 43}H296', FAINT, 3), line(f'M426 {y + 43}H462', FAINT, 3))
        s.add(s.pulse(s.move(sheet(252, y + 24, 30, 38, ''.join(bar(6, 10 + 7 * n, 18, PURPLE, 3.5) for n in range(3))), (.8 + k, 0, 0), (1.8 + k, 60, 0)), .7 + k, 2 + k))
        s.add(s.show(sheet(470, y + 12, 50, 62, ''.join(bar(9, 16 + 11 * n, 31, GREEN, 5) for n in range(4))) + tick(520, y + 14, 13), 6.4 + .5 * k, dy=0))
    s.add(rect(304, 98, 118, 190, SCRIPT[0], 16, SCRIPT[1]), text(363, 180, 'same', 20, INK, 700, 'middle'), text(363, 206, 'words?', 20, INK, 700, 'middle'))
    s.add(s.pulse(frame(304, 98, 118, 190, RED, 16, 4) + cross(422, 98, 15), 3, 4.8), s.pulse(frame(304, 98, 118, 190, GREEN, 16, 4), 5.6, 9))
    s.add(s.pulse(text(280, 348, 'one word differs: refused, nothing changed', 18, RED, 700, 'middle'), 3, 4.9), s.show(pill(110, 324, 340, 'all words found: taken', SCRIPT), 5.8, dy=0))
    s.save()


if __name__ == '__main__':
    for draw in (words, template, equation, look, references, tokens, thesis, repair):
        draw()
