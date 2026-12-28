const HOV=(()=>{
 const st=document.createElement('style');st.textContent=`[data-hov] [data-k]{transition:opacity .12s}[data-hov].hl [data-k]:not(.on){opacity:.18}[data-hov].hl [data-e]{opacity:.07}[data-hov].hl [data-e].on{opacity:1;stroke:var(--acc)!important;stroke-width:2.2!important}[data-hov].hl text[data-k].on,[data-hov].hl tspan[data-k].on,[data-hov].hl .on>text{font-weight:600}[data-hov] [data-k]{cursor:pointer}
.htip{position:absolute;z-index:50;pointer-events:none;width:310px;max-width:calc(100vw - 24px);background:var(--bg);color:var(--ink);border:1px solid var(--ink);border-radius:8px;padding:12px 14px;font:13px/1.42 Inter,system-ui,sans-serif;box-shadow:0 6px 22px rgba(0,0,0,.16);opacity:0;transition:opacity .1s}.htip.on{opacity:1}.htip.held{pointer-events:auto}.htip a{color:var(--acc)}
.htip>b{display:block;font:400 18px/1.2 'Libre Caslon Text',Georgia,serif}.htip .m{color:var(--mut);display:block;margin:2px 0 6px}.htip dl{display:grid;grid-template-columns:auto minmax(0,1fr);gap:2px 10px;margin:4px 0}.htip dt{color:var(--mut)}.htip dd{margin:0}.htip h4{font:600 12px Inter,sans-serif;margin:8px 0 2px}.htip p{margin:0}.htip .pin{color:var(--mut);margin-top:6px}.htip .go{margin-top:8px}[data-hov] .fig:focus-visible{outline:2px solid var(--acc);outline-offset:6px;border-radius:4px}`;
 document.head.appendChild(st);
 const tip=document.createElement('div');tip.className='htip';tip.setAttribute('role','tooltip');document.body.appendChild(tip);
 const esc=v=>String(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const MN={F:'F financial',I:'I impact',D:'D double',T:'T threshold-based',N:'N not stated',X:'X not applicable'};
 const FL={family:'Wheel family',superfamily:'Super-family',materiality:'Materiality',decade:'Decade',function:'Function',issuer:'Issuer',issuerGroup:'Issuer group',legal:'Legal force',assurance:'Checked by',checker:'Checked by',unit:'Applies to',sector:'Sector',breadth:'Breadth',pillars:'Pillars',audience:'Audience',alive:'Status'};
 let S=[],SC={},PAR=[],found=null;const REL={},EXTRA={},XG={},LBL={},CARD={},cur={};
 const val=(f,v)=>f==='materiality'?MN[v]||v:v;
 function init(schemes,parents){S=schemes;SC={};S.forEach(s=>SC[s.id]=s);PAR=parents||[]}
 const gkeys=s=>Object.keys(FL).filter(f=>s[f]!=null).map(f=>`g:${f}=${s[f]}`);
 function members(key,cid){if(key.startsWith('g:')){const i=key.indexOf('=');const f=key.slice(2,i),v=key.slice(i+1);return S.filter(s=>String(s[f])===v).map(s=>s.id)}
  return (XG[cid]&&XG[cid][key])||[]}
 function focus(key,cid){const set=new Set([key]);
  if(key.startsWith('s:')){const id=key.slice(2),s=SC[id];if(!s)return set;gkeys(s).forEach(k=>set.add(k));(REL[cid]?REL[cid](id):[]).forEach(k=>set.add(k));Object.entries(XG[cid]||{}).forEach(([k,ids])=>{if(ids.includes(id))set.add(k)})}
  else{members(key,cid).forEach(id=>{set.add('s:'+id);if(SC[id])gkeys(SC[id]).forEach(k=>set.add(k))});if(REL[cid]&&REL[cid].group)REL[cid].group(key).forEach(k=>set.add(k))}
  return set}
 function apply(c){const s=cur[c.dataset.hov];if(!s){c.classList.remove('hl');c.querySelectorAll('.on').forEach(e=>e.classList.remove('on'));return}
  c.classList.add('hl');c.querySelectorAll('[data-k]').forEach(e=>e.classList.toggle('on',s.set.has(e.dataset.k)));c.querySelectorAll('[data-e]').forEach(e=>{const [a,b]=e.dataset.e.split(' ');e.classList.toggle('on',s.set.has(a)&&s.set.has(b))})}
 const names=ids=>ids.map(i=>SC[i]?SC[i].short:i);
 const list=(arr,n=10)=>esc(arr.slice(0,n).join(', '))+(arr.length>n?` and ${arr.length-n} more`:'');
 const basis=s=>s.recode?`${MN[s.materiality]} since ${s.recode.year}, ${MN[s.recode.from].replace(/^[A-Z](?=[a-z])/,c=>c.toLowerCase())} before`:MN[s.materiality];
 function schemeCard(id,cid){const s=SC[id];if(!s)return'';const pre=PAR.filter(p=>p[1]===id).map(p=>p[0]),suc=PAR.filter(p=>p[0]===id).map(p=>p[1]);
  return`<b>${esc(s.name)}</b><span class="m">${s.year} · ${esc(s.family)} · ${esc(s.superfamily)}${s.alive==='Active'?'':' · '+esc(s.status)}</span><dl><dt>Materiality</dt><dd>${esc(basis(s))}</dd><dt>Function</dt><dd>${esc(s.function)}</dd><dt>Issuer</dt><dd>${esc(s.issuer)}</dd><dt>Checked by</dt><dd>${esc(s.assurance)}</dd><dt>Legal force</dt><dd>${esc(s.legal)}</dd><dt>Applies to</dt><dd>${esc(s.unit)}${s.sector!=='Cross-sector'?', '+esc(s.sector):''}</dd></dl>`+
  (pre.length?`<p><b style="font-weight:600">Preceded or informed by:</b> ${list(names(pre))}</p>`:'')+(suc.length?`<p><b style="font-weight:600">Fed into:</b> ${list(names(suc))}</p>`:'')+(EXTRA[cid]?EXTRA[cid](id):'')}
 function groupCard(key,cid){const ids=members(key,cid),ms=ids.map(i=>SC[i]).filter(Boolean);let title;
  if(LBL[cid]&&LBL[cid][key])title=LBL[cid][key];else if(key.startsWith('g:')){const i=key.indexOf('=');const f=key.slice(2,i);title=`${FL[f]||f}: ${val(f,key.slice(i+1))}`}else if(key.startsWith('o:'))title=key.slice(2);else title=key;
  if(!ms.length)return`<b>${esc(title)}</b><span class="m">No schemes in this group</span>`;
  const ys=ms.map(s=>s.year),cnt=f=>{const m={};ms.forEach(s=>m[s[f]]=(m[s[f]]||0)+1);return Object.entries(m).sort((a,b)=>b[1]-a[1])};
  return`<b>${esc(title)}</b><span class="m">${ms.length} scheme${ms.length>1?'s':''} · ${Math.min(...ys)}${Math.max(...ys)!==Math.min(...ys)?' to '+Math.max(...ys):''}</span><h4>Materiality</h4><p>${cnt('materiality').map(([v,c])=>esc(MN[v]||v)+' '+c).join(', ')}</p><h4>Functions</h4><p>${cnt('function').slice(0,3).map(([v,c])=>esc(v.toLowerCase())+' '+c).join(', ')}</p><h4>Members</h4><p>${list(ms.slice().sort((a,b)=>a.year-b.year).map(s=>s.short),14)}</p>`+(EXTRA[cid]&&EXTRA[cid].group?EXTRA[cid].group(key):'')}
 let pinned=null;
 function show(key,cid,ev){const own=CARD[cid]&&CARD[cid](key);tip.classList.toggle('held',!!pinned);tip.innerHTML=(own||(key.startsWith('s:')?schemeCard(key.slice(2),cid):groupCard(key,cid)))+(pinned&&pinned.key===key&&SC[key.slice(2)]?`<p class="go"><a href="${SV.profile(key.slice(2))}">Open profile</a></p>`:'')+`<p class="pin">${pinned&&pinned.key===key?'Tap again to unpin':'Tap to pin'}</p>`;tip.classList.add('on');place(ev)}
 function place(ev){const w=tip.offsetWidth,h=tip.offsetHeight,vw=document.documentElement.clientWidth,vh=window.innerHeight;let x=ev.clientX+16,y=ev.clientY+14;if(x+w>vw-8)x=Math.max(8,ev.clientX-w-16);if(y+h>vh-8)y=Math.max(8,vh-h-8);tip.style.left=(x+window.scrollX)+'px';tip.style.top=(y+window.scrollY)+'px'}
 const rest=c=>{const cid=c.dataset.hov,k='s:'+found;if(found&&c.querySelector(`[data-k="${k}"]`))cur[cid]={key:null,set:focus(k,cid)};else delete cur[cid]};
 function set(c,key,ev){const cid=c.dataset.hov;if(key){cur[cid]={key,set:focus(key,cid)};show(key,cid,ev)}else{rest(c);tip.classList.remove('on')}apply(c)}
 let last=null;
 document.addEventListener('pointermove',e=>{if(e.pointerType==='touch'||pinned)return;const c=e.target.closest&&e.target.closest('[data-hov]'),t=c&&e.target.closest('[data-k]');const key=t&&c.contains(t)?t.dataset.k:null;
  if(last&&last!==c){rest(last);apply(last);tip.classList.remove('on')}last=c;if(!c)return;
  if((cur[c.dataset.hov]?cur[c.dataset.hov].key:null)!==key)set(c,key,e);else if(key)place(e)});
 document.addEventListener('click',e=>{if(e.target.closest&&e.target.closest('.htip.held'))return;const c=e.target.closest&&e.target.closest('[data-hov]'),t=c&&e.target.closest('[data-k]');
  if(!t){if(pinned){const pc=pinned.c;pinned=null;set(pc,null)}return}
  const key=t.dataset.k;if(pinned&&pinned.key===key&&pinned.c===c){pinned=null;set(c,null);return}
  if(pinned&&pinned.c!==c)set(pinned.c,null);pinned={key,c};set(c,key,e)});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&pinned){const pc=pinned.c;pinned=null;set(pc,null)}});
 document.addEventListener('focusin',e=>{const c=e.target.closest&&e.target.closest('[data-hov]'),t=c&&e.target.closest('[data-k]');if(!t||pinned)return;const b=t.getBoundingClientRect();set(c,t.dataset.k,{clientX:b.right,clientY:b.bottom})});
 document.addEventListener('focusout',e=>{const c=e.target.closest&&e.target.closest('[data-hov]');if(c&&!pinned&&!c.contains(e.relatedTarget))set(c,null)});
 function reapply(cid){const c=document.querySelector(`[data-hov="${cid}"]`);if(!c)return;if(found&&!(cur[cid]&&cur[cid].key))rest(c);apply(c)}
 // the search in the top bar lights the same scheme in every chart; returns its first mark
 SV.finders.push(id=>{found=id;if(pinned){pinned=null;tip.classList.remove('on')}let first=null;document.querySelectorAll('[data-hov]').forEach(c=>{const m=id&&c.querySelector(`[data-k="s:${id}"]`);if(m&&!first)first=m;rest(c);apply(c)});return first});
 // one tab stop per chart: arrow keys step through its schemes, Enter pins the card
 document.querySelectorAll('[data-hov] .fig').forEach(f=>{f.tabIndex=0;f.setAttribute('role','group');f.setAttribute('aria-label','Chart. Use the arrow keys to step through its schemes and Enter to pin a card.');let i=-1;
  f.addEventListener('keydown',e=>{const d={ArrowRight:1,ArrowDown:1,ArrowLeft:-1,ArrowUp:-1}[e.key],c=f.closest('[data-hov]');if(!d&&e.key!=='Enter')return;if(e.target!==f)return;e.preventDefault();
   const keys=[...new Set([...f.querySelectorAll('[data-k^="s:"]')].map(m=>m.dataset.k))];if(!keys.length)return;if(d)i=(i+d+keys.length)%keys.length;if(i<0)i=0;const m=f.querySelector(`[data-k="${keys[i]}"]`);m.scrollIntoView({block:'nearest',inline:'nearest'});const b=m.getBoundingClientRect();
   pinned=e.key==='Enter'&&!(pinned&&pinned.key===keys[i])?{key:keys[i],c}:null;tip.setAttribute('aria-live','polite');set(c,keys[i],{clientX:b.right,clientY:b.bottom})})});
 const col=x=>typeof x==='string'?`var(--${x})`:`var(--c-${x.id})`;
 return{init,REL,EXTRA,XG,LBL,CARD,reapply,esc,names,list,col}})();
