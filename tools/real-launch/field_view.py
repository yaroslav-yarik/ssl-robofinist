"""Join field multicast on the wired NIC and display the manual route in Serviz.

No robot commands or robot configuration changes are made here.
"""
import argparse
import json
from pathlib import Path
import select
import socket
import sys
import time
import zmq
from slow_drive import trajectory
from runtime_tuning import drawing_target

p=argparse.ArgumentParser()
p.add_argument('--project',required=True)
p.add_argument('--interface',required=True)
args=p.parse_args()
sys.path.insert(0,str(Path(args.project)/'PAcmaCS'/'transnet'))
from protopy.vision.ssl_vision_wrapper_pb2 import SSL_WrapperPacket
listeners=[]
for group,port in [('224.5.23.2',10006),('224.5.23.1',10003)]:
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    s.bind((group,port))
    s.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,
                 socket.inet_aton(group)+socket.inet_aton(args.interface))
    s.setblocking(False);listeners.append(s)
context=zmq.Context()
draw=context.socket(zmq.PUB);draw.setsockopt(zmq.LINGER,0)
draw.connect('ipc:///tmp/ether.draw.xsub')
telemetry=context.socket(zmq.PUB);telemetry.setsockopt(zmq.LINGER,0)
telemetry.connect('ipc:///tmp/ether.telemetry.xsub')
state_path=Path(__file__).with_name('motion-status.json')
last_draw=0;team_positions={};packet_count=0;last_vision=0
print('Field multicast joined on '+args.interface+'; no motion commands',flush=True)
while True:
    ready,_,_=select.select(listeners,[],[],.1)
    for s in ready:
        for _ in range(100):
            try:data,source=s.recvfrom(65535)
            except BlockingIOError:break
            if s.getsockname()[1]!=10006 or source[0]!='10.0.120.47':continue
            packet=SSL_WrapperPacket()
            try:packet.ParseFromString(data)
            except Exception:continue
            packet_count+=1;last_vision=time.monotonic()
            if packet.HasField('detection'):
                for color,rs in [('BLUE',packet.detection.robots_blue),('YELLOW',packet.detection.robots_yellow)]:
                    for r in rs:team_positions[(color,r.robot_id)]=(r.x,r.y,time.monotonic())
    now=time.monotonic()
    if now-last_draw<.2:continue
    last_draw=now
    try:state=json.loads(state_path.read_text())
    except (OSError,ValueError):state={'state':'paused'}
    if time.time()-state.get('updated',0)>1:state.update(state='paused',target=None)
    selected_id=state.get('robot_id',0)
    selected_team=state.get('team','BLUE')
    selected_pose=team_positions.get((selected_team,selected_id))
    blue0=selected_pose[:2] if selected_pose and now-selected_pose[2]<.3 else None
    route=trajectory(4500,3000)
    shapes=[{'type':'line','x_list':[-1950,1950],'y_list':[0,0],'color':'#FFD166','width':3}]
    for label,x,y in route[-4:]:
        shapes.extend([{'type':'circle','x':x,'y':y,'radius':60,'color':'#C080FF'},
                       {'type':'text','x':x,'y':y+90,'text':label,'font_size':65,'align':'middle','color':'#C080FF'}])
    target=drawing_target(state)
    if blue0 and target is not None:
        tx,ty=target
        shapes.extend([{'type':'line','x_list':[blue0[0],tx],'y_list':[blue0[1],ty],'color':'#FF8020','width':5},
                       {'type':'circle','x':tx,'y':ty,'radius':70,'color':'#FF8020'}])
    shapes.append({'type':'text','x':0,'y':1320,'text':f'{selected_team} {selected_id}: '+state.get('label',state['state']).upper(),
                   'font_size':90,'align':'middle','color':'#FFFFFF'})
    draw.send_json({'REAL_TEST_PLAN':{'data':shapes,'is_visible':True}})
    telemetry.send_json({'REAL MANUAL TEST':f"State: {state.get('label',state['state'])}\n{selected_team} {selected_id} only; FB4 existing config\nRequested speed <={state.get('speed',300)}mm/s\nDribbler: {state.get('dribbler',0)}; lower kicker setting: {state.get('kicker',0)}\nVision age: {now-last_vision:.2f}s; packets: {packet_count}"})
