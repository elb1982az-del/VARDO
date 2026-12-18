#!/usr/bin/env bash
# Install VARDO launchers from this repository.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
chmod +x "$ROOT/bin/vardo" "$ROOT/panel.py" "$ROOT/one-shot.py"
ln -sfn "$ROOT/bin/vardo" /usr/local/bin/cairn
ln -sfn "$ROOT/bin/vardo" /usr/local/bin/vardo
echo "VARDO installed: /usr/local/bin/vardo -> $ROOT/bin/vardo"
echo "Next: uv sync --project $ROOT/cairn"
echo "      cp $ROOT/dispatch.vardo.example.yaml $ROOT/dispatch.yaml  # add your API key"
