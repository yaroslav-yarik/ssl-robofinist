"""Existing Strategy('baseline') on real FB4; explicit team/IDs, raw wired vision."""
import argparse,fcntl,json,math,os,select,signal,socket,sys,time
from pathlib import Path
from types import SimpleNamespace
from command_gate import stopped
from vision_recovery import VisionRecovery
from formation import targets as formation_targets, command as formation_command
from ball_drill import wrap
from runtime_tuning import read_tuning
from fast_capture import accelerate_actions,ContactStop
from shot_choice import ShotChoice,action_target


def velocity_step(desired,previous,dt,limit=1000.,acceleration=2400.):
    magnitude=math.hypot(*desired)
    scale=min(1.,limit/max(1.,magnitude));desired=(desired[0]*scale,desired[1]*scale)
    dx,dy=desired[0]-previous[0],desired[1]-previous[1]
    amount=min(1.,acceleration*dt/max(1e-9,math.hypot(dx,dy)))
    return previous[0]+amount*dx,previous[1]+amount*dy


def angular_command(value,multiplier,limit=None):
    value*=multiplier
    return max(-limit,min(limit,value)) if limit is not None else value


def load_baseline(root,team,ids,attack,profile='baseline'):
    os.environ.update(IS_SIMULATOR_USED='False',TWO_TEAMS_PLAYING='False',DEBUG_MODE='False',COLOR=team,DIVISION='C',POLARITY=str(attack if team=='BLUE' else -attack),GK=str(min(ids)))
    sys.path.insert(0,str(root/'StrategyTemplate'))
    import environment.setup_environment as settings
    settings.USER_ENV_FILE=str(root/'StrategyTemplate'/'.env')
    settings.check_environment_existence=lambda:None  # Read stock .env without template synchronization writes.
    from bridge import const
    from bridge.auxiliary import fld
    from bridge.strategy.strategy import Strategy
    for i in const.CONTROL_MAPPING:const.CONTROL_MAPPING[i]=i if i in ids else -1
    field=fld.Field(const.Color[team]);field.game_state=const.State.RUN;field.active_team=const.Color.ALL
    assert round(field.enemy_goal.center.x)==attack*2250
    if profile=='defense-clear':
        from defensive_clear import DefensiveClearStrategy
        return field,DefensiveClearStrategy()
    return field,Strategy('baseline')


def main():
    p=argparse.ArgumentParser();p.add_argument('--project',required=True);p.add_argument('--interface',required=True)
    p.add_argument('--team',choices=('BLUE','YELLOW'),default='BLUE');p.add_argument('--ids',default='5,6,7');p.add_argument('--attack',type=int,choices=(-1,1),default=-1)
    p.add_argument('--profile',choices=('baseline','defense-clear'),default='defense-clear');p.add_argument('--formation',action='store_true');p.add_argument('--dry-run',action='store_true');p.add_argument('--seconds',type=float,default=0)
    a=p.parse_args();ids=tuple(sorted(map(int,a.ids.split(','))))
    if len(ids)!=3 or len(set(ids))!=3 or any(i not in range(16) for i in ids):p.error('Exactly three distinct IDs 0..15 required')
    root=Path(a.project);field,strategy=load_baseline(root,a.team,ids,a.attack,a.profile)
    from bridge import const
    from bridge.auxiliary import aux
    from bridge.router.actions.action import ActionDomain,ActionValues
    sys.path.insert(0,str(root/'PAcmaCS'/'transnet'));sys.path.insert(0,str(root/'PAcmaCS'/'control_decoder'))
    from strategy_bridge.pb.messages_robocup_ssl_wrapper_pb2 import SSL_WrapperPacket
    from control_models.footbot4 import FB4Decoder
    import subprocess
    stock=json.loads(subprocess.check_output([str(root/'PAcmaCS'/'venv'/'bin'/'python'),'-c','import json,yaml,sys; print(json.dumps(yaml.safe_load(open(sys.argv[1]))))',str(root/'PAcmaCS'/'config.yml')]))
    lock=open(root/'StrategyTemplate'/'.runner-BLUE.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    decoder=None if a.dry_run else FB4Decoder(stock,lambda *unused:None)
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);s.bind(('',10006));s.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,socket.inet_aton('224.5.23.2')+socket.inet_aton(a.interface));s.setblocking(False)
    def stop_signal(*unused):raise KeyboardInterrupt
    signal.signal(signal.SIGINT,stop_signal);signal.signal(signal.SIGTERM,stop_signal)
    directory=Path(__file__).parent;log=(directory/'baseline-3v3-events.jsonl').open('a',buffering=1)
    tuning=read_tuning(directory/'runtime-tuning.json');last_tuning=0.
    recovery=VisionRecovery(ids);contact_stop=ContactStop();shot_choice=ShotChoice()
    control_path=directory/'match-control.json'
    staging=a.formation; formation_started=time.monotonic()
    if staging:control_path.write_text(json.dumps({'mode':'formation'}))
    frames={};velocities={i:(0.,0.) for i in ids};rollers={i:0. for i in ids};last=time.monotonic();started=last;last_status=0.;previous=None
    print(f'{a.profile.upper()} {a.team} IDs={ids}, GK={min(ids)}, attack={a.attack:+d}X; continuous training RUN; dry_run={a.dry_run}',flush=True)
    try:
        while not a.seconds or time.monotonic()-started<a.seconds:
            select.select([s],[],[],.02)
            for _ in range(150):
                try:data,src=s.recvfrom(65535)
                except BlockingIOError:break
                if src[0]!='10.0.120.47':continue
                packet=SSL_WrapperPacket()
                try:packet.ParseFromString(data)
                except Exception:continue
                if not packet.HasField('detection'):continue
                d=packet.detection
                if d.frame_number<=frames.get(d.camera_id,-1):continue
                frames[d.camera_id]=d.frame_number;now=time.time()
                field.detection_get_time=now;field.last_update=now
                for color,rs in [(const.Color.BLUE,d.robots_blue),(const.Color.YELLOW,d.robots_yellow)]:
                    robots=field.b_team if color==const.Color.BLUE else field.y_team
                    for r in rs:
                        if r.confidence<.7 or not r.HasField('robot_id') or not r.HasField('orientation'):continue
                        if not 0<=r.robot_id<16 or not all(math.isfinite(v) for v in (r.x,r.y,r.orientation)):continue
                        if now<=robots[r.robot_id].last_update():continue  # Duplicate ID in same detection frame.
                        robots[r.robot_id].update(aux.Point(r.x,r.y),r.orientation,now)
                balls=[b for b in d.balls if b.confidence>=.7 and abs(b.x)<=2250 and abs(b.y)<=1500]
                if balls and now>field.ball.last_update():
                    b=max(balls,key=lambda b:b.confidence);field.update_ball(aux.Point(b.x,b.y),now)
            wall=time.time();now=time.monotonic()
            if now-last_tuning>.2:tuning=read_tuning(directory/'runtime-tuning.json');last_tuning=now
            dt=min(.05,max(0.,now-last));last=now
            for robot in field.all_bots:
                allowed=robot.color!=const.Color[a.team] or robot.r_id in ids
                robot.used(int(allowed and wall-robot.last_update()<.3))
            field.update_active_allies([r for r in field.allies if r.is_used() and r.r_id!=field.gk_id])
            field.update_active_enemies([r for r in field.enemies if r.is_used() and r.r_id!=field.enemy_gk_id])
            field.update_robot_with_ball(next((r for r in field.all_bots if r.is_used() and wall-field.ball.last_update()<.3 and field._is_ball_in(r)),None))
            actions=accelerate_actions(strategy.process(field),ids,min(ids));commands=[];roles={};live=[];angular_limits={}
            for rid in ids:
                robot=field.allies[rid];cmd=stopped(rid)
                if robot.is_used() and wall-field.detection_get_time<.3 and (wall-field.ball.last_update()<.3 or getattr(actions[rid],'allow_occlusion',False)):
                    live.append(rid);values=ActionValues();actions[rid].process(ActionDomain(field,const.State.RUN,True,robot),values)
                    world=(values.vel.x,values.vel.y);heading=robot.get_angle()
                    if values.beep:world=(world[0]*math.cos(heading)-world[1]*math.sin(heading),world[0]*math.sin(heading)+world[1]*math.cos(heading))
                    if all(math.isfinite(v) for v in (*world,values.angle)):
                        keeper_scale=tuning['goalkeeper_linear_multiplier'] if rid==min(ids) else (tuning['attacker_linear_multiplier'] if rid==strategy.attacker and not getattr(actions[rid],'keep_dribbler',False) else 1.)
                        world=tuple(v*keeper_scale for v in world)
                        velocity=velocity_step(world,velocities[rid],dt,limit=1000.*keeper_scale)
                        pos=robot.get_pos();ball=field.ball.get_pos()
                        velocity=contact_stop.apply(rid,(pos.x,pos.y,heading),(ball.x,ball.y),world,velocity,
                            enabled=not staging and rid==strategy.attacker and rid!=min(ids) and
                            wall-field.ball.last_update()<.3 and getattr(actions[rid],'capture_brake',False))
                        velocities[rid]=velocity
                        c,sin=math.cos(heading),math.sin(heading)
                        omega=-values.angle if values.beep else max(-2.,min(2.,2.*wrap(values.angle-heading)))
                        angular_limits[rid]=getattr(actions[rid],'angular_limit',None)
                        dx,dy=ball.x-pos.x,ball.y-pos.y
                        if wall-field.ball.last_update()<.3 and math.hypot(dx,dy)<=170 and dx*c+dy*sin>0 and abs(-dx*sin+dy*c)<=45:
                            angular_limits[rid]=.6
                        near=aux.dist(robot.get_pos(),field.ball.get_pos())<700 or getattr(actions[rid],'keep_dribbler',False)
                        rollers[rid]=min(15.,rollers[rid]+15.*dt) if near else 0.
                        cmd.update(forward_vel=velocity[0]*c+velocity[1]*sin,left_vel=-velocity[0]*sin+velocity[1]*c,angular_vel=-omega,
                                   dribbler_setting=int(rollers[rid]),kicker_setting=6,
                                   auto_kick_forward=values.auto_kick==1,kick_forward=bool(values.kick_forward))
                else:velocities[rid]=(0.,0.);rollers[rid]=0.;contact_stop.reset(rid)
                commands.append(SimpleNamespace(**cmd));roles[rid]='goalkeeper' if rid==min(ids) else strategy.roles.get(rid,'field')
            poses={i:(field.allies[i].get_pos().x,field.allies[i].get_pos().y,field.allies[i].get_angle()) for i in ids if field.allies[i].is_used()}
            ball_fresh=wall-field.ball.last_update()<.3
            handler=None
            if ball_fresh and poses:
                closest=min(poses,key=lambda i:aux.dist(field.allies[i].get_pos(),field.ball.get_pos()))
                if aux.dist(field.allies[closest].get_pos(),field.ball.get_pos())<250:handler=closest
                elif strategy.attacker in poses and aux.dist(field.allies[strategy.attacker].get_pos(),field.ball.get_pos())<700:handler=strategy.attacker
            wall_carry=any(getattr(actions[i],'allow_occlusion',False) for i in poses)
            chosen=recovery.apply(now,poses,ball_fresh or wall_carry,handler,{c.robot_id:vars(c) for c in commands})
            commands=[SimpleNamespace(**chosen[i]) for i in ids]
            for i in recovery.jobs:velocities[i]=(0.,0.);rollers[i]=0.;contact_stop.reset(i)
            if staging:
                try: requested=json.loads(control_path.read_text()).get('mode')
                except (OSError,ValueError): requested='formation'
                if requested=='match':
                    staging=False;recovery=VisionRecovery(ids);velocities={i:(0.,0.) for i in ids}
                else:
                    shot_choice.reset()
                    destinations=formation_targets(ids,a.attack);ready=[];commands=[]
                    for i in ids:
                        cmd=stopped(i)
                        if i in poses:
                            obstacles=[(r.get_pos().x,r.get_pos().y) for r in field.all_bots if r.is_used() and not (r.color==const.Color[a.team] and r.r_id==i)]
                            cmd,reached=formation_command(i,poses[i],destinations[i],a.attack,obstacles)
                            if i==min(ids):
                                cmd['forward_vel']*=tuning['goalkeeper_linear_multiplier'];cmd['left_vel']*=tuning['goalkeeper_linear_multiplier']
                            if reached:ready.append(i)
                            if now-formation_started>=60:cmd=stopped(i)
                        commands.append(SimpleNamespace(**cmd))
                    strategy.phase='ready' if len(ready)==len(ids) else ('formation-timeout' if now-formation_started>=60 else 'formation')
                    recovery=VisionRecovery(ids)
            else:
                control_path.write_text(json.dumps({'mode':'match'})) if not control_path.exists() else None
            for cmd in commands:
                cmd.angular_vel=angular_command(cmd.angular_vel,tuning['angular_multiplier'],None if staging or cmd.robot_id in recovery.jobs else angular_limits.get(cmd.robot_id))
            if a.profile=='defense-clear' and min(ids) in poses and min(ids) not in recovery.jobs:
                from defensive_clear import keeper_contains,keeper_project
                px,py,h=poses[min(ids)];cmd=next(c for c in commands if c.robot_id==min(ids))
                if keeper_contains(field,aux.Point(px,py)):
                    wx=cmd.forward_vel*math.cos(h)-cmd.left_vel*math.sin(h)
                    wy=cmd.forward_vel*math.sin(h)+cmd.left_vel*math.cos(h)
                    future=aux.Point(px+wx*.15,py+wy*.15)
                    if not keeper_contains(field,future):
                        target=keeper_project(field,future);wx=(target.x-px)/.15;wy=(target.y-py)/.15
                        cmd.forward_vel=wx*math.cos(h)+wy*math.sin(h);cmd.left_vel=-wx*math.sin(h)+wy*math.cos(h)

            if a.profile=='defense-clear':
                from defensive_clear import field_keeper_velocity
                for cmd in commands:
                    if cmd.robot_id==min(ids) or cmd.robot_id not in poses:continue
                    px,py,h=poses[cmd.robot_id];c,sin=math.cos(h),math.sin(h)
                    desired=aux.Point(cmd.forward_vel*c-cmd.left_vel*sin,cmd.forward_vel*sin+cmd.left_vel*c)
                    safe=field_keeper_velocity(field,aux.Point(px,py),desired)
                    cmd.forward_vel=safe.x*c+safe.y*sin;cmd.left_vel=-safe.x*sin+safe.y*c
                    if (safe-desired).mag()>1e-6:velocities[cmd.robot_id]=(safe.x,safe.y)
            if not staging:
                goal=field.enemy_goal.center
                for cmd in commands:
                    target=None if cmd.robot_id in recovery.jobs else action_target(actions[cmd.robot_id])
                    shot_choice.apply(cmd,target,(goal.x,goal.y),const.GOAL_DY)

            if decoder:decoder.process(SimpleNamespace(robot_commands=commands,isteamyellow=a.team=='YELLOW'))
            if now-last_status>.2:
                event=dict(time=wall,team=a.team,ids=ids,gk=min(ids),attack=a.attack,profile=a.profile,phase=strategy.phase,tuning=tuning,recovery=recovery.jobs,contact_hold=list(contact_stop.held),shot_mode=shot_choice.modes,last_handler=recovery.last_handler,roles=roles,visible=live,observed=[i for i in ids if field.allies[i].is_used()],commands=[vars(c) for c in commands],dry_run=a.dry_run)
                log.write(json.dumps(event)+'\n');label=(strategy.phase,tuple(live),tuple((i,j['stage']) for i,j in recovery.jobs.items()))
                if label!=previous:print(json.dumps({k:v for k,v in event.items() if k!='commands'}),flush=True);previous=label
                if not a.dry_run:
                    status=dict(team=a.team,robot_id=min(ids),robot_ids=ids,polarity=a.attack,state='moving' if live else 'wait',label=f'DEFENSE CLEAR 3x3 GK{min(ids)} FIELD{ids[1:]} / {strategy.phase}',updated=wall,dribbler=max(c.dribbler_setting for c in commands),kicker=max(c.kicker_setting for c in commands),speed=1000,target=None)
                    (directory/'motion-status.json').write_text(json.dumps(status))
                last_status=now
    except KeyboardInterrupt:pass
    finally:
        if decoder:
            for _ in range(20):decoder.process(SimpleNamespace(robot_commands=[SimpleNamespace(**stopped(i)) for i in ids],isteamyellow=a.team=='YELLOW'));time.sleep(.02)
            decoder.s_outbound_real_low.close();decoder.s_outbound_real_high.close()
            (directory/'motion-status.json').write_text(json.dumps(dict(team=a.team,robot_id=min(ids),robot_ids=ids,state='paused',label='BASELINE STOPPED',updated=time.time())))
        log.close();s.close();lock.close();print('STOP all selected robots; actuators OFF' if decoder else 'Dry run complete; no robot packets sent',flush=True)

if __name__=='__main__':main()
