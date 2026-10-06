#!/usr/bin/env bash
set -euo pipefail
runner_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if systemctl --user is-active --quiet robocup-ssl-baseline-3v3.service || systemctl --user is-active --quiet robocup-ssl-direct-ball.service || systemctl --user is-active --quiet robocup-ssl-auto-ball.service; then
  echo 'Stop robot control before switching teams.' >&2; exit 1
fi
python3 - "$runner_dir" "${1:-BLUE}" "${2:-6}" <<'PY'
from pathlib import Path
import sys,json,time
p=Path(sys.argv[1]);team=sys.argv[2].upper();robot_id=int(sys.argv[3])
if team not in ('BLUE','YELLOW') or not 0<=robot_id<=15:raise SystemExit('Usage: select_game.sh BLUE|YELLOW [ID 0..15]')
s=json.loads((p/'games'/f'{team.lower()}.json').read_text());s['robot_id']=robot_id
(p/'selected-game.json').write_text(json.dumps(s,indent=2)+'\n')
(p/'motion-status.json').write_text(json.dumps(dict(team=team,polarity=s['polarity'],robot_id=robot_id,state='paused',updated=time.time(),label=f'{team}{robot_id} READY / ATTACK {s["polarity"]:+d}X / STOPPED',dribbler=0,kicker=0,autokick=False)))
print(f'Selected {team}{robot_id}, attack {s["polarity"]:+d}X; control stays OFF')
PY
