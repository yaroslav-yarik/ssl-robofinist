"""Local-only stop endpoint for Serviz. Start/stop the selected real match."""
import json,subprocess,threading
from pathlib import Path
DIRECTORY=Path(__file__).parent
CONTROL=DIRECTORY/'match-control.json'
LOCK=threading.Lock()
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
UNITS=['robocup-ssl-baseline-3v3.service','robocup-ssl-direct-ball.service','robocup-ssl-auto-ball.service']
ORIGINS={'http://localhost:8000','http://127.0.0.1:8000'}
def active():
    return [u for u in UNITS if subprocess.run(['systemctl','--user','is-active','--quiet',u]).returncode==0]
class Handler(BaseHTTPRequestHandler):
    def reply(self,code,data):
        raw=json.dumps(data).encode();self.send_response(code)
        origin=self.headers.get('Origin')
        if origin in ORIGINS:self.send_header('Access-Control-Allow-Origin',origin)
        self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    def do_OPTIONS(self):
        if self.headers.get('Origin') not in ORIGINS:self.reply(403,{'error':'Origin denied'});return
        self.send_response(204);self.send_header('Access-Control-Allow-Origin',self.headers['Origin']);self.send_header('Access-Control-Allow-Methods','POST, GET, OPTIONS');self.send_header('Access-Control-Allow-Headers','Content-Type,X-Robot-Control');self.end_headers()
    def do_GET(self):
        if self.path!='/status':self.reply(404,{});return
        try: mode=json.loads(CONTROL.read_text()).get('mode','match')
        except (OSError,ValueError): mode='match'
        units=active();self.reply(200,{'active':units,'mode':mode if units else 'stopped'})
    def do_POST(self):
        action=self.path.removeprefix('/')
        if action not in ('stop','start','formation'):self.reply(404,{});return
        if self.headers.get('Origin') not in ORIGINS or self.headers.get('X-Robot-Control')!=action:self.reply(403,{'error':'Origin/header denied'});return
        try:
            with LOCK:
                if action=='stop':
                    for unit in active():subprocess.run(['systemctl','--user','stop',unit],check=True,timeout=15)
                    CONTROL.write_text(json.dumps({'mode':'stopped'}))
                    remaining=active();self.reply(200 if not remaining else 500,{'stopped':not remaining,'active':remaining})
                else:
                    game=json.loads((DIRECTORY/'baseline-selected-game.json').read_text())
                    if action=='formation':
                        for unit in active():subprocess.run(['systemctl','--user','stop',unit],check=True,timeout=15)
                    CONTROL.write_text(json.dumps({'mode':'formation' if action=='formation' else 'match'}))
                    subprocess.run(['bash',str(DIRECTORY/'start_baseline_3v3.sh'),game['team'],','.join(map(str,game['ids'])),str(game['attack'])]+(['formation'] if action=='formation' else []),check=True,timeout=15,capture_output=True)
                    running=active();self.reply(200 if running else 500,{'started':bool(running),'active':running})
        except Exception as e:
            detail=getattr(e,'stderr',None) or getattr(e,'stdout',None)
            if isinstance(detail,bytes):detail=detail.decode('utf-8',errors='replace')
            self.reply(500,{'error':str(e),'detail':detail,'active':active()})
if __name__=='__main__':ThreadingHTTPServer(('127.0.0.1',8009),Handler).serve_forever()
