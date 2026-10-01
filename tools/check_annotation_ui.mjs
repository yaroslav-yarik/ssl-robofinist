// Offline startup/interaction regression. No browser or simulator access.
import vm from 'node:vm';
import {fileURLToPath} from 'node:url';
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const folder=path.join(root,'PAcmaCS/serviz/frontend/public/training');
const source=fs.readFileSync(path.join(folder,'annotate.js'),'utf8');
const html=fs.readFileSync(path.join(folder,'index.html'),'utf8');
const dataset=JSON.parse(fs.readFileSync(path.join(folder,'cases.json'),'utf8'));
for(const base of ['http://localhost:8000/training','http://localhost:8000/training/']){
 const script=html.match(/src="([^"]*annotate.js[^"]*)"/)[1];assert.equal(new URL(script,base).pathname,'/training/annotate.js');
 for(const offline of [false,true]){
  const nodes=new Map(),errors=[],posts=[];
  function node(){return {textContent:'',style:{},classList:{toggle(){}},children:[],events:{},value:'direct',checked:true,append(child){this.children.push(child)},addEventListener(name,fn){this.events[name]=fn},setPointerCapture(){},getBoundingClientRect(){return {left:0,top:0,width:1100,height:800}},toDataURL(){return 'data:image/png;base64,'},getContext(){return new Proxy({},{get(){return ()=>{}}})},click(){}}}
  const get=id=>{if(!nodes.has(id))nodes.set(id,node());return nodes.get(id)};
  const document={getElementById:get,createElement:node,querySelectorAll:()=>get('cases').children};
  const fakeFetch=async(url,options={})=>{const resolved=new URL(url,base);if(resolved.pathname==='/training/cases.json')return {json:async()=>dataset};assert.equal(resolved.pathname,'/shot_labels','asset resolved outside training directory');if(options.method==='POST'){posts.push(JSON.parse(options.body));return {ok:true}}if(offline)throw Error('offline');return {ok:true,json:async()=>({labels:{}})}};
  class Image{set src(url){assert.equal(new URL(url,base).pathname.startsWith('/training/case-'),true)}async decode(){}}
  vm.runInNewContext(source,{document,Image,fetch:fakeFetch,location:new URL(base),localStorage:{getItem:()=>null,setItem(){}},AbortSignal,setInterval(){},console:{error:e=>errors.push(e)},URL,Blob,Date,Math,Map,JSON,Object});
  const flush=async()=>{for(let i=0;i<12;i++)await new Promise(r=>setImmediate(r))};await flush();assert.deepEqual(errors,[]);assert.equal(get('cases').children.length,60);assert.equal(typeof get('next').onclick,'function');assert.match(get('detail').textContent,/001/);
  await get('next').onclick();assert.match(get('detail').textContent,/002/);await get('yellow').onclick();assert.match(get('detail').textContent,/Жёлтые/);
  get('canvas').events.pointerdown({preventDefault(){},pointerId:1,clientX:700,clientY:400});await flush();assert.equal(posts.length,1);assert.equal(posts[0].case,'002');assert.equal(posts[0].color,'yellow');assert.deepEqual(posts[0].points[0],[dataset.cases[1].ball.x,dataset.cases[1].ball.y]);
  console.log('OK',base,offline?'API unavailable: controls remain active':'API online: click persisted');
 }
}

import {createRequire} from 'node:module';
import {Writable,Readable} from 'node:stream';
const require=createRequire(fileURLToPath(new URL('../PAcmaCS/serviz/frontend/package.json',import.meta.url)));
const handler=require('serve-handler');
const start=JSON.parse(fs.readFileSync(path.join(root,'PAcmaCS/serviz/frontend/package.json'),'utf8')).scripts.start;
assert.ok(!start.includes(' -s '),'SPA catch-all must not hide training route');
const files={'/virtual/index.html':'MAIN','/virtual/training/index.html':'TRAINING','/virtual/training/annotate.js':'SCRIPT'};
for(const url of ['/training','/training/','/training/annotate.js']){
 let content='';const headers={};
 const response=new Writable({write(chunk,encoding,done){content+=chunk.toString();done()}});response.setHeader=(k,v)=>headers[k]=v;response.getHeader=k=>headers[k];response.removeHeader=k=>delete headers[k];response.writeHead=(s,h)=>{response.statusCode=s;Object.assign(headers,h)};
 const finished=new Promise(resolve=>response.on('finish',resolve));
 await handler({url,method:'GET',headers:{}},response,{public:'/virtual'}, {
  lstat:async p=>{if(!(p in files)){const e=Error('not found');e.code='ENOENT';throw e}return {isDirectory:()=>false,isSymbolicLink:()=>false,isFile:()=>true,size:Buffer.byteLength(files[p]),mtime:new Date('2026-01-01')}},
  createReadStream:p=>Readable.from([files[p]])
 });await finished;
 if(content!==(url.endsWith('.js')?'SCRIPT':'TRAINING'))throw Error(url+' routed to '+content);
 console.log('Routing OK',url);
}
