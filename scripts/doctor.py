"""Show which tools this computer has and what each missing one means. usage: python doctor.py"""
import importlib.util
import shutil
import sys
from pathlib import Path

from audit import WITNESS


def main():
    word = any(Path(p).is_file() for p in (r'C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE', r'C:\Program Files (x86)\Microsoft Office\root\Office16\WINWORD.EXE'))
    office = shutil.which('soffice') or shutil.which('libreoffice') or next((p for p in (r'C:\Program Files\LibreOffice\program\soffice.exe', '/Applications/LibreOffice.app/Contents/MacOS/soffice') if Path(p).is_file()), None)
    have = lambda name: importlib.util.find_spec(name) is not None
    checks = [('Python 3.10+', sys.version_info >= (3, 10), 'NEEDED for every script'), ('python-docx', have('docx'), 'only for Word files: pip install python-docx'), ('lxml', have('lxml'), 'only for Word files: pip install lxml'),
              ('LaTeX (pdflatex)', shutil.which('pdflatex'), 'cannot compile here: build on Overleaf and say it was not built here'), ('biber', shutil.which('biber'), 'only for templates with biblatex'), ('bibtex', shutil.which('bibtex'), 'only for templates with .bst files'),
              ('Word or LibreOffice', word or office, 'cannot see Word pages: the look of a .docx stays unchecked, say so'), ('pdftoppm or pypdfium2', shutil.which('pdftoppm') or have('pypdfium2'), 'no page images'), ('Pillow', have('PIL'), 'no contact sheets, only single pages'),
              ('pdfplumber', have('pdfplumber'), 'cannot measure a PDF template: pip install pdfplumber'), ('second witness (Rust)', WITNESS.is_file(), 'only one program compares the words; build it once: cargo build --release --manifest-path engine/Cargo.toml'), ('pandoc (optional)', shutil.which('pandoc'), 'not needed; useful as a second opinion on hard equations')]
    for name, ok, note in checks:
        print(f"{'ok     ' if ok else 'MISSING'} {name}{'' if ok else ' - ' + note}")
    print('Ask the user before installing anything.')


if __name__ == '__main__':
    main()
