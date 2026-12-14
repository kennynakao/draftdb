/* Draft replay, historical test chart and illustrated annual. */
(() => {
  'use strict';
  const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s));
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  function play(el,keys,duration,extra={}) {
    if (!reduced.matches && el.animate) return el.animate(keys,{duration,easing:'cubic-bezier(.2,.8,.2,1)',...extra});
  }
  const {teams,picks,scores}=window.DraftArchive;
  const available=[...new Set(picks.map(row=>row[0]))];
  const choice=$('.dd-move select');
  const selectYear=$('.dd-years');
  const pad=n=>String(n).padStart(2,'0');
  const war=n=>n.toFixed(1).replace('-','−');
  let board=[],pos=0;
  available.forEach(y=>{
    const b=document.createElement('button');
    b.type='button';b.textContent=y;
    b.addEventListener('click',()=>jump(y,board[pos][1]));
    selectYear.append(b);
  });
  function jump(year,pick){
    board=picks.filter(row=>row[0]===year);
    for (const b of selectYear.children)b.setAttribute('aria-pressed',+b.textContent===year);
    choice.replaceChildren(...board.map(row=>new Option('Pick '+pad(row[1]),row[1])));
    let index=board.findIndex(row=>row[1]>=pick);
    renderPick(index<0?board.length-1:index);
  }
  function renderPick(i){
    pos=(i+board.length)%board.length;
    const [year,num,code,a,wa,b,wb,difference]=board[pos];
    const [name,slug]=teams[code];
    choice.value=num;
    const ball=$('#ink-ball');
    if (ball && choice.dataset.ready) play(ball,[{transform:'translate(0,0) rotate(0)'},{transform:'translate(-5px,-7px) rotate(-8deg)',offset:.32},{transform:'translate(1px,2px) rotate(3deg)',offset:.76},{transform:'none'}],480);
    choice.dataset.ready='1';
    $('.dd-code').textContent=code;
    $('.dd-team h3').textContent=name;
    const k=Math.min(5,2026-year);
    $('.dd-caption').textContent=year+' draft · '+k+' season'+(k===1?'':'s')+' scored';
    $$('.dd-versus article').forEach((e,j)=>{
      e.querySelector('h3').textContent=j?b:a;
      e.querySelector('b').textContent=war(j?wb:wa);
      play(e.querySelector('h3'),[{opacity:.1,transform:'translateY(8px)'},{opacity:1,transform:'none'}],340,{delay:j*60,fill:'backwards'});
      play(e.querySelector('.dd-value'),[{opacity:.1},{opacity:1}],340);
    });
    $('.dd-detail p').textContent=difference===0?(a===b?'Same choice. Both boards picked '+a+'.':'The gap was under 0.05 WAR, so this counts as a tie.'):
      (difference>0?'DraftDB’s pick':'The team’s pick')+' added '+war(Math.abs(difference))+' more wins above replacement.';
    $('.dd-detail a').href='teams/'+slug+'.html#p'+year+'-'+num;
  }
  $$('.dd-move button').forEach(b=>b.addEventListener('click',()=>renderPick(pos+Number(b.dataset.step))));
  choice.addEventListener('change',()=>renderPick(choice.selectedIndex));
  jump(2020,2);
  function show(mode){
    $$('.dd-switch button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===mode));
    const rows=scores[mode];
    const chart=$('.dd-chart');
    chart.replaceChildren();
    const mean=j=>rows.reduce((s,r)=>s+r[j],0)/rows.length;
    $$('.dd-numbers b').forEach((e,i)=>{e.textContent=mean(i+2).toFixed(3);play(e,[{opacity:0},{opacity:1}],300)});
    $('#dd-description').textContent=mode==='strict'?'Strict keeps the training classes fixed at 2007–2018. The score averages seven drafts.':'Expanding adds earlier classes as more results become available. The score averages six drafts.';
    for(const [year,k,a,b] of rows){
      const row=document.createElement('div');
      row.className='dd-ch';
      row.setAttribute('role','img');
      row.setAttribute('aria-label',year+', '+k+' seasons maximum, DraftDB '+a.toFixed(3)+', NBA draft '+b.toFixed(3));
      row.innerHTML='<span>'+year+'</span><div class="dd-pair"><i></i><i></i></div><div><span>'+a.toFixed(3)+'</span>'+b.toFixed(3)+'</div>';
      row.querySelectorAll('i').forEach((bar,i)=>{bar.style.width=((i?b:a)*100)+'%';bar.style.animationDelay=(year-2019)*45+'ms'});
      chart.append(row);
    }
  }
  $$('.dd-switch button').forEach(b=>b.addEventListener('click',()=>show(b.dataset.mode)));
  show('expanding');
  if ('IntersectionObserver' in window&&!reduced.matches){
    const io=new IntersectionObserver(entries=>{
      for(const en of entries)if(en.isIntersecting){
        play(en.target,[{opacity:.35,transform:'translateY(16px)'},{opacity:1,transform:'none'}],500);
        if(en.target.matches('.dd-back'))show($('.dd-switch button[aria-pressed="true"]').dataset.mode);
        io.unobserve(en.target);
      }
    },{threshold:.08});
    $$('.dd-back,.dd-method,.dd-steps button').forEach(el=>io.observe(el));
  }
})();
