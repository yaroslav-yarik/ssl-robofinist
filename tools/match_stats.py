"""Observed shot departures, active-time quarters and strategy-confirmed passes.

A shot points at the goal mouth plus 200 mm each side for near misses,
before any wall reflection; not xG.
No event is inferred from a reset, missing vision or a ball ricochet alone.
"""
import math

class MatchStats:
    def __init__(self,saved=None):
        self.shots={'blue':0,'yellow':0}
        self.passes={c:{'total':0,'successful':0} for c in self.shots}
        self.quarters=[0.,0.,0.,0.]
        self.started_at=None
        if isinstance(saved,dict) and saved.get('version')==2:
            self.started_at=saved.get('started_at')
            for c in self.shots:
                self.shots[c]=max(0,int(saved.get('shots',{}).get(c,0)))
                for k in self.passes[c]:self.passes[c][k]=max(0,int(saved.get('passes',{}).get(c,{}).get(k,0)))
            q=saved.get('quarter_seconds',[])
            if len(q)==4:self.quarters=[max(0,float(v)) for v in q]
        self.counters={};self.reset_observation()

    def reset_observation(self):
        self.previous=None;self.touch=None;self.last_release=-1000.

    def team_events(self,color,epoch,events):
        key=(color,epoch)
        old=self.counters.get(key,{'launched':0,'received':0})
        for source,target in [('launched','total'),('received','successful')]:
            current=max(0,int(events.get(source,0)))
            self.passes[color][target]+=max(0,current-old[source])
        self.counters[key]={k:max(0,int(events.get(k,0))) for k in ('launched','received')}

    def observe(self,now,ball,robots):
        x,y=ball
        if self.previous is None:self.previous=(now,ball,0.);return
        previous_time,previous_ball,previous_speed=self.previous
        dt=now-previous_time
        if not 0<dt<=.25:
            self.reset_observation();self.previous=(now,ball,0.);return
        vx=(x-previous_ball[0])/dt;vy=(y-previous_ball[1])/dt
        speed=math.hypot(vx,vy)
        if abs(x)<=2250 and abs(y)<=1500:
            # Left to right, four equal vertical strips. Exclude reset/missing time.
            index=min(3,max(0,int((previous_ball[0]+2250)/1125)))
            self.quarters[index]+=dt
        candidates=[(math.dist(ball,(r['x'],r['y'])),c,r['id']) for c,team in robots.items() for r in team]
        nearest=min(candidates,default=(10000,None,None))
        if nearest[0]<140:
            # Do not assign a collision with two teams as an unambiguous touch.
            opponents=[d for d,c,i in candidates if c!=nearest[1]]
            if min(opponents,default=10000)>nearest[0]+15:
                self.touch=(now,nearest[1],nearest[2])
        if self.touch and now-self.touch[0]<.35 and nearest[0]>140 and speed>=550:
            color=self.touch[1]
            if now-self.last_release>.45:
                goal_x=2250 if color=='blue' else -2250
                if abs(vx)>1:
                    arrival=(goal_x-x)/vx
                    if 0<arrival<10 and abs(y+vy*arrival)<=600:
                        self.shots[color]+=1
                self.last_release=now
            self.touch=None
        if self.touch and now-self.touch[0]>=.35:self.touch=None
        self.previous=(now,ball,speed)

    def snapshot(self):
        total=sum(self.quarters)
        return {'version':2,'started_at':self.started_at,'shots':dict(self.shots),
                'passes':{c:dict(v) for c,v in self.passes.items()},
                'quarter_seconds':list(self.quarters),'observed_seconds':total,
                'quarter_percent':[100*v/total if total else 0 for v in self.quarters]}
