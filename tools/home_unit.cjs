// Exercise the site logic in isolation. No browser globals are required.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const js=(name)=>fs.readFileSync(require('node:path').join(__dirname,'..','js',name+'.js'),'utf8');
function unit(reduced){
 let animated=0,focus,draws=0;
 class Node{
   constructor(s=''){this.s=s;this.listeners={};this.attrs={};this.dataset={};this.children=[];this.cache={};this.style={};this.width=900;this.isConnected=true;
     const classes=new Set(); this.classList={add:k=>classes.add(k),contains:k=>classes.has(k),toggle:(k,b)=>b?classes.add(k):classes.delete(k)}}
   querySelector(s){return this.querySelectorAll(s)[0]}
   querySelectorAll(s){
     if(s==='.dd-switch button[aria-pressed="true"]')return this.querySelectorAll('.dd-switch button').filter(b=>b.attrs['aria-pressed']==='true')
     if(!this.cache[s]){
       let n=['.dd-versus article','.dd-move button','.dd-switch button','.dd-numbers b','i'].includes(s)?2:1
       this.cache[s]=Array.from({length:n},(_,i)=>{let v=new Node(s);if(s==='.dd-switch button')v.dataset.mode=['expanding','strict'][i];if(s==='.dd-move button')v.dataset.step=['-1','1'][i];return v})
     }
     return this.cache[s]
   }
   append(...nodes){this.children.push(...nodes)}
   replaceChildren(...nodes){this.children=nodes}
   addEventListener(k,v){(this.listeners[k]??=[]).push(v)}
   fire(k='click',target=this,key){for(const f of this.listeners[k]||[])f({target,key,preventDefault(){}})}
   setAttribute(k,v){this.attrs[k]=String(v)}
   focus(){focus=this}
   showModal(){this.open=true}
   close(){this.open=false;this.fire('close')}
   closest(sel){return sel==='[data-help]'&&this.dataset.help?this:null}
   contains(){return false}
   animate(frames,options){animated++;if(this.s==="#ink-ball")draws++;assert.ok(options.duration>0);assert.ok(!JSON.stringify(frames).includes('NaN'));return {cancel(){}}}
   set innerHTML(s){this.html=s;if(s==='')this.children=[]}
   get innerHTML(){return this.html}
 }
 let doc=new Node,body=doc.body=new Node;
 doc.createElement=s=>new Node(s);
 const env={Math, document:doc,matchMedia:()=>({matches:reduced}),window:{},Option:class{constructor(text,value){this.text=text;this.value=value}}};
 const $=s=>doc.querySelector(s),all=s=>doc.querySelectorAll(s);
 for(const f of ['archive','shell','home'])vm.runInNewContext(js(f),env);
 const archive=env.window.DraftArchive;
 assert.equal($('.dd-detail a').href,'teams/golden-state-warriors.html#p2020-2');
 const buttons=$('.dd-years').children;
 assert.equal(buttons.length,7);
 let n=0;
 for(const b of buttons){
   b.fire();assert.equal(b.attrs['aria-pressed'],'true');
   const rows=archive.picks.filter(r=>r[0]===b.textContent);
   const choice=$('.dd-move select');assert.equal(choice.children.length,rows.length);
   for(const [i,r] of rows.entries()){
     choice.selectedIndex=i;choice.fire('change');
     const [y,num,c,p,wa,a,wb]=r;
     assert.equal($('.dd-detail a').href,'teams/'+archive.teams[c][1]+'.html#p'+y+'-'+num);
     assert.equal(all('.dd-versus article')[0].querySelector('h3').textContent,p);
     assert.equal(all('.dd-versus article')[1].querySelector('h3').textContent,a);
     assert.ok(!$('.dd-detail p').textContent.includes('NaN'));n++;
   }
   all('.dd-move button')[1].fire();assert.equal(choice.value,rows[0][1]);
   all('.dd-move button')[0].fire();assert.equal(choice.value,rows.at(-1)[1]);
 }
 assert.equal(n,385);
 for(const [i,button] of all('.dd-switch button').entries()){
    button.fire();assert.equal($('.dd-chart').children.length,6+i);
    assert.equal(all('.dd-numbers b')[0].textContent,['0.506','0.418'][i]);
    for(const node of $('.dd-chart').children)assert.ok(node.querySelectorAll('i').every(e=>parseFloat(e.style.width)>0&&parseFloat(e.style.width)<=100))
 }
 const bar=$('.db-bar'),menu=bar.querySelector('.db-menu');
 menu.fire();assert.equal(menu.attrs['aria-expanded'],'true');doc.fire('keydown',doc,'Escape');assert.equal(menu.attrs['aria-expanded'],'false');assert.equal(focus,menu);
 const guide=body.children[0],trigger=new Node;
 for(const key of ['guide','replay','war','rank','slot','horizon','pool','expanding','strict','correlation','gap','source']){
   trigger.dataset.help=key;doc.fire('click',trigger);assert.ok(guide.open);
   assert.ok(guide.querySelector('.db-copy').innerHTML.includes('id="db-title"'));
   guide.querySelector('.db-close').fire();assert.equal(guide.open,false);assert.equal(focus,trigger);
 }
 assert.ok(reduced?animated===0:animated>385);
 assert.equal(draws,reduced?0:406);
 console.log({reduced,matched:n,topics:12,animations: animated});
 const html=fs.readFileSync(require("node:path").join(__dirname,"..","index.html"),"utf8");
 assert.equal((html.match(/id="ink-ball"/g)||[]).length,1);
}
unit(false);unit(true);
