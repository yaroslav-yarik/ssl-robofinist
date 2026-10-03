"""Manage the continuous local demo via a user systemd service."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];UNIT='robocup-ssl-demo.service'
p=argparse.ArgumentParser();p.add_argument('action',choices=['start','stop','restart','status']);p.add_argument('--blue',default='football',choices=['adaptive','adaptive-free','attack-map','football','adaptive-old','baseline']);p.add_argument('--yellow',default='baseline',choices=['adaptive','adaptive-free','attack-map','football','adaptive-old','baseline']);a=p.parse_args()
def active():return subprocess.run(['systemctl','--user','is-active','--quiet',UNIT]).returncode==0
if a.action in ('stop','restart'):
    subprocess.run(['systemctl','--user','stop',UNIT],check=True)
if a.action in ('start','restart'):
    if active():print('Demo already running')
    else:
        sys.path.insert(0,str(ROOT/'tools'));from train import assert_idle
        assert_idle()
        subprocess.run(['systemd-run','--user','--unit='+UNIT,'--collect','--property=Restart=on-failure','--property=RestartSec=3','--property=TimeoutStopSec=12','--working-directory='+str(ROOT),str(ROOT/'PAcmaCS/venv/bin/python'),'-u',str(ROOT/'tools/demo.py'),'--blue',a.blue,'--yellow',a.yellow],check=True)
if a.action=='status':
    subprocess.run(['systemctl','--user','status','--no-pager',UNIT])
    path=ROOT/'.runtime/live-match.json'
    if path.exists():print(path.read_text())
