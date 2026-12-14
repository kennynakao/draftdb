(() => {
  'use strict';
  const topics = {
    replay:['How a replay works','Start with the first pick. Give that team the highest player on the DraftDB board, then remove that player. Keep going in draft order. Each player can go to only one team in the replay.','A team can lose a favorite player because another team selected him earlier in the replay. The replay follows the team announced at the pick and ignores later trades.'],
    war:['Wins above replacement','WAR estimates how many wins a player added above an available replacement over the seasons we measured. More is better. The value follows the player, even if he switched teams.','A player with 6 WAR added about four more wins than a player with 2 WAR. Negative values are possible. When a missing record counts as zero, the breakdown flags it.'],
    rank:['Model rank and draft pick','A draft pick is where a team actually chose a player. A model rank is where DraftDB placed him among the players it could evaluate that year. A smaller number is better.','A player ranked 5th and chosen 18th went 13 places later than his model rank. That difference alone tells us nothing about how well he played.'],
    slot:['What a pick is worth','Slot value estimates the typical five-season production at a draft position based on past drafts. It gives early and late picks different starting points.','If a slot is worth 4 WAR and a player records 6, the difference is +2. A recent player may still have several seasons left in that window.'],
    horizon:['How much time counts?','Each player has up to five NBA seasons in the score. We compare players in the same draft class over the same maximum window.','2019, 2020 and 2021 have five seasons each. 2022 has four, 2023 has three, 2024 has two and 2025 has one. A rookie season is an early signal.'],
    pool:['Who can be selected?','The main replay uses players who were drafted and have the required records. The wider pool also includes eligible players who went undrafted. It uses a separate model run.','Choosing from everyone is harder. Some wider-pool picks never played an NBA game and count as zero wins.'],
    expanding:['Expanding training','The model can learn from earlier classes as the draft year advances. The published expanding score averages six classes, from 2020 to 2025.','Think of a scout who updates their notes each summer. Information from a later class must stay out of earlier predictions.'],
    strict:['Fixed training years','The published strict model learns from the 2007–2018 draft classes and uses that training set for every replay from 2019 to 2025.','This gives seven tests of the same training period, even as the league changes.'],
    correlation:['How close was the order?','Spearman rank correlation compares two lists. Here we compare a predicted order with the order by early NBA wins. A score of 1 means the lists match, 0 means no consistent relationship and −1 means the order is reversed.','The expanding score of 0.506 is an average across six classes. It doesn’t mean 50.6% of individual picks were correct.'],
    gap:['Reading the difference','Subtract the real pick’s WAR from the replay pick’s WAR at the same slot. A positive difference favors DraftDB, a negative difference favors the team, and a gap under 0.05 WAR counts as a tie. Each displayed value is rounded separately.','The two players built those records in real NBA careers. We cannot know how they would have performed on a different team.'],
    source:['Where do the numbers come from?','The model uses historical player measurements, scouting grades, college and international production, and mock-draft rankings. Actual NBA results are used to evaluate each class.','The replay board ran out of players before the final pick in some years. Of 413 picks, 385 have a match and 28 show only the real selection. The published ranking test used a different board with 392 players.']
  };
  const bar=document.querySelector('.db-bar');
  if(!bar)return;
  const menu=bar.querySelector('.db-menu'),nav=bar.querySelector('.db-nav');
  function toggle(open){
    nav.classList.toggle('open',open);
    menu.setAttribute('aria-expanded',String(open));menu.textContent=open?'Close':'Menu';
  }
  menu.addEventListener('click',()=>toggle(!nav.classList.contains('open')));
  document.addEventListener('click',e=>{if(!bar.contains(e.target)||e.target.closest('a'))toggle(false)});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&nav.classList.contains('open')){toggle(false);menu.focus()}});
  const guide=document.createElement('dialog');
  guide.className='db-guide';guide.setAttribute('aria-labelledby','db-title');guide.setAttribute('data-lenis-prevent','');
  guide.innerHTML='<div class="db-head"><span>DraftDB &nbsp; / &nbsp; Field guide</span><button type="button" aria-label="Close guide" class="db-close">×</button></div><div class="db-copy"></div>';
  document.body.append(guide);
  const body=guide.querySelector('.db-copy');
  let opener;
  function show(term,trigger){
    const item=topics[term];
    if(!item&&term!=='guide')return;
    if(typeof guide.showModal!=='function'){
      window.alert(item?item.join('\n\n'):Object.values(topics).map(t=>t.slice(0,2).join('\n')).join('\n\n'));
      return;
    }
    if(!guide.open)opener=trigger;
    body.innerHTML=item
      ? '<h2 id="db-title" tabindex="-1">'+item[0]+'</h2><p>'+item[1]+'</p><p class="db-example">'+item[2]+'</p><button type="button" class="db-back" data-help="guide">← All explanations</button>'
      : '<h2 id="db-title" tabindex="-1">DraftDB in plain English</h2><p>Choose a topic for a short explanation and an example.</p>'+Object.entries(topics).map(([k,v])=>'<button class="db-term" type="button" data-help="'+k+'">'+v[0]+'</button>').join('');
    if(!guide.open)guide.showModal();
    guide.scrollTop=0;
    body.querySelector('h2').focus({preventScroll:true});
  }
  document.addEventListener('click',e=>{
    const b=e.target.closest('[data-help]');
    if(b){e.preventDefault();show(b.dataset.help,b)}
  });
  guide.querySelector('.db-close').addEventListener('click',()=>guide.close());
  guide.addEventListener('click',e=>{if(e.target===guide){const r=guide.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)guide.close()}});
  guide.addEventListener('close',()=>{if(opener&&opener.isConnected)opener.focus({preventScroll:true})});
})();
