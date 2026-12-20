(()=>{const R=document.documentElement,g=(k,f)=>{try{const v=localStorage.getItem(k);return v==null?f:JSON.parse(v)}catch(_){return f}},st=()=>g('scrSettings',{});
function theme(){const t=st().theme||'auto';if(t==='auto')delete R.dataset.theme;else R.dataset.theme=t}
theme();
const ready=f=>document.addEventListener('DOMContentLoaded',()=>{try{f()}catch(e){console.error(e)}});
window.Settings={get:st,set(o){try{localStorage.setItem('scrSettings',JSON.stringify({...st(),...o}))}catch(_){}theme()}};
window.tgSend=(token,chat,text)=>fetch('https://api.telegram.org/bot'+encodeURIComponent(token)+'/sendMessage',{method:'POST',body:new URLSearchParams({chat_id:chat,text})}).then(r=>r.json());
window.notifyAll=(title,body)=>{const s=st();if(s.alertsOff)return;
 if(window.Notification&&Notification.permission==='granted'){try{new Notification(title,{body})}catch(_){try{navigator.serviceWorker.ready.then(r=>r.showNotification(title,{body}))}catch(__){}}}
 if(s.tgOn&&s.tgToken&&s.tgChat)window.tgSend(s.tgToken,s.tgChat,title+'\n'+body).catch(()=>{})};
const SRC=document.currentScript&&document.currentScript.src,root=SRC?new URL('../',SRC).href:'../';let idx=null;
const load=()=>idx||(idx=fetch(new URL('symbols.json',SRC).href).then(r=>r.json()).catch(()=>[]));
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
window.Search={root,lookup:async s=>(await load()).find(e=>e[0]===s)||null,
 attach(input,pick){const box=document.createElement('div');box.className='sg';input.parentNode.style.position='relative';input.parentNode.appendChild(box);let t;
  const run=async()=>{const q=input.value.trim().toUpperCase();if(!q){box.style.display='none';return}const a=await load(),r=[];
   for(const e of a){const s=e[0].toUpperCase(),n=e[1].toUpperCase();const k=s===q?0:s.startsWith(q)?1:s.includes(q)?2:n.startsWith(q)?3:n.includes(q)?4:9;if(k<9)r.push([k,e])}
   r.sort((x,y)=>x[0]-y[0]||x[1][0].localeCompare(y[1][0]));
   box.innerHTML=r.slice(0,10).map(([,e])=>`<button type="button" data-s="${esc(e[0])}"><b>${esc(e[0])}</b> <span>${esc(e[1])}</span></button>`).join('')||'<div class="empty">No match</div>';box.style.display='block'};
  input.addEventListener('input',()=>{clearTimeout(t);t=setTimeout(run,120)});input.addEventListener('focus',()=>{load();if(input.value)run()});
  box.addEventListener('mousedown',e=>{const b=e.target.closest('[data-s]');if(b){e.preventDefault();box.style.display='none';input.value='';pick(b.dataset.s)}});
  input.addEventListener('keydown',e=>{if(e.key==='Enter'){const b=box.querySelector('[data-s]');if(b){box.style.display='none';input.value='';pick(b.dataset.s)}}if(e.key==='Escape')box.style.display='none'});
  input.addEventListener('blur',()=>setTimeout(()=>box.style.display='none',150))}};
ready(()=>{const g=document.getElementById('gs');if(!g)return;g.className='gs';g.innerHTML='<input class="field" type="search" placeholder="Search any NSE stock" autocomplete="off" aria-label="Search stocks">';
 Search.attach(g.firstChild,s=>{location.href=root+'stock/?s='+encodeURIComponent(s)})});

window.Panes=el=>{const ps=[...el.querySelectorAll(':scope>.pane')],bar=document.createElement('div');bar.className='tabs';
 ps.forEach(p=>{const b=document.createElement('button');b.textContent=p.dataset.t;b.addEventListener('click',()=>{ps.forEach(x=>x.style.display=x===p?'':'none');[...bar.children].forEach(c=>c.classList.toggle('on',c===b))});bar.appendChild(b)});
 el.insertBefore(bar,el.firstChild);if(bar.firstChild)bar.firstChild.click()};
ready(()=>{const m=document.querySelector('main');if(!m||document.querySelector('.hero'))return;
 const n=document.createElement('nav');n.className='tabs sitenav';
 n.innerHTML=[['Home',''],['Technical','technical/'],['Fundamental','fundamental/'],['Trades','trades/'],['Reports','reports/'],['Compare','compare/']].map(([l,p])=>`<a href="${root}${p}"${p&&location.pathname.includes('/'+p)?' class="on"':''}>${l}</a>`).join('');m.insertBefore(n,m.firstChild)});
})();
