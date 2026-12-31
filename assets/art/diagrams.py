"""Draw how-it-works.svg (the way of a paper), council.svg (one round of the reviewers) and benchmark.svg (from the result files)."""
import json

from kit import AGENT, AMBER, ASSETS, FAINT, FILE, GREEN, INK, PURPLE, RED, SCRIPT, SOFT, Scene, group, line, rect, sheet, text, tick


def chip(x, y, w, title, note, kind, h=50):
    return rect(x, y, w, h, kind[0], 10, kind[1]) + text(x + w / 2, y + 21, title, 16, INK, 700, 'middle') + text(x + w / 2, y + 40, note, 13.5, SOFT, 400, 'middle')


def legend(x, y):
    out = ''
    for name, kind, step in (('script: exact, no tokens', SCRIPT, 200), ('agent: judges', AGENT, 130), ('file', FILE, 0)):
        out += rect(x, y - 12, 16, 16, kind[0], 4, kind[1]) + text(x + 23, y + 1, name, 14, SOFT)
        x += step
    return out


STAGES = [('Start', [('Lock', 'every word is stored', SCRIPT), ('Convert', 'into the new template', SCRIPT), ('Show', 'what needs a hand', SCRIPT)]),
          ('Repair', [('Fixers', 'propose layout edits', AGENT), ('Guard', 'a word changed? undone', SCRIPT), ('Build, compare', 'every word, every part', SCRIPT)]),
          ('Judge', [('Eagle Eye', 'layout', AGENT), ('Gatekeeper', 'template rules', AGENT), ('Detail Hunter', 'tables, maths', AGENT), ('Word Guardian', 'open lines', AGENT)]),
          ('Finish', [('Seal', 'a fresh agent audits it', AGENT), ('Five gates', 'all open, or NOT DELIVERED', SCRIPT)])]
GATES = ('Same text', 'Template', 'Layout', 'Guard', 'Seal')


def gate(s, x, y, w, name, start):
    """A gate that is shut until `start`, then open."""
    shut = rect(x, y, w, 46, '#fdecef', 10, RED) + text(x + w / 2, y + 29, name, 16, RED, 600, 'middle')
    opened = rect(x, y, w, 46, SCRIPT[0], 10, GREEN) + text(x + w / 2, y + 29, name, 16, INK, 700, 'middle') + tick(x + w, y, 11)
    return shut + s.show(opened, start, dy=0)


def pipeline():
    s = Scene('how-it-works.svg', 900, 760, 12, 'How PaperMorph works: start, repair, judge and finish, led by one script. Faults go back to the repair step. The paper is delivered when five gates are open: same text, template, layout, guard and Seal.')
    s.add(text(36, 46, 'Four steps, five gates', 25, INK, 800), legend(440, 45))
    s.add(chip(170, 72, 250, 'Your paper', 'Word or LaTeX', FILE), chip(480, 72, 250, 'Your template', 'link, PDF, zip, .cls or Word file', FILE))
    top, step, tall = 156, 108, 84
    for k, (name, chips) in enumerate(STAGES):
        y, start = top + k * step, 1 + 1.6 * k
        s.add(line(f'M450 {y - 24 if k else 126}V{y - 4}', FAINT, 4), rect(70, y, 794, tall, 'white', 16, FAINT))
        s.add(s.pulse(rect(70, y, 794, tall, 'none', 16, PURPLE, 'style="stroke-width:3"'), start, start + 1.5))
        s.add(f'<circle cx="100" cy="{y + 28}" r="15" fill="{PURPLE}"/>', text(100, y + 33.5, str(k + 1), 16, 'white', 700, 'middle'), text(88, y + 66, name, 17, INK, 700))
        w = (660 - 10 * (len(chips) - 1)) / len(chips)
        s.add(*(chip(192 + n * (w + 10), y + 17, w, *c) for n, c in enumerate(chips)))
    back, to = top + 2 * step + 42, top + step + 42
    s.add(line(f'M70 {back}H48a14 14 0 0 1-14-14V{to + 14}a14 14 0 0 1 14-14H62', RED, 2.6, 'stroke-dasharray="7 6"'), line(f'M56 {to - 7}l8 7-8 7', RED, 2.6))
    s.add(f'<text transform="translate(24 {(back + to) / 2}) rotate(-90)" font-size="14" font-weight="600" fill="{RED}" text-anchor="middle">faults go back</text>')
    y = top + 4 * step
    s.add(line(f'M450 {y - 24}V{y - 6}', FAINT, 4), *(gate(s, 70 + 162 * k, y, 146, name, 7.4 + .35 * k) for k, name in enumerate(GATES)))
    s.add(line(f'M450 {y + 52}V{y + 70}', FAINT, 4), rect(250, y + 76, 400, 62, 'url(#g)', 16), text(450, y + 103, 'Your paper, in the new template', 18, 'white', 700, 'middle'), text(450, y + 124, 'with its PDF and a list of what was checked', 14.5, '#e6e1ff', 400, 'middle'))
    s.add(s.pulse(rect(246, y + 72, 408, 70, 'none', 19, GREEN, 'style="stroke-width:4"'), 9.3, 11))
    s.save()


ROUNDS = [('pairs-round3', 'Round 3', 'older version, 10 new papers', 'Claude alone is cheaper'), ('pairs-round5', 'Round 5', 'new design, first try, 5 papers', 'PaperMorph lost'),
          ('pairs-round6', 'Round 6', 'new design, repaired, same 5', 'no difference shown')]
MEASURES = [('look', 'Look of the pages', 'marks of a blind judge, more is better', 10, '{:.1f}'.format), ('priced', 'Price', 'tokens weighted by price, less is better', 1e6, lambda v: f'{round(v / 1000)},000'), ('minutes', 'Time', 'minutes, less is better', 12, '{:.1f}'.format)]


def benchmark():
    """The numbers come from the result files, so the picture cannot say anything else."""
    results = ASSETS.parent / 'benchmark' / 'results'
    s = Scene('benchmark.svg', 900, 510, 1, 'Mean results of Claude with PaperMorph and Claude alone in rounds 3, 5 and 6. The numbers are in the table below the picture.')
    s.css.append('@keyframes grow{from{transform:scaleX(0)}}.grow{animation:grow 1.2s ease-out both;transform-box:fill-box;transform-origin:left}')
    s.add(text(36, 46, 'With PaperMorph, and Claude alone', 25, INK, 800))
    for x, name, colour in ((560, 'with PaperMorph', PURPLE), (726, 'Claude alone', AMBER)):
        s.add(rect(x, 33, 16, 16, colour, 4), text(x + 24, 46, name, 15, INK, 600))
    for k, (file, name, note, verdict) in enumerate(ROUNDS):
        pairs, x = json.loads((results / f'{file}.json').read_text(encoding='utf-8')).values(), 30 + 283 * k
        s.add(rect(x, 70, 273, 418, 'white', 16, FAINT), text(x + 18, 100, name, 19, INK, 800), text(x + 18, 121, note, 14.5, SOFT))
        for m, (key, title, unit, full, form) in enumerate(MEASURES):
            y = 152 + 98 * m
            s.add(text(x + 18, y, title, 15.5, INK, 700), text(x + 18, y + 17, unit, 13, SOFT))
            for n, (side, colour) in enumerate((('with', PURPLE), ('alone', AMBER))):
                mean = sum(p[side][key] for p in pairs) / len(pairs)
                w = 168 * mean / full
                s.add(group(rect(x + 18, y + 26 + 22 * n, round(w, 1), 16, colour, 4), 'grow'), text(x + 26 + w, y + 39 + 22 * n, form(mean), 15, INK, 700))
        s.add(rect(x + 18, 444, 237, 30, '#f3f1fb', 15), text(x + 136, 464, verdict, 15, INK, 700, 'middle'))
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
    benchmark()
