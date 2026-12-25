"""Install PaperMorph as a skill.

usage: python install.py                 a menu asks what to install
       python install.py all             everything below in one go
       python install.py claude codex    only the apps you name:
           claude     copy it to ~/.claude/skills/papermorph   (Claude Code)
           codex      copy it to ~/.agents/skills/papermorph   (Codex)
           desktop    make papermorph.zip to upload in Claude Desktop or claude.ai

The Python packages are installed too, unless you add --no-packages. Run it again with --update after you downloaded a new version.
Only files of PaperMorph are written; nothing is deleted. install.sh downloads PaperMorph and starts this file."""
import argparse
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = 'papermorph'
FOLDERS = {'claude': '.claude/skills', 'codex': '.agents/skills'}
APPS = {'claude': 'Claude Code', 'codex': 'Codex', 'desktop': 'Claude Desktop (a zip to upload)'}
START = {'claude': f'start it with /{NAME}', 'codex': f'start it with ${NAME}', 'desktop': 'open Claude > Customize > Skills > + > Create skill > Upload a skill, and choose this file'}
PARTS = ('SKILL.md', 'README.md', 'LICENSE', 'requirements.txt', 'agents', 'references', 'scripts', 'assets/logo.svg', 'engine/Cargo.toml', 'engine/Cargo.lock', 'engine/src')
MAX_DESCRIPTION = 1024  # claude.ai refuses a longer one


def skill_files() -> list[Path]:
    """Every file the skill needs, relative to this folder. Tests, pictures and build output stay out."""
    found = [p for part in PARTS for p in ([HERE / part] if (HERE / part).is_file() else sorted((HERE / part).rglob('*')))]
    return [p.relative_to(HERE) for p in found if p.is_file() and '__pycache__' not in p.parts]


def copy_skill(target: Path, update: bool) -> None:
    if target.resolve() == HERE:
        raise SystemExit(f'PaperMorph already runs from {target}: nothing to copy')
    if (target / '.git').exists():
        raise SystemExit(f'{target} was made with git clone. Update it with: git -C "{target}" pull')
    if target.exists() and not update:
        raise SystemExit(f'{target} exists already. Add --update to write the new version over it')
    for name in skill_files():
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / name, target / name)


def make_zip(path: Path, update: bool) -> None:
    """The upload wants one folder, named like the skill, at the top of the zip."""
    if path.exists() and not update:
        raise SystemExit(f'{path} exists already. Add --update to replace it')
    text = re.search(r'(?m)^description: (.*)$', (HERE / 'SKILL.md').read_text(encoding='utf-8'))[1]
    if len(text) > MAX_DESCRIPTION:
        raise SystemExit(f'the description in SKILL.md has {len(text)} letters, claude.ai takes {MAX_DESCRIPTION}')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for name in skill_files():
            z.write(HERE / name, f'{NAME}/{name.as_posix()}')


def packages() -> None:
    command = [sys.executable, '-m', 'pip', 'install', '--quiet', '--disable-pip-version-check', '-r', str(HERE / 'requirements.txt')]
    done = subprocess.run(command, capture_output=True, text=True)
    if done.returncode == 0:
        print('Python packages: ready')
        return
    print(f'Python packages: NOT installed. {(done.stderr.strip().splitlines() or ["pip failed"])[0]}\nInstall them yourself: python-docx lxml pypdfium2 Pillow')
    if sys.platform == 'linux':
        print('On Debian or Ubuntu: sudo apt install python3-pip python3-docx python3-lxml python3-pil, then: python3 -m pip install --user --break-system-packages pypdfium2')


def install(apps: list[str], to: Path | None, update: bool) -> int:
    """Each app by itself: one that cannot be written does not stop the others. Returns how many failed."""
    failed = 0
    for app in apps:
        try:
            target = target_of(app, to, len(apps) > 1)
            (make_zip if app == 'desktop' else copy_skill)(target, update)
            print(f'{APPS[app]}: {target}\n    {START[app]}')
        except (SystemExit, OSError) as e:
            failed += 1
            print(f'{APPS[app]}: NOT DONE. {e}')
    return failed


def target_of(app: str, to: Path | None, several: bool) -> Path:
    if app == 'desktop':
        return (to or Path.cwd()) / f'{NAME}.zip'
    return ((to / app if several else to) if to else Path.home() / FOLDERS[app]) / NAME


def chosen(answer: str) -> list[str]:
    """'1 3', '1,3' or '' (all) as app names; [] when it makes no sense."""
    numbers = re.findall(r'\w+', answer) or ['4']
    if not all(n in ('1', '2', '3', '4') for n in numbers):
        return []
    return list(APPS) if '4' in numbers else [app for k, app in enumerate(APPS, 1) if str(k) in numbers]


def menu(to: Path | None) -> tuple[list[str], bool]:
    """(apps, update) as the user answers."""
    print('PaperMorph - new shape, same words\n\nWhat do you want to install?')
    print(*(f'  {k}  {name}' for k, name in enumerate(APPS.values(), 1)), '  4  all of them', sep='\n')
    try:
        apps = []
        while not apps:
            apps = chosen(input('Type one or more numbers, or press Enter for all: '))
        old = [app for app in apps if target_of(app, to, len(apps) > 1).exists()]
        update = bool(old) and input(f'Already there: {", ".join(APPS[app] for app in old)}. Write the new version over it? [Y/n] ').strip().lower() in ('', 'y', 'yes')
    except (EOFError, KeyboardInterrupt):
        raise SystemExit('\nNothing was installed.')
    print()
    return apps, update


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('app', nargs='*', help='all, claude, codex, desktop; none: a menu asks')
    ap.add_argument('--update', action='store_true', help='write over an earlier version')
    ap.add_argument('--to', type=Path, help='another skills folder, or another folder for the zip')
    ap.add_argument('--no-packages', action='store_true', help='do not install the Python packages')
    a = ap.parse_args()
    unknown = [app for app in a.app if app not in ('all', *APPS)]
    if unknown:
        ap.error(f'unknown app {", ".join(unknown)}: choose from all, {", ".join(APPS)}')
    apps, update = (list(APPS) if 'all' in a.app else list(dict.fromkeys(a.app)), a.update) if a.app else menu(a.to)
    failed = install(apps, a.to, update or a.update)
    if not a.no_packages and failed < len(apps) and set(apps) & set(FOLDERS):
        packages()
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
