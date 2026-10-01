"""Live official-GC -> relay -> strategy -> grSim check; exits nonzero on failure."""
import json,os,random,signal,subprocess,time
from pathlib import Path
import zmq
from train import ROOT,reset,stop,SSL_WrapperPacket,assert_idle,code_version


def command(kind,team='UNKNOWN'):
    result=subprocess.run([str(ROOT/'.runtime/node/bin/node'),str(ROOT/'tools/referee.mjs'),kind,team],capture_output=True,text=True,timeout=5)
    if result.returncode:raise RuntimeError(result.stderr)
    return json.loads(result.stdout)


def collect(sock,seconds):
    end=time.monotonic()+seconds;bots={};ball=None
    while time.monotonic()<end:
        if not sock.poll(100):continue
        d=SSL_WrapperPacket.FromString(sock.recv()).detection
        if d.balls:ball=(d.balls[0].x,d.balls[0].y)
        for name,rs in (('blue',d.robots_blue),('yellow',d.robots_yellow)):
            for b in rs:bots[name,b.robot_id]=(b.x,b.y)
    return bots,ball


def main():
    assert_idle()
    ctx=zmq.Context();v=ctx.socket(zmq.SUB);v.setsockopt(zmq.SUBSCRIBE,b'');v.connect('tcp://localhost:4242')
    ref=ctx.socket(zmq.SUB);ref.setsockopt(zmq.SUBSCRIBE,b'');ref.connect('tcp://localhost:4243')
    out=ROOT/'runs'/time.strftime('%Y%m%d-%H%M%S-referee');out.mkdir(parents=True)
    log=open(out/'runner.log','w');runner=None
    try:
        command('HALT');reset(random.Random(42))
        env=dict(os.environ,DEBUG_MODE='False',IS_SIMULATOR_USED='True')
        runner=subprocess.Popen([str(ROOT/'StrategyTemplate/.venv/bin/python'),'main.py','--blue','adaptive','--yellow','baseline'],cwd=ROOT/'StrategyTemplate',env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        collect(v,1)
        command('FORCE_START');a,_=collect(v,1);b,_=collect(v,2)
        movement=sum(((b[k][0]-a[k][0])**2+(b[k][1]-a[k][1])**2)**.5 for k in a.keys()&b.keys())
        if movement<100:raise AssertionError(f'RUN robots did not move: {movement}')
        command('HALT');collect(v,.5);a,_=collect(v,.5);b,_=collect(v,.5)
        halted=max((((b[k][0]-a[k][0])**2+(b[k][1]-a[k][1])**2)**.5 for k in a.keys()&b.keys()),default=9999)
        if halted>10:raise AssertionError(f'HALT movement: {halted} mm')
        reset(random.Random(42));command('STOP');bots,ball=collect(v,3)
        if ball is None or len(bots)<6:raise AssertionError('Missing vision')
        stop_distance=min(((p[0]-ball[0])**2+(p[1]-ball[1])**2)**.5 for p in bots.values())
        if stop_distance<599:raise AssertionError(f'STOP center distance: {stop_distance}')
        command('KICKOFF','BLUE');collect(v,.4);command('NORMAL_START','BLUE')
        end=time.monotonic()+2;seen=None
        while time.monotonic()<end:
            if ref.poll(100):
                msg=ref.recv_json()
                if msg['state']==6 and msg['team']==1:seen=msg;break
        if not seen:raise AssertionError('BLUE ownership lost on NORMAL_START')
        if runner.poll() is not None:raise AssertionError('Runner crashed')
        result={"code":code_version(),'run_displacement_sum_mm':movement,'halt_max_displacement_mm':halted,'stop_min_center_distance_mm':stop_distance,'kickoff_team_preserved':True}
        (out/'results.json').write_text(json.dumps(result,indent=2));print(json.dumps(result));print('Results:',out)
    finally:
        try:command('HALT')
        except Exception:pass
        if runner and runner.poll() is None:
            os.killpg(runner.pid,signal.SIGINT)
            try:runner.wait(timeout=4)
            except subprocess.TimeoutExpired:os.killpg(runner.pid,signal.SIGKILL);runner.wait()
        stop();log.close();v.close();ref.close();ctx.term()

if __name__=='__main__':main()
