"""Draw the step-by-step guides. They are drawings of the steps, not recordings."""
from kit import AGENT, FAINT, FILE, INK, NIGHT, PURPLE, SOFT, Scene, line, mono, rect, text, tick

WIDTH, HEIGHT, SIZE = 900, 400, 15
CLONE = 'git clone https://github.com/youssefmohana/PaperMorph.git'
CURL = 'curl -fsSL https://raw.githubusercontent.com/youssefmohana/PaperMorph/main/install.sh | sh'
LETTERS = 28  # typed in one second


def head(k, steps, title):
    dots = ''.join(rect(WIDTH - 40 - 34 * (steps - n), 30, 26, 7, PURPLE if n <= k else FAINT, 3.5) for n in range(steps))
    return f'<circle cx="56" cy="38" r="18" fill="{PURPLE}"/>' + text(56, 44.5, str(k + 1), 19, 'white', 700, 'middle') + text(88, 46, title, 23, INK, 700) + dots


def shell(*lines):
    """A terminal. A line is (mark, text) and is typed when it has a mark. Gives the picture and the second when it is finished."""
    def draw(s, start):
        out = rect(30, 76, 840, 296, NIGHT, 14) + ''.join(f'<circle cx="{54 + 22 * k}" cy="98" r="6" fill="{c}"/>' for k, c in enumerate(('#ff6b6b', '#ffd166', '#5dd39e')))
        t = start + .5
        for k, (mark, said) in enumerate(lines):
            y = 132 + 27 * k
            if mark:
                out += s.show(mono(52, y, mark, SIZE, '#a99ff0'), t - .3, dy=0, fade=.1) + s.typed(74, y, said, t, SIZE, speed=LETTERS)
                t += len(said) / LETTERS + .5
            elif said:
                out += s.show(mono(52, y, said, SIZE, '#8fe3b5'), t, dy=0, fade=.15)
                t += .22
        return f'<g clip-path="url(#c)">{out}</g>', t
    return draw


def cards(*rows, note=''):
    """Buttons to press, one after the other."""
    def draw(s, start):
        out, t = rect(30, 76, 840, 296, 'white', 14, FAINT), start + .5
        for r, row in enumerate(rows):
            widths = [len(word) * 11 + 44 for word in row]
            x, y = (WIDTH - sum(widths) - 44 * (len(row) - 1)) / 2, 124 + 92 * r
            for k, (word, w) in enumerate(zip(row, widths)):
                out += rect(x, y, w, 52, AGENT[0], 14, AGENT[1]) + text(x + w / 2, y + 33, word, 19, INK, 700, 'middle')
                out += s.show(rect(x - 3, y - 3, w + 6, 58, 'none', 16, more=f'stroke="{PURPLE}" stroke-width="3.5"') + tick(x + w, y, 11), t, dy=0)
                if k + 1 < len(row):
                    out += line(f'M{x + w + 14} {y + 26}h16m-7-7l7 7-7 7', PURPLE, 3)
                x, t = x + w + 44, t + .8
        return out + text(WIDTH / 2, 344, note, 17, SOFT, 400, 'middle'), t
    return draw


def result(title, *facts):
    def draw(s, start):
        out, t = rect(30, 76, 840, 296, 'white', 14, FAINT) + rect(60, 104, 780, 58, FILE[0], 12, FILE[1]) + text(84, 141, title, 20, INK, 700), start + .6
        for k, fact in enumerate(facts):
            y = 206 + 46 * k
            out += s.show(tick(84, y - 6, 13) + text(112, y, fact, 19, INK), t, dy=0)
            t += .5
        return out, t
    return draw


def guide(name, steps, label):
    """Each step is (heading, draw); draw(scene, start) gives (picture, end). The last step stays."""
    probe, starts, t = Scene('', WIDTH, HEIGHT, 1, ''), [], .1
    for _, draw in steps:
        starts.append(t)
        t = draw(probe, t)[1] + 2.4
    s = Scene(f'guide-{name}.svg', WIDTH, HEIGHT, round(t + .8, 1), label)
    s.defs.append(f'<clipPath id="c">{rect(30, 76, 840, 296, r=14)}</clipPath>')
    for k, (heading, draw) in enumerate(steps):
        stop = starts[k + 1] - .35 if k + 1 < len(steps) else None
        s.add(s.show(head(k, len(steps), heading) + draw(s, starts[k])[0], starts[k], stop, dy=0, fade=.3))
    s.save()


MENU = [('', 'What do you want to install?'), ('', '  1  Claude Code'), ('', '  2  Codex'), ('', '  3  Claude Desktop (a zip to upload)'), ('', '  4  all of them')]


def main():
    guide('start', [
        ('Install it with one line (Linux, macOS)', shell(('$', CURL), *MENU, ('>', '1 2'), ('', 'Claude Code: start it with /papermorph'), ('', 'Codex: start it with $papermorph'))),
        ('Ask for it: name your paper and the template', shell(('>', '/papermorph Put my paper my.docx in this template: https://...'))),
        ('Get your paper, and see what was checked', result('Your paper, in the new template, with its PDF', 'words, numbers and citations compared with your original', 'layout, format, tables and maths reviewed', 'anything that could not be checked is listed'))],
        'Quick start: install PaperMorph with one line, ask for it, and get your paper in the new template')
    guide('codex', [
        ('Download PaperMorph', shell(('$', CLONE), ('$', 'cd PaperMorph'))),
        ('Add it to Codex', shell(('$', 'python install.py codex'), ('', 'Codex: ~/.agents/skills/papermorph'), ('', '    start it with $papermorph'))),
        ('Start Codex and name the skill', shell(('$', 'codex'), ('>', '$papermorph Put my paper main.tex in the Word style of template.pdf')))],
        'How to add PaperMorph to Codex: download it, run the installer, then type $papermorph')
    guide('claude-desktop', [
        ('Make the zip', shell(('$', CLONE), ('$', 'cd PaperMorph'), ('$', 'python install.py desktop'), ('', 'Claude Desktop (a zip to upload): papermorph.zip'))),
        ('Allow Claude to create files', cards(('Settings', 'Capabilities'), ('Code execution and file creation',), note='Switch it on once.')),
        ('Upload the zip', cards(('Customize', 'Skills', '+'), ('Create skill', 'Upload a skill'), note='Choose papermorph.zip. Some versions say Plugins > Add > Upload plugin.')),
        ('Attach your paper and ask', cards(('New chat', 'my.docx', 'template.pdf'), ('Use papermorph: put my paper in this template',), note='The buttons in your version may look different.'))],
        'How to add PaperMorph to Claude Desktop: make the zip, allow file creation, upload the zip, then ask for it in a new chat')
    guide('references', [
        ('Ask for the check', shell(('>', '/papermorph Check the references in my paper.docx and find related papers'))),
        ('See what would be sent, then decide', shell(('', 'Would be sent to Crossref, OpenAlex and arXiv:'), ('', '- the text, DOI or arXiv number of 38 references'), ('', '- the search words: continual graph learning'), ('', ''), ('', 'Nothing was sent yet. Do you agree?'), ('>', 'yes'))),
        ('Read the list and choose', result('suggested-references.md', 'references with a wrong year, DOI or first author', 'references listed twice, and retracted papers', 'related papers, with links and where they may fit', 'your paper was not changed'))],
        'How to check references: ask, see what would be sent, say yes, then read suggested-references.md')


if __name__ == '__main__':
    main()
