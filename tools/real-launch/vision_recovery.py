"""One bounded recovery per visibility loss; no hardware I/O."""
import math
from command_gate import stopped

class VisionRecovery:
    def __init__(self,ids):
        self.ids=tuple(ids);self.was_visible={i:False for i in ids};self.pose={};self.motion={}
        self.jobs={};self.charge_since={i:None for i in ids};self.ball_seen=False;self.last_handler=None

    def apply(self,now,poses,ball_fresh,handler,desired):
        if ball_fresh and handler in self.ids:self.last_handler=handler
        if self.ball_seen and not ball_fresh and self.last_handler in self.ids:
            rid=self.last_handler
            if rid not in self.jobs and rid in poses:
                self.jobs[rid]=dict(kind='ball',stage='charge',at=now,charged=self.charge_since[rid] if self.charge_since[rid] is not None else now)
        self.ball_seen=ball_fresh
        for rid in self.ids:
            visible=rid in poses
            if self.was_visible[rid] and not visible:
                self.jobs.pop(rid,None)  # Never arm the kicker without a robot marker.
                motion=self.motion.get(rid)
                if motion and math.hypot(*motion)>40.:
                    magnitude=math.hypot(*motion)
                    self.jobs[rid]=dict(kind='robot',stage='back',at=now,local=(-200*motion[0]/magnitude,-200*motion[1]/magnitude))
            self.was_visible[rid]=visible
            if visible:self.pose[rid]=poses[rid]
        result={i:dict(desired.get(i,stopped(i))) for i in self.ids}
        for rid in self.ids:
            if rid not in poses:result[rid]=stopped(rid)
            job=self.jobs.get(rid)
            if job:
                cmd=stopped(rid)
                if job['stage']=='charge':
                    cmd.update(dribbler_setting=15,kicker_setting=6)
                    if now-job['charged']>=5.:job.update(stage='shot',at=now)
                if job['stage']=='shot':
                    if now-job['at']<1.:cmd.update(dribbler_setting=15,kicker_setting=6,auto_kick_forward=True)
                    else:job.update(stage='back',at=now,local=(-200.,0.))
                if job['stage']=='back':
                    # Last local direction is usable even when the marker has disappeared.
                    if now-job['at']<.5:
                        cmd=stopped(rid);cmd.update(forward_vel=job['local'][0],left_vel=job['local'][1])
                    else:self.jobs.pop(rid,None);cmd=stopped(rid)
                result[rid]=cmd
            cmd=result[rid]
            if not job and rid in poses and math.hypot(cmd['forward_vel'],cmd['left_vel'])>40.:
                self.motion[rid]=(cmd['forward_vel'],cmd['left_vel'])
            if cmd['kicker_setting']>0:
                if self.charge_since[rid] is None:self.charge_since[rid]=now
            else:self.charge_since[rid]=None
        return result
