"""Build a paper to PDF and make page images to look at.

usage: python render.py FILE(.tex|.docx|.pdf) -o OUT_DIR [--engine pdflatex|xelatex|lualatex] [--dpi 85]
.tex: copies the project to OUT_DIR/build, runs LaTeX and biber/bibtex there as often as needed, then lists the problems from the log.
.docx: uses Microsoft Word (Windows) or LibreOffice. Pages go to OUT_DIR/page-NN.png and OUT_DIR/sheet-N.png (4 pages each, 6 for a long paper)."""
import argparse
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import common  # noqa: F401  (sets the console to UTF-8)

FEW = 16  # pages; up to here the sheets hold four pages each

WORD_SCRIPT = r'''$ErrorActionPreference='Stop'; $w=New-Object -ComObject Word.Application; $w.Visible=$false; $w.DisplayAlerts=0; $w.AutomationSecurity=3
try { $d=$w.Documents.Open($env:PAPER_IN,$false,$true,$false); foreach($t in $d.TablesOfContents){$t.Update()}; foreach($f in $d.Fields){ if(@(3,12,37) -contains [int]$f.Type){ $f.Update() | Out-Null } }; $d.ExportAsFixedFormat($env:PAPER_OUT,17); $d.Close(0) } finally { $w.Quit(0) }'''


def run(cmd, cwd=None, timeout=240, env=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, env=env)


def build_copy(tex, out):
    """Build in a copy, so that no PDF or other file of the author is replaced."""
    target, source = out / 'build', tex.parent
    if sum(p.stat().st_size for p in source.rglob('*') if p.is_file()) > 1_000_000_000:
        raise SystemExit(f'{source} holds more than 1 GB: put the paper in a folder of its own')
    skip = lambda folder, names: [n for n in names if (Path(folder) / n).resolve() == out or n in ('.git', '__pycache__') or (Path(folder) == source and n.startswith(tex.stem + '.') and Path(n).suffix not in ('.tex', '.bib', '.cls', '.sty', '.bst'))]
    shutil.copytree(source, target, ignore=skip)
    pictures_for_pdflatex(target)
    return target / tex.name


def pictures_for_pdflatex(folder):
    """pdflatex reads no .eps itself, and here LaTeX may start no programs: convert the pictures before."""
    tool = shutil.which('epstopdf')
    waiting = [p for p in folder.rglob('*.eps') if not p.with_suffix('.pdf').is_file() and not p.with_name(p.stem + '-eps-converted-to.pdf').is_file()] if tool else []
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda p: run([tool, f'--outfile={p.stem}-eps-converted-to.pdf', p.name], p.parent), waiting))


def build_tex(tex, engine):
    if not shutil.which(engine):
        raise SystemExit(f'{engine} is not installed: compile on Overleaf, or install TeX Live / MiKTeX')
    cwd, stem = tex.parent, tex.stem
    draft = '-no-pdf' if engine == 'xelatex' else '-draftmode'  # the first passes only collect numbers: no pictures, no PDF
    compile_once = lambda *options: run([engine, '-interaction=nonstopmode', '-no-shell-escape', *options, tex.name], cwd)
    compile_once(draft)
    log_path, aux = cwd / f'{stem}.log', cwd / f'{stem}.aux'
    if not log_path.is_file():
        raise SystemExit('LaTeX did not start; run it by hand to see why')
    if (cwd / f'{stem}.bcf').is_file():
        bibliography_tool(['biber', stem], cwd)
    elif aux.is_file() and '\\bibdata' in aux.read_text(encoding='utf-8', errors='replace'):
        bibliography_tool(['bibtex', stem], cwd)
        for other in sorted(cwd.glob('*.aux')):  # a second list of the package multibib
            if other != aux and '\\bibdata' in other.read_text(encoding='utf-8', errors='replace'):
                bibliography_tool(['bibtex', other.stem], cwd)
    numbers = lambda: [p.read_bytes() for p in sorted(cwd.rglob('*')) if p.suffix in ('.aux', '.toc', '.lof', '.lot', '.out')]
    before = None
    for _ in range(3):  # pictures are only needed once the numbers stand still
        before = numbers()
        compile_once(draft)
        if numbers() == before:
            break
    for _ in range(2):
        before = numbers()
        compile_once()
        log = log_path.read_text(encoding='utf-8', errors='replace')
        if numbers() == before and not re.search(r'Rerun to get|rerun LaTeX', log):  # another pass would print the same; a label that does not exist stays unknown
            break
    report_log(log)
    return cwd / f'{stem}.pdf'


def bibliography_tool(cmd, cwd):
    if not shutil.which(cmd[0]):
        print(f'ERROR: {cmd[0]} is not installed, so the reference list is missing')
        return
    lines = [l for l in run(cmd, cwd).stdout.splitlines() if re.search(r'warn|error|missing|empty|repeated', l, re.I) and not re.search(r'warnings?: 0|There (?:was|were)', l)]
    print(f'{cmd[0]}:', *(lines[:15] or ['no warnings']), sep='\n  ')


def report_log(log):
    flat = re.sub(r'(?<=.{79})\n', '', log)
    kinds = {'ERROR': r'^! .*(?:\n(?!! ).*){0,12}?\nl\.\d+.*|^! .*', 'UNDEFINED': r"^(?:LaTeX|Package \w+) Warning: .*undefined.*", 'MISSING CHARACTER': r'^Missing character.*',
             'TOO LARGE': r'^LaTeX Warning: Float too large.*', 'DUPLICATE LABEL': r'^LaTeX Warning: Label .* multiply defined.*'}
    if re.search(r'\.\d*pk>', flat):
        print('ROUGH FONTS: the PDF holds bitmap letters, which look rough and cannot be searched; install the font package cm-super (ask first), or compile on Overleaf')
    clean = True
    for kind, pattern in kinds.items():
        hits = list(dict.fromkeys(m[0].split('\n')[0][:160] + (' -> ' + m[0].split('\n')[-1][:120] if '\nl.' in m[0] else '') for m in re.finditer(pattern, flat, re.M)))
        clean = clean and not hits
        for h in hits[:15]:
            print(f'{kind}: {h}')
    wide = [(float(m[1]), m[0][:150]) for m in re.finditer(r'^Overfull \\hbox \(([\d.]+)pt too wide\).*', flat, re.M) if float(m[1]) > 2]
    for _, line in sorted(wide, reverse=True)[:12]:
        print('TOO WIDE:', line)
    if any('detected at line' in line for _, line in wide):
        print('Lines "detected at" are mostly displayed equations: run fit_equations.py on the main file once')
    print('LaTeX log:', 'no errors' if clean else 'HAS PROBLEMS', f'({len(wide)} lines more than 2pt too wide)')


def docx_to_pdf(path, out):
    pdf = out / (path.stem + '.pdf')
    office = shutil.which('soffice') or shutil.which('libreoffice') or next((p for p in (r'C:\Program Files\LibreOffice\program\soffice.exe', '/Applications/LibreOffice.app/Contents/MacOS/soffice') if Path(p).is_file()), None)
    if sys.platform == 'win32':
        env = {**os.environ, 'PAPER_IN': str(path), 'PAPER_OUT': str(pdf)}
        done = run(['powershell', '-NoProfile', '-NonInteractive', '-Command', WORD_SCRIPT], env=env)
        if pdf.is_file():
            return pdf
        print('Word could not open or print the file:', done.stderr.strip()[:400])
    if office:
        done = run([office, '--headless', '--convert-to', 'pdf', '--outdir', str(out), str(path)])
        if pdf.is_file():
            return pdf
        print('LibreOffice failed:', done.stderr[:400])
    raise SystemExit('No PDF made. Needs Microsoft Word or LibreOffice; without them the look of the Word file is NOT checked - say so.')


def page_images(pdf, out, dpi):
    """pypdfium2 comes first: it is about five times faster, because it opens the file only once."""
    try:
        import pypdfium2
    except ImportError:
        return images_by_poppler(pdf, out, dpi)
    doc = pypdfium2.PdfDocument(str(pdf))
    try:
        for i, page in enumerate(doc, 1):
            page.render(scale=dpi / 72).to_pil().save(out / f'page-{i:0{max(2, len(str(len(doc))))}d}.png')
    finally:
        doc.close()
    return sorted(out.glob('page-*.png'))


def images_by_poppler(pdf, out, dpi):
    tool = shutil.which('pdftoppm')
    if not tool:
        raise SystemExit('no page images: needs the Python package pypdfium2 or pdftoppm (poppler / TeX)')
    run([tool, '-r', str(dpi), '-png', str(pdf), str(out / 'page')])
    return sorted(out.glob('page-*.png'))


def contact_sheets(pages, out):
    """Short papers get four pages on a sheet, large enough to judge without opening single pages."""
    per, wide = (4, 2) if len(pages) <= FEW else (6, 3)
    try:
        from PIL import Image
    except ImportError:
        return []
    sheets = []
    for k in range(0, len(pages), per):
        ims = [Image.open(p).convert('RGB') for p in pages[k:k + per]]
        w, h = max(i.width for i in ims), max(i.height for i in ims)
        sheet = Image.new('RGB', ((w + 4) * wide, (h + 4) * -(-len(ims) // wide)), 'gray')
        for i, im in enumerate(ims):
            sheet.paste(im, ((i % wide) * (w + 4), (i // wide) * (h + 4)))
        sheets.append(out / f'sheet-{k // per + 1}.png')
        sheet.save(sheets[-1])
    return sheets


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('file')
    ap.add_argument('-o', '--out', required=True)
    ap.add_argument('--engine', default='pdflatex', choices=('pdflatex', 'xelatex', 'lualatex'))
    ap.add_argument('--dpi', type=int, default=85)
    a = ap.parse_args()
    path, out = Path(a.file).resolve(), Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(p.resolve() != path for p in out.iterdir()):
        raise SystemExit(f'{out} is not empty; use a new folder so old pages are not mistaken for new ones')
    kind = path.suffix.lower()
    pdf = build_tex(build_copy(path, out), a.engine) if kind == '.tex' else path if kind == '.pdf' else docx_to_pdf(path, out)
    if not pdf.is_file():
        raise SystemExit('no PDF was made: fix the errors above')
    if kind == '.tex':
        print('aux:', pdf.with_suffix('.aux'), '(for check_parts.py)', flush=True)  # morph.py starts the check of the parts at this line
    pages = page_images(pdf, out, a.dpi)
    print('pdf:', pdf, '\npages:', len(pages), '\nlook at:', *contact_sheets(pages, out) or pages, sep='\n  ')


if __name__ == '__main__':
    main()
