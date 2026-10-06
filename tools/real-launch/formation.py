"""Formation velocities; all ball actuators remain off."""
import math
from command_gate import stopped

def targets(ids,attack):
    return {ids[0]:(-attack*1900.,0.),ids[1]:(-attack*650.,550.),ids[2]:(-attack*650.,-550.)}

def command(rid,pose,target,attack,obstacles=()):
    cmd=stopped(rid)
    x,y,h=pose;dx,dy=target[0]-x,target[1]-y;distance=math.hypot(dx,dy)
    goal_heading=0. if attack==1 else math.pi
    error=(goal_heading-h+math.pi)%(2*math.pi)-math.pi
    reached=distance<60 and abs(error)<.12
    vx,vy=(0.,0.) if distance<60 else (dx*min(2.,600/max(distance,1)),dy*min(2.,600/max(distance,1)))
    # Slow down and yield before another robot; never push through its marker.
    for ox,oy in obstacles:
        rx,ry=ox-x,oy-y;gap=math.hypot(rx,ry)
        if gap<320 and vx*rx+vy*ry>0:
            scale=max(0.,min(1.,(gap-210)/110));vx*=scale;vy*=scale
    cmd.update(forward_vel=vx*math.cos(h)+vy*math.sin(h),left_vel=-vx*math.sin(h)+vy*math.cos(h),angular_vel=0. if abs(error)<.12 else -max(-1.,min(1.,2*error)))
    return cmd,reached
