"""Seeded continuous-RUN drill, NOT a rules-certified match referee.
Run with PAcmaCS/venv/bin/python. Never counts autoref A events as divC decisions.
"""
import argparse,fcntl,hashlib,json,os,random,signal,socket,subprocess,sys,time
from pathlib import Path
import zmq
from arena import arena_event
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"PAcmaCS/transnet"))
from protopy.grsim.grSim_Packet_pb2 import grSim_Packet
from protopy.vision.ssl_vision_wrapper_pb2 import SSL_WrapperPacket


def send(packet):
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.sendto(packet.SerializeToString(),("127.0.0.1",20011))


def stop():
    for yellow in (False,True):
        p=grSim_Packet();p.commands.isteamyellow=yellow;p.commands.timestamp=time.time()
        for i in range(3):
            c=p.commands.robot_commands.add();c.id=i;c.kickspeedx=0;c.kickspeedz=0
            c.veltangent=0;c.velnormal=0;c.velangular=0;c.spinner=False;c.wheelsspeed=False
        send(p)


def reset(rng):
    stop();p=grSim_Packet()
    p.replacement.ball.x=0;p.replacement.ball.y=rng.uniform(-.5,.5)
    p.replacement.ball.vx=0;p.replacement.ball.vy=0
    for yellow,sign in ((False,-1),(True,1)):
        for i in range(3):
            b=p.replacement.robots.add();b.yellowteam=yellow;b.id=i
            b.x=sign*(2.05 if i==0 else .7);b.y=0 if i==0 else (-.8 if i==1 else .8)
            b.dir=180 if yellow else 0
    send(p)


def assert_idle():
    locks=[]
    try:
        for color in ("BLUE","YELLOW"):
            f=open(ROOT/"StrategyTemplate"/(".runner-"+color+".lock"),"a")
            locks.append(f)
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise RuntimeError(color+" already has a runner; stop it before resetting simulation")
    finally:
        for f in locks:f.close()


def code_version():
    repo=ROOT/"StrategyTemplate"
    paths=subprocess.check_output(["git","ls-files","--cached","--others","--exclude-standard","-z"],cwd=repo).decode().split("\0")
    digest=hashlib.sha256()
    for name in sorted(set(p for p in paths if p.endswith(".py"))):
        digest.update(name.encode());digest.update((repo/name).read_bytes())
    return {"revision":subprocess.check_output(["git","rev-parse","HEAD"],cwd=repo).decode().strip(),"python_source_sha256":digest.hexdigest(),"dirty":bool(subprocess.check_output(["git","status","--porcelain"],cwd=repo))}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--blue",choices=("adaptive","adaptive-free","attack-map","football","adaptive-old","baseline"),default="adaptive")
    ap.add_argument("--yellow",choices=("adaptive","adaptive-free","attack-map","football","adaptive-old","baseline"),default="baseline")
    ap.add_argument("--seconds",type=float,default=60);ap.add_argument("--episodes",type=int,default=2)
    ap.add_argument("--seed",type=int,default=42);ap.add_argument("--swap",action="store_true")
    args=ap.parse_args()
    if args.seconds<=0 or args.episodes<1:ap.error("positive duration and episodes required")
    assert_idle()
    trainlock=open(ROOT/".training.lock","a")
    try:fcntl.flock(trainlock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:ap.error("another drill is running")
    out=ROOT/"runs"/time.strftime("%Y%m%d-%H%M%S");out.mkdir(parents=True)
    ctx=zmq.Context();vision=ctx.socket(zmq.SUB);vision.setsockopt(zmq.SUBSCRIBE,b"")
    vision.connect("tcp://127.0.0.1:4242")
    results=[]
    version=code_version()
    try:
        for episode in range(args.episodes):
            blue,yellow=args.blue,args.yellow
            if args.swap and episode%2:blue,yellow=yellow,blue
            rng=random.Random(args.seed+episode//2 if args.swap else args.seed+episode)
            reset(rng)
            log=open(out/f"episode-{episode}.log","w")
            env=dict(os.environ,DEBUG_MODE="True",DEBUG_GAME_STATE="RUN",POLARITY="1",IS_SIMULATOR_USED="True")
            runner=subprocess.Popen([str(ROOT/"StrategyTemplate/.venv/bin/python"),"main.py","--blue",blue,"--yellow",yellow],cwd=ROOT/"StrategyTemplate",env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            stats={"episode":episode,"seed":args.seed+episode//2 if args.swap else args.seed+episode,"blue":blue,"yellow":yellow,"goals_blue":0,"goals_yellow":0,"outs":0,"escapes":0,"boards":True,"board_margin_mm":0,"frames":0,"ball_distance_mm":0,"max_ball_speed_m_s":0,"robot_distance_mm":0,"rule_profile":"debug-run-drill","code":version,"geometry_mm":[4500,3000]}
            traces=open(out/f"episode-{episode}-vision.jsonl","w");next_trace=0
            end=time.monotonic()+args.seconds;previous=None;last_reset=time.monotonic();previous_bots={};last_frame=time.monotonic()
            try:
                while time.monotonic()<end:
                    if runner.poll() is not None:raise RuntimeError(f"Strategy exited; inspect {log.name}")
                    if not vision.poll(200):
                        if time.monotonic()-last_frame>2:raise RuntimeError("No fresh vision for 2s")
                        continue
                    packet=SSL_WrapperPacket.FromString(vision.recv())
                    if not packet.HasField("detection") or not packet.detection.balls:continue
                    last_frame=time.monotonic();det=packet.detection;b=det.balls[0];stats["frames"]+=1
                    if time.monotonic()-last_reset<1:previous=None;previous_bots={};continue
                    if previous:
                        distance=((b.x-previous[0])**2+(b.y-previous[1])**2)**.5
                        dt=det.t_capture-previous[2]
                        if 0<dt<.2 and distance<500:
                            stats["ball_distance_mm"]+=distance
                            stats["max_ball_speed_m_s"]=max(stats["max_ball_speed_m_s"],distance/dt/1000)
                    event=arena_event(previous[:2] if previous else None,(b.x,b.y),boards=True)
                    previous=(b.x,b.y,det.t_capture)
                    for color,robots in (("blue",det.robots_blue),("yellow",det.robots_yellow)):
                        for bot in robots:
                            key=(color,bot.robot_id);old=previous_bots.get(key)
                            if old:stats["robot_distance_mm"]+=((bot.x-old[0])**2+(bot.y-old[1])**2)**.5
                            previous_bots[key]=(bot.x,bot.y)
                    if time.monotonic()>next_trace:
                        traces.write(json.dumps({"capture":det.t_capture,"ball":[b.x,b.y],"robots":{str(k):list(p) for k,p in previous_bots.items()}})+"\n")
                        next_trace=time.monotonic()+.1
                    if event is not None:
                        if event.startswith("goal-"):stats["goals_"+event[5:]]+=1
                        elif event=="escape":stats["escapes"]+=1
                        else:stats["outs"]+=1
                        reset(rng);last_reset=time.monotonic();previous=None;previous_bots={}
            finally:
                os.killpg(runner.pid,signal.SIGINT) if runner.poll() is None else None
                try:runner.wait(timeout=4)
                except subprocess.TimeoutExpired:os.killpg(runner.pid,signal.SIGKILL);runner.wait()
                stop();log.close();traces.close()
            stats["duration_s"]=args.seconds;results.append(stats)
            (out/"results.json").write_text(json.dumps(results,indent=2))
            print(json.dumps(stats),flush=True)
    finally:
        stop();vision.close();ctx.term()
    print("Results:",out)

if __name__=="__main__":main()
