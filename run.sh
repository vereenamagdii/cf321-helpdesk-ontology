#!/usr/bin/env bash
# One-step launcher for macOS / Linux.
# Creates a virtual environment, installs the requirements and starts the app.
set -e
cd "$(dirname "$0")"

if ! command -v java >/dev/null 2>&1; then
  echo "Java is required: HermiT, the reasoner, runs on Java."
  echo "Install Java 11 or newer (for example https://adoptium.net) and run this file again."
  exit 1
fi

PY=python3
if ! command -v python3 >/dev/null 2>&1; then
  PY=python
fi

if [ ! -d .venv ]; then
  echo "Creating the virtual environment..."
  "$PY" -m venv .venv
fi

. .venv/bin/activate
echo "Installing the requirements..."
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

echo
echo "Smart IT Help Desk is starting on http://127.0.0.1:5000"
echo "Press Ctrl+C to stop it."
echo
python app.py
