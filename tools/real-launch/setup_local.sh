#!/usr/bin/env bash
set -euo pipefail
runner_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if [[ $# -gt 1 || ${1:-} != '' && ${1:-} != --auto ]]; then
    echo 'Usage: setup_local.sh [--auto]' >&2
    exit 2
fi
python3 - "$runner_dir" "${1:-}" <<'PY'
import json
from pathlib import Path
import sys

directory = Path(sys.argv[1])
pairs = [(source, source.with_name(source.name.replace('.example.json', '.json')))
         for source in sorted(directory.glob('*.example.json'))]
if sys.argv[2] == '--auto':
    pairs.append((directory/'calibration'/'2026-10-04.json', directory/'ball-tuning-state.json'))
for source, target in pairs:
    if target.exists():
        print('Preserved:', target.name)
        continue
    data = json.loads(source.read_text())
    try:
        with target.open('x') as handle:
            handle.write(json.dumps(data, indent=2) + '\n')
        print('Created:', target.name)
    except FileExistsError:
        print('Preserved:', target.name)
PY
