#!/bin/sh
# Install PaperMorph on Linux or macOS.
#   curl -fsSL https://raw.githubusercontent.com/youssefmohana/PaperMorph/main/install.sh | sh
#   sh install.sh                    a menu asks what to install
#   sh install.sh all --update       the same words as install.py takes
# It downloads PaperMorph to a temporary folder, starts install.py there and removes that folder again.
set -eu

SOURCE=https://github.com/youssefmohana/PaperMorph/archive/refs/heads/main.tar.gz

fail() { echo "PaperMorph was not installed: $1" >&2; exit 1; }

python=
for name in python3 python; do
    if command -v "$name" >/dev/null 2>&1 && "$name" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
        python=$name
        break
    fi
done
[ -n "$python" ] || fail "it needs Python 3.10 or newer (Ubuntu: sudo apt install python3 python3-pip; macOS: brew install python)"

here=$(dirname -- "$0")
if [ -f "$here/install.py" ] && [ -f "$here/SKILL.md" ]; then
    folder=$here  # started from a download of PaperMorph
else
    folder=$(mktemp -d)
    trap 'rm -rf "$folder"' EXIT
    trap 'exit 130' INT TERM
    echo "Downloading PaperMorph..."
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL "$SOURCE" -o "$folder/papermorph.tar.gz" || fail "the download did not work"
    elif command -v wget >/dev/null 2>&1; then
        wget -qO "$folder/papermorph.tar.gz" "$SOURCE" || fail "the download did not work"
    else
        fail "it needs curl or wget"
    fi
    tar -xzf "$folder/papermorph.tar.gz" -C "$folder" --strip-components=1 || fail "the download is damaged"
fi

if [ $# -eq 0 ] && [ ! -t 0 ]; then  # "curl | sh": the script itself is the input, so the menu reads the keyboard
    if (: </dev/tty) 2>/dev/null; then
        "$python" "$folder/install.py" </dev/tty
    else
        "$python" "$folder/install.py" all
    fi
else
    "$python" "$folder/install.py" "$@"
fi
