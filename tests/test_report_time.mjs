import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import test from 'node:test';

class Element {
  constructor() { this.children=[]; this.dataset={}; this.style={}; this.attributes={}; this.classList={add(){}}; this.hidden=false; this.disabled=false; this.textContent=''; }
  append(...items) { this.children.push(...items.filter(x=>typeof x!=='string')); }
  after() {}
  replaceChildren(...items) { this.children=[...items]; }
  setAttribute(key,value) { this.attributes[key]=String(value); }
  getAttribute(key) { return this.attributes[key] ?? null; }
  querySelector() { return null; }
  addEventListener() {}
  focus() {}
}

function render(overrides) {
  const ids=new Map(); const range=new Element(); const image=new Element(); const logs=new Element();
  const get=id=>{if(!ids.has(id))ids.set(id,new Element());return ids.get(id);};
  const report={report_kind:'generic-probe',scenario:'generic-main-reset',status_label:'Observed',passed:true,boundary:'capture',virtual_us:0,time_available:false,screen:true,enhanced:false,points:[],replies:[],frames:[],timed:[],stages:[],identity:{},limitations:[],...overrides};
  const document={getElementById:get,createElement:()=>new Element(),createElementNS:()=>new Element(),createTextNode:text=>text,querySelector:s=>s==='input[type=range]'?range:s==='.guest'?image:logs};
  const window={BLACKWALL_REPORT:report,matchMedia:()=>({matches:true})};
  runInNewContext(readFileSync('web/report/report.js','utf8'),{document,window,requestAnimationFrame(){},setInterval,clearInterval});
  return {get,range,image};
}

test('an untimed framebuffer remains visible without an invented zero timestamp',()=>{
  const {get,range,image}=render({time_available:false,virtual_us:0});
  assert.match(get('events').textContent,/time unavailable/i);
  assert.doesNotMatch(get('events').textContent,/\+0{9} µs/);
  assert.match(get('clock').textContent,/time unavailable/i);
  assert.equal(range.disabled,true);
  assert.equal(get('play').disabled,true);
  assert.equal(image.style.visibility,'visible');
});

test('an observed zero timestamp remains a valid timestamp',()=>{
  const {get,range}=render({time_available:true,virtual_us:0});
  assert.match(get('events').textContent,/\+0{9} µs/);
  assert.equal(range.disabled,false);
});

test('legacy reports without the optional time flag retain their timeline',()=>{
  const {get}=render({time_available:undefined,report_kind:'stock',virtual_us:42});
  assert.match(get('events').textContent,/\+0{7}42 µs/);
});

test('post-screen comparison labels the later event and separates nearest and final counts',()=>{
  const {get}=render({touch_comparison:{accepted:true,available:true,event_label:'Post-screen virtual touch',tick:15,
    before:{ticks:10,sequence:0,image:'before.png'},after:{ticks:20,sequence:1,image:'after.png'},
    different_pixels:32,final:{ticks:30,image:'final.png'},final_different_pixels:3790,control_different_pixels:0}});
  const button=get('tabs').children.find(item=>item.dataset.name==='Touch compare');
  button.onclick();
  const text=node=>[node.textContent,...node.children.map(text)].join(' ');
  const content=text(get('panel'));
  assert.match(content,/Post-screen virtual touch/);
  assert.match(content,/32 raw changed pixels/);
  assert.match(content,/3790 raw changed pixels/);
  assert.match(content,/control.*0/i);
});
