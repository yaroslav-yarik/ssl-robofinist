#!/usr/bin/env bash
set -euo pipefail
runner_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
robot_project=$(cd -- "${ROBOCUP_PROJECT:-$runner_dir/../..}" && pwd)
robot_team=${1:-BLUE}
robot_ids=${2:-5,6,7}
robot_attack=${3:--1}
robot_extra=()
if [[ ${4:-} == formation ]]; then robot_extra+=(--formation); fi
[[ $robot_team == BLUE || $robot_team == YELLOW ]] || { echo 'Team must be BLUE or YELLOW'; exit 1; }
[[ $robot_attack == 1 || $robot_attack == -1 ]] || { echo 'Attack must be 1 or -1'; exit 1; }
field_address=$(/usr/sbin/ip -4 address show eno1)
[[ $field_address == *'10.0.120.112/24'* ]] || { echo 'Field network address missing'; exit 1; }
if ! systemctl --user is-active --quiet robocup-ssl-field-view.service; then
    systemd-run --user --unit=robocup-ssl-field-view --collect --property=Restart=on-failure --property=RestartSec=2 "$robot_project/PAcmaCS/venv/bin/python" "$runner_dir/field_view.py" --project "$robot_project" --interface 10.0.120.112
fi
if ! systemctl --user is-active --quiet robocup-ssl-stop-button.service; then
    systemd-run --user --unit=robocup-ssl-stop-button --collect /usr/bin/python3 "$runner_dir/stop_server.py"
fi
if systemctl --user is-active --quiet robocup-ssl-baseline-3v3.service; then echo 'BASELINE 3x3 already active'; exit 0; fi
systemctl --user stop robocup-ssl-direct-ball.service 2>/dev/null || true
systemctl --user stop robocup-ssl-auto-ball.service 2>/dev/null || true
systemd-run --user --unit=robocup-ssl-baseline-3v3 --collect --property=KillSignal=SIGINT --property=TimeoutStopSec=5 --property=Restart=no "$robot_project/StrategyTemplate/.venv/bin/python" "$runner_dir/baseline_3v3.py" --project "$robot_project" --interface 10.0.120.112 --team "$robot_team" --ids "$robot_ids" --attack "$robot_attack" "${robot_extra[@]}"
