import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
const root=new URL('../',import.meta.url);
const ts=createRequire(new URL('PAcmaCS/serviz/frontend/package.json',root))('typescript');
const compile=s=>ts.transpileModule(s,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS}}).outputText;
const helpers={exports:{}};
vm.runInNewContext(compile(fs.readFileSync(new URL('PAcmaCS/serviz/frontend/src/components/field_view.ts',root),'utf8')),helpers);
const {safeViewport,safeGeometry,containsField}=helpers.exports;
assert.equal(safeGeometry(null,{}),null);assert.equal(safeGeometry({length:NaN,width:3000},{}),null);
assert.equal(safeGeometry({length:-1,width:3000},{}),null);
const geometry=safeGeometry({length:4500,width:3000,goalWidth:Infinity},{goalWidth:800});assert.equal(geometry.goalWidth,800);
assert.equal(containsField({root:{content:[{componentType:'Field'}]}}),true);assert.equal(containsField({root:{content:[]}}),false);
for(const scale of [.3,.9,10])for(const x of [-1e6,1e6])for(const y of [-1e6,1e6]) {
 const v=safeViewport(800,600,scale,x,y);
 assert(v.x+(1-v.scale)*400<800 && v.x+(1+v.scale)*400>0);
 assert(v.y+(1-v.scale)*300<600 && v.y+(1+v.scale)*300>0);
}
class Target {
 constructor(){this.listeners=new Map();}
 addEventListener(n,f){if(!this.listeners.has(n))this.listeners.set(n,new Set());this.listeners.get(n).add(f);}
 removeEventListener(n,f){this.listeners.get(n)?.delete(f);}
 fire(n,event={}){for(const f of this.listeners.get(n)||[])f(event);}
}
class Element extends Target {
 constructor(tag){super();this.tag=tag;this.style={};this.children=[];this.attributes={};this.parent=null;}
 setAttribute(k,v){this.attributes[k]=String(v);}
 append(...items){for(const i of items)this.appendChild(i);}
 appendChild(i){i.remove();this.children.push(i);i.parent=this;return i;}
 remove(){if(this.parent)this.parent.children=this.parent.children.filter(e=>e!==this);this.parent=null;}
 replaceChildren(...items){this.children=[];this.append(...items);}
 set innerHTML(s){assert.equal(s,'');this.children=[];}
 get innerHTML(){return this.children.length?'content':'';}
 getBoundingClientRect(){return {width:800,height:600,left:0,right:800,top:0,bottom:600};}
}
const window=new Target(),document=new Target();document.createElement=t=>new Element(t);document.createElementNS=(_,t)=>new Element(t);
const callbacks=[];const bus=new Target();bus.on=bus.addEventListener;bus.off=bus.removeEventListener;
let disconnected=false;const warnings=[];
const context={exports:{},...helpers.exports,document,window,bus,subscribeToTopic(){},sendMessage(){},getRobotImageHref:()=>'/robot.svg',getRobotSkinMode:()=> 'id_pattern',requestAnimationFrame:f=>callbacks.push(f),ResizeObserver:class{observe(){}disconnect(){disconnected=true;}},console:{warn:(...args)=>warnings.push(args),log(){}}};
const source=fs.readFileSync(new URL('PAcmaCS/serviz/frontend/src/components/field.ts',root),'utf8').replace(/^import .*;$/gm,'');
vm.runInNewContext(compile(source),context);
const container=new Element('section');const cleanup=context.exports.default.factory({element:container});
const flush=()=>{while(callbacks.length)callbacks.shift()();};flush();
const field=container.children[0],drawing=container.children[2],button=container.children.find(e=>e.tag==='button');
assert.equal(field.style.width,'100%');assert.equal(field.style.height,'100%');
const down=()=>container.fire('mousedown',{clientX:100,clientY:100,altKey:false});
down();window.fire('mousemove',{clientX:999999,clientY:999999,buttons:1});assert(!field.style.transform.includes('999999'));
button.fire('click');assert.equal(field.style.transform,'translate(0px, 0px) scale(0.9)');
down();window.fire('mousemove',{clientX:400,clientY:200,buttons:0});assert.equal(field.style.transform,'translate(0px, 0px) scale(0.9)');
down();window.fire('blur');window.fire('mousemove',{clientX:400,clientY:200,buttons:1});assert.equal(field.style.transform,'translate(0px, 0px) scale(0.9)');
const original=field.attributes.viewBox;bus.fire('update_geometry',null);assert.equal(field.attributes.viewBox,original);
bus.fire('update_geometry',{length:4500,width:3000});assert(!field.attributes.viewBox.includes('NaN'));
bus.fire('update_sprites',{vision_feed:{data:[{type:'ball'}],is_visible:true}});flush();assert.equal(warnings.length,1);
bus.fire('update_sprites',{vision_feed:{data:[{type:'ball',x:0,y:0}],is_visible:true}});flush();assert(drawing.children.some(g=>g.children.some(e=>e.tag==='circle')),'valid frame after bad frame must draw');
cleanup();assert.equal(window.listeners.get('mousemove').size,0);assert(disconnected);
console.log('OK: actual field fits viewport, survives missing mouseup/blur/invalid geometry/frame, resets view and cleans listeners; closed layout detection.');

const mainSource=fs.readFileSync(new URL('PAcmaCS/serviz/frontend/src/main.ts',root),'utf8').replace(/^import .*;$/gm,'');
for(const saved of ['{',JSON.stringify({root:{type:'stack',content:[]}}),JSON.stringify({root:{content:[{componentType:'Field'}]}})]) {
 const instances=[];
 class Layout {
  constructor(){this.state={};this.added=0;instances.push(this);}
  registerComponentFactoryFunction(){}newDragSource(){}on(){}updateRootSize(){}
  saveLayout(){return this.state;}
  loadLayout(config){this.state=JSON.parse(JSON.stringify(config));}
  addComponent(type){this.added++;this.state.root.content.push({componentType:type});}
 }
 const mainBus=new Target();mainBus.on=mainBus.addEventListener;mainBus.emit=mainBus.fire;
 const doc={querySelector:()=>new Element('div'),querySelectorAll:()=>[],createElement:tag=>new Element(tag)};
 vm.runInNewContext(compile(mainSource),{GoldenLayout:Layout,LayoutConfig:{fromResolved:v=>v},DefaultConfig:{root:{content:[{componentType:'Field'}]}},bus:mainBus,containsField,document:doc,window:new Target(),localStorage:{getItem:()=>saved,setItem(){}},loadComponents:()=>[[{name:'Field',factory(){}}],[]],loadLayouts(){},console:{warn(){},log(){}}});
 assert(containsField(instances[0].state),'missing/corrupt saved layout must recover field');
 assert(instances[0].added<=1,'existing field must not duplicate');
}
console.log('OK: actual main startup recovers malformed saved layout or closed field without duplicating an existing field.');
