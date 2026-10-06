"""Read live speed tuning without reloading a robot process."""
import json,math
DEFAULTS={'angular_multiplier':1.2,'goalkeeper_linear_multiplier':1.2,'attacker_linear_multiplier':1.5}
def read_tuning(path):
    try:data=json.loads(path.read_text())
    except (OSError,ValueError):data={}
    result=dict(DEFAULTS)
    for key in result:
        value=data.get(key,result[key])
        if isinstance(value,(int,float)) and math.isfinite(value) and .1<=value<=2:result[key]=float(value)
    return result

def drawing_target(state):
    target=state.get('target')
    if state.get('state')!='moving' or not isinstance(target,(list,tuple)) or len(target)!=2:return None
    if not all(isinstance(v,(int,float)) and math.isfinite(v) for v in target):return None
    return target
