"""Round 4 of the benchmark: hiding changes and counting what was found. The text is invented."""
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'benchmark' / 'tools'))
from find_score import score  # noqa: E402
from hide import KINDS, hide  # noqa: E402

FILL = 'Plain words stand here so that two hidden places are never close to each other in this file. ' * 6
TEX = ('\\documentclass{article}\n\\begin{document}\n\\title{The first title is higher than all}\n\\section{One}\n% the comment is higher than all\n'
       + FILL + '\nThe measured value is 12.5 seconds in this case.\n' + FILL + '\nThe second rate is higher than the others \\cite{alpha}.\n' + FILL
       + '\nWe follow \\cite{beta} here and find $a + b$ again.\n' + FILL + '\n\\end{document}\n')
BIB = '@article{alpha,\n  year = {2001},\n}\n@article{unused,\n  year = {1990},\n}\n'


def hidden(seed):
    with tempfile.TemporaryDirectory() as d:
        folder = pathlib.Path(d)
        (folder / 'main.tex').write_bytes(TEX.encode())
        (folder / 'refs.bib').write_bytes(BIB.encode())
        done = hide(folder, seed, list(KINDS))
        return done, (folder / 'main.tex').read_text('utf8'), (folder / 'refs.bib').read_text('utf8')


def entry(h):
    left, right = h['around'].split('[[')[0], h['around'].split(']]')[1]
    return {'file': h['file'], 'line': h['line'], 'original': left + h['old'] + right, 'new': left + h['new'] + right}


def main():
    done, tex, bib = hidden('a')
    assert (done, tex, bib) == hidden('a'), 'the same seed hides the same changes'
    assert len(done) >= 6, done
    assert tex.split('\\section')[0] == TEX.split('\\section')[0], 'the title block stays'
    assert '% the comment is higher than all' in tex, 'comments stay'
    assert '1990' in bib and '2001' not in bib, 'only the year of a cited work changes'
    assert score(done, [entry(h) for h in done]) == ([h['kind'] for h in done], [])
    assert score(done, []) == ([], [])
    wrong = {'file': 'main.tex', 'line': done[0]['line'], 'original': 'something else', 'new': 'another thing'}
    assert score(done, [wrong]) == ([], [wrong]), 'the right line with the wrong words does not count'
    same = {**entry(done[0]), 'new': entry(done[0])['original']}
    assert score(done, [same])[0] == [], 'an entry that shows no change does not count'
    print('ok')


if __name__ == '__main__':
    main()
