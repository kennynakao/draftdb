/* Enhance server-rendered team pages. All pick details remain available without JavaScript. */
(() => {
  'use strict';
  const root = document.querySelector('main.rp');
  if (!root) return;
  const one = (s, base = root) => base.querySelector(s);
  const all = (s, base = root) => Array.from(base.querySelectorAll(s));
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  function motion(el, frames, duration = 310, delay = 0) {
    if (!el.animate || reduced.matches) return;
    el.animate(frames, {duration, delay, easing: 'cubic-bezier(.21,.84,.23,1)', fill: 'backwards'});
  }
  const switcher = one('[data-switch]');
  if (switcher) {
    switcher.addEventListener('change', () => {
      if (/^[a-z0-9-]+\.html$/.test(switcher.value)) window.location.assign(switcher.value);
    });
    window.addEventListener('pageshow', () => {
      const current = one('option[selected]', switcher);
      if (current) switcher.value = current.value;
    });
  }

  const modes = all('[data-compare]');
  const scoreBars = all('.rp-bar');
  const note = one('.rp-note');
  const pretty = new Intl.NumberFormat('en-US', {minimumFractionDigits: 1, maximumFractionDigits: 1});
  modes.forEach(button => {
    button.addEventListener('click', () => {
      if (button.getAttribute('aria-pressed') === 'true') return;
      modes.forEach(b => b.setAttribute('aria-pressed', String(b === button)));
      const values = [+button.dataset.team, +button.dataset.model];
      const min = Math.min(0, ...values), span = Math.max(0, ...values) - min || 1;
      const zero = -min / span * 100;
      scoreBars.forEach((bar, k) => {
        const value = values[k], track = one('.rp-track', bar);
        const segment = one('i', track), figure = one('b', bar);
        figure.textContent = pretty.format(value).replace('-', '−');
        if (k === 1) one('span',bar).textContent = button.dataset.openPool === 'true' ? 'Open-pool picks' : 'DraftDB picks';
        track.style.setProperty('--rp-zero', zero + '%');
        segment.style.transformOrigin = value < 0 ? 'right' : 'left';
        segment.style.left = Math.min(zero, 100 * (value - min) / span) + '%';
        segment.style.width = Math.abs(value) / span * 100 + '%';
        motion(figure, [{opacity: .2, transform: 'translateY(5px)'}, {opacity: 1, transform: 'translateY(0)'}]);
      });
      note.textContent = button.dataset.note;
      motion(note, [{opacity: .2}, {opacity: 1}]);
    });
  });

  const list = one('.rp-clubs');
  let items = all('[data-filter-record]');
  const years = all('.rp-year');
  const search = one('input[type=search]');
  const filters = all('[data-filter]');
  const clear = one('[data-reset]');
  const count = one('[data-count]');
  const empty = one('.rp-no-results');
  const normalize = text => text.toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]/g, '');
  const labels = new Map(items.map(row => {
    const fields = list ? [row.dataset.name, one('text',row).textContent] :
      all('.rp-summary-player > span', row).map(el => el.lastChild.textContent);
    return [row, fields.map(normalize)];
  }));
  function refresh(animate = false) {
    const q = normalize(search.value);
    const settings = filters.filter(f => f.dataset.filter !== 'sort' && f.value);
    const sorter = one('[data-filter=sort]');
    if (sorter) {
      const key = sorter.value, asc = key === 'deficit';
      const field = asc ? 'edge' : key;
      const alpha = (a, b) => a.dataset.name.localeCompare(b.dataset.name, 'en');
      items.sort((a,b) => key === 'name' ? alpha(a,b) :
        ((+a.dataset[field] - +b.dataset[field]) * (asc ? 1 : -1)) || alpha(a,b));
      if (items.some((el, i) => list.children[i] !== el)) list.append(...items);
    }
    let n = 0;
    items.forEach(row => {
      const fields = labels.get(row);
      const show = settings.every(f => f.value === row.dataset[f.dataset.filter]) &&
                   (!q || fields.some(t => t.includes(q)));
      row.hidden = !show;
      if (show) {
        n++;
        if (animate && n <= 10) motion(row, [{opacity:.3, transform:'translateY(8px)'},{opacity:1,transform:'none'}], 245, n * 18);
      }
    });
    const active = Boolean(q || settings.length);
    years.forEach(year => {
      const allPicks = all('.rp-pick', year);
      const remaining = allPicks.filter(row => !row.hidden);
      year.hidden = active && !remaining.length;
      const meta = one('.rp-year-head > span', year);
      if (!meta.dataset.original) meta.dataset.original = meta.textContent;
      meta.textContent = allPicks.length === remaining.length ? meta.dataset.original : remaining.length+' of '+allPicks.length+' picks';
    });
    const unit = list ? 'team' : 'pick';
    count.textContent = (active ? n+' of '+items.length : n) + ' ' + unit + (items.length === 1 ? '' : 's');
    clear.hidden = !(search.value || settings.length || (sorter && sorter.value !== 'name'));
    empty.hidden = n !== 0;
  }
  function reset() {
    search.value = '';
    filters.forEach(f => { f.selectedIndex = 0; });
    refresh();
  }
  search.addEventListener('input', () => refresh());
  filters.forEach(f => f.addEventListener('change', () => refresh(true)));
  clear.addEventListener('click', () => { reset(); search.focus({preventScroll:true}); });
  all('.rp-years a').forEach(a => a.addEventListener('click', reset));

  const popup = one('#rp-dialog');
  if (popup && typeof popup.showModal === 'function') {
    let current = null, opener = null;
    const content = one('.rp-modal-content');
    const previous = one('[data-move="-1"]');
    const next = one('[data-move="1"]');
    const visible = () => items.filter(item => !item.hidden);
    function review(row, direction = 1) {
      const rows = visible(), index = rows.indexOf(row);
      if (index < 0) return;
      current = row;
      const detail = one('.rp-detail',row).cloneNode(true);
      const bits = one('.rp-meta',detail).textContent.split(' · ');
      const title = bits.slice(0,3).join(' · ');
      one('#rp-modal-heading').textContent = title;
      const subhead = one('.rp-meta',detail);
      if (bits.length > 3) subhead.textContent = bits.slice(3).join(' · ');
      else subhead.remove();
      content.replaceChildren(detail);
      content.scrollTop = 0;
      previous.disabled = index <= 0;
      next.disabled = index >= rows.length - 1;
      one('[data-place]').textContent = (index + 1)+' / '+rows.length;
      if (!popup.open) {
        opener = one('summary',row);
        opener.setAttribute('aria-expanded','true');
        popup.showModal();
      } else {
        if (document.activeElement === document.body) (next.disabled ? previous : next).focus({preventScroll:true});
        motion(detail, [{opacity:.2,transform:'translateX('+direction*13+'px)'},{opacity:1,transform:'none'}]);
      }
    }
    function step(d) {
      const rows = visible(), index = rows.indexOf(current);
      const target = rows[index + d];
      if (target) review(target,d);
    }
    items.forEach(row => {
      const trigger = one('summary',row);
      trigger.setAttribute('aria-haspopup','dialog');
      trigger.setAttribute('aria-controls',popup.id);
      trigger.setAttribute('aria-expanded','false');
      trigger.addEventListener('click', e => { e.preventDefault(); review(row); });
    });
    one('[data-close]').addEventListener('click', () => popup.close());
    popup.addEventListener('close', () => {
      if (opener) {
        opener.setAttribute('aria-expanded','false');
        opener.focus({preventScroll:true});
      }
      current = opener = null;
      content.replaceChildren();
    });
    popup.addEventListener('click', e => {
      if (e.target !== popup) return;
      const r = popup.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) popup.close();
    });
    all('[data-move]').forEach(button => button.addEventListener('click', () => step(+button.dataset.move)));
    popup.addEventListener('keydown', e => {
      if (e.altKey || e.metaKey || e.ctrlKey || e.shiftKey) return;
      if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
        e.preventDefault();
        step(e.key === 'ArrowRight' ? 1 : -1);
      }
    });
    function followHash() {
      if (!/^#[py]20\d\d(?:-\d+)?$/.test(location.hash)) return;
      const to = document.getElementById(location.hash.slice(1));
      if (!to) return;
      if (to.hidden) reset();
      if (to.classList.contains('rp-pick')) review(to);
    }
    window.addEventListener('hashchange', followHash);
    followHash();
  }

  refresh();
  root.classList.add('rp-live');
  if ('IntersectionObserver' in window && !reduced.matches) {
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        const el = entry.target;
        observer.unobserve(el);
        el.classList.add('rp-seen');
        motion(el,[{opacity:.27, transform:'translateY(11px)'},{opacity:1,transform:'none'}],390);
      });
    }, {rootMargin:'0px 0px 25px'});
    (list ? items : years).forEach(el => observer.observe(el));
  }
})();
