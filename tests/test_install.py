"""The installer writes a complete skill and touches nothing without --update."""
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def install(*args, answer=''):
    return subprocess.run([sys.executable, str(HERE.parent / 'install.py'), '--no-packages', *map(str, args)], capture_output=True, text=True, input=answer)


def test_folder_is_complete_and_runs():
    for app in ('claude', 'codex'):
        with tempfile.TemporaryDirectory() as tmp:
            done = install(app, '--to', tmp)
            assert done.returncode == 0, done.stderr
            skill = Path(tmp) / 'papermorph'
            assert (skill / 'SKILL.md').is_file() and (skill / 'agents/openai.yaml').is_file() and (skill / 'assets/logo.svg').is_file() and (skill / 'LICENSE').is_file() and not (skill / 'tests').exists()
            assert subprocess.run([sys.executable, str(skill / 'scripts/morph.py'), '--help'], capture_output=True).returncode == 0
            (skill / 'SKILL.md').write_text('mine', encoding='utf-8')
            assert install(app, '--to', tmp).returncode and (skill / 'SKILL.md').read_text(encoding='utf-8') == 'mine'
            assert install(app, '--to', tmp, '--update').returncode == 0 and (skill / 'SKILL.md').read_text(encoding='utf-8') != 'mine'


def test_all_installs_every_app_and_one_failure_stops_no_other():
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'claude/papermorph').mkdir(parents=True)
        done = install('all', '--to', tmp)
        assert done.returncode == 1 and 'Claude Code: NOT DONE' in done.stdout, done.stdout + done.stderr
        assert (Path(tmp) / 'codex/papermorph/SKILL.md').is_file() and (Path(tmp) / 'papermorph.zip').is_file()
        assert install('all', '--to', tmp, '--update').returncode == 0 and (Path(tmp) / 'claude/papermorph/SKILL.md').is_file()


def test_the_menu_installs_what_is_chosen():
    with tempfile.TemporaryDirectory() as tmp:
        assert install('--to', tmp, answer='9\n1, 3\n').returncode == 0  # a wrong number is asked again
        assert (Path(tmp) / 'claude/papermorph/SKILL.md').is_file() and (Path(tmp) / 'papermorph.zip').is_file() and not (Path(tmp) / 'codex').exists()
        (Path(tmp) / 'claude/papermorph/SKILL.md').write_text('mine', encoding='utf-8')
        assert install('--to', tmp, answer='1 2\nn\n').returncode == 1 and (Path(tmp) / 'claude/papermorph/SKILL.md').read_text(encoding='utf-8') == 'mine'
        assert install('--to', tmp, answer='\n\n').returncode == 0 and (Path(tmp) / 'claude/papermorph/SKILL.md').read_text(encoding='utf-8') != 'mine'
        assert 'Nothing was installed' in install('--to', tmp).stderr


def test_a_git_clone_is_left_alone():
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'papermorph/.git').mkdir(parents=True)
        assert 'pull' in install('codex', '--to', tmp, '--update').stdout


def test_zip_has_one_folder_with_the_skill():
    with tempfile.TemporaryDirectory() as tmp:
        assert install('desktop', '--to', tmp).returncode == 0
        names = zipfile.ZipFile(Path(tmp) / 'papermorph.zip').namelist()
        assert 'papermorph/SKILL.md' in names and all(n.startswith('papermorph/') and '__pycache__' not in n and '/target/' not in n for n in names)


if __name__ == '__main__':
    from test_convert import run_all
    sys.exit(run_all(globals()))
