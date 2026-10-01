"""Aggregate tools/scenarios run results: usage
PAcmaCS/venv/bin/python tools/scenarios/summarize.py runs/<ts>-zbench
"""
import json,sys
from collections import defaultdict
from pathlib import Path

BLUE,YELLOW="blue","yellow"

def pass_outcomes(e):
    """Classify touch chains of the tested profile: completed pass = own touch then
    different own robot before any scripted touch; interception = scripted touch
    between own touches. Heuristic by construction (vision distances)."""
    tested=e.get("tested")
    if not tested:return {"passes":0,"completed":0,"intercepted":0,"lost":0}
    color=tested["color"];own=0;res={"passes":0,"completed":0,"intercepted":0,"lost":0}
    last_own=None
    for t in e["touches"]:
        if t["color"]==color:
            if last_own is not None and t["id"]!=last_own["id"]:
                res["passes"]+=1;res["completed"]+=1
            own+=1;last_own=t
        elif last_own is not None:
            res["intercepted"]+=1;last_own=None
    return res

def main():
    out=Path(sys.argv[1])
    data=json.loads((out/"results.json").read_text())
    eps=data["episodes"]
    print(f"run: {out}  episodes: {len(eps)}  dir_unit: {data['meta']['dir_unit']}  "
          f"code: {data['meta']['code']['revision'][:9]} dirty={data['meta']['code']['dirty']}")

    duel=defaultdict(lambda:{"w":0,"d":0,"l":0,"gf":0,"ga":0,"first":0,"pairs":0})
    for scenario in sorted({e["scenario"] for e in eps}):
        pairs=defaultdict(dict)
        for e in eps:
            if e["scenario"]==scenario:pairs[e["pair"]][e["episode"]]=e
        for pair in sorted(pairs):
            a=pairs[pair].get(0);b=pairs[pair].get(1)
            if not a or not b:continue
            if scenario=="pass_moving_defender":
                ga=a["goals_blue"] if a["tested"]["color"]==BLUE else a["goals_yellow"]
                gb=b["goals_blue"] if b["tested"]["color"]==BLUE else b["goals_yellow"]
            else:
                ga=a["goals_blue"]+b["goals_yellow"]   # adaptive: blue in ep0, yellow in ep1
                gb=a["goals_yellow"]+b["goals_blue"]
            fa=a["first_touch"] and a["first_touch"]["color"]==(BLUE if scenario!="pass_moving_defender" else a["tested"]["color"])
            fb=b["first_touch"] and b["first_touch"]["color"]==(YELLOW if scenario!="pass_moving_defender" else b["tested"]["color"])
            d=duel[scenario]
            d["pairs"]+=1;d["gf"]+=ga;d["ga"]+=gb
            d["w"]+=ga>gb;d["d"]+=ga==gb;d["l"]+=ga<gb
            d["first"]+=bool(fa)+bool(fb)
    for scenario,d in sorted(duel.items()):
        if d["pairs"]:
            print(f"{scenario:22s} pairs={d['pairs']} adaptive W/D/L={d['w']}/{d['d']}/{d['l']} "
                  f"goals {d['gf']}:{d['ga']} first_touch {d['first']}")

    by=defaultdict(list)
    for e in eps:by[e["scenario"]].append(e)
    print("\nper-scenario details:")
    for scenario,items in sorted(by.items()):
        goals=sum(e["goals_blue"]+e["goals_yellow"] for e in items)
        outs=sum(e["outs"] for e in items)
        touches=defaultdict(int)
        for e in items:
            for t in e["touches"]:touches[t["color"]]+=1
        speeds=[e["max_ball_speed_m_s"] for e in items]
        rspeeds=[v for e in items for v in e["max_robot_speed_m_s"].values()]
        dt=sum(len(e["double_touches"]) for e in items)
        line=(f"{scenario:22s} eps={len(items)} goals={goals} outs={outs} "
              f"touches B/Y={touches[BLUE]}/{touches[YELLOW]} "
              f"max_ball={max(speeds):.2f}m/s max_robot={max(rspeeds):.2f}m/s double_touches={dt}")
        if scenario=="pass_moving_defender":
            agg=defaultdict(int)
            for e in items:
                for k,v in pass_outcomes(e).items():agg[k]+=v
            line+=f" pass_attempts={agg['passes']} completed={agg['completed']} intercepted={agg['intercepted']}"
        print(line)
    ft=[e["first_touch"]["latency_ms"] for e in by.get("restart_return",[]) if e["first_touch"]]
    if ft:
        ft.sort()
        print(f"restart_return first-touch latency ms: min={ft[0]} median={ft[len(ft)//2]} max={ft[-1]} n={len(ft)}")

if __name__=="__main__":main()
