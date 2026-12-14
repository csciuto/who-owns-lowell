// Page behavior: ranking tooltip, Methods & data dialog, footnote popups, script listings.
// Placement math is in layout.js.
{
// Phone layout stacks table cells; each cell shows its column header as a label.
for (const c of document.querySelectorAll('.stack td')) {
  let i = 0, p = c;
  while ((p = p.previousElementSibling)) i += p.colSpan;
  c.dataset.l = c.closest('table').rows[0].cells[i]?.textContent || '';
}

const el = document.getElementById('chart'), tip = document.getElementById('tip');
el.querySelectorAll('.row').forEach((row) => {
  const bar = row.querySelector('.bar');
  const show = () => {
    tip.textContent = '';
    const t = document.createElement('b');
    t.textContent = row.dataset.name;
    tip.append(t, document.createElement('br'));
    tip.append(row.dataset.acres + ' acres across ' + row.dataset.parcels + ' parcels', document.createElement('br'), 'Largest: ' + row.dataset.top);
    const r = row.getBoundingClientRect(), c = el.getBoundingClientRect(), b = bar.getBoundingClientRect();
    tip.style.left = tipLeft(b.right, c.left, c.width) + 'px';
    tip.style.top = (r.top - c.top - 4) + 'px';
    tip.style.opacity = 1;
  };
  const hide = () => { tip.style.opacity = 0; };
  row.addEventListener('mouseenter', show); row.addEventListener('mouseleave', hide);
  row.addEventListener('focus', show); row.addEventListener('blur', hide);
  row.addEventListener('click', show);
});

const modal = document.getElementById('methods');
let lastFocus = null;
const openM = () => {
  if (!modal.hidden) return;
  lastFocus = document.activeElement;
  modal.hidden = false;
  document.documentElement.style.overflow = 'hidden';
  modal.querySelector('.mclose').focus();
};
const closeM = () => {
  if (modal.hidden) return;
  modal.hidden = true;
  document.documentElement.style.overflow = '';
  if (location.hash === '#methods') history.replaceState(null, '', location.pathname + location.search);
  if (lastFocus) lastFocus.focus();
};
document.querySelectorAll('.mopen').forEach((b) => b.addEventListener('click', openM));
modal.querySelector('.mclose').addEventListener('click', closeM);
modal.addEventListener('click', (e) => { if (e.target === modal) closeM(); });
modal.querySelectorAll('.mnav a').forEach((a) => a.addEventListener('click', (e) => {
  e.preventDefault();
  document.getElementById(a.getAttribute('href').slice(1))?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}));
const route = () => { if (location.hash === '#methods') openM(); };
route();
window.addEventListener('hashchange', route);

let pop = null, popRef = null, popAt = 0;
const closePop = () => { if (pop) { pop.remove(); pop = null; popRef = null; } };
const jump = (id) => {
  const t = document.getElementById(id);
  if (!t) return;
  if (t.closest('#methods')) openM(); else closeM();
  setTimeout(() => {
    t.scrollIntoView({ behavior: 'smooth', block: 'center' });
    t.classList.add('flash');
    setTimeout(() => t.classList.remove('flash'), 1600);
  }, 30);
};
document.querySelectorAll('sup.fn a').forEach((a) => a.addEventListener('click', (e) => {
  e.preventDefault(); e.stopPropagation();
  if (popRef === a) { closePop(); return; }
  closePop();
  const key = a.getAttribute('href').slice(1), li = document.getElementById(key);
  if (!li) return;
  pop = document.createElement('div'); pop.className = 'fnpop'; pop.setAttribute('role', 'dialog');
  pop.setAttribute('aria-label', 'Note ' + a.textContent.replace(/[[\]]/g, ''));
  const head = document.createElement('div'); head.className = 'fnhead';
  const lab = document.createElement('span'); lab.textContent = 'Note ' + a.textContent.replace(/[[\]]/g, '');
  const go = document.createElement('button'); go.type = 'button'; go.textContent = 'See all notes ↓';
  go.addEventListener('click', () => { closePop(); jump(key); });
  head.append(lab, go); pop.append(head);
  pop.append(li.querySelector('.nt').cloneNode(true));
  document.body.append(pop); popRef = a; popAt = performance.now();
  const { x, y } = popPosition(a.getBoundingClientRect(), pop.offsetWidth, pop.offsetHeight,
    document.documentElement.clientWidth, window.innerHeight);
  pop.style.left = x + 'px'; pop.style.top = y + 'px';
}));
document.addEventListener('click', (e) => { if (pop && !pop.contains(e.target)) closePop(); });
// Scrolling closes the popup, except the scroll-into-view that came with the click that opened it.
document.addEventListener('scroll', () => { if (performance.now() - popAt > 400) closePop(); }, true);
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') { if (pop) closePop(); else closeM(); } });
document.querySelectorAll('ol.notes .ups a').forEach((a) => a.addEventListener('click', (e) => { e.preventDefault(); jump(a.getAttribute('href').slice(1)); }));

// Sections: the link for the section on screen is marked current (and named in the phone bar); on a phone the
// Sections button opens the list and picking a section closes it.
const toc = document.getElementById('toc'), toggle = document.getElementById('toc-toggle'), now = document.getElementById('toc-now');
const links = [...toc.querySelectorAll('a')];
const targets = links.map((a) => document.getElementById(a.hash.slice(1)));
const setOpen = (open) => { toc.classList.toggle('open', open); toggle.setAttribute('aria-expanded', String(open)); };
toggle.addEventListener('click', () => setOpen(!toc.classList.contains('open')));
links.forEach((a) => a.addEventListener('click', () => setOpen(false)));
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && toc.classList.contains('open')) { setOpen(false); toggle.focus(); } });
const mark = () => {
  const cur = currentSection(targets.map((t) => t.getBoundingClientRect().top), window.innerHeight / 3);
  links.forEach((a, i) => a.setAttribute('aria-current', String(i === cur)));
  now.textContent = cur ? links[cur].textContent : '';
};
window.addEventListener('scroll', mark, { passive: true });
mark();

// The listings are the files in scripts/, fetched so the page and the repo can't drift apart.
// Built-up URLs miss the deploy's ?v= stamp, so add it here.
const v = document.querySelector('[title="Version"]').textContent;
document.querySelectorAll('code[data-src]').forEach(async (code) => {
  try {
    const res = await fetch(code.dataset.src + '?v=' + v);
    if (!res.ok) throw new Error(res.status);
    code.textContent = await res.text();
  } catch (e) {
    code.textContent = 'Couldn’t load ' + code.dataset.src + '.';
  }
});
document.querySelectorAll('.copy').forEach((b) => b.addEventListener('click', async () => {
  try { await navigator.clipboard.writeText(document.getElementById(b.dataset.t).textContent); b.textContent = 'Copied'; }
  catch (e) { b.textContent = 'Select the code and copy'; }
  setTimeout(() => { b.textContent = 'Copy'; }, 2000);
}));
}
