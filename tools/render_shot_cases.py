"""Render strategy snapshots as original PNG diagrams, not browser captures."""
import json,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'PAcmaCS/serviz/frontend/public/training'
data=json.loads((OUT/'cases.json').read_text());T=data['transform'];font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
f=ImageFont.truetype(font,19);small=ImageFont.truetype(font,14);big=ImageFont.truetype(font,27)
def pt(x,y):return (550+x*.2,420-y*.2)
def line(d,a,b,fill,width=2):d.line([pt(*a),pt(*b)],fill=fill,width=width)
def arrow(d,a,b,color):
    p,q=pt(*a),pt(*b);d.line([p,q],fill=color,width=3);theta=math.atan2(q[1]-p[1],q[0]-p[0]);
    d.polygon([q,(q[0]-14*math.cos(theta-.45),q[1]-14*math.sin(theta-.45)),(q[0]-14*math.cos(theta+.45),q[1]-14*math.sin(theta+.45))],fill=color)
def frame(scene,color=None):
    im=Image.new('RGB',(1100,800),'#101925');d=ImageDraw.Draw(im)
    title=f"Ситуация {scene['id']} · {scene['category']}";d.text((35,24),title,font=big,fill='white')
    d.rectangle([pt(-2250,1500),pt(2250,-1500)],fill='#226b49',outline='#c4cbd4',width=5)
    for x in (-2250,2250):
        d.rectangle([pt(min(x,x+(-180 if x<0 else 180)),400),pt(max(x,x+(-180 if x<0 else 180)),-400)],fill='#18392d',outline='#73aaff' if x<0 else '#f5d351',width=3)
        line(d,(x,-385),(x,385),'#226b49',6)
        px=x+ (500 if x<0 else -500);d.rectangle([pt(min(x,px),675),pt(max(x,px),-675)],outline='#a7d0bb',width=2)
    line(d,(0,-1500),(0,1500),'#a7d0bb');d.ellipse([pt(-300,300),pt(300,-300)],outline='#a7d0bb',width=2)
    d.text((100,83),'Синие атакуют →',font=f,fill='#8ebaff');d.text((745,83),'← Жёлтые атакуют',font=f,fill='#ffe17b')
    for name,fill in [('blue','#3888ed'),('yellow','#f2cf42')]:
        for r in scene[name]:
            x,y=pt(r['x'],r['y']);rad=20
            d.ellipse((x-rad,y-rad,x+rad,y+rad),fill=fill,outline='white',width=2)
            d.text((x,y),str(r['id']),font=small,anchor='mm',fill='black' if name=='yellow' else 'white')
            h=r['heading'];d.line((x+14*math.cos(h),y-14*math.sin(h),x+24*math.cos(h),y-24*math.sin(h)),fill='white',width=3)
            if abs(r['vx'])+abs(r['vy'])>0:arrow(d,(r['x'],r['y']),(r['x']+r['vx']*.4,r['y']+r['vy']*.4),'#92f4b8')
    b=scene['ball'];x,y=pt(b['x'],b['y']);d.ellipse((x-7,y-7,x+7,y+7),fill='#ff8b2b',outline='white',width=2)
    if color:
        dec=scene['decisions'][color];d.text((35,747),f"{color.upper()} / {dec['profile']} · {dec['phase']} · {dec['decision']}",font=f,fill='white')
        for p in dec['proposals']:
            r=scene[color][p['robot']];x,y=pt(r['x'],r['y']);d.ellipse((x-27,y-27,x+27,y+27),outline='#fafafa',width=3)
            if p['endpoint']:arrow(d,(b['x'],b['y']),p['endpoint'],'white')
    else:d.text((35,747),'Кадр синтетической сцены · 3 × 3 · физические борта по линиям',font=f,fill='#b1bdcc')
    return im
for scene in data['cases']:
    frame(scene).save(OUT/f"case-{scene['id']}.png")
    for color in ('blue','yellow'):frame(scene,color).save(OUT/f"case-{scene['id']}-{color}.png")
print('180 PNG snapshots rendered')
