"""One runner owns selected colors; each color has independent tactical memory."""
import argparse
import fcntl
import os
import signal
from pathlib import Path
from strategy_bridge.runner import Runner, BridgeManager
from strategy_bridge.bus import DataBus
from multiprocessing import Process
from bridge import const
from bridge.processors.drawing_processor import Drawer
from bridge.processors.field_creator import FieldCreator
from bridge.processors.python_controller import SSLController
from bridge.processors.router_processor import CommandSink
from environment.setup_environment import get_from_env


def ignore_interrupt():
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def stop_once(*_):
    signal.signal(signal.SIGINT,signal.SIG_IGN)
    signal.signal(signal.SIGTERM,signal.SIG_IGN)
    raise KeyboardInterrupt


class SafeRunner(Runner):
    def run(self):
        BridgeManager.register("data_bus",DataBus)
        manager=BridgeManager()
        manager.start(initializer=ignore_interrupt)
        processes=[]
        try:
            bus=manager.data_bus()
            processes=[Process(target=self.run_processor,args=(p,bus)) for p in self.processors]
            for process in processes:
                process.start()
            self.wait_for_processes(processes)
        except KeyboardInterrupt:
            pass
        finally:
            self.stop_processes(processes)
            manager.shutdown()

    def run_processor(self,processor,data_bus):
        signal.signal(signal.SIGINT,stop_once)
        signal.signal(signal.SIGTERM,stop_once)
        try:
            processor.initialize(data_bus)
            processor.run()
        except KeyboardInterrupt:
            if processor.is_initialized:
                processor.finalize()

    def stop_processes(self, processes):
        for process in processes:
            if process.is_alive():
                os.kill(process.pid,signal.SIGINT)
        for process in processes:
            process.join(timeout=1)
        super().stop_processes(processes)


def main():
    parser=argparse.ArgumentParser()
    for color in ("blue","yellow"):
        parser.add_argument("--"+color, choices=("adaptive","adaptive-free","attack-map","football","adaptive-old","baseline","none"))
    args=parser.parse_args()
    profiles={const.COLOR:"adaptive"}
    if get_from_env("TWO_TEAMS_PLAYING",bool):
        profiles[const.COLOR.reverse()]="adaptive"
    if args.blue is not None or args.yellow is not None:
        profiles={const.Color.BLUE:args.blue or "none", const.Color.YELLOW:args.yellow or "none"}
        profiles={c:p for c,p in profiles.items() if p!="none"}
    if not profiles:
        parser.error("Select at least one controlled color")
    if const.DIV != const.Div.C:
        parser.error("These tactics require divC geometry")
    if not const.IS_SIMULATOR_USED:
        parser.error("This entry point is enabled for simulation only")
    # Advisory locks survive subprocess workers; released on normal exit/crash.
    locks=[]
    for color in sorted(profiles,key=lambda c:c.value):
        lock=open(Path(__file__).parent / (".runner-"+color.name+".lock"),"w")
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error(color.name+" already has a strategy runner")
        locks.append(lock)
    print("Simulation teams:", {c.name:p for c,p in profiles.items()},flush=True)
    processors=[FieldCreator()]+[SSLController(ally_color=c,profile=p) for c,p in profiles.items()]
    processors += [Drawer(),CommandSink(owned_colors=tuple(profiles))]
    signal.signal(signal.SIGTERM,stop_once)
    signal.signal(signal.SIGINT,stop_once)
    SafeRunner(processors=processors).run()


if __name__=="__main__":
    main()
