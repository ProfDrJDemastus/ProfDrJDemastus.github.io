/* Shared by every page: search, highlighting one scheme, the color switch and one view at a time on phones. */
const SV=(()=>{
 const ROOT='__ROOT__',MODES=__MODES__,VER=__VERSION_OF__;
 // id, short name, name, first year, family, other names and issuer, then its place in each color set
 const ALL=__INDEX__.map(([id,short,name,year,family,other,...at])=>({id,short,name,year,family,other,at}));
 const BY={};ALL.forEach(s=>BY[s.id]=s);
 const $=i=>document.getElementById(i),esc=v=>String(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const finders=[],listeners=[];let now=null,mode='materiality';

 /* search */
 const flat=v=>v.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9&+ ]+/g,' '),tight=v=>flat(v).replace(/ /g,'');
 ALL.forEach(s=>{s.k1=flat(s.short);s.k2=flat(s.name+' '+s.other);s.k3=tight(s.short+s.name+s.other)});
 const hits=v=>{const w=flat(v).trim(),words=w.split(/ +/),t=tight(v);if(!t)return[];
  return ALL.map(s=>[s,s.k1===w?0:s.k1.startsWith(w)?1:words.every(x=>s.k1.includes(x))?2:words.every(x=>(' '+s.k1+' '+s.k2).includes(' '+x))?3:t.length>2&&s.k3.includes(t)?4:9]).filter(x=>x[1]<9).sort((a,b)=>a[1]-b[1]||a[0].short.localeCompare(b[0].short)).map(x=>x[0])};
 const q=$('svq'),box=$('svl');let shown=[],at=-1;
 const paint=()=>{[...box.children].forEach((li,i)=>li.setAttribute('aria-selected',String(i===at)));q.setAttribute('aria-activedescendant',at>=0?'svo'+at:'');if(at>=0)box.children[at].scrollIntoView({block:'nearest'})};
 const close=()=>{box.hidden=true;q.setAttribute('aria-expanded','false');at=-1};
 const list=()=>{const all=hits(q.value);shown=all.slice(0,9);at=shown.length?0:-1;if(!q.value.trim())return close();
  box.innerHTML=shown.length?shown.map((s,i)=>`<li id="svo${i}" role="option" data-i="${i}">${esc(s.short)}<small>${s.year} · ${esc(s.family)}</small></li>`).join('')+(all.length>9?`<li class="none">${all.length-9} more. Keep typing.</li>`:''):'<li class="none">No scheme matches. The list of schemes says what is in and why.</li>';
  box.hidden=false;q.setAttribute('aria-expanded','true');paint()};
 const pick=s=>{close();q.value='';if(!s)return;q.blur();if(api.onpick)api.onpick(s.id);else if(finders.length)find(s.id,true);else location.href=ROOT+'schemes/?s='+s.id};
 q.addEventListener('input',list);q.addEventListener('focus',()=>{if(q.value)list()});
 q.addEventListener('keydown',e=>{if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();if(!shown.length)return;at=(at+(e.key==='ArrowDown'?1:-1)+shown.length)%shown.length;paint()}else if(e.key==='Enter'){e.preventDefault();pick(shown[at])}else if(e.key==='Escape'){q.value='';close()}});
 box.addEventListener('pointerdown',e=>{const li=e.target.closest('[data-i]');if(li){e.preventDefault();pick(shown[+li.dataset.i])}});
 q.addEventListener('blur',()=>setTimeout(close,120));

 /* highlight one scheme in every chart on the page */
 function find(id,go,part){if(!BY[id])return;now=id;const on=finders.map(f=>f(id)).filter(Boolean),s=BY[id],n=$('svn');n.hidden=false;
  n.innerHTML=`<span><b>${esc(s.short)}</b> ${on.length?'is highlighted on this page.':'is not on this page, because it has no recorded link.'}</span><a href="${ROOT}schemes/?s=${id}">Open its profile</a><button type="button" id="svc">Clear</button>`;
  $('svc').addEventListener('click',clear);const first=on.filter(e=>e.getClientRects&&e.getClientRects().length).sort((a,b)=>a.getBoundingClientRect().top-b.getBoundingClientRect().top)[0];if(go&&first)first.scrollIntoView({block:'center',behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth'});
  // opened at one chart: bring the scheme into view there
  const m=part&&[...on,...part.querySelectorAll(`[data-k="s:${id}"]`)].find(e=>part.contains(e)&&e.getClientRects().length);if(m){const b=m.getBoundingClientRect();if(b.top<60||b.bottom>innerHeight-20||b.left<0||b.right>innerWidth)m.scrollIntoView({block:'center',inline:'center'})}}
 function clear(){now=null;finders.forEach(f=>f(null));$('svn').hidden=true}

 /* color switch: every mark of a scheme uses --c-<id>, and text on it --o-<id> */
 const names=Object.keys(MODES),root=document.documentElement.style;
 function paintAll(){const m=names.indexOf(mode),items=MODES[mode].items,put=(id,c)=>{root.setProperty('--c-'+id,`var(--${c})`);root.setProperty('--o-'+id,`var(--o${c})`)};
  ALL.forEach(s=>put(s.id,items[s.at[m]][2]));Object.entries(VER).forEach(([v,[id,basis]])=>put(v,m?items[BY[id].at[m]][2]:basis));
  document.querySelectorAll('[data-legend]').forEach(l=>l.innerHTML=items.map(([,t,c])=>`<span><i class="sw" style="background:var(--${c})"></i>${esc(t)}</span>`).join('')+`<span><i class="sw" style="border:2px solid var(--ink)"></i>Absorbed or ended</span>`);
  document.querySelectorAll('[data-cby] button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.m===mode)))}
 function color(m){if(!MODES[m]||m===mode)return;mode=m;try{sessionStorage.setItem('sv-color',m)}catch(e){}paintAll();listeners.forEach(f=>f(m))}
 try{const m=sessionStorage.getItem('sv-color');if(MODES[m])mode=m}catch(e){}

 /* wide charts on a narrow screen start in the middle */
 const mid=()=>document.querySelectorAll('[data-mid]:not([data-set])').forEach(e=>{if(e.clientWidth&&e.scrollWidth>e.clientWidth+8){e.scrollLeft=(e.scrollWidth-e.clientWidth)/2;e.dataset.set=1}});

 /* phones show one view at a time */
 function plates(){const nav=document.querySelector('.nav'),parts=[...document.querySelectorAll('section.band[id]')];if(!nav||parts.length<3)return;
  const small=matchMedia('(max-width:700px)'),wrap=document.createElement('div');wrap.className='sv-pick';
  wrap.innerHTML=`<label for="svp">Choose a view (${parts.length})</label><select id="svp">${[...nav.querySelectorAll('a')].map(a=>`<option value="${a.hash.slice(1)}">${esc(a.textContent)}</option>`).join('')}</select>`;
  nav.after(wrap);const sel=wrap.querySelector('select');
  const show=id=>{if(!parts.some(p=>p.id===id))id=parts[0].id;sel.value=id;parts.forEach(p=>p.classList.toggle('sv-on',p.id===id));setTimeout(mid,60)};
  const set=()=>{document.body.classList.toggle('sv-one',small.matches);wrap.hidden=!small.matches;const h=location.hash.slice(1),el=h&&document.getElementById(h);show(el?(el.closest('section.band[id]')||el).id:'')};
  sel.addEventListener('change',()=>{history.replaceState(null,'','#'+sel.value);show(sel.value)});small.addEventListener('change',set);addEventListener('hashchange',()=>{if(small.matches){set();const el=document.getElementById(location.hash.slice(1));if(el)el.scrollIntoView()}});set()}

 function start(){document.querySelectorAll('[data-cby]').forEach(c=>{c.innerHTML='<span>Color by</span>'+names.map(m=>`<button type="button" data-m="${m}">${esc(MODES[m].label)}</button>`).join('');c.addEventListener('click',e=>{const b=e.target.closest('button');if(b)color(b.dataset.m)})});
  paintAll();plates();setTimeout(mid,60);const id=new URLSearchParams(location.search).get('s');if(id&&BY[id]&&finders.length)setTimeout(()=>{const part=location.hash&&document.getElementById(location.hash.slice(1));find(id,!part,part)},350)}
 const menu=document.querySelector('.sv-menu');document.addEventListener('click',e=>{if(!e.target.closest('.sv-menu')||e.target.closest('.sv-menu nav a'))menu.open=false});document.addEventListener('keydown',e=>{if(e.key==='Escape')menu.open=false});
 paintAll();
 const api={onpick:null,ALL,BY,MODES,ROOT,finders,find,clear,color,start,esc,hits,on:f=>listeners.push(f),get mode(){return mode},get now(){return now},of:id=>VER[id]?VER[id][0]:id,rank:s=>BY[s.id].at[names.indexOf(mode)],profile:id=>`${ROOT}schemes/?s=${id}`};return api})();
