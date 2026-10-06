"""Final FB4 boundary: explicit IDs, bounded motion, no ball actuators."""
import math


def stopped(robot_id):
    return dict(robot_id=robot_id, forward_vel=0., left_vel=0., angular_vel=0.,
                angle=None, kick_up=False, kick_forward=False, auto_kick_up=False,
                auto_kick_forward=False, auto_kick_momentum=False,
                kicker_setting=0, dribbler_setting=0)


def constrain(payload, ids, yellow, moving, max_speed=300.):
    commands = {i: stopped(i) for i in ids}
    if payload.get('control') != 'actuate_robot':
        return list(commands.values())
    data = payload.get('data', {})
    if data.get('isteamyellow') != yellow:
        return list(commands.values())
    for raw in data.get('robot_commands', []):
        rid = raw.get('robot_id')
        if rid not in commands or not moving:
            continue
        x, y = raw.get('forward_vel', 0.), raw.get('left_vel', 0.)
        angle, angular = raw.get('angle'), raw.get('angular_vel')
        numbers = [x, y] + ([angle] if angle is not None else [angular])
        if any(not isinstance(v, (int, float)) or not math.isfinite(v) for v in numbers):
            continue
        scale = min(1., max_speed / max(math.hypot(x, y), 1.))
        commands[rid].update(forward_vel=x*scale, left_vel=y*scale,
                             angle=max(-.25, min(.25, angle)) if angle is not None else None,
                             angular_vel=max(-.5, min(.5, angular)) if angle is None else None)
    return list(commands.values())
