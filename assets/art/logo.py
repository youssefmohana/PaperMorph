"""Draw logo.svg and banner.svg: the same lines of text on a page with one column and on a page with two."""
from kit import ASSETS as HERE, Scene, line, sheet as kit_sheet, text

PURPLE, DARK, INK, SOFT = '#7a6bea', '#4a3da8', '#2b2640', '#6f6a85'
WORDS = ('#f0a92e', '#6b5fc7', '#2f9f8f', '#6b5fc7')  # colours of the lines: the same on both pages


def bar(x, y, width, colour, height=9):
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{height / 2}" fill="{colour}"/>'


def sheet(fill, fold, lines):
    """A page of 116 x 150 with a folded corner."""
    return f'<path d="M10 0H84L116 32V140a10 10 0 0 1-10 10H10a10 10 0 0 1-10-10V10A10 10 0 0 1 10 0Z" fill="{fill}"/><path d="M84 0L116 32H94a10 10 0 0 1-10-10Z" fill="{fold}"/>' + ''.join(lines)


def two_columns():
    return [bar(16, 22, 52, WORDS[0])] + [bar(x, 52 + 20 * k, 37, WORDS[1 + (k + (x > 50)) % 3]) for x in (16, 63) for k in range(4)]


def mark():
    """The logo, 256 x 256."""
    back = [bar(16, 48 + 22 * k, 84, '#ffffff') for k in range(4)]
    return (f'<rect width="256" height="256" rx="58" fill="url(#g)"/><g transform="translate(38 58) rotate(-9 58 75)" opacity=".45">{sheet("#b9affa", "#ffffff", back)}</g>'
            f'<g transform="translate(94 56) scale(1.06)">{sheet("#ffffff", "#cfc8fb", two_columns())}</g>')


def svg(width, height, label, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{label}"><defs>'
            f'<linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{PURPLE}"/><stop offset="1" stop-color="{DARK}"/></linearGradient>'
            f'</defs>{body}</svg>\n')


def banner():
    """The lines of the left page fly to the right page and find their place in two columns."""
    s = Scene('banner.svg', 1200, 300, 7, 'PaperMorph: new shape, same words')
    s.add(f'<g transform="translate(52 66) scale(.656)">{mark()}</g>', text(252, 143, 'PaperMorph', 68, INK, 800, more='letter-spacing="-1.5"'), text(256, 188, 'New shape. Same words.', 27, '#6b5fc7', 600),
          text(256, 222, 'Your finished paper, in any journal or conference template', 19, SOFT))
    left, right, top = 846, 1042, 74
    s.add(kit_sheet(left, top, 116, 150, ''.join(bar(16, 48 + 22 * k, 84, '#e4e0f6') for k in range(4))), kit_sheet(right, top, 116, 150))
    s.add(line('M982 149h40M1012 134l17 15-17 15', PURPLE, 7), text(904, 256, 'your paper', 15, SOFT, 600, 'middle'), text(1100, 256, 'their template', 15, SOFT, 600, 'middle'))
    rows = [((16, 22, 52), 0)] + [((x, 52 + 20 * k, 37), 1 + (k + (x > 50)) % 3) for x in (16, 63) for k in range(4)]
    for n, ((x, y, w), colour) in enumerate(rows):
        start, dx, dy = .9 + .13 * n, left - right, 48 + 22 * colour - y
        s.add(s.move(bar(right + x, top + y, w, WORDS[colour]), (start, dx, dy), (start + .9, 0, 0), (5.9, 0, 0), (6.7, dx, dy)))
    s.save()


if __name__ == '__main__':
    (HERE / 'logo.svg').write_text(svg(256, 256, 'PaperMorph logo', mark()), encoding='utf-8', newline='\n')
    banner()
