#!/usr/bin/env bash
set -euo pipefail
runner_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
robot_project=$(cd -- "${ROBOCUP_PROJECT:-$runner_dir/../..}" && pwd)
python_runtime="$robot_project/PAcmaCS/venv/bin/python"
selected_robot_id=${1:-$("$python_runtime" -c 'import json,sys; print(json.load(open(sys.argv[1])).get("robot_id",0))' "$runner_dir/ball-tuning-state.json")}
ip -4 address show eno1 | rg -q '10\.0\.120\.112/24' || { echo 'eno1 needs the existing field address 10.0.120.112'; exit 1; }
(cd "$robot_project/PAcmaCS" && env VERSION="$(jq -r '.version' package.json)" CTRL=FB4 DIV=divC UID="$(id -u)" GID="$(id -g)" docker compose up -d pacmacs serviz_frontend)
if ! systemctl --user is-active --quiet robocup-ssl-field-view.service; then
  systemd-run --user --unit=robocup-ssl-field-view --collect "$python_runtime" "$runner_dir/field_view.py" --project "$robot_project" --interface 10.0.120.112
fi
if systemctl --user is-active --quiet robocup-ssl-auto-ball.service; then
  echo 'AUTO already running'; exit 0
fi
systemd-run --user --unit=robocup-ssl-auto-ball --collect --property=KillSignal=SIGINT --property=TimeoutStopSec=5 --property=Restart=no "$python_runtime" "$runner_dir/auto_ball.py" --project "$robot_project" --interface 10.0.120.112 --robot-id "$selected_robot_id"
