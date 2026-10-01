async function startAnnotation(){
const $=id=>document.getElementById(id),canvas=$('canvas'),ctx=canvas.getContext('2d');
const api=`${location.protocol}//${location.hostname}:8100/shot_labels`;
const dataset=await fetch('/training/cases.json').then(r=>r.json());
let index=0,color='blue',image=null,drawing=false,draft=null,serial=0;
const cacheKey=`ssl-labels:${dataset.dataset}`;
const pending=new Map();
let labels={};try{labels=JSON.parse(localStorage.getItem(cacheKey)||'{}')}catch{}
try{const r=await fetch(api,{signal:AbortSignal.timeout(4000)});if(!r.ok)throw Error(r.status);const saved=await r.json();for(const [k,label] of Object.entries(labels)){if(!saved.labels[k]||label.updated_at>saved.labels[k].updated_at)pending.set(k,label)}labels={...labels,...saved.labels,...Object.fromEntries(pending)}}catch{$('status').textContent='Сервер сохранения пока недоступен; стрелки сохраняются в браузере.'}
const scene=()=>dataset.cases[index],key=()=>scene().id+'-'+color;
const xy=([x,y])=>[550+x*.2,420-y*.2],world=e=>{const b=canvas.getBoundingClientRect();return [Math.max(-2500,Math.min(2500,((e.clientX-b.left)*1100/b.width-550)/.2)),Math.max(-1600,Math.min(1600,(420-(e.clientY-b.top)*800/b.height)/.2))]};
function path(points,stroke,dash=[]){if(points.length<2)return;ctx.beginPath();ctx.setLineDash(dash);ctx.strokeStyle=stroke;ctx.lineWidth=4;points.map(xy).forEach((p,i)=>i?ctx.lineTo(...p):ctx.moveTo(...p));ctx.stroke();ctx.setLineDash([]);const a=xy(points.at(-2)),b=xy(points.at(-1)),t=Math.atan2(b[1]-a[1],b[0]-a[0]);ctx.beginPath();ctx.moveTo(...b);ctx.lineTo(b[0]-16*Math.cos(t-.45),b[1]-16*Math.sin(t-.45));ctx.lineTo(b[0]-16*Math.cos(t+.45),b[1]-16*Math.sin(t+.45));ctx.fillStyle=stroke;ctx.fill()}
function render(){if(!image)return;ctx.drawImage(image,0,0);const s=scene(),decision=s.decisions[color];if($('proposal').checked){for(const p of decision.proposals){const r=s[color][p.robot],pos=xy([r.x,r.y]);ctx.beginPath();ctx.strokeStyle='white';ctx.lineWidth=3;ctx.arc(...pos,27,0,Math.PI*2);ctx.stroke();if(p.endpoint)path([[s.ball.x,s.ball.y],p.endpoint],'#ffffff',[10,8])}}
 const points=draft||labels[key()]?.points;if(points)path(points,'#ff7bac');$('download').href=canvas.toDataURL('image/png');$('download').download=`shot-${key()}.png`;
 $('detail').textContent=`${s.id} · ${s.category} · ${color==='blue'?'Синие':'Жёлтые'} / ${decision.profile}: ${decision.phase}, ${decision.decision}. ${decision.proposals.length?'Удар разрешён: '+(decision.proposals.some(p=>p.allow_kick)?'да':'ожидаем партнёра'):'Сейчас стратегия не выбирает удар; можно указать, что делать при владении.'}`;
 $('progress').textContent=`Размечено ${Object.keys(labels).length} / 120`;document.querySelectorAll('#cases button').forEach((b,i)=>{b.classList.toggle('selected',i===index);b.classList.toggle('done',!!labels[dataset.cases[i].id+'-'+color])});$('blue').style.outline=color==='blue'?'2px solid white':'';$('yellow').style.outline=color==='yellow'?'2px solid white':'';
}
async function load(){draft=null;const token=++serial,s=scene(),im=new Image();im.src=`/training/case-${s.id}.png`;await im.decode();if(token!==serial)return;image=im;render()}
async function save(){if(!draft||draft.length<2)return;const label={dataset:dataset.dataset,case:scene().id,color,points:draft.map(p=>p.map(x=>Math.round(x*100)/100)),updated_at:new Date().toISOString()};labels[key()]=label;pending.set(key(),label);localStorage.setItem(cacheKey,JSON.stringify(labels));draft=null;render();$('status').textContent='Сохраняю…';try{const r=await fetch(api,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(label)});if(!r.ok)throw Error(await r.text());if(pending.get(label.case+'-'+label.color)===label)pending.delete(label.case+'-'+label.color);$('status').textContent='Сохранено на компьютере. Codex и ZCode увидят стрелку.'}catch{$('status').textContent='Сохранено в браузере; сервер недоступен. Не закрывай страницу — повторим отправку.'}}
canvas.addEventListener('pointerdown',e=>{e.preventDefault();canvas.setPointerCapture(e.pointerId);const p=world(e),b=[scene().ball.x,scene().ball.y];if($('mode').value==='direct'){draft=[b,p];save()}else if($('mode').value==='path'){draft=draft||[b];draft.push(p);render()}else{draft=[b,p];drawing=true;render()}});
canvas.addEventListener('pointermove',e=>{if(!drawing)return;const p=world(e),last=draft.at(-1);if(Math.hypot(p[0]-last[0],p[1]-last[1])>20){draft.push(p);if(draft.length>250)draft.splice(1,1);render()}});
canvas.addEventListener('pointerup',()=>{if(drawing){drawing=false;save()}});canvas.addEventListener('pointercancel',()=>{drawing=false;draft=null;render()});
$('finish').onclick=save;$('undo').onclick=()=>{draft=draft||labels[key()]?.points.map(p=>[...p]);if(draft?.length>1)draft.pop();render()};$('proposal').onchange=render;
async function move(i,c=color){if(draft?.length>1)await save();index=(i+60)%60;color=c;$('status').textContent='';await load()}
$('next').onclick=()=>move(index+1);$('prev').onclick=()=>move(index-1);$('blue').onclick=()=>move(index,'blue');$('yellow').onclick=()=>move(index,'yellow');
dataset.cases.forEach((s,i)=>{const b=document.createElement('button');b.textContent=s.id;b.title=s.category;b.onclick=()=>move(i);$('cases').append(b)});
$('export').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify({dataset:dataset.dataset,labels},null,2)],{type:'application/json'}));a.download='ssl-shot-labels.json';a.click();URL.revokeObjectURL(a.href)};
// Retry local annotations after a transient backend failure; never require a manual handoff.
setInterval(async()=>{for(const [k,label] of pending){try{const r=await fetch(api,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...label,dataset:dataset.dataset})});if(r.ok&&pending.get(k)===label){pending.delete(k);$('status').textContent='Сохранено на компьютере.'}}catch{break}}},30000);
await load();

}
startAnnotation().catch(error=>{document.getElementById("status").textContent="Не удалось загрузить разметку. Обнови страницу. Причина: "+error.message;console.error(error)});
