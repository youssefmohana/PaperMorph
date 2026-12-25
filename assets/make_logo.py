"""Draw assets/logo.svg and assets/banner.svg: the same lines of text on a page with one column and on a page with two."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
PURPLE, DARK, INK, SOFT = '#7a6bea', '#4a3da8', '#2b2640', '#6f6a85'
WORDS = ('#f0a92e', '#6b5fc7', '#2f9f8f', '#6b5fc7')  # colours of the lines: the same on both pages
FONT = "font-family=\"'Segoe UI', 'Helvetica Neue', Helvetica, Arial, sans-serif\""


def bar(x, y, width, colour, height=9):
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{height / 2}" fill="{colour}"/>'


def sheet(fill, fold, lines):
    """A page of 116 x 150 with a folded corner."""
    return f'<path d="M10 0H84L116 32V140a10 10 0 0 1-10 10H10a10 10 0 0 1-10-10V10A10 10 0 0 1 10 0Z" fill="{fill}"/><path d="M84 0L116 32H94a10 10 0 0 1-10-10Z" fill="{fold}"/>' + ''.join(lines)


def one_column():
    return [bar(16, 48 + 22 * k, 84, colour) for k, colour in enumerate(WORDS)]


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
            f'<linearGradient id="b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fbfaff"/><stop offset="1" stop-color="#ece8ff"/></linearGradient></defs>{body}</svg>\n')


def banner():
    page = lambda x, lines: f'<g transform="translate({x} 74)"><path d="M13 6H87L119 38V146a10 10 0 0 1-10 10H13a10 10 0 0 1-10-10V16A10 10 0 0 1 13 6Z" fill="{DARK}" opacity=".14"/>{sheet("#ffffff", "#d8d2fb", lines)}</g>'
    text = lambda x, y, size, weight, colour, s, more='': f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{colour}" {FONT} {more}>{s}</text>'
    arrow = f'<path d="M982 149h40" stroke="{PURPLE}" stroke-width="7" stroke-linecap="round"/><path d="M1012 134l17 15-17 15" fill="none" stroke="{PURPLE}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>'
    return (f'<rect width="1200" height="300" rx="26" fill="url(#b)"/><g transform="translate(52 66) scale(.656)">{mark()}</g>'
            + text(252, 143, 68, 800, INK, 'PaperMorph', 'letter-spacing="-1.5"') + text(256, 188, 27, 600, '#6b5fc7', 'New shape. Same words.')
            + text(256, 222, 19, 400, SOFT, 'Your finished paper, in any journal or conference template')
            + page(846, one_column()) + arrow + page(1042, two_columns())
            + text(904, 256, 15, 600, SOFT, 'your paper', 'text-anchor="middle"') + text(1100, 256, 15, 600, SOFT, 'their template', 'text-anchor="middle"'))


if __name__ == '__main__':
    (HERE / 'logo.svg').write_text(svg(256, 256, 'PaperMorph logo', mark()), encoding='utf-8', newline='\n')
    (HERE / 'banner.svg').write_text(svg(1200, 300, 'PaperMorph: new shape, same words', banner()), encoding='utf-8', newline='\n')
