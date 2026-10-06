import json,tempfile,threading,unittest,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer
import stop_server as controls

class ControlTests(unittest.TestCase):
    def test_start_selects_saved_team_and_stop_clears_run(self):
        with tempfile.TemporaryDirectory() as folder:
            directory=Path(folder)
            (directory/'baseline-selected-game.json').write_text(json.dumps(dict(team='YELLOW',ids=[1,3,4],attack=1)))
            with patch.object(controls,'DIRECTORY',directory),patch.object(controls,'CONTROL',directory/'match-control.json'),patch.object(controls,'active',return_value=['robocup-ssl-baseline-3v3.service']),patch.object(controls.subprocess,'run') as run:
                server=ThreadingHTTPServer(('127.0.0.1',0),controls.Handler)
                worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
                try:
                    request=urllib.request.Request(f'http://127.0.0.1:{server.server_port}/start',data=b'{}',headers={'Origin':'http://localhost:8000','X-Robot-Control':'start'})
                    with urllib.request.urlopen(request) as reply:self.assertTrue(json.load(reply)['started'])
                    self.assertEqual(run.call_args.args[0][-3:],['YELLOW','1,3,4','1'])
                    self.assertEqual(json.loads((directory/'match-control.json').read_text())['mode'],'match')
                    with patch.object(controls,'active',side_effect=[['robocup-ssl-baseline-3v3.service'],['robocup-ssl-baseline-3v3.service']]):
                        request=urllib.request.Request(f'http://127.0.0.1:{server.server_port}/formation',data=b'{}',headers={'Origin':'http://localhost:8000','X-Robot-Control':'formation'})
                        with urllib.request.urlopen(request) as reply:self.assertTrue(json.load(reply)['started'])
                    self.assertEqual(run.call_args.args[0][-4:],['YELLOW','1,3,4','1','formation'])
                    self.assertEqual(json.loads((directory/'match-control.json').read_text())['mode'],'formation')
                    denied=urllib.request.Request(f'http://127.0.0.1:{server.server_port}/start',data=b'{}',headers={'Origin':'http://untrusted.test','X-Robot-Control':'start'})
                    with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(denied)
                    self.assertEqual(error.exception.code,403)
                    with patch.object(controls,'active',side_effect=[['robocup-ssl-baseline-3v3.service'],[]]):
                        request=urllib.request.Request(f'http://127.0.0.1:{server.server_port}/stop',data=b'{}',headers={'Origin':'http://localhost:8000','X-Robot-Control':'stop'})
                        with urllib.request.urlopen(request) as reply:self.assertTrue(json.load(reply)['stopped'])
                    self.assertEqual(run.call_args.args[0],['systemctl','--user','stop','robocup-ssl-baseline-3v3.service'])
                    self.assertEqual(json.loads((directory/'match-control.json').read_text())['mode'],'stopped')
                    failure=controls.subprocess.CalledProcessError(1,['bash','start'],output=b'Field network address missing',stderr=b'')
                    with patch.object(controls,'active',return_value=[]),patch.object(controls.subprocess,'run',side_effect=failure):
                        request=urllib.request.Request(f'http://127.0.0.1:{server.server_port}/start',data=b'{}',headers={'Origin':'http://localhost:8000','X-Robot-Control':'start'})
                        with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(request)
                        self.assertEqual(error.exception.code,500)
                        self.assertEqual(json.load(error.exception)['detail'],'Field network address missing')
                finally:server.shutdown();server.server_close();worker.join()

if __name__=='__main__':unittest.main()
