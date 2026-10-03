"""Continuous simulator drill with bounded logs and source reloads (not a referee)."""
import argparse,fcntl,hashlib,json,logging,math,os,random,signal,subprocess,time
from logging.handlers import RotatingFileHandler
from pathlib import Path
import zmq
from train import ROOT,assert_idle,send,stop,grSim_Packet,SSL_WrapperPacket
from arena import arena_event
from match_stats import MatchStats


def source_hash():
    root=ROOT/'StrategyTemplate'
    h=hashlib.sha256()
    for p in sorted([root/'main.py',root/'.env',*list((root/'bridge').rglob('*.py'))]):
        if p.exists():h.update(str(p.relative_to(root)).encode());h.update(p.read_bytes())
    return h.hexdigest()


def reset_round(rng):
    robots=[(False,0,-2050,0,0),(False,1,-700,-800,0),(False,2,-700,800,0),
            (True,0,2050,0,180),(True,1,700,-800,180),(True,2,700,800,180)]
    while True:
        x,y=rng.uniform(-1400,1400),rng.uniform(-1000,1000)
        if all(math.hypot(x-r[2],y-r[3])>250 for r in robots):break
    p=grSim_Packet();p.replacement.ball.x=x/1000;p.replacement.ball.y=y/1000
    p.replacement.ball.vx=0;p.replacement.ball.vy=0
    for yellow,i,rx,ry,angle in robots:
        b=p.replacement.robots.add();b.id=i;b.yellowteam=yellow;b.turnon=True
        b.x=rx/1000;b.y=ry/1000;b.dir=angle
    stop();send(p)
    return [x,y]


def end_runner(runner):
    if runner is not None and runner.poll() is None:
        os.killpg(runner.pid,signal.SIGINT)
        try:runner.wait(timeout=4)
        except subprocess.TimeoutExpired:os.killpg(runner.pid,signal.SIGKILL);runner.wait()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--blue',choices=['adaptive','adaptive-free','attack-map','football','adaptive-old','baseline'],default='football')
    ap.add_argument('--yellow',choices=['adaptive','adaptive-free','attack-map','football','adaptive-old','baseline'],default='baseline')
    ap.add_argument('--seed',type=int,default=42)
    ap.add_argument('--stall-seconds',type=float,default=15)
    ap.add_argument('--overlap-seconds',type=float,default=1,help='reset a sustained invalid ball/body overlap; 0 disables')
    ap.add_argument('--round-seconds',type=float,default=90)
    ap.add_argument('--duration',type=float,default=0,help='0 means unlimited')
    args=ap.parse_args()
    if args.stall_seconds<=0 or args.round_seconds<=0 or args.duration<0 or args.overlap_seconds<0:ap.error('invalid duration')
    runtime=ROOT/'.runtime';runtime.mkdir(exist_ok=True)
    lock=open(ROOT/'.training.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    assert_idle()
    (runtime/'demo.pid').write_text(str(os.getpid())+'\n')
    (runtime/'demo-info.json').write_text(json.dumps({'pid':os.getpid(),'service':'robocup-ssl-demo.service','started':time.strftime('%Y-%m-%d %H:%M:%S'),'log':str(runtime/'live-match.log'),'duration':'unlimited'},indent=2))
    log=logging.getLogger('live');log.setLevel(logging.INFO)
    handler=RotatingFileHandler(runtime/'live-match.log',maxBytes=1_000_000,backupCount=3)
    handler.setFormatter(logging.Formatter('%(asctime)s %(message)s'));log.addHandler(handler)
    ctx=zmq.Context();vision=ctx.socket(zmq.SUB);vision.setsockopt(zmq.SUBSCRIBE,b'')
    vision.setsockopt(zmq.CONFLATE,1);vision.connect('tcp://127.0.0.1:4242')
    state={'pid':os.getpid(),'mode':'debug-run-demo','blue':args.blue,'yellow':args.yellow,
           'round':0,'goals_blue':0,'goals_yellow':0,'outs':0,'stalls':0,'physics_resets':0,'timed_resets':0,'reloads':0,'running':True,'boards':True,'escapes':0}
    score_path=runtime/'match-score.json'
    prior_path=score_path if score_path.exists() else runtime/'live-match.json'
    if prior_path.exists():
        try:
            prior=json.loads(prior_path.read_text())
            if prior.get('blue')==args.blue and prior.get('yellow')==args.yellow:
                for key in ('goals_blue','goals_yellow'):state[key]=max(0,int(prior.get(key,0)))
        except (ValueError,TypeError):log.warning('Ignoring invalid saved score')
    statistics=MatchStats(prior.get('stats')) if prior_path.exists() and 'prior' in locals() and prior.get('blue')==args.blue and prior.get('yellow')==args.yellow else MatchStats()
    if not statistics.started_at:statistics.started_at=time.strftime('%Y-%m-%d %H:%M:%S')
    events=ctx.socket(zmq.SUB);events.setsockopt(zmq.SUBSCRIBE,b'');events.connect('ipc:///tmp/ether.telemetry.xpub')
    score_pub=ctx.socket(zmq.PUB);score_pub.connect('ipc:///tmp/ether.telemetry.xsub')
    runner=None;stream=None;rng=random.Random(args.seed);owned=False
    start=time.monotonic();last_frame=start;next_state=0;next_hash=0;digest=source_hash()
    anchor=None;last_progress=start;round_start=start;last_ball_seen=start;robot_cache={};overlap_since=None;previous_ball=None
    def publish():
        state['stats']=statistics.snapshot()
        state['updated_at']=time.strftime('%Y-%m-%d %H:%M:%S')
        tmp=runtime/'live-match.json.tmp';tmp.write_text(json.dumps(state,indent=2));tmp.replace(runtime/'live-match.json')
        score={key:state[key] for key in ('blue','yellow','goals_blue','goals_yellow','stats')}
        saved=runtime/'match-score.json.tmp';saved.write_text(json.dumps(score));saved.replace(score_path)
        score_pub.send_json({'MATCH_SCORE':{**score,'round':state['round'],'running':state['running'],'boards':state['boards'],'updated_at':state['updated_at']}})
    def new_round(reason,restart=False):
        nonlocal runner,stream,owned,anchor,last_progress,round_start,overlap_since,previous_ball
        if restart:
            end_runner(runner)
            if stream:stream.close()
            assert_idle()
        statistics.reset_observation()
        state['ball_start_mm']=reset_round(rng)
        previous_ball=state['ball_start_mm']
        if runner is None or restart:
            stream=open(runtime/'live-strategy.log','w')
            env=dict(os.environ,DEBUG_MODE='True',DEBUG_GAME_STATE='RUN',POLARITY='1',IS_SIMULATOR_USED='True',FIELD_BOARDS='True')
            runner=subprocess.Popen([str(ROOT/'StrategyTemplate/.venv/bin/python'),'main.py','--blue',args.blue,'--yellow',args.yellow],
                                    cwd=ROOT/'StrategyTemplate',env=env,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
            owned=True
        state['runner_pid']=runner.pid;state['source_sha256']=digest
        state['round']+=1;state['last_reset_reason']=reason
        anchor=None;overlap_since=None;round_start=last_progress=time.monotonic()
        log.info('ROUND %s %s ball=%s',state['round'],reason,state['ball_start_mm']);publish()
    def interrupt(signum,frame):raise KeyboardInterrupt
    signal.signal(signal.SIGINT,interrupt);signal.signal(signal.SIGTERM,interrupt)
    try:
        new_round('start')
        while args.duration==0 or time.monotonic()-start<args.duration:
            now=time.monotonic()
            if runner.poll() is not None:raise RuntimeError('strategy exited; see .runtime/live-strategy.log')
            if now>=next_hash:
                current=source_hash();next_hash=now+3
                if current!=digest:
                    digest=current;state['reloads']+=1;new_round('source-change',restart=True);continue
            for _ in range(100):
                if not events.poll(0):break
                message=events.recv_json()
                for color in ('blue','yellow'):
                    event=message.get('TEAM_EVENTS_'+color.upper())
                    if isinstance(event,dict) and event.get('runner_pid')==runner.pid:
                        statistics.team_events(color,runner.pid,event.get('events',{}))
            if not vision.poll(100):
                if now-last_frame>3:raise RuntimeError('vision missing for 3 seconds')
                continue
            packet=SSL_WrapperPacket.FromString(vision.recv())
            if not packet.HasField('detection'):continue
            last_frame=time.monotonic();d=packet.detection
            for color,bots in [('blue',d.robots_blue),('yellow',d.robots_yellow)]:
                for r in bots:robot_cache[(color,r.robot_id)]=(last_frame,{'id':r.robot_id,'x':r.x,'y':r.y})
            state['robots']={color:[v for (c,i),(ts,v) in robot_cache.items() if c==color and last_frame-ts<1]
                             for color in ('blue','yellow')}
            if not d.balls:
                if last_frame-last_ball_seen>args.stall_seconds:
                    state['stalls']+=1;new_round('ball-missing')
                continue
            last_ball_seen=last_frame
            b=d.balls[0];ball=[b.x,b.y];state['ball_mm']=ball
            # Ignore queued observations immediately after a teleport.
            if now-round_start<1:continue
            statistics.observe(last_frame,ball,{c:[r for (color,i),(ts,r) in robot_cache.items() if color==c and last_frame-ts<.1] for c in ('blue','yellow')})
            if anchor is None or math.dist(ball,anchor)>80:
                anchor=ball;last_progress=now
            inside=any(now-ts<.1 and math.hypot(b.x-r['x'],b.y-r['y'])<85
                       for ts,r in robot_cache.values())
            overlap_since=(overlap_since if overlap_since is not None else now) if inside else None
            reason=None
            event=arena_event(previous_ball,ball,boards=state['boards']);previous_ball=ball
            if event is not None:
                reason=event
                if event.startswith('goal-'):state['goals_'+event[5:]]+=1
                elif event=='escape':state['escapes']+=1
                else:state['outs']+=1
            elif (args.overlap_seconds>0 and overlap_since is not None
                  and now-overlap_since>args.overlap_seconds):
                state['physics_resets']+=1;reason='physics-overlap'
            elif now-last_progress>args.stall_seconds:
                state['stalls']+=1;reason='stall'
            elif now-round_start>args.round_seconds:
                state['timed_resets']+=1;reason='round-limit'
            if reason:new_round(reason)
            if now>=next_state:
                state['round_elapsed_s']=round(now-round_start,1);publish();next_state=now+1
    except KeyboardInterrupt:pass
    except Exception as exc:
        state['error']=str(exc);log.exception('demo failed');raise
    finally:
        if owned:end_runner(runner);stop()
        if stream:stream.close()
        state['running']=False;publish();vision.close();events.close();score_pub.close();ctx.term();lock.close()

if __name__=='__main__':main()
