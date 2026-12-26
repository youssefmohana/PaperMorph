"""Small kit for animated SVG drawings. They play in a README; without animation every drawing shows its last picture."""
from html import escape
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent
INK, SOFT, FAINT, PURPLE, DARK = '#2b2640', '#6f6a85', '#d9d5f2', '#6b5fc7', '#4a3da8'
AMBER, GREEN, RED, PINK, NIGHT = '#f0a92e', '#2f9f8f', '#e0526a', '#d9658b', '#1e1b2e'
SCRIPT, AGENT, FILE = ('#e6f4f1', GREEN), ('#efeaff', PURPLE), ('#fff4e0', '#d99a2b')
SANS, MONO = "'Segoe UI','Helvetica Neue',Helvetica,Arial,sans-serif", "Consolas,Menlo,'DejaVu Sans Mono',monospace"
MONO_WIDTH = .55  # width of one letter; textLength holds every font to it


def rect(x, y, w, h, fill='white', r=10, line=None, more=''):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"' + (f' stroke="{line}" stroke-width="1.6"' if line else '') + f' {more}/>'


def text(x, y, s, size=16, fill=INK, weight=400, anchor='start', more=''):
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" {more}>{escape(s)}</text>'


def mono(x, y, s, size=16, fill='white'):
    return text(x, y, s, size, fill, more=f'font-family="{MONO}" xml:space="preserve" textLength="{len(s) * size * MONO_WIDTH:.1f}"') if s else ''


def bar(x, y, w, fill, h=9):
    return rect(x, y, w, h, fill, h / 2)


def line(d, colour=PURPLE, width=2.4, more=''):
    return f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" {more}/>'


def tick(x, y, r=11, fill=GREEN):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"/>' + line(f'M{x - r * .45} {y}l{r * .35} {r * .38}l{r * .6} {-r * .75}', 'white', r * .2)


def cross(x, y, r=11, fill=RED):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"/>' + line(f'M{x} {y - r * .5}v{r * .55}M{x} {y + r * .5}v.1', 'white', r * .22)


def sheet(x, y, w, h, body='', fill='white'):
    """A page with a folded corner; `body` is drawn from its top left corner."""
    c = w * .2
    return (f'<g transform="translate({x} {y})"><path d="M4 6H{w - c + 4}L{w + 4} {c + 6}V{h + 6}H4Z" fill="{DARK}" opacity=".12"/>'
            f'<path d="M8 0H{w - c}L{w} {c}V{h - 8}a8 8 0 0 1-8 8H8a8 8 0 0 1-8-8V8A8 8 0 0 1 8 0Z" fill="{fill}" stroke="#e2ddf8"/><path d="M{w - c} 0L{w} {c}H{w - c + 6}a6 6 0 0 1-6-6Z" fill="#d8d2fb"/>{body}</g>')


def group(body, cls='', x=0, y=0):
    return f'<g{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}' + (f' transform="translate({x} {y})"' if x or y else '') + f'>{body}</g>'


class Scene:
    """A drawing that repeats every `seconds`."""

    def __init__(self, name, width, height, seconds, label):
        self.name, self.width, self.height, self.seconds, self.label = name, width, height, seconds, label
        self.css, self.body, self.defs = [], [], []

    def add(self, *parts):
        self.body += parts

    def fx(self, *frames, ease='cubic-bezier(.4,0,.2,1)'):
        """Class for keyframes [(second, css)]; the first and the last one hold to the ends."""
        n, at = f'a{len(self.css)}', lambda t: f'{min(100, t / self.seconds * 100):.2f}%'
        steps = [(0, frames[0][1]), *[f for f in frames if 0 < f[0] < self.seconds], (self.seconds, frames[-1][1])]
        self.css.append(f'@keyframes {n}{{' + ''.join(f'{at(t)}{{{c}}}' for t, c in steps) + f'}}.{n}{{animation:{n} {self.seconds}s {ease} infinite}}')
        return n

    def show(self, body, start, stop=None, dx=0, dy=10, fade=.35):
        """Fades in at `start`, and out at `stop` or at the end of the round."""
        end = stop or self.seconds - .5
        off, moved = f'opacity:0;transform:translate({dx}px,{dy}px)', 'opacity:1;transform:none'
        cls = self.fx((start, off), (start + fade, moved), (end, moved), (end + fade, 'opacity:0;transform:none'))
        return f'<g class="{cls}"' + (' opacity="0"' if stop else '') + f'>{body}</g>'

    def move(self, body, *stops, ease='cubic-bezier(.4,0,.2,1)'):
        """Moves `body`: [(second, x, y)] measured from where it is drawn. Back to the first place at the end."""
        return group(body, self.fx(*((t, f'transform:translate({x}px,{y}px)') for t, x, y in stops), ease=ease))

    def pulse(self, body, start, stop):
        """Seen only from `start` to `stop`."""
        return self.show(body, start, stop, dy=0, fade=.25)

    def typed(self, x, y, s, start, size=16, back=NIGHT, speed=28):
        """Text that is typed letter by letter; a cover in the colour of the ground moves off it."""
        w = len(s) * size * MONO_WIDTH
        cls = self.fx((start, 'transform:none;opacity:1'), (start + len(s) / speed, f'transform:translateX({w:.1f}px);opacity:1'), (start + len(s) / speed + .5, f'transform:translateX({w:.1f}px);opacity:0'), ease=f'steps({len(s)})')
        cover = rect(x - 1, y - size, 1200, size * 1.4, back, 0) + self.pulse(rect(x, y - size * .85, size * .5, size * 1.1, '#a99ff0', 1), start - .3, start + len(s) / speed + .2)
        return mono(x, y, s, size) + f'<g class="{cls}" opacity="0">{cover}</g>'

    def save(self):
        still = '@media (prefers-reduced-motion:reduce){*{animation:none!important}}'
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}" font-family="{SANS}" role="img" aria-label="{escape(self.label)}"><title>{escape(self.label)}</title>'
               f'<style>{"".join(self.css)}{still}</style><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7a6bea"/><stop offset="1" stop-color="{DARK}"/></linearGradient>'
               f'<linearGradient id="b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fbfaff"/><stop offset="1" stop-color="#ece8ff"/></linearGradient>{"".join(self.defs)}</defs>'
               f'{rect(1, 1, self.width - 2, self.height - 2, "url(#b)", 22, FAINT)}{"".join(self.body)}</svg>\n')
        (ASSETS / self.name).write_text(svg, encoding='utf-8', newline='\n')
