"""Bounded manual trajectory for BLUE 0 using the existing PAcmaCS FB4 config."""
import argparse
import fcntl
import json
import math
from pathlib import Path
import select
import signal
import socket
import sys
import time
from types import SimpleNamespace

from command_gate import stopped


def local_velocity(dx, dy, heading, speed=150):
    distance = math.hypot(dx, dy)
    scale = min(speed, distance*.7)/max(distance, 1)
    x, y = dx*scale, dy*scale
    return x*math.cos(heading)+y*math.sin(heading), -x*math.sin(heading)+y*math.cos(heading)


def trajectory(length, width):
    x, y = length/2-300, width/2-300
    return [('own_goal', -x, 0), ('goal_to_goal', x, 0),
            ('square_start', -400, -400), ('square_1', 400, -400),
            ('square_2', 400, 400), ('square_3', -400, 400), ('square_close', -400, -400),
            ('corner_1', x, y), ('corner_2', -x, y),
            ('corner_3', -x, -y), ('corner_4', x, -y)]


def ramp_velocity(dx,dy,previous,dt,speed,acceleration):
    distance=math.hypot(dx,dy)
    wanted=min(speed,math.sqrt(2*.9*acceleration*max(distance-40,0)))
    target=(dx*wanted/max(distance,1),dy*wanted/max(distance,1))
    delta=(target[0]-previous[0],target[1]-previous[1])
    magnitude=math.hypot(*delta)
    scale=min(1,acceleration*max(0,min(dt,.05))/max(magnitude,1e-9))
    return previous[0]+delta[0]*scale,previous[1]+delta[1]*scale


def phase_speed(previous,dt,speed,acceleration,braking):
    step=acceleration*max(0,min(dt,.05))
    return max(0,previous-step) if braking else min(speed,previous+step)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--project', required=True)
    p.add_argument('--interface', required=True)
    p.add_argument('--vision-source', required=True)
    p.add_argument('--observe-only', action='store_true')
    p.add_argument('--skip-response-check', action='store_true')
    p.add_argument('--speed', type=float, default=150)
    p.add_argument('--waypoint', choices=[name for name,x,y in trajectory(4500,3000)])
    p.add_argument('--trial', action='store_true')
    p.add_argument('--acceleration',type=float,default=2400)
    p.add_argument('--full-field',action='store_true')
    p.add_argument('--center-brake',action='store_true')
    args=p.parse_args()
    max_speed=4000 if args.trial else 300
    if not math.isfinite(args.speed) or not 0<args.speed<=max_speed:p.error(f'Speed must be between 0 and {max_speed}mm/s')
    if not math.isfinite(args.acceleration) or not 0<args.acceleration<=6000:p.error('Acceleration must be between 0 and 6000mm/s2')
    root=Path(args.project)
    sys.path.insert(0,str(root/'PAcmaCS'/'control_decoder'))
    sys.path.insert(0,str(root/'PAcmaCS'/'transnet'))
    import yaml
    from control_models.footbot4 import FB4Decoder
    from protopy.vision.ssl_vision_wrapper_pb2 import SSL_WrapperPacket
    config=yaml.safe_load((root/'PAcmaCS'/'config.yml').read_text())
    listener=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    listener.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    listener.bind(('',10006))
    listener.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,
                       socket.inet_aton('224.5.23.2')+socket.inet_aton(args.interface))
    listener.setblocking(False)
    positions={}; frames={}; geometry=None

    def receive(wait=.025):
        nonlocal geometry
        ready,_,_=select.select([listener],[],[],wait)
        if not ready:return
        # Bound queue processing so a flood cannot delay the safety loop.
        for _ in range(200):
            try:data,address=listener.recvfrom(65535)
            except BlockingIOError:break
            if address[0]!=args.vision_source:continue
            packet=SSL_WrapperPacket()
            try:packet.ParseFromString(data)
            except Exception:continue
            now=time.monotonic()
            if packet.HasField('geometry'):
                geometry=(packet.geometry.field.field_length,packet.geometry.field.field_width)
            if not packet.HasField('detection'):continue
            d=packet.detection
            if d.frame_number<=frames.get(d.camera_id,-1):continue
            frames[d.camera_id]=d.frame_number
            for color,robots in [('BLUE',d.robots_blue),('YELLOW',d.robots_yellow)]:
                for r in robots:
                    if r.confidence<.7 or not r.HasField('robot_id') or not r.HasField('orientation'):continue
                    values=(r.x,r.y,r.orientation)
                    if all(math.isfinite(v) for v in values):positions[(color,r.robot_id)]=(*values,now)

    deadline=time.monotonic()+6
    while time.monotonic()<deadline:
        receive(.1)
        if geometry and ('BLUE',0) in positions:break
    if args.observe_only:
        observe_end=time.monotonic()+3
        while time.monotonic()<observe_end:receive(.1)
    pose=positions.get(('BLUE',0))
    if not pose or time.monotonic()-pose[3]>.3 or geometry!=(4500,3000):
        raise RuntimeError(f'No fresh BLUE 0 or unexpected geometry: {geometry}, pose={pose}')
    print(json.dumps({'mode':'OBSERVE','geometry':geometry,'robots':{
        f'{c}{rid}':list(v[:3]) for (c,rid),v in positions.items()},
        'configured_base_for_ID0':config['control_decoder']['fb4_ip_low'],
        'route':trajectory(*geometry)},ensure_ascii=False),flush=True)
    if args.observe_only:return

    lock=open(root/'StrategyTemplate'/'.runner-BLUE.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    decoder=FB4Decoder(config,lambda *unused:None)
    def send(forward=0.,left=0.):
        cmd=stopped(0);cmd.update(forward_vel=forward,left_vel=left)
        decoder.process(SimpleNamespace(robot_commands=[SimpleNamespace(**cmd)],isteamyellow=False))
    def interrupt(*unused):raise KeyboardInterrupt
    signal.signal(signal.SIGINT,interrupt);signal.signal(signal.SIGTERM,interrupt)
    completed=[]
    samples=[];trial_peak=0
    status_path=Path(__file__).with_name('motion-status.json')
    def status(state,target=None,label=None):
        pending=status_path.with_suffix('.tmp')
        pending.write_text(json.dumps({'state':state,'target':target,'label':label,'speed':args.speed,'updated':time.time()}))
        pending.replace(status_path)
    try:
        send()
        # Verify the physical response before starting the long path.
        start=positions[('BLUE',0)]
        probe_x=start[0]-200 if start[0]>0 else start[0]+200
        route=trajectory(*geometry)
        if args.waypoint:route=[point for point in route if point[0]==args.waypoint]
        if args.trial:
            side=1950 if start[0]>=0 else -1950
            route=[('trial_start',side,0),('speed_profile',-side,0) if args.center_brake else (('board_to_board',-side,0) if args.full_field else ('board_to_center',0,0))]
        if not args.skip_response_check:route.insert(0,('response_check',probe_x,start[1]))
        for label,tx,ty in route:
            start=positions[('BLUE',0)];begin=time.monotonic();last_report=0;prev=start
            stage_speed=300 if label=='trial_start' else args.speed
            stage_acceleration=500 if label=='trial_start' else args.acceleration
            if label=='trial_start' and abs(start[0])>2100:stage_speed,stage_acceleration=100,200
            previous_velocity=(0.,0.);last_command=time.monotonic();measured_prev=start
            profile_speed=0.;braking=False;profile_phase='ACCEL';brake_started=None
            direction=-1 if start[0]>0 else 1
            timeout=math.hypot(tx-start[0],ty-start[1])/70+12
            print(f'TARGET {label} ({tx:.0f},{ty:.0f}) cap={stage_speed:.0f}mm/s acceleration={stage_acceleration:.0f}mm/s2',flush=True)
            while True:
                receive()
                now=time.monotonic();pose=positions[('BLUE',0)]
                if now-pose[3]>.3:raise RuntimeError('Vision lost for BLUE 0: stopped')
                x,y,heading,stamp=pose
                inward_recovery=(label=='trial_start' and abs(x)<geometry[0]/2-90 and abs(tx)<abs(x) and abs(y)<geometry[1]/2-150)
                if (abs(x)>geometry[0]/2-150 or abs(y)>geometry[1]/2-150) and not inward_recovery:
                    raise RuntimeError('Robot too close to field boundary: stopped')
                if stamp>prev[3]+.04:
                    measured=math.hypot(x-prev[0],y-prev[1])/(stamp-prev[3])
                    if measured>max(500,stage_speed*1.8):raise RuntimeError(f'Unexpected speed {measured:.0f}mm/s: stopped')
                    prev=pose
                if stamp-measured_prev[3]>=.2:
                    observed=math.hypot(x-measured_prev[0],y-measured_prev[1])/(stamp-measured_prev[3])
                    if label in ('board_to_center','board_to_board','speed_profile'):trial_peak=max(trial_peak,observed)
                    measured_prev=pose
                distance=math.hypot(tx-x,ty-y)
                profile_finished=label=='speed_profile' and braking and profile_speed==0
                if profile_finished or (label!='speed_profile' and distance<60):
                    send();completed.append(label);print(f'REACHED {label} ({x:.0f},{y:.0f})',flush=True)
                    time.sleep(.3);break
                vx,vy=(tx-x)/distance,(ty-y)/distance
                for key,other in positions.items():
                    if key==('BLUE',0) or now-other[3]>.3:continue
                    rx,ry=other[0]-x,other[1]-y
                    along=rx*vx+ry*vy;cross=abs(rx*vy-ry*vx)
                    horizon=max(450,stage_speed**2/(2*stage_acceleration)+300)
                    if math.hypot(rx,ry)<300 or (0<along<horizon and cross<300):
                        raise RuntimeError(f'Path obstructed by {key} at ({other[0]:.0f},{other[1]:.0f}): stopped')
                if now-begin>2.5 and math.hypot(x-start[0],y-start[1])<25:
                    raise RuntimeError('No motion response. Existing config ID0 -> '+config['control_decoder']['fb4_ip_low']+'. No address changes attempted.')
                if now-begin>timeout:raise RuntimeError('Waypoint timeout: stopped')
                if label=='speed_profile':
                    if direction*x>=0 and not braking:
                        braking=True;brake_started=now
                        print(f'PHASE BRAKE at ({x:.0f},{y:.0f})',flush=True)
                    profile_speed=phase_speed(profile_speed,now-last_command,stage_speed,stage_acceleration,braking)
                    new_phase='BRAKE' if braking else ('CRUISE' if profile_speed>=stage_speed else 'ACCEL')
                    if new_phase!=profile_phase:
                        profile_phase=new_phase;print('PHASE '+profile_phase,flush=True)
                    wx=direction*profile_speed
                    wy=max(-80,min(80,-y*.7)) if profile_speed>0 else 0
                    previous_velocity=(wx,wy)
                    send(wx*math.cos(heading)+wy*math.sin(heading),-wx*math.sin(heading)+wy*math.cos(heading))
                    last_command=now
                elif args.trial:
                    previous_velocity=ramp_velocity(tx-x,ty-y,previous_velocity,now-last_command,stage_speed,stage_acceleration)
                    wx,wy=previous_velocity
                    send(wx*math.cos(heading)+wy*math.sin(heading),-wx*math.sin(heading)+wy*math.cos(heading))
                    last_command=now
                else:send(*local_velocity(tx-x,ty-y,heading,stage_speed))
                samples.append({'time':time.time(),'stage':label,'phase':profile_phase if label=='speed_profile' else None,'x':x,'y':y,'command_world':previous_velocity})
                status('moving',(tx,ty),label)
                if now-last_report>5:
                    print(f'PROGRESS {label} pos=({x:.0f},{y:.0f}) remaining={distance:.0f}mm',flush=True);last_report=now
        print('COMPLETE '+','.join(completed),flush=True)
        if args.trial:print(f'TRIAL peak_speed_200ms={trial_peak:.0f}mm/s requested={args.speed:.0f} acceleration_limit={args.acceleration:.0f}',flush=True)
    finally:
        for _ in range(20):send();time.sleep(.02)
        status('paused')
        if args.trial:
            output=Path(__file__).with_name('trial-'+time.strftime('%Y%m%d-%H%M%S')+'.json')
            output.write_text(json.dumps({'requested_speed':args.speed,'requested_acceleration':args.acceleration,
                'completed':completed,'peak_speed_200ms':trial_peak,'samples':samples},ensure_ascii=False))
            print('TRIAL_RESULT '+str(output),flush=True)
        decoder.s_outbound_real_low.close();decoder.s_outbound_real_high.close()
        listener.close();lock.close()
        print('STOP sent to BLUE 0; completed='+','.join(completed),flush=True)


if __name__=='__main__':main()
