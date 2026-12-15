#!/usr/bin/env bash
# Bundles LocalMind and its Python dependencies into dist/LocalMind/ with PyInstaller.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m pip install --quiet -r requirements.txt pyinstaller
rm -rf build/LocalMind dist/LocalMind
python3 -m PyInstaller --noconfirm --clean --windowed --name LocalMind \
    --add-data "localmind/assets:localmind/assets" \
    packaging/launcher.py
echo "Built dist/LocalMind/LocalMind"
