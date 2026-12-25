"""Install PaperMorph as a skill.

usage: python install.py claude     copy it to ~/.claude/skills/papermorph   (Claude Code)
       python install.py codex      copy it to ~/.agents/skills/papermorph   (Codex)
       python install.py desktop    make papermorph.zip to upload in Claude Desktop or claude.ai

Run it again with --update after you downloaded a new version. Only files of PaperMorph are written; nothing is deleted."""
import argparse
import re
import shutil
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = 'papermorph'
FOLDERS = {'claude': '.claude/skills', 'codex': '.agents/skills'}
PARTS = ('SKILL.md', 'README.md', 'requirements.txt', 'agents', 'references', 'scripts', 'engine/Cargo.toml', 'engine/Cargo.lock', 'engine/src')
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


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('app', choices=(*FOLDERS, 'desktop'))
    ap.add_argument('--update', action='store_true', help='write over an earlier version')
    ap.add_argument('--to', type=Path, help='another skills folder, or another folder for the zip')
    a = ap.parse_args()
    if a.app == 'desktop':
        path = (a.to or Path.cwd()) / f'{NAME}.zip'
        make_zip(path, a.update)
        print(f'made {path}\nNow open Claude > Customize > Skills > + > Create skill > Upload a skill, and choose this file.')
        return
    target = (a.to or Path.home() / FOLDERS[a.app]) / NAME
    copy_skill(target, a.update)
    print(f'installed in {target}\nPython packages: "{sys.executable}" -m pip install -r "{target / "requirements.txt"}"')
    print(f'Start it with {"/" if a.app == "claude" else "$"}{NAME}')


if __name__ == '__main__':
    main()
