"""BENCH-02 scenario benchmark (ZCode). DEBUG/RUN drill, NOT a rules-certified referee.

Runs the two strategy profiles (adaptive/baseline) in scripted initial situations
and records heuristic metrics from SSL-Vision. Reuses the grSim transport,
color locks and code-version helper from tools/train.py; adds no strategy of
its own. Run with PAcmaCS/venv/bin/python from the project root.

Placement coordinates are millimetres; placement angles are degrees, converted
once per run according to --dir-unit (verify the unit with --probe first).
"""
import argparse,fcntl,json,math,os,random,signal,subprocess,sys,time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools"))
import train  # noqa: E402  (send/stop/assert_idle/code_version + protopy path)
import zmq  # noqa: E402
from protopy.grsim.grSim_Packet_pb2 import grSim_Packet  # noqa: E402
from protopy.vision.ssl_vision_wrapper_pb2 import SSL_WrapperPacket  # noqa: E402

FIELD_X=2250.0;FIELD_Y=1500.0          # half sizes, mm
GOAL_LINE=2272.0;OUT_LINE=1522.0;GOAL_HALF=378.0  # train.py geometric goal/out rule
PEN_X=1750.0;PEN_Y=675.0               # divC penalty area (half depth/width) + margin
CONTACT=125.0                          # heuristic touch: robot-ball centre distance, mm
POSSESSION_R=200.0
BLUE,YELLOW="blue","yellow"


def _pack(rows):
    return [{"color":c,"id":i,"x":float(x),"y":float(y),"dir":float(d)} for c,i,x,y,d in rows]


def _rev(color):
    return YELLOW if color==BLUE else BLUE


def mirror_spec(spec):
    """Point-reflection through the centre AND team color swap: the same
    situation attacked from the other side (tested profile moves to the
    opposite color, scripted side follows)."""
    ball=dict(spec["ball"]);ball["x"]=-ball["x"];ball["y"]=-ball["y"]
    robots=[{"color":_rev(r["color"]),"id":r["id"],"x":-r["x"],"y":-r["y"],"dir":(r["dir"]+180)%360}
            for r in spec["robots"]]
    out={"ball":ball,"robots":robots,"script":None}
    s=spec.get("script")
    if s:
        out["script"]={"color":_rev(s["color"]),"id":s["id"],
                       "waypoints":[(-x,-y) for x,y in s["waypoints"]],
                       "speed":s["speed"],"static_ids":[(_rev(c),i) for c,i in s["static_ids"]]}
    return out


def free_play(rng):
    ball={"x":0.0,"y":rng.uniform(-400,400)}
    robots=[(BLUE,0,-2050,0,0),(BLUE,1,-700,-800,0),(BLUE,2,-700,800,0),
            (YELLOW,0,2050,0,180),(YELLOW,1,700,800,180),(YELLOW,2,700,-800,180)]
    return {"ball":ball,"robots":_pack(robots),"script":None}

def closed_shot(rng):
    # Blue attacks +x; yellow-1 parks on the direct lane, yellow-2 covers the top.
    ball={"x":1550.0,"y":-250.0}
    robots=[(BLUE,0,-2050,0,0),(BLUE,1,1400,-250,0),(BLUE,2,1150,500,0),
            (YELLOW,0,2050,0,180),(YELLOW,1,1720,-250,180),(YELLOW,2,1500,700,180)]
    return {"ball":ball,"robots":_pack(robots),"script":None}

def penalty_clear(rng):
    # Ball inside BLUE's own penalty area: only the blue keeper may play it.
    ball={"x":-1950.0,"y":-300.0}
    robots=[(BLUE,0,-2150,-150,0),(BLUE,1,-1600,300,0),(BLUE,2,-1350,-700,0),
            (YELLOW,0,2050,0,180),(YELLOW,1,-1550,-350,180),(YELLOW,2,-1150,500,180)]
    return {"ball":ball,"robots":_pack(robots),"script":None}

def pass_moving_defender(rng):
    # Blue carries the profile under test; the whole yellow side is scripted
    # (one defender crosses the pass lane) so the situation is identical for
    # both profiles and no opponent strategy interferes.
    ball={"x":500.0,"y":0.0}
    robots=[(BLUE,0,-2050,0,0),(BLUE,1,350,0,0),(BLUE,2,1300,400,0),
            (YELLOW,0,2050,0,180),(YELLOW,1,900,-550,180),(YELLOW,2,400,-800,180)]
    script={"color":YELLOW,"id":1,"waypoints":[(900,-550),(900,550)],"speed":450.0,
            "static_ids":[(YELLOW,0),(YELLOW,2)]}
    return {"ball":ball,"robots":_pack(robots),"script":script}

def restart_return(rng):
    # Ball re-placed at the centre like after an out; measures return to play.
    ball={"x":0.0,"y":rng.uniform(-300,300)}
    robots=[(BLUE,0,-2050,0,0),(BLUE,1,-650,-700,0),(BLUE,2,-650,700,0),
            (YELLOW,0,2050,0,180),(YELLOW,1,650,-700,180),(YELLOW,2,650,700,180)]
    return {"ball":ball,"robots":_pack(robots),"script":None}

SCENARIOS={"free_play":free_play,"closed_shot":closed_shot,
           "penalty_clear":penalty_clear,"pass_moving_defender":pass_moving_defender,
           "restart_return":restart_return}


def validate_spec(spec):
    errors=[]
    b=spec["ball"]
    if not (abs(b["x"])<=FIELD_X and abs(b["y"])<=FIELD_Y):errors.append("ball outside field")
    for r in spec["robots"]:
        if abs(r["x"])>FIELD_X or abs(r["y"])>FIELD_Y:errors.append(f"robot {r} outside field")
        if r["id"]!=0 and abs(r["x"])>PEN_X and abs(r["y"])<PEN_Y:
            errors.append(f"field robot {r} inside a penalty area")
        if math.hypot(r["x"]-b["x"],r["y"]-b["y"])<130:errors.append(f"robot {r} overlaps ball")
    return errors


def replace(spec,dir_unit):
    p=grSim_Packet()
    p.replacement.ball.x=spec["ball"]["x"]/1000;p.replacement.ball.y=spec["ball"]["y"]/1000
    p.replacement.ball.vx=spec["ball"].get("vx",0.0)/1000;p.replacement.ball.vy=spec["ball"].get("vy",0.0)/1000
    for r in spec["robots"]:
        b=p.replacement.robots.add();b.yellowteam=(r["color"]==YELLOW);b.id=r["id"]
        b.x=r["x"]/1000;b.y=r["y"]/1000
        # Verified by --probe 2026-10-01: grSim replacement `dir` is DEGREES;
        # vision returns radians and millimetres.
        b.dir=math.radians(r["dir"]) if dir_unit=="radians" else r["dir"]
    train.send(p)


def world_to_robot(vx,vy,dir_rad):
    # grSim: veltangent is along the robot heading, velnormal to its left.
    t=vx*math.cos(dir_rad)+vy*math.sin(dir_rad)
    n=-vx*math.sin(dir_rad)+vy*math.cos(dir_rad)
    return t,n


class ScriptedTeam:
    """Drives one whole color with raw grSim velocity commands (no strategy
    attached): one mover ping-pongs across its waypoints, the rest hold their
    starting positions. Velocity commands persist in grSim, so holders keep
    correcting and nothing keeps motion from a previous episode."""
    def __init__(self,script,dir_unit):
        self.script=script;self.dir_unit=dir_unit;self.wpt=0
        self.color=script["color"];self.mover=script["id"]
        self.holds={}
    def reset(self,robots):
        self.wpt=0
        for c,i in self.script["static_ids"]:
            pos=robots.get((c,i))
            if pos is not None:self.holds[(c,i)]=(pos["x"],pos["y"])
        self.holds[(self.color,self.mover)]=None
    def step(self,robots):
        dir_key=(self.color,self.mover)
        if dir_key not in robots:return  # brief vision dropout: last command persists
        dir_rad=robots[dir_key]["dir"]  # vision orientation is always radians
        tx,ty=self.script["waypoints"][self.wpt]
        x,y=robots[dir_key]["x"],robots[dir_key]["y"]
        if math.hypot(tx-x,ty-y)<60:
            self.wpt=(self.wpt+1)%len(self.script["waypoints"]);tx,ty=self.script["waypoints"][self.wpt]
        speed=self.script["speed"]
        vx=max(-speed,min(speed,2.0*(tx-x)));vy=max(-speed,min(speed,2.0*(ty-y)))
        self._cmd(robots,self.mover,vx,vy,dir_rad)
        for key,hold in self.holds.items():
            if hold is None or key[1]==self.mover or key not in robots:continue
            c,i=key
            hx,hy=hold
            vx=max(-250,min(250,1.2*(hx-robots[key]["x"])))
            vy=max(-250,min(250,1.2*(hy-robots[key]["y"])))
            self._cmd(robots,i,vx,vy,robots[key]["dir"])
    def _cmd(self,robots,rid,vx,vy,dir_rad):
        t,n=world_to_robot(vx,vy,dir_rad)
        p=grSim_Packet();p.commands.isteamyellow=(self.color==YELLOW);p.commands.timestamp=time.time()
        c=p.commands.robot_commands.add();c.id=rid
        c.veltangent=t/1000;c.velnormal=n/1000;c.velangular=0.0
        c.kickspeedx=0;c.kickspeedz=0;c.spinner=False;c.wheelsspeed=False
        train.send(p)


def snapshot(packet):
    det=packet.detection
    ball={"x":det.balls[0].x,"y":det.balls[0].y,"t":det.t_capture} if det.balls else None
    robots={}
    for name,rs in ((BLUE,det.robots_blue),(YELLOW,det.robots_yellow)):
        for r in rs:robots[(name,r.robot_id)]={"x":r.x,"y":r.y,"dir":r.orientation}
    return ball,robots


def run_episode(spec,spawn,seconds,seed,scenario,pair_idx,episode,dir_unit,out):
    """spawn: {"blue":profile|"none","yellow":profile|"none","tested":(profile,color)|None}"""
    train.assert_idle()
    replace(spec,dir_unit)
    env=dict(os.environ,DEBUG_MODE="True",DEBUG_GAME_STATE="RUN",POLARITY="1",IS_SIMULATOR_USED="True")
    log=open(out/f"{scenario}-p{pair_idx}-e{episode}.log","w")
    runner=subprocess.Popen([str(ROOT/"StrategyTemplate/.venv/bin/python"),"main.py",
                             "--blue",spawn["blue"],"--yellow",spawn["yellow"]],
                            cwd=ROOT/"StrategyTemplate",env=env,stdout=log,stderr=subprocess.STDOUT,
                            start_new_session=True)
    script=ScriptedTeam(spec["script"],dir_unit) if spec.get("script") else None
    ctx=zmq.Context();vision=ctx.socket(zmq.SUB);vision.setsockopt(zmq.SUBSCRIBE,b"")
    vision.connect("tcp://127.0.0.1:4242")
    while vision.poll(0):vision.recv()  # drop stale frames buffered before this episode
    stats={"scenario":scenario,"pair":pair_idx,"episode":episode,"seed":seed,
           "blue":spawn["blue"],"yellow":spawn["yellow"],
           "tested":{"profile":spawn["tested"][0],"color":spawn["tested"][1]} if spawn["tested"] else None,
           "seconds":seconds,"dir_unit":dir_unit,"goals_blue":0,"goals_yellow":0,"outs":0,"resets":0,
           "touches":[],"first_touch":None,"double_touches":[],"possession_ms":{BLUE:0,YELLOW:0},
           "max_ball_speed_m_s":0.0,"max_robot_speed_m_s":{BLUE:0.0,YELLOW:0.0},
           "goal_events":[],"cycles":[],"frames":0,"code":train.code_version()}
    traces=open(out/f"{scenario}-p{pair_idx}-e{episode}-vision.jsonl","w")
    previous=None;prev_bots={};last_reset=time.monotonic();last_frame=time.monotonic();last_cmd=0.0;last_trace=0.0
    last_touch_time={};prev_touch=None;prev_frame_t=None;script_started=False
    cycle_start=None
    try:
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            if runner.poll() is not None:raise RuntimeError(f"Strategy exited; inspect {log.name}")
            if not vision.poll(20):
                if time.monotonic()-last_frame>2:raise RuntimeError("No fresh vision for 2s")
                continue
            packet=SSL_WrapperPacket.FromString(vision.recv())
            if not packet.HasField("detection") or not packet.detection.balls:continue
            last_frame=time.monotonic();ball,robots=snapshot(packet);stats["frames"]+=1
            if script is not None:
                if not script_started and all((c,i) in robots for c,i in
                                              [(script.color,script.mover)]+script.script["static_ids"]):
                    script.reset(robots);script_started=True
            if script is not None and script_started and time.monotonic()-last_cmd>0.02:
                script.step(robots);last_cmd=time.monotonic()
            now=time.monotonic()
            if now-last_reset<1.0:
                previous=None;prev_bots={k:{"x":v["x"],"y":v["y"]} for k,v in robots.items()};continue
            if cycle_start is None:
                cycle_start=now-last_reset  # settled cycle begins after the 1s hold
            frame_dt=ball["t"]-prev_frame_t if prev_frame_t else 0.033
            if not (0.005<frame_dt<0.2):frame_dt=0.033
            prev_frame_t=ball["t"]
            # ball speed from successive captures
            if previous and 0<frame_dt<0.2:
                d=math.hypot(ball["x"]-previous[0],ball["y"]-previous[1])
                if d<500:
                    stats["max_ball_speed_m_s"]=max(stats["max_ball_speed_m_s"],d/frame_dt/1000)
            previous=(ball["x"],ball["y"],ball["t"])
            # robot speeds, touches, possession
            for key,pos in robots.items():
                old=prev_bots.get(key)
                if old:
                    v=math.hypot(pos["x"]-old["x"],pos["y"]-old["y"])/frame_dt/1000
                    if v<20:stats["max_robot_speed_m_s"][key[0]]=max(stats["max_robot_speed_m_s"][key[0]],v)
                d=math.hypot(pos["x"]-ball["x"],pos["y"]-ball["y"])
                if d<CONTACT:
                    if now-last_touch_time.get(key,0)>0.35:
                        last_touch_time[key]=now
                        event={"t":round(now-last_reset,3),"color":key[0],"id":key[1],"dist_mm":round(d)}
                        stats["touches"].append(event)
                        if stats["first_touch"] is None:
                            stats["first_touch"]={**event,"latency_ms":round((now-last_reset)*1000)}
                        if prev_touch and prev_touch["color"]==key[0] and prev_touch["id"]==key[1]:
                            stats["double_touches"].append({"after":prev_touch,"again":event})
                        prev_touch=event
            nearest=None
            for key,pos in robots.items():
                d=math.hypot(pos["x"]-ball["x"],pos["y"]-ball["y"])
                if d<POSSESSION_R and (nearest is None or d<nearest[0]):nearest=(d,key)
            if nearest:stats["possession_ms"][nearest[1][0]]+=frame_dt*1000
            prev_bots={k:{"x":v["x"],"y":v["y"]} for k,v in robots.items()}
            # goal / out, train.py geometric rule
            if abs(ball["x"])>GOAL_LINE or abs(ball["y"])>OUT_LINE:
                if abs(ball["x"])>GOAL_LINE and abs(ball["y"])<GOAL_HALF:
                    scorer=BLUE if ball["x"]>0 else YELLOW
                    stats["goals_"+scorer]+=1
                    stats["goal_events"].append({"t":round(now-last_reset,3),"color":scorer})
                else:stats["outs"]+=1
                stats["resets"]+=1
                stats["cycles"].append({"duration_s":round(now-last_reset,2),
                                        "first_touch":stats["first_touch"] if not stats["cycles"] else None})
                if script is not None:script_started=False  # re-init holds at spec positions
                replace(spec,dir_unit);last_reset=now;cycle_start=None
                previous=None;prev_bots={};prev_touch=None;last_touch_time={}
            if now-last_trace>0.1:
                traces.write(json.dumps({"t":round(now,3),"ball":[round(ball["x"]),round(ball["y"])],
                                         "robots":{f"{k[0]}{k[1]}":[round(v["x"]),round(v["y"]),round(v["dir"],2)] for k,v in robots.items()}})+"\n")
                last_trace=now
    finally:
        if runner.poll() is None:
            os.killpg(runner.pid,signal.SIGINT)
            try:runner.wait(timeout=4)
            except subprocess.TimeoutExpired:
                os.killpg(runner.pid,signal.SIGKILL);runner.wait()
        train.stop();vision.close();ctx.term();log.close();traces.close()
    return stats


def probe(vision,dir_unit):
    """Place one blue robot with raw dir=90, detect the grSim replacement angle
    unit from vision, then verify tangent/normal command axes."""
    def drain():
        while vision.poll(0):vision.recv()
    def read(seconds):
        drain()
        end=time.monotonic()+seconds;acc=[]
        while time.monotonic()<end:
            if not vision.poll(50):continue
            packet=SSL_WrapperPacket.FromString(vision.recv())
            if not packet.HasField("detection"):continue
            for r in packet.detection.robots_blue:
                if r.robot_id==2:acc.append((r.orientation,r.x,r.y))
        return acc
    replace({"ball":{"x":0,"y":0},"robots":_pack([(BLUE,2,0,-500,90)])},dir_unit or "degrees")
    time.sleep(0.3)
    acc=read(0.8)
    if not acc:raise RuntimeError("no vision for probe robot")
    orient=sorted(a[0] for a in acc)[len(acc)//2]
    deg=math.degrees(orient)%360
    if min(abs(deg-90),abs(deg-450))<20:
        unit="degrees"      # raw 90 -> 90 deg: grSim takes replacement dir in degrees
    elif abs(deg-116.6)<20: # raw 90 radians == 90-14*2pi rad == 116.6 deg
        unit="radians"
    else:
        raise RuntimeError(f"unexpected probe orientation {deg:.1f} deg; cannot classify unit")
    print(f"raw dir=90 -> vision {orient:.3f} rad ({deg:.1f} deg) -> grSim unit={unit} "
          f"(placements are degrees; radians mode converts on send)")
    p0=acc[-1]
    def drive(axis,value):
        for _ in range(35):
            p=grSim_Packet();p.commands.isteamyellow=False;p.commands.timestamp=time.time()
            c=p.commands.robot_commands.add();c.id=2
            c.veltangent=value if axis=="tangent" else 0
            c.velnormal=value if axis=="normal" else 0
            c.velangular=0;c.kickspeedx=0;c.kickspeedz=0
            c.spinner=False;c.wheelsspeed=False
            train.send(p);time.sleep(0.02)
    drive("tangent",0.6)
    acc1=read(0.7)
    if not acc1:train.stop();return unit
    _,x1,y1=acc1[-1]
    print(f"tangent=+0.6 move: dx={x1-p0[1]:.0f} dy={y1-p0[2]:.0f} mm; expected ~+x at heading 90 deg")
    drive("normal",0.6)
    acc2=read(0.7)
    train.stop()
    if acc2:
        _,x2,y2=acc2[-1]
        print(f"normal=+0.6 move: dx={x2-x1:.0f} dy={y2-y1:.0f} mm; expected ~-x (left of heading +y)")
    return unit


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--scenario",choices=tuple(SCENARIOS)+("selfplay",),required=True)
    ap.add_argument("--pairs",type=int,default=1)
    ap.add_argument("--seconds",type=float,default=15)
    ap.add_argument("--seed",type=int,default=1000)
    ap.add_argument("--dir-unit",choices=("radians","degrees"),default=None,
                    help="grSim replacement angle unit; verify with --probe")
    ap.add_argument("--probe",action="store_true",help="verify dir unit and command axes, then exit")
    ap.add_argument("--tag",default="zbench")
    args=ap.parse_args()
    if args.seconds<=0 or args.pairs<1:ap.error("positive duration and pairs required")
    train.assert_idle()
    lock=open(ROOT/".training.lock","a")
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:ap.error("another drill is running")
    ctx=zmq.Context();vision=ctx.socket(zmq.SUB);vision.setsockopt(zmq.SUBSCRIBE,b"")
    vision.connect("tcp://127.0.0.1:4242")
    try:
        if args.probe:
            print("dir_unit:",probe(vision,args.dir_unit));return
        if args.dir_unit is None:ap.error("--dir-unit required for runs (run --probe first)")
        out=ROOT/"runs"/(time.strftime("%Y%m%d-%H%M%S")+"-"+args.tag);out.mkdir(parents=True)
        results={"meta":{"tool":"tools/scenarios/scenario_runner.py","dir_unit":args.dir_unit,
                         "code":train.code_version(),"started":time.strftime("%Y-%m-%d %H:%M:%S"),
                         "note":"DEBUG/RUN drill; heuristic metrics; not a divC-certified match"},
                 "episodes":[]}
        for pair_idx in range(args.pairs):
            seed=args.seed+pair_idx
            for episode in range(2):
                profile="adaptive" if episode==0 else "baseline"  # episode 0/1 = profile under test
                if args.scenario=="selfplay":
                    spawn={"blue":"adaptive","yellow":"adaptive","tested":None}
                    spec=free_play(random.Random(seed))
                elif args.scenario=="pass_moving_defender":
                    if pair_idx%2==0:   # tested profile attacks +x, scripted yellow defends
                        spec=pass_moving_defender(random.Random(seed))
                        spawn={"blue":profile,"yellow":"none","tested":(profile,BLUE)}
                    else:               # mirrored: tested profile attacks -x, scripted blue defends
                        spec=mirror_spec(pass_moving_defender(random.Random(seed)))
                        spawn={"blue":"none","yellow":profile,"tested":(profile,YELLOW)}
                else:
                    blue,yellow=("adaptive","baseline") if episode==0 else ("baseline","adaptive")
                    spec=SCENARIOS[args.scenario](random.Random(seed))
                    # tested tracks where ADAPTIVE plays in this episode (aggregation anchor)
                    spawn={"blue":blue,"yellow":yellow,
                           "tested":("adaptive",BLUE if episode==0 else YELLOW)}
                errs=validate_spec(spec)
                if errs:raise RuntimeError(f"bad placement: {errs}")
                stats=run_episode(spec,spawn,args.seconds,seed,args.scenario,pair_idx,episode,args.dir_unit,out)
                results["episodes"].append(stats)
                (out/"results.json").write_text(json.dumps(results,indent=2))
                print(json.dumps({k:stats[k] for k in ("scenario","pair","episode","blue","yellow",
                                                       "goals_blue","goals_yellow","outs","first_touch")}),flush=True)
        print("Results:",out)
    finally:
        train.stop();vision.close();ctx.term()


if __name__=="__main__":main()
