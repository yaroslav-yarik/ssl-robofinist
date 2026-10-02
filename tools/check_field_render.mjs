// Offline regression against actual TypeScript renderer: empty frames and independent fields.
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const require=createRequire(path.join(root,'PAcmaCS/serviz/frontend/package.json'));
const ts=require('typescript');
let source=fs.readFileSync(path.join(root,'PAcmaCS/serviz/frontend/src/components/field.ts'),'utf8').replace(/^import .*;$/gm,'');
source+='\nexports.drawForTest=drawImageSvg;';
const code=ts.transpileModule(source,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS}}).outputText;
class Element {
 constructor(tag){this.tag=tag;this.children=[];this.style={};this.attributes={};this.parent=null;}
 setAttribute(k,v){this.attributes[k]=v;}
 appendChild(child){child.remove();this.children.push(child);child.parent=this;return child;}
 remove(){if(this.parent){this.parent.children=this.parent.children.filter(c=>c!==this);this.parent=null;}}
 replaceChildren(...children){for(const child of [...this.children])child.remove();for(const child of children)this.appendChild(child);}
 set innerHTML(text){assert.equal(text,'');this.replaceChildren();}
}
const context={exports:{},document:{createElementNS:(_,tag)=>new Element(tag)},getRobotImageHref:()=>'/robot.svg',getRobotSkinMode:()=> 'id_pattern',console};
vm.runInNewContext(code,context);
const draw=context.exports.drawForTest;
const a=new Element('svg'),b=new Element('svg');
const objects=[{type:'robot_blu',robot_id:1,x:0,y:0,vx:0,vy:0,rotation:0},{type:'line',x_list:[0,100],y_list:[0,100],color:'white',width:2}];
const frame={vision_feed:{data:objects,is_visible:true,height:0}};
draw(a,frame,[]);const ga=a.children[0];assert.equal(ga.children.length,2);
draw(b,frame,[]);const gb=b.children[0];assert.notEqual(ga,gb);assert.equal(ga.parent,a);assert.equal(gb.parent,b);
const robots=[];draw(a,{vision_feed:{...frame.vision_feed,data:[]}},robots);
assert.equal(ga.children.length,0,'empty frame must remove old robots and lines');assert.equal(robots.length,0);assert.equal(gb.children.length,2,'second field must keep its own frame');
draw(a,frame,[]);draw(a,{},[]);assert.equal(a.children.length,0,'missing layer must be removed');assert.equal(gb.parent,b);
for(let i=0;i<100;i++){draw(a,frame,[]);draw(a,{vision_feed:{...frame.vision_feed,data:[]}},[]);assert.equal(a.children[0].children.length,0);}
console.log('OK: empty/missing layers clear sprites; two fields stay independent; 100 replacements leave no ghosts.');
