"""Local boarded drill geometry and crossing-based goals, millimetres."""
FIELD_X=2250.;FIELD_Y=1500.;MARGIN=0.;BALL_RADIUS=22.
WALL_X=FIELD_X+MARGIN;WALL_Y=FIELD_Y+MARGIN
GOAL_LINE=FIELD_X+BALL_RADIUS;GOAL_HALF=400.-BALL_RADIUS


def arena_event(previous,current,boards=True):
    if previous is not None:
        for sign,color in ((1,'blue'),(-1,'yellow')):
            a,b=previous[0]*sign,current[0]*sign
            if a<=GOAL_LINE<b:
                fraction=(GOAL_LINE-a)/(b-a)
                y=previous[1]+(current[1]-previous[1])*fraction
                if abs(y)<GOAL_HALF:return 'goal-'+color
    limit_x,limit_y=(WALL_X+80,WALL_Y+80) if boards else (FIELD_X+BALL_RADIUS,FIELD_Y+BALL_RADIUS)
    if boards and abs(current[1])<GOAL_HALF:limit_x=FIELD_X+180+80
    if abs(current[0])>limit_x or abs(current[1])>limit_y:return 'escape' if boards else 'out'
    return None
