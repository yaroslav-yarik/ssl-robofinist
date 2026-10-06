#!/usr/bin/env bash
set -euo pipefail
runner_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
robot_project=$(cd -- "${ROBOCUP_PROJECT:-$runner_dir/../..}" && pwd)
python_runtime="$robot_project/PAcmaCS/venv/bin/python"
if systemctl --user is-active --quiet robocup-ssl-auto-ball.service; then
  echo 'Current center-shot script is still running. Stop it separately before starting direct shots.' >&2
  exit 1
fi
if systemctl --user is-active --quiet robocup-ssl-direct-ball.service; then
  echo 'DIRECT already running'; exit 0
fi
if systemctl --user is-active --quiet robocup-ssl-baseline-3v3.service; then echo 'Stop baseline 3x3 before launching single-robot control.' >&2; exit 1; fi
selected_robot_id=${1:-$("$python_runtime" -c 'import json,sys; print(json.load(open(sys.argv[1]))["robot_id"])' "$runner_dir/selected-game.json")}
selected_team=$("$python_runtime" -c 'import json,sys; print(json.load(open(sys.argv[1]))["team"])' "$runner_dir/selected-game.json")
selected_polarity=$("$python_runtime" -c 'import json,sys; print(json.load(open(sys.argv[1]))["polarity"])' "$runner_dir/selected-game.json")
ip -4 address show eno1 | rg -q '10\.0\.120\.112/24' || { echo 'eno1 needs the existing field address 10.0.120.112'; exit 1; }
systemd-run --user --unit=robocup-ssl-direct-ball --collect --property=KillSignal=SIGINT --property=TimeoutStopSec=5 --property=Restart=no "$python_runtime" "$runner_dir/direct_ball.py" --project "$robot_project" --interface 10.0.120.112 --robot-id "$selected_robot_id" --team "$selected_team" --polarity "$selected_polarity"
