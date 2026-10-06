"""Shoot at the enemy goal on the ground; chip other clearances."""


def action_target(action):
    for _ in range(8):
        target=getattr(action,'target',None)
        if target is not None:return target.x,target.y
        action=getattr(action,'inner',None)
        if action is None:break
    return None


def target_mode(target,enemy_goal,goal_width=800.):
    return 'ground' if abs(target[0]-enemy_goal[0])<=1. and abs(target[1]-enemy_goal[1])<=goal_width/2 else 'chip'


class ShotChoice:
    def __init__(self):self.modes={}

    def reset(self):self.modes.clear()

    def apply(self,cmd,target=None,enemy_goal=None,goal_width=800.):
        rid=cmd.robot_id
        if target is not None and enemy_goal is not None:
            self.modes[rid]=target_mode(target,enemy_goal,goal_width)
        auto=cmd.auto_kick_forward or cmd.auto_kick_up
        manual=cmd.kick_forward or cmd.kick_up
        if not (auto or manual):return
        if rid not in self.modes:self.modes[rid]='chip'
        chip=self.modes[rid]=='chip'
        cmd.auto_kick_forward=bool(auto and not chip);cmd.auto_kick_up=bool(auto and chip)
        cmd.kick_forward=bool(manual and not chip);cmd.kick_up=bool(manual and chip)
