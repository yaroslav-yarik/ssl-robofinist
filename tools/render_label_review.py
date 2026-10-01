import json,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
r=Path(__file__).resolve().parents[1];d=json.loads((r/'PAcmaCS/serviz/frontend/public/training/cases.json').read_text());cs={x['id']:x for x in d['cases']};ls=json.loads((r/'.runtime/label-review/labels-snapshot.json').read_text())['labels'];font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';f=ImageFont.truetype(font,20);small=ImageFont.truetype(font,15)
im=Image.new('RGB',(1400,1060),'#111c29');draw=ImageDraw.Draw(im)
for n,key in enumerate(['003-blue','013-blue','019-blue','055-blue']):
 ox=(n%2)*700;oy=(n//2)*530;scene=cs[key[:3]];label=ls[key];color=label['color']
 def pt(p):return ox+350+p[0]*.13,oy+285-p[1]*.13
 def segment(a,b,c,w=3):draw.line([pt(a),pt(b)],fill=c,width=w)
 def arrow(points,c):
  for a,b in zip(points,points[1:]):segment(a,b,c)
  a,b=pt(points[-2]),pt(points[-1]);t=math.atan2(b[1]-a[1],b[0]-a[0]);draw.polygon([b,(b[0]-12*math.cos(t-.5),b[1]-12*math.sin(t-.5)),(b[0]-12*math.cos(t+.5),b[1]-12*math.sin(t+.5))],fill=c)
 draw.text((ox+30,oy+18),key+' · '+scene['category'],font=f,fill='white')
 draw.text((ox+30,oy+49),'Белый: стратегия · розовый: твой план',font=small,fill='#c4d0e0')
 draw.rectangle([pt([-2250,1500]),pt([2250,-1500])],fill='#23684c',outline='#c4cbd4',width=3)
 segment([0,-1500],[0,1500],'#7eb49a',1)
 for name,c in [('blue','#398af3'),('yellow','#e6c63c')]:
  for b in scene[name]:
   x,y=pt([b['x'],b['y']]);draw.ellipse((x-12,y-12,x+12,y+12),fill=c,outline='white');draw.text((x,y),str(b['id']),font=small,anchor='mm',fill='black' if name=='yellow' else 'white')
 ball=[scene['ball']['x'],scene['ball']['y']]
 for proposal in scene['decisions'][color]['proposals']:
  if proposal['endpoint']:arrow([ball,proposal['endpoint']],'white')
 clean=[label['points'][0]]
 for p in label['points'][1:]:
  if math.dist(p,clean[-1])>=80:clean.append(p)
 arrow(clean,'#ff83b3')
 for i,p in enumerate(clean[1:-1],1):
  x,y=pt(p);draw.ellipse((x-6,y-6,x+6,y+6),fill='#ff83b3');draw.text((x+10,y-20),f'Приём {i}',font=small,fill='#ffb3d2')
 x,y=pt(ball);draw.ellipse((x-5,y-5,x+5,y+5),fill='#ff932f',outline='white')
 text=['Прямой удар: направление почти совпадает','Пас партнёру → удар в свободный край','Пас в будущую точку → приём → удар','Первый пас ≈ 2,61 м: нужно укоротить цепочку'][n]
 draw.text((ox+30,oy+505),text,font=small,fill='#d5e0ed')
p=r/'.runtime/label-review/examples.png';im.save(p);print(p)
