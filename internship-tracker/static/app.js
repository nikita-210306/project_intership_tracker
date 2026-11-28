const $ = (s) => document.querySelector(s);
const labels = {applied:'Откликнулся',test:'Тестовое',interview:'Собеседование',offer:'Оффер',rejected:'Отказ'};
const tg = window.Telegram?.WebApp;
tg?.ready(); tg?.expand();
let records = [];
const dateLocal = () => {const d=new Date();return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;};
const esc = (s) => String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt = (s) => s ? new Date(`${s}T12:00:00`).toLocaleDateString('ru-RU') : 'Без дедлайна';
async function api(path, options={}) {
  const r=await fetch(`/api${path}`,{...options,headers:{'Content-Type':'application/json','X-Telegram-Init-Data':tg?.initData||'',...options.headers}});
  if(!r.ok){let text='Не удалось выполнить запрос';try{const d=await r.json();text=Array.isArray(d.detail)?d.detail.map(e=>`${e.loc.at(-1)}: ${e.msg}`).join('; '):d.detail||text;}catch{}throw new Error(text);}
  return r.status===204?null:r.json();
}
function failure(e){$('#error').textContent=e.message||'Нет соединения с сервером';$('#error').hidden=false;}
async function load(){records=await api('/applications');$('#error').hidden=true;render();}
function render(){
 const today=dateLocal(), end=new Date(`${today}T12:00:00`);end.setDate(end.getDate()+7);
 const endDay=`${end.getFullYear()}-${String(end.getMonth()+1).padStart(2,'0')}-${String(end.getDate()).padStart(2,'0')}`;
 $('#total').textContent=records.length;$('#interviews').textContent=records.filter(x=>x.status==='interview').length;$('#offers').textContent=records.filter(x=>x.status==='offer').length;
 $('#due').textContent=records.filter(x=>x.deadline&&x.deadline>=today&&x.deadline<=endDay&&!['offer','rejected'].includes(x.status)).length;
 const query=$('#search').value.toLowerCase();const status=$('#filter').value;
 const visible=records.filter(x=>(!status||x.status===status)&&`${x.company} ${x.position}`.toLowerCase().includes(query));
 $('#count').textContent=`${visible.length} из ${records.length}`;
 $('#list').innerHTML=visible.length?visible.map(x=>`<article class="card"><div><div class="company">${esc(x.company)}</div><div class="position">${esc(x.position)}</div>${x.url?`<a class="vacancy" href="${esc(x.url)}" target="_blank" rel="noopener noreferrer">Вакансия ↗</a>`:''}</div><div><span class="badge ${x.status}">${labels[x.status]}</span><div class="position">Отклик ${fmt(x.applied_on)}</div></div><div class="deadline ${x.deadline&&x.deadline<today&&!['offer','rejected'].includes(x.status)?'overdue':''}">${fmt(x.deadline)}<div class="position">${esc(x.next_action||'Следующий шаг не указан')}</div></div><div class="actions"><button class="quiet" data-edit="${x.id}">Изменить</button><button class="quiet" data-history="${x.id}" aria-label="История статусов">↺</button><button class="quiet" data-delete="${x.id}" aria-label="Удалить отклик">✕</button></div></article>`).join(''):`<div class="empty"><strong>${records.length?'Ничего не найдено':'Твой первый шаг — здесь'}</strong>${records.length?'Попробуй изменить поиск или фильтр.':'Добавь первый отклик, чтобы держать поиск стажировки под контролем.'}</div>`;
}
function edit(id){const row=records.find(x=>x.id===id), form=$('#form');form.reset();$('#record-id').value=id||'';$('#form-title').textContent=row?'Редактирование':'Новый отклик';$('#form-error').textContent='';form.elements.applied_on.value=dateLocal();if(row)for(const key of ['company','position','url','status','applied_on','deadline','next_action','notes'])form.elements[key].value=row[key]||'';$('#editor').showModal();}
$('#add').onclick=()=>edit();$('#close').onclick=()=>$('#editor').close();$('#close-history').onclick=()=>$('#history').close();
$('#search').oninput=render;$('#filter').onchange=render;
$('#form').onsubmit=async(e)=>{e.preventDefault();const data=Object.fromEntries(new FormData(e.target));data.deadline=data.deadline||null;const id=$('#record-id').value;$('#save').disabled=true;try{await api(`/applications${id?'/'+id:''}`,{method:id?'PUT':'POST',body:JSON.stringify(data)});$('#editor').close();await load();}catch(e){$('#form-error').textContent=e.message;}finally{$('#save').disabled=false;}};
$('#list').onclick=async(e)=>{const b=e.target.closest('button');if(!b)return;try{if(b.dataset.edit)edit(Number(b.dataset.edit));if(b.dataset.delete&&confirm('Удалить этот отклик?')){await api('/applications/'+b.dataset.delete,{method:'DELETE'});await load();}if(b.dataset.history){const rows=await api(`/applications/${b.dataset.history}/history`);$('#history-content').innerHTML=rows.map(x=>`<div class="history-line"><span>${labels[x.status]}</span><span>${esc(new Date(x.created_at).toLocaleString('ru-RU'))}</span></div>`).join('');$('#history').showModal();}}catch(e){failure(e);}};
$('#export').onclick=async()=>{try{const r=await fetch('/api/export',{headers:{'X-Telegram-Init-Data':tg?.initData||''}});if(!r.ok)throw new Error('Не удалось скачать файл. Откройте трекер заново.');const url=URL.createObjectURL(await r.blob());const a=document.createElement('a');a.href=url;a.download='applications.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);}catch(e){failure(e);}};
$('#erase').onclick=async()=>{if(!confirm('Удалить все отклики, историю и события? Отменить это действие нельзя.'))return;try{await api('/account',{method:'DELETE'});records=[];render();}catch(e){failure(e);}};
(async()=>{try{const me=await api('/me');if(me.mode==='demo'){$('#mode').hidden=false;$('#mode').textContent='Локальный деморежим · данные сохраняются в SQLite. Для Telegram нужен APP_MODE=telegram.';}await load();}catch(e){failure(e);}})();
