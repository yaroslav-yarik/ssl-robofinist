"""Isolated real FB4 entry point; simulation main.py remains untouched."""
import argparse
import fcntl
import os
from pathlib import Path
import signal
import sys
import time
from types import SimpleNamespace

from command_gate import constrain


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--project', required=True)
    parser.add_argument('--color', required=True, choices=['BLUE', 'YELLOW'])
    parser.add_argument('--ids', required=True, type=lambda s: tuple(map(int, s.split(','))))
    parser.add_argument('--base', required=True)
    parser.add_argument('--polarity', required=True, choices=['1', '-1'])
    parser.add_argument('--gk', type=int, default=0)
    args = parser.parse_args()
    if not args.ids or len(set(args.ids)) != len(args.ids) or any(i not in range(16) for i in args.ids):
        parser.error('IDs must be unique integers from 0 to 15')
    root = Path(args.project)
    os.chdir(root / 'StrategyTemplate')
    os.environ.update(IS_SIMULATOR_USED='False', TWO_TEAMS_PLAYING='False',
                      DEBUG_MODE='False', DEBUG_GAME_STATE='HALT', COLOR=args.color,
                      DIVISION='C', POLARITY=args.polarity, GK=str(args.gk))
    sys.path.insert(0, str(root / 'StrategyTemplate'))
    sys.path.insert(0, str(root / 'PAcmaCS' / 'control_decoder'))
    from main import SafeRunner, stop_once
    from bridge import const
    from bridge.processors.field_creator import FieldCreator
    from bridge.processors.python_controller import SSLController
    from bridge.processors.router_processor import CommandSink
    from bridge.processors.drawing_processor import Drawer
    from control_models.footbot4 import FB4Decoder
    for rid in const.CONTROL_MAPPING:
        const.CONTROL_MAPPING[rid] = rid if rid in args.ids else -1

    class RealSink(CommandSink):
        def initialize(self, bus):
            super().initialize(bus)
            self.s_control.close()
            self.s_control = Transport(self)

        def process(self):
            super().process()
            # Refresh zero commands even before first vision or after loss.
            if time.monotonic() - self.s_control.last_send > .05:
                self.s_control.send_json({'control': 'actuate_robot', 'data': {
                    'isteamyellow': args.color == 'YELLOW', 'robot_commands': []}})

    class Transport:
        def __init__(self, sink):
            self.sink = sink
            self.last_send = 0.
            self.decoder = FB4Decoder({'control_decoder': {
                'fb4_ip_low': args.base, 'fb4_ip_high': args.base, 'fb4_port': 10000}},
                lambda *unused: None)

        def send_json(self, payload):
            field = self.sink.field[const.COLOR]
            fresh = time.time() - field.detection_get_time < .3
            moving = fresh and field.game_state == const.State.RUN
            commands = constrain(payload, args.ids, args.color == 'YELLOW', moving)
            self.decoder.process(SimpleNamespace(robot_commands=[SimpleNamespace(**c) for c in commands]))
            self.last_send = time.monotonic()

        def close(self):
            self.decoder.s_outbound_real_low.close()
            self.decoder.s_outbound_real_high.close()

    # Uses the same color lock as the simulator, held by the parent and workers.
    lock = open(root / 'StrategyTemplate' / ('.runner-' + args.color + '.lock'), 'a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    signal.signal(signal.SIGTERM, stop_once)
    signal.signal(signal.SIGINT, stop_once)
    print('FB4:', args.color, args.ids, args.base, 'cap=300mm/s, kicks=OFF, external referee', flush=True)
    SafeRunner(processors=[FieldCreator(), SSLController(ally_color=const.COLOR, profile='football'),
                           Drawer(), RealSink(owned_colors=(const.COLOR,))]).run()


if __name__ == '__main__':
    main()
