"""Draw install-claude.gif and install-codex.gif. They are drawings of the steps, not recordings. Needs Pillow and the fonts of Windows."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT, FONTS = Path(__file__).resolve().parent, Path('C:/Windows/Fonts')
SIZE, INK, SOFT, ACCENT, PAPER, DARK = (900, 480), '#2b2640', '#6f6a85', '#6b5fc7', '#faf9ff', '#1e1b2e'
font = lambda size, name='segoeui.ttf': ImageFont.truetype(str(FONTS / name), size)
BOLD, MONO = 'segoeuib.ttf', 'consola.ttf'
CLONE = ['git clone https://github.com/youssefmohana/PaperMorph.git', 'cd PaperMorph']
PIP = 'pip install -r requirements.txt'


def page(title, step, steps, text):
    im = Image.new('RGB', SIZE, PAPER)
    d = ImageDraw.Draw(im)
    d.text((40, 22), title, INK, font(28, BOLD))
    d.ellipse((40, 74, 76, 110), ACCENT)
    d.text((58, 92), str(step), 'white', font(20, BOLD), anchor='mm')
    d.text((90, 92), text, INK, font(21), anchor='lm')
    for k in range(steps):
        d.rounded_rectangle((40 + k * 34, 452, 66 + k * 34, 458), 3, ACCENT if k < step else '#d9d5f2')
    return im, d


def terminal(head, lines, typed=None):
    """One picture; the last line is cut after `typed` letters."""
    im, d = page(*head)
    d.rounded_rectangle((40, 130, 860, 430), 12, DARK)
    for k, color in enumerate(('#ff6b6b', '#ffd166', '#5dd39e')):
        d.ellipse((58 + k * 22, 146, 70 + k * 22, 158), color)
    for k, (mark, line) in enumerate(lines):
        last = k == len(lines) - 1
        shown = line[:typed] + '▌' if last and typed is not None else line
        d.text((60, 180 + k * 32), mark, '#a99ff0', font(18, MONO))
        d.text((60 + 11 * len(mark), 180 + k * 32), shown, 'white' if mark else '#8fe3b5', font(18, MONO))
    return im


def typing(head, done, mark, line):
    return [(terminal(head, [*done, (mark, line)], n), 60) for n in range(0, len(line) + 1, 4)] + [(terminal(head, [*done, (mark, line)]), 900)]


def menu(head, path, button, note):
    """The way through the menus, with the last choice marked."""
    im, d = page(*head)
    x = 40
    for k, name in enumerate(path):
        w = d.textlength(name, font(20, BOLD)) + 36
        last = k == len(path) - 1
        d.rounded_rectangle((x, 170, x + w, 216), 10, ACCENT if last else 'white', ACCENT, 2)
        d.text((x + w / 2, 193), name, 'white' if last else INK, font(20, BOLD), anchor='mm')
        x += w + 34
        if not last:
            d.text((x - 17, 192), '›', ACCENT, font(28, BOLD), anchor='mm')
    if button:
        d.rounded_rectangle((40, 262, 860, 360), 12, 'white', '#cfc9f0', 2)
        d.text((450, 311), button, INK, font(22, BOLD), anchor='mm')
    d.text((40, 400), note, SOFT, font(18), anchor='lm')
    return im


def save(name, frames):
    images = [im.quantize(48, dither=Image.Dither.NONE) for im, _ in frames]
    images[0].save(OUT / name, save_all=True, append_images=images[1:], duration=[ms for _, ms in frames], loop=0, optimize=True)


def get(title, steps, app, done_text):
    """Steps 1 and 2 of every way: download, then run the installer."""
    first = (title, 1, steps, 'Download PaperMorph')
    out = typing(first, [], '$ ', CLONE[0])[:-1] + typing(first, [('$ ', CLONE[0])], '$ ', CLONE[1])
    second = (title, 2, steps, 'Run the installer')
    done = [('$ ', f'python install.py {app}'), ('', done_text)]
    return out + typing(second, [], '$ ', done[0][1]) + [(terminal(second, done), 1800)], done


def main():
    title = 'Add PaperMorph to Claude Desktop'
    frames, _ = get(title, 5, 'desktop', 'made papermorph.zip')
    frames += [
        (menu((title, 3, 5, 'Open the skills page in Claude'), ['Customize', 'Skills', '+'], None, 'First turn on Settings › Capabilities › Code execution and file creation.'), 3200),
        (menu((title, 4, 5, 'Upload the zip'), ['Create skill', 'Upload a skill'], 'papermorph.zip', 'Choose the file from step 2, then switch the skill on.'), 3200),
        (menu((title, 5, 5, 'Attach your paper and ask'), ['New chat'], 'Use papermorph: put my paper in this template', 'In Claude Code: python install.py claude, then /papermorph'), 4000)]
    save('install-claude.gif', frames)
    title = 'Add PaperMorph to Codex'
    frames, done = get(title, 4, 'codex', 'installed in ~/.agents/skills/papermorph')
    frames += typing((title, 3, 4, 'Install the Python packages'), done, '$ ', PIP)
    last = (title, 4, 4, 'Start Codex and name the skill')
    ask = '$papermorph Put my paper main.tex in template.pdf'
    frames += typing(last, [('$ ', 'codex')], '> ', ask) + [(terminal(last, [('$ ', 'codex'), ('> ', ask)]), 3500)]
    save('install-codex.gif', frames)


if __name__ == '__main__':
    main()
