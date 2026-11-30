#!/usr/bin/env bash
# One-command installer for macOS / Linux:   ./install.sh
# Creates a private virtual environment in ./.venv (inside THIS copy of the project)
# and installs the C5 prototype with all dependencies. Safe to re-run (it updates).
set -euo pipefail
cd "$(dirname "$0")"

PY=""
for cand in python3.13 python3.12 python3.11 python3.10 python3 python; do
  if command -v "$cand" >/dev/null 2>&1 && "$cand" -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' 2>/dev/null; then
    PY="$cand"; break
  fi
done
if [ -z "$PY" ]; then
  # fall back to any python3 >= 3.10 (e.g. 3.14)
  if command -v python3 >/dev/null 2>&1 && python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)'; then PY=python3; fi
fi
if [ -z "$PY" ]; then
  echo "ERROR: Python 3.10 or newer is required."
  echo "  macOS:  brew install python      (or download from https://www.python.org/downloads/)"
  echo "  Linux:  sudo apt install python3 python3-venv"
  exit 1
fi
echo ">> Using $("$PY" --version) ($PY)"

if [ ! -x .venv/bin/python ]; then
  echo ">> Creating virtual environment in .venv ..."
  "$PY" -m venv .venv
fi
echo ">> Installing C5 prototype and dependencies (this can take a minute) ..."
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -e ".[dev]"
chmod +x c5 run_gui.sh run_gui.command 2>/dev/null || true

echo ""
echo "Done. Try:"
echo "  ./c5 gui        # graphical interface in your browser"
echo "  ./c5            # interactive terminal menu"
echo "  ./c5 --help     # all commands"
