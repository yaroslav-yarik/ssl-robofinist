"""New adaptive choices; the frozen yellow does not import this module."""
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.pressure import shot_opportunity
from bridge.strategy.tactics import lane_margin,ball_arrival,receiver_arrival,MAX_PASS_LENGTH


def finish_combination(field,receiver):
    """Move a receiver into reachable space with the widest useful goal angle."""
    ball=field.ball.get_pos();sign=-field.polarity
    candidates=[receiver.get_pos()]
    candidates += [aux.Point(sign*x,y) for x in (600,950,1250,1500) for y in (-950,-600,-300,0,300,600,950)]
    choices=[]
    for point in candidates:
        distance=aux.dist(ball,point)
        if not 350<distance<=MAX_PASS_LENGTH:continue
        if abs(point.x)>1500 or abs(point.y)>1120:continue
        flight=ball_arrival(distance)
        if flight==float('inf'):continue
        if receiver_arrival(receiver,point)>flight+1.1:continue
        if lane_margin(field,receiver.get_pos(),point,1000)<180:continue
        corridor=lane_margin(field,ball,point,distance/flight)
        if corridor<165:continue
        future=shot_opportunity(field,point,flight+.3)
        if future.clearance<165 or future.opening<.18:continue
        safety=min((aux.dist(point,e.get_pos()+e.get_vel()*min(flight,1.5)) for e in field.active_enemies(True)),default=2000)
        if safety<250:continue
        score=min(future.opening,1.4)*900+future.score*220+min(corridor,400)*.15-aux.dist(receiver.get_pos(),point)*.08
        choices.append((score,point,False,future.target,future.clearance))
    if not choices:return None
    _,point,lead,target,clearance=max(choices,key=lambda c:c[0])
    return point,lead,target,clearance
