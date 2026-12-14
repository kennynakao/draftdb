/**
 * Offline harness. Uses Python lxml to preserve order and mixed text from the actual
 * team pages, then runs the production script with a small event/DOM implementation.
 * Does not render CSS, exercise native focus trapping, or load external resources.
 */
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const {execFileSync} = require('node:child_process');
const assert = require('node:assert/strict');
const site = path.resolve(__dirname, '..');
const source = fs.readFileSync(path.join(site, 'js/team.js'), 'utf8');
const parse = String.raw`
from pathlib import Path
from lxml.html import fromstring
import json,sys
def convert(root):
    content=[]
    if root.text:content.append(root.text)
    for e in root:
        if isinstance(e.tag,str):content.append(convert(e))
        if e.tail:content.append(e.tail)
    return [root.tag,dict(root.attrib),content]
print(json.dumps({p.stem:convert(fromstring(p.read_text(encoding="utf-8")).xpath("//main")[0]) for p in sorted((Path(sys.argv[1])/"teams").glob("*.html"))}))
`;
const pages = JSON.parse(execFileSync('python3',['-B','-c',parse,site],{encoding:'utf8',maxBuffer:32*1024*1024}));
function load(slug, startingHash = '', reduced = false) {
  const doc = {body:{}, activeElement:null}, metrics = {animations:0};
  class EventTarget {
    constructor(){ this.events = {}; }
    addEventListener(name,fn){(this.events[name] ||= []).push(fn);}
    fire(name,params={}) {
      const evt = {target:this, preventDefault(){this.defaultPrevented = true;}, ...params};
      for (let fn of this.events[name] || []) fn(evt);
      return evt;
    }
  }
  function matchSimple(el,selector) {
    const m = selector.match(/^([a-z0-9]*)(?:([.#])([\w-]+)|\[([\w-]+)(?:=["']?([\w-]+)["']?)?\])?$/);
    if (!m) throw Error('Unknown selector '+selector);
    const [,tag,sign,id,key,val] = m;
    return (!tag || el.tag===tag) && (sign==='.' ? el.classList.contains(id):sign==='#'? el.id===id:
      key? key in el.attrs && (val==null || val===el.attrs[key]):true);
  }
  function match(el,selector) {
    const parts = selector.split(/ +(> +)?/);
    if (parts.length===1) return matchSimple(el,selector);
    if (parts.length!==3 || !matchSimple(el,parts[2])) return false;
    if (parts[1]) return !!el.parent && matchSimple(el.parent,parts[0]);
    for (let p=el.parent;p;p=p.parent) if (matchSimple(p,parts[0])) return true;
    return false;
  }
  class El extends EventTarget {
    constructor([tag,attrs,content],parent) {
      super();this.tag=tag;this.attrs={...attrs};this.id=attrs.id;this.parent=parent;
      this.hidden='hidden' in attrs;this.disabled='disabled' in attrs;this.open=false;
      this.style={setProperty(k,v){this[k]=v;}};
      this.dataset={};
      for(let [k,v] of Object.entries(attrs)) if(k.startsWith('data-')) this.dataset[k.slice(5).replace(/-([a-z])/g,(_,x)=>x.toUpperCase())]=v;
      const classes=new Set((attrs.class||'').split(' '));
      this.classList={contains:k=>classes.has(k),add:k=>classes.add(k)};
      this.nodes=content.map(e=>typeof e==='string'?{textContent:e}:new El(e,this));
      this.value=attrs.value||'';
      if (tag==='select') this.selectedIndex=Math.max(0,this.children.findIndex(n=>'selected' in n.attrs));
    }
    set selectedIndex(n){this.value=this.children[n].value;}
    get children(){return this.nodes.filter(x=>x instanceof El);}
    get lastChild(){return this.nodes.at(-1);}
    get textContent(){return this.nodes.map(x=>x.textContent).join('');}
    set textContent(v){this.nodes=[{textContent:v}];}
    getAttribute(k){return this.attrs[k]??null;}
    setAttribute(k,v){this.attrs[k]=String(v);}
    focus(){doc.activeElement=this;}
    click(){if(this.disabled)return;this.focus();return this.fire('click');}
    querySelectorAll(sel) {
      const found=[];
      function visit(parent){for(let child of parent.children){if(match(child,sel))found.push(child);visit(child);}}
      visit(this);
      return found;
    }
    querySelector(sel){return this.querySelectorAll(sel)[0]||null;}
    serialize(){return [this.tag,this.attrs,this.nodes.map(x=>x instanceof El?x.serialize():x.textContent)];}
    cloneNode(deep){assert(deep);return new El(this.serialize());}
    replaceChildren(...elements){this.nodes=elements;for(const child of elements)child.parent=this;}
    append(...elements){for (const el of elements){el.remove();el.parent=this;this.nodes.push(el);}}
    remove(){this.parent.nodes=this.parent.nodes.filter(x=>x!==this);}
    showModal(){assert(!this.open);this.open=true;this.querySelector('[autofocus]')?.focus();}
    close(){this.open=false;this.fire('close');}
    getBoundingClientRect(){return {left:30,right:400,top:30,bottom:400};}
    animate(){metrics.animations++;}
  }
  const root = new El(pages[slug]);
  const q = str=>root.querySelector(str), all=str=>root.querySelectorAll(str);
  doc.querySelector = sel => match(root,sel)?root:q(sel);
  doc.getElementById = id => q('#'+id);
  const location={hash:startingHash,assign(u){this.destination=u;}};
  const win=Object.assign(new EventTarget(),{location,matchMedia:()=>({matches:reduced})});
  vm.runInNewContext(source, {window:win,document:doc,location},{filename:'js/team.js'});
  assert(root.classList.contains('rp-live'));
  const set=(sel,val,event='change')=>{const target=q(sel);target.value=val;target.fire(event);};
  const search = val=>set('input[type=search]',val,'input');
  const filter = (name,val)=> set('[data-filter='+name+']',val);
  const visible=()=>all('[data-filter-record]').filter(x=>!x.hidden);
  const reset=()=>q('[data-reset]').click();
  return {root,doc,win,location,q,all,set,search,filter,visible,reset,metrics};
}
const log = msg=>console.log('PASS',msg);
assert.equal(Object.keys(pages).length,31);
{
 const {q,all,filter,search,visible,reset} = load('index');
 assert.equal(visible().length,30);search('LaL');assert.deepEqual(visible().map(e=>e.dataset.name),['Los Angeles Lakers']);
 filter('conf','East'); assert.equal(visible().length,0);assert.equal(q('.rp-no-results').hidden,false);reset();
 filter('conf','West');assert.equal(visible().length,15);filter('sort','team');
 assert.equal(visible()[0].dataset.name,'Oklahoma City Thunder');
 for (const [name,key,dir] of [['team','team',-1],['model','model',-1],['edge','edge',-1],['deficit','edge',1],['record','record',-1]]) {
   filter('sort',name);
   const vals=visible().map(el=>+el.dataset[key]);assert.deepEqual(vals,vals.slice().sort((a,b)=>dir*(a-b)));
 }
 reset();assert.equal(visible()[0].dataset.name,'Atlanta Hawks');assert.equal(visible().length,30);
 log('directory search, conference, empty state, five sorts, reset');
}
{
 const {q,all,search,visible,filter,reset,doc,win,location,set,metrics} = load('los-angeles-lakers');
 assert.equal(visible().length,9);
 search('deandre hunter');assert.deepEqual(visible().map(x=>x.id),['p2019-4']);
 assert.equal(q('[data-count]').textContent,'1 of 9 picks');
 assert.equal(all('.rp-year').filter(e=>!e.hidden).length,1);
 search('jarrett culver');assert.deepEqual(visible().map(x=>x.id),['p2019-4']);
 filter('round','2');assert.equal(visible().length,0);reset();
 assert.equal(visible().length,9);assert.equal(doc.activeElement,q('input[type=search]'));
 filter('result','team');assert.equal(visible().length,6);filter('year','2019');assert.equal(visible().length,1);reset();
 set('[data-switch]','boston-celtics.html');assert.equal(location.destination,'boston-celtics.html');
 win.fire('pageshow');assert.equal(q('[data-switch]').value,'los-angeles-lakers.html');
 log('Lakers real and alternate name search, conditional filters, reset, switch teams');
 const modes = all('[data-compare]');
 for (const [i,left,right] of [[1,'18.0','2.4'],[2,'18.3','15.7'],[3,'19.7','4.8'],[0,'18.3','2.0']]) {
   modes[i].click();
   assert.equal(modes.filter(b=>b.attrs['aria-pressed']==='true').length,1);
   assert.equal(q('.rp-note').textContent,modes[i].dataset.note);
   assert.deepEqual(all('.rp-bar b').map(b=>b.textContent), [left,right]);
   assert.equal(all('.rp-bar span')[1].textContent,i===2?'Open-pool picks':'DraftDB picks');
 }
 assert(metrics.animations>0);
 log('all four chart modes, numeric results, pressed states, notes, labels and animation hook');
 filter('result','team');
 const picks=visible(), trigger=picks[0].querySelector('summary');
 const dialog=q('#rp-dialog'), next=q('[data-move="1"]'), prev=q('[data-move="-1"]');
 assert(trigger.click().defaultPrevented);
 assert(dialog.open);assert.equal(q('[data-place]').textContent,'1 / 6');
 assert(prev.disabled);assert(!next.disabled);
 const title=q('#rp-modal-heading').textContent;
 next.click();assert.equal(q('[data-place]').textContent,'2 / 6');assert.notEqual(q('#rp-modal-heading').textContent,title);
 prev.click();assert.equal(q('#rp-modal-heading').textContent,title);
 dialog.fire('keydown',{key:'ArrowRight'});assert.equal(q('[data-place]').textContent,'2 / 6');
 dialog.fire('keydown',{key:'ArrowLeft'});assert.equal(q('[data-place]').textContent,'1 / 6');
 for(let i=1;i<picks.length;i++)next.click();
 assert(next.disabled);assert.match(q('.rp-modal-content').textContent,/Jarrett Culver/);
 q('[data-close]').click();assert(!dialog.open);assert.equal(doc.activeElement,trigger);
 assert.equal(q('.rp-modal-content').textContent,'');assert.equal(trigger.attrs['aria-expanded'],'false');
 log('filtered dialog open, next/previous, keyboard arrows, limits, close and focus restoration');
}
{
 const {q,metrics} = load('los-angeles-lakers','#p2019-4',true);
 assert(q('dialog').open);assert.match(q('#rp-modal-heading').textContent,/2019 draft · Round 1 · Pick 4/);
 assert.match(q('.rp-modal-content').textContent,/De'Andre Hunter/);
 q('dialog').fire('click',{clientX:10,clientY:10});assert(!q('dialog').open);
 q('[data-compare]').click();assert.equal(metrics.animations,0);
 log('deep link, modal content, click outside and reduced-motion initialization');
}
let n=0,unmatched=0,negative=0,modeCount=0;
for(const slug of Object.keys(pages).filter(k=>k!=='index')) {
 const {q,all,visible,metrics,filter,reset}=load(slug,'',true);
 for (const button of [...all('[data-compare]').slice(1),q('[data-compare]')]) {
   button.click();modeCount++;
   for (const s of all('.rp-track i')) {
     let left=parseFloat(s.style.left),width=parseFloat(s.style.width);
     assert(left>=0 && width>=0 && left+width<=100.00001);
     if(s.style.transformOrigin==='right')negative++;
   }
 }
 assert.equal(metrics.animations,0);
 const popup=q('#rp-dialog'), content=q('.rp-modal-content'), close=q('[data-close]');
 const rows=visible();
 for (let i=0;i<rows.length;i++) {
   const row=rows[i];n++;
   row.querySelector('summary').click();assert(popup.open);
   assert.equal(q('[data-place]').textContent,(i+1)+' / '+rows.length);
   assert.equal(q('#rp-modal-heading').textContent,row.querySelector('.rp-meta').textContent.split(' · ').slice(0,3).join(' · '));
   for (const name of row.querySelectorAll('.rp-summary-player > span')) {
     if(name.lastChild.textContent==='No model pick'){unmatched++;assert.match(content.textContent,/No entry/);}
     else assert(content.textContent.includes(name.lastChild.textContent));
   }
   close.click();assert(!popup.open);
 }
 filter('year','2019');assert(visible().every(x=>x.dataset.year==='2019'));reset();assert.equal(visible().length,rows.length);
}
assert.equal(n,413);assert.equal(unmatched,28);assert.equal(modeCount,120);assert(negative>0);
log(n+' pick dialogs across 30 teams including '+unmatched+' unmatched, '+modeCount+' chart states, '+negative+' negative bars, year filtering and reduced motion');
