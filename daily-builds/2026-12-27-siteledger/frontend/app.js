'use strict';
(function(){
const state={projects:[],projectId:null,tab:'overview',project:null,kpi:null,
 bom:[],bomSummary:null,unitPrices:[],upLibrary:[],selectedUpId:null,
 schedule:null,vos:[],voSummary:null,risks:[],report:null,
 pos:[],suggestions:[],warnings:[],vendors:[],samples:[],audit:[],
 theme:'dark',editingBomId:null,editingUpId:null,editingTaskId:null,
 editingVoId:null,editingRiskId:null,backupText:''};
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=n=>Number(n)||0;
const fmtKRW=n=>Math.round(num(n)).toLocaleString('ko-KR')+'원';
const fmtNum=n=>{const v=num(n);return Number.isInteger(v)?v.toLocaleString('ko-KR'):v.toLocaleString('ko-KR',{maximumFractionDigits:3});};
const fmtPct=(n,d=1)=>num(n).toFixed(d)+'%';
const fmtDate=s=>s?String(s).slice(0,10):'-';
function compactKRW(n){const v=num(n);if(Math.abs(v)>=1e8)return (v/1e8).toFixed(1)+'억';if(Math.abs(v)>=1e4)return Math.round(v/1e4).toLocaleString('ko-KR')+'만';return fmtNum(v);}
async function api(path,opts={}){
 const res=await fetch(path,{headers:{'Content-Type':'application/json',...(opts.headers||{})},...opts});
 const text=await res.text();let data=null;
 if(text){try{data=JSON.parse(text);}catch(e){data=null;}}
 if(!res.ok){
  const err=data&&data.error?data.error:{};
  const details=Array.isArray(err.details)&&err.details.length?
   ' ('+err.details.map(d=>typeof d==='string'?d:(d.field?d.field+': ':'')+(d.message||'')).join(', ')+')':'';
  throw new Error((err.message||('요청 실패 ('+res.status+')'))+details);
 }
 return data;
}
const post=(p,b)=>api(p,{method:'POST',body:JSON.stringify(b??{})});
const put=(p,b)=>api(p,{method:'PUT',body:JSON.stringify(b??{})});
const del=p=>api(p,{method:'DELETE'});
let toastTimer=null;
function showToast(msg,kind='ok'){const t=$('toast');t.textContent=msg;
 t.style.borderColor=kind==='error'?'var(--danger)':'';t.classList.add('show');
 clearTimeout(toastTimer);toastTimer=setTimeout(()=>t.classList.remove('show'),3000);}
function fail(e){showToast(e&&e.message?e.message:String(e),'error');}
let confirmResolve=null,lastFocus=null;
function confirmDialog(message){return new Promise(resolve=>{
 confirmResolve=resolve;lastFocus=document.activeElement;
 $('confirm-message').textContent=message;$('confirm-modal').hidden=false;
 $('btn-confirm-ok').focus();});}
function closeConfirm(v){$('confirm-modal').hidden=true;
 if(confirmResolve){const r=confirmResolve;confirmResolve=null;r(v);}
 if(lastFocus&&lastFocus.focus)lastFocus.focus();}
function applyTheme(){document.documentElement.dataset.theme=state.theme;
 $('theme-toggle').textContent=state.theme==='dark'?'라이트':'다크';}
function setTab(tab){state.tab=tab;renderTab();}
function renderTab(){
 document.querySelectorAll('#nav-tabs button[data-tab]').forEach(b=>{
  const on=b.dataset.tab===state.tab;b.classList.toggle('active',on);
  if(on)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');});
 ['overview','bom','unitprice','schedule','vo','exports','data'].forEach(t=>{
  const el=$('tab-'+t);if(el)el.hidden=t!==state.tab;});
 if(!state.projectId){if(state.tab==='data'){$('view').hidden=false;$('empty-state').hidden=true;renderData();}else{$('view').hidden=true;$('empty-state').hidden=false;}return;}
 ({overview:renderOverview,bom:renderBom,unitprice:renderUnitPrice,
   schedule:renderSchedule,vo:renderVo,exports:renderExports,data:renderData}
  [state.tab]||renderOverview)();
}
function updateHeader(){const p=state.project;
 $('header-status').textContent=p?
  `${p.name} · BOM ${state.bom.length}건 · 공정 ${state.schedule?state.schedule.duration_days:0}일`:'';}
async function loadProjects(){const d=await api('/api/projects');
 state.projects=d.items||[];const sel=$('project-select');sel.innerHTML='';
 state.projects.forEach(p=>{const o=document.createElement('option');
  o.value=p.id;o.textContent=`${p.name} (${p.code})`;sel.appendChild(o);});
 if(state.projectId)sel.value=String(state.projectId);}
async function loadProjectData(id){const b='/api/projects/'+encodeURIComponent(id);
 const [pd,bom,up,sch,vo,risk,rep,po,vendors,audit]=await Promise.all([
  api(b),api(b+'/bom'),api(b+'/unit-prices'),api(b+'/schedule'),
  api(b+'/change-orders'),api(b+'/risks'),api(b+'/risk-report'),
  api(b+'/purchase-orders'),api(b+'/vendors'),
  api('/api/audit-logs?project_id='+encodeURIComponent(id)+'&limit=50')]);
 state.project=pd.project;state.kpi=pd.kpi;
 state.bom=bom.items||[];state.bomSummary=bom.summary||null;
 state.unitPrices=up.items||[];state.upLibrary=up.library||[];
 state.schedule=sch;state.vos=vo.items||[];state.voSummary=vo.summary||null;
 state.risks=risk.items||[];state.report=rep;
 state.pos=po.items||[];state.suggestions=po.suggestions||[];
 state.warnings=po.lead_time_warnings||[];
 state.vendors=vendors.items||[];state.audit=audit.items||[];
 updateHeader();}
async function selectProject(id){state.projectId=id;$('project-select').value=String(id);
 $('empty-state').hidden=true;$('view').hidden=false;
 await loadProjectData(id);renderTab();}
async function refreshAfterMutation(){await loadProjects();
 if(state.projectId)await loadProjectData(state.projectId);
 renderTab();updateHeader();}

/* 1) Overview */
function setKpi(id,value,sub){const el=$(id);if(!el)return;
 el.querySelector('.kpi-value').textContent=value;
 el.querySelector('.kpi-sub').textContent=sub;}
function badge(text,cls){return `<span class="badge ${cls||'badge-muted'}">${esc(text)}</span>`;}
function renderOverview(){const k=state.kpi||{},p=state.project||{};
 setKpi('kpi-contract',fmtKRW(k.contract_amount),'기준 계약 (VAT 별도)');
 setKpi('kpi-revised',fmtKRW(k.revised_supply),
  `승인 ${fmtKRW(k.approved_subtotal)} (${num(k.approved_subtotal)>=0?'+':''}${fmtKRW(k.approved_subtotal)})`);
 setKpi('kpi-bom-total',fmtKRW(k.bom_total),
  `품목 ${num(k.bom_item_count)}건 · 공급가액 ${fmtKRW(k.supply_amount)}`);
 setKpi('kpi-schedule',`${num(k.schedule_duration_days)}일`,
  `완료 ${k.schedule_finish_date||'-'} · 진행 ${fmtNum(k.schedule_progress_pct)}%`);
 setKpi('kpi-critical',`${num(k.critical_count)}건`,'크리티컬 작업');
 setKpi('kpi-vo-pending',`${num(k.vo_pending_count)}건`,`경고 ${num(k.vo_alerts_count)}건`);
 setKpi('kpi-risk-exposure',fmtKRW(k.risk_exposure),
  `${k.risk_tier||'-'} · 리스크 ${num(k.risk_count)}건`);
 const trades=(state.bomSummary&&state.bomSummary.by_trade||[]).slice(0,8);
 $('overview-trade-bars').innerHTML=trades.length?trades.map(t=>
  `<div class="bar-row"><span class="bar-label">${esc(t.trade||'미지정')}</span>
   <span class="bar-track"><span class="bar-fill" style="display:block;width:${Math.min(100,Math.max(0,num(t.share_pct)))}%"></span></span>
   <span class="bar-amount">${fmtKRW(t.amount)} · ${fmtPct(t.share_pct)}</span></div>`).join('')
  :'<p class="empty">없음</p>';
 const rows=[['발주처',p.client],['현장',p.site],['유형',p.kind],
  ['기간',`${fmtDate(p.start_date)} ~ ${fmtDate(k.schedule_finish_date)}`],
  ['부가세율',fmtPct(num(p.vat_rate)*100)],['일반관리비율',fmtPct(num(p.overhead_rate)*100)],
  ['이윤율',fmtPct(num(p.profit_rate)*100)],['예비비율',fmtPct(num(p.contingency_rate)*100)]];
 $('overview-meta').innerHTML=rows.map(r=>
  `<div class="row row-between"><span class="muted">${esc(r[0])}</span><span>${esc(r[1]||'-')}</span></div>`).join('');
 const pending=state.vos.filter(v=>['submitted','deferred'].includes(v.status));
 $('overview-vo-list').innerHTML=pending.length?pending.map(v=>
  `<div class="list-row" data-vo-id="${v.id}"><span class="main">${esc(v.vo_no)} ${esc(v.title)}</span>
   <span class="side">${fmtKRW(v.subtotal)} ${badge(v.status,'badge-warn')}</span></div>`).join('')
  :'<p class="muted">승인 대기 VO 없음</p>';
 const risks=state.risks.filter(r=>r.status!=='closed')
  .sort((a,b)=>num(b.exposure)-num(a.exposure)).slice(0,5);
 $('overview-risk-list').innerHTML=risks.length?risks.map(r=>
  `<div class="list-row"><span class="main">${esc(r.name)}</span>
   <span class="side">${badge(r.tier||r.risk_level||'-',tierCls(r.tier))} ${fmtKRW(r.exposure)}</span></div>`).join('')
  :'<p class="muted">없음</p>';}
function tierCls(t){return {LOW:'badge-muted',MEDIUM:'badge-info',HIGH:'badge-warn',CRITICAL:'badge-danger'}[t]||'badge-muted';}

/* 2) BOM */
const calcLabel={area:'면적',length:'길이',volume:'체적',count:'개수',manual:'수동'};
function fillSelect(id,values,allLabel){const sel=$(id);if(!sel)return;
 const cur=sel.value;sel.innerHTML=`<option value="">${esc(allLabel)}</option>`+
  values.map(v=>`<option value="${esc(v)}">${esc(v)}</option>`).join('');
 if(values.includes(cur))sel.value=cur;}
function renderBom(){
 const trades=[...new Set(state.bom.map(i=>i.trade).filter(Boolean))].sort();
 const zones=[...new Set(state.bom.map(i=>i.zone).filter(Boolean))].sort();
 fillSelect('bom-filter-trade',trades,'전체 공종');
 fillSelect('bom-filter-zone',zones,'전체 구역');
 fillSelect('sim-trade',trades,'전체 공종');
 applyBomFilter();
 const s=state.bomSummary||{},vat=Math.round(num(s.total_amount)*num(state.project&&state.project.vat_rate));
 $('bom-summary').innerHTML=
  `<div class="row row-between"><span>BOM 합계</span><strong>${fmtKRW(s.total_amount)}</strong></div>
   <div class="row row-between"><span>추정 부가세</span><span>${fmtKRW(vat)}</span></div>
   <div class="row row-between"><span>추정 총액</span><strong>${fmtKRW(num(s.total_amount)+vat)}</strong></div>`;
 $('bom-trade-summary').innerHTML=(s.by_trade||[]).map(t=>
  `<span class="badge badge-info">${esc(t.trade||'미지정')} · ${fmtKRW(t.amount)} · ${fmtPct(t.share_pct)}</span>`).join(' ')
  ||'<span class="muted">없음</span>';}
function filteredBom(){const q=$('bom-search').value.trim().toLowerCase();
 const tr=$('bom-filter-trade').value,zn=$('bom-filter-zone').value;
 return state.bom.filter(i=>(!tr||i.trade===tr)&&(!zn||i.zone===zn)&&
  (!q||[i.code,i.name,i.spec,i.note].join(' ').toLowerCase().includes(q)));}
function applyBomFilter(){const items=filteredBom();
 $('bom-tbody').innerHTML=items.map(i=>`<tr data-id="${i.id}">
  <td>${esc(i.code)}</td><td>${esc(i.zone)}</td><td>${esc(i.trade)}</td>
  <td>${esc(i.name)}</td><td>${esc(i.spec)}</td><td>${esc(i.unit)}</td>
  <td>${esc(calcLabel[i.calc_type]||i.calc_type)}</td>
  <td class="num">${fmtNum(i.order_qty)}</td>
  <td class="num">${fmtPct(num(i.waste_rate)*100)}</td>
  <td class="num">${fmtKRW(i.unit_price)}</td><td class="num">${fmtKRW(i.amount)}</td>
  <td>${esc(i.note)}</td></tr>`).join('')
  ||'<tr><td colspan="12" class="muted">항목 없음</td></tr>';
 if(items.length!==state.bom.length){
  const el=$('bom-summary');if(el&&!el.dataset.filterNote){}
  showFilterNote(items.length);}}
function showFilterNote(n){const el=$('bom-trade-summary');
 if(el)el.insertAdjacentHTML('beforeend',
  ` <span class="muted">전체 ${state.bom.length}건 중 ${n}건 표시</span>`);}
function bomCalc(type,l,w,h,count,manual,waste,unit,price){
 let net=0;const c=num(count);
 if(type==='area')net=num(l)*num(w)/1e6*c;
 else if(type==='length')net=num(l)/1000*c;
 else if(type==='volume')net=num(l)*num(w)*num(h)/1e9*c;
 else if(type==='count')net=c;else net=num(manual);
 let order=net*(1+num(waste));
 order=['개','EA','ea','개소','set','식','대','인'].includes(unit)?
  Math.ceil(order):Math.ceil(order*1000)/1000;
 return{net,order,amount:Math.round(order*num(price))};}
function updateBomPreview(){const r=bomCalc($('f-calc-type').value,
  $('f-length').value,$('f-width').value,$('f-height').value,$('f-count').value,
  state.editingBomId?(state.bom.find(i=>i.id===state.editingBomId)||{}).manual_qty:0,
  num($('f-waste').value)/100,$('f-unit').value.trim(),$('f-unit-price').value);
 $('bom-drawer-preview').textContent=
  `산출량 ${fmtNum(r.net)} · 발주량 ${fmtNum(r.order)} · 금액 ${fmtKRW(r.amount)}`;}
function openBomDrawer(item){state.editingBomId=item?item.id:null;lastFocus=document.activeElement;
 $('f-zone').value=item?item.zone||'':'';$('f-trade').value=item?item.trade||'':'';
 $('f-code').value=item?item.code||'':'';$('f-name').value=item?item.name||'':'';
 $('f-spec').value=item?item.spec||'':'';$('f-unit').value=item?item.unit||'':'';
 $('f-calc-type').value=item?item.calc_type||'area':'area';
 $('f-length').value=item?num(item.length_mm):0;$('f-width').value=item?num(item.width_mm):0;
 $('f-height').value=item?num(item.height_mm):0;$('f-count').value=item?num(item.count):1;
 $('f-waste').value=item?num(item.waste_rate)*100:5;
 $('f-unit-price').value=item?num(item.unit_price):0;$('f-note').value=item?item.note||'':'';
 $('btn-delete-bom').hidden=!item;
 $('drawer').hidden=false;$('drawer-backdrop').hidden=false;
 updateBomPreview();$('f-zone').focus();}
function closeBomDrawer(){$('drawer').hidden=true;$('drawer-backdrop').hidden=true;
 if(lastFocus&&lastFocus.focus)lastFocus.focus();}
async function saveBom(){const payload={zone:$('f-zone').value.trim(),
  trade:$('f-trade').value.trim(),code:$('f-code').value.trim(),
  name:$('f-name').value.trim(),spec:$('f-spec').value.trim(),
  unit:$('f-unit').value.trim(),calc_type:$('f-calc-type').value,
  length_mm:num($('f-length').value),width_mm:num($('f-width').value),
  height_mm:num($('f-height').value),count:num($('f-count').value),manual_qty:0,
  waste_rate:num($('f-waste').value)/100,unit_price:num($('f-unit-price').value),
  note:$('f-note').value.trim()};
 if(payload.calc_type==='manual'&&state.editingBomId){
  const old=state.bom.find(i=>i.id===state.editingBomId);
  if(old)payload.manual_qty=num(old.manual_qty);}
 if(state.editingBomId)await put('/api/bom/'+state.editingBomId,payload);
 else await post(`/api/projects/${state.projectId}/bom`,payload);
 closeBomDrawer();await refreshAfterMutation();showToast('저장했습니다');}

/* 3) Unit prices */
function upRow(u,lib){return `<div class="up-row${state.selectedUpId===u.id&&!lib?' selected':''}"
 data-id="${u.id}"${lib?' data-library="1"':''}>
 <span class="up-name">${esc(u.code)} ${esc(u.name)}</span>
 <span class="up-price">${fmtKRW(u.unit_price)}</span>
 <span class="up-meta">${esc(u.trade)} · ${esc(u.unit)}</span><span></span></div>`;}
function renderUnitPrice(){
 $('unitprice-list').innerHTML=
  (state.unitPrices.map(u=>upRow(u,false)).join('')||'<p class="muted">항목 없음</p>')+
  (state.upLibrary.length?'<h3>공용 라이브러리</h3>'+
   state.upLibrary.map(u=>upRow(u,true)).join(''):'');
 const sel=state.unitPrices.find(u=>u.id===state.selectedUpId)||
  state.upLibrary.find(u=>u.id===state.selectedUpId);
 if(!sel){$('unitprice-detail').innerHTML='<p class="muted">항목을 선택하세요.</p>';return;}
 const cats={labor:'노무',material:'재료',equipment:'장비',expense:'경비'};
 let html=[['재료비',sel.material_cost],['노무비',sel.labor_cost],
  ['장비비',sel.equipment_cost],['경비',sel.expense_cost],
  ['직접공사비',sel.direct_cost],['일반관리비',sel.overhead_cost],
  ['이윤',sel.profit_cost],['단가',sel.unit_price]].map(r=>
  `<div class="row row-between"><span class="muted">${r[0]}</span><span>${fmtKRW(r[1])}</span></div>`).join('');
 Object.keys(cats).forEach(c=>{const lines=(sel.breakdown&&sel.breakdown[c])||[];
  if(lines.length)html+=`<h3>${cats[c]}</h3><div class="table-scroll"><table>
   <thead><tr><th>이름</th><th>단위</th><th class="num">수량</th><th class="num">단가</th><th class="num">금액</th></tr></thead>
   <tbody>${lines.map(l=>`<tr><td>${esc(l.name)}</td><td>${esc(l.unit)}</td>
   <td class="num">${fmtNum(l.qty)}</td><td class="num">${fmtKRW(l.unit_price)}</td>
   <td class="num">${fmtKRW(l.amount??num(l.qty)*num(l.unit_price))}</td></tr>`).join('')}</tbody></table></div>`;});
 $('unitprice-detail').innerHTML=html;}
function resetUpForm(){state.editingUpId=null;state.selectedUpId=null;
 ['u-code','u-name','u-trade','u-unit'].forEach(id=>$(id).value='');
 ['u-material','u-labor','u-equipment','u-expense'].forEach(id=>$(id).value=0);
 $('u-overhead').value=6;$('u-profit').value=5;
 $('u-breakdown').value='{"labor":[],"material":[],"equipment":[],"expense":[]}';
 $('u-breakdown-error').textContent='';$('u-preview').textContent='';renderUnitPrice();}
function loadUp(u,lib){state.selectedUpId=u.id;state.editingUpId=lib?null:u.id;
 $('u-code').value=u.code||'';$('u-name').value=u.name||'';
 $('u-trade').value=u.trade||'';$('u-unit').value=u.unit||'';
 $('u-material').value=num(u.material_cost);$('u-labor').value=num(u.labor_cost);
 $('u-equipment').value=num(u.equipment_cost);$('u-expense').value=num(u.expense_cost);
 $('u-overhead').value=num(u.overhead_rate)*100;$('u-profit').value=num(u.profit_rate)*100;
 $('u-breakdown').value=JSON.stringify(u.breakdown||{labor:[],material:[],equipment:[],expense:[]});
 renderUnitPrice();previewUp();}
function upPayload(){let breakdown;
 try{breakdown=JSON.parse($('u-breakdown').value||'{}');}
 catch(e){$('u-breakdown-error').textContent='JSON 형식 오류: '+e.message;throw e;}
 $('u-breakdown-error').textContent='';
 return{code:$('u-code').value.trim(),name:$('u-name').value.trim(),
  trade:$('u-trade').value.trim(),unit:$('u-unit').value.trim(),
  material_cost:num($('u-material').value),labor_cost:num($('u-labor').value),
  equipment_cost:num($('u-equipment').value),expense_cost:num($('u-expense').value),
  overhead_rate:num($('u-overhead').value)/100,profit_rate:num($('u-profit').value)/100,
  breakdown,note:''};}
let upTimer=null;
function previewUp(){clearTimeout(upTimer);upTimer=setTimeout(async()=>{
 let payload;try{payload=upPayload();}catch(e){$('u-preview').textContent='';return;}
 try{const r=await post('/api/unit-prices/preview',payload);
  $('u-preview').textContent=`직접공사비 ${fmtKRW(r.direct_cost)} · 일반관리비 ${fmtKRW(r.overhead_cost)} · 이윤 ${fmtKRW(r.profit_cost)} · 단가 ${fmtKRW(r.unit_price)}`;}
 catch(e){$('u-preview').textContent=e.message;}},300);}

/* 4) Schedule */
function renderSchedule(){const s=state.schedule||{tasks:[],deps:[],warnings:[]};
 $('schedule-warnings').innerHTML=(s.warnings||[]).length?
  s.warnings.map(w=>`<div class="alert ${s.has_cycle?'alert-high':'alert-warn'}">${esc(w.message||w.code||w)}</div>`).join('')
  :'<p class="muted">경고 없음</p>';
 renderGantt(s);
 $('schedule-tbody').innerHTML=(s.tasks||[]).map(t=>`<tr data-task-id="${t.id}">
  <td>${esc(t.code)}</td><td>${esc(t.name)}</td><td class="num">${num(t.duration_days)}</td>
  <td class="num">${fmtNum(t.es)}</td><td class="num">${fmtNum(t.ef)}</td>
  <td class="num">${fmtNum(t.ls)}</td><td class="num">${fmtNum(t.lf)}</td>
  <td class="num">${fmtNum(t.total_float)}</td><td class="num">${fmtNum(t.free_float)}</td>
  <td>${t.is_critical?'●':'–'}</td><td class="num">${num(t.progress_pct)}%</td>
  <td>${esc(t.assignee)} <button class="btn btn-sm btn-edit-task" type="button">수정</button>
  <button class="btn btn-sm btn-danger btn-del-task" type="button">삭제</button></td></tr>`).join('')
  ||'<tr><td colspan="12" class="muted">작업 없음</td></tr>';
 $('dep-list').innerHTML=(s.deps||[]).map(d=>`<li class="dep-row" data-dep-id="${d.id}">
  <span>${esc(d.pred_code)} → ${esc(d.succ_code)} · ${esc(d.dep_type)}${d.lag_days?(d.lag_days>0?` +${d.lag_days}일`:` ${d.lag_days}일`):''}</span>
  <button class="btn btn-sm btn-danger btn-del-dep" type="button">삭제</button></li>`).join('')
  ||'<li class="muted">의존성 없음</li>';}
function renderGantt(s){const D=Math.max(1,num(s.duration_days));
 const unit=s.timeline_unit||'day';
 const step=unit==='week'?7:unit==='4week'?28:1;
 const cols=Math.max(1,Math.ceil(D/step));
 let scale='';for(let i=0;i<cols;i++){const day=i*step+1;
  const label=unit==='day'?(D>45&&(day-1)%5!==0?'':day+'일'):day+'일';
  scale+=`<span>${esc(label)}</span>`;}
 let todayHtml='';const p=state.project;
 if(p&&p.start_date&&s.finish_date){const start=new Date(p.start_date+'T00:00:00');
  const now=new Date();now.setHours(0,0,0,0);
  const off=(now-start)/86400000;
  if(off>=0&&off<=D)todayHtml=`<span class="gantt-today" style="left:${off/D*100}%"></span>`;}
 const rows=(s.tasks||[]).map(t=>{
  const left=num(t.es)/D*100,width=Math.max(num(t.duration_days)/D*100,1.2);
  const float=num(t.total_float)>0?
   `<span class="gantt-float" style="left:${num(t.ef)/D*100}%;width:${num(t.total_float)/D*100}%"></span>`:'';
  return `<div class="gantt-row" data-code="${esc(t.code)}">
   <div class="gantt-label">${esc(t.code)} ${esc(t.name)}</div>
   <div class="gantt-track">${todayHtml}${float}
   <span class="gantt-bar${t.is_critical?' is-critical':''}" style="left:${left}%;width:${width}%">
   <span class="gantt-progress" style="width:${Math.min(100,num(t.progress_pct))}%"></span>
   <span class="gantt-bar-label">${esc(t.name)} ${num(t.progress_pct)}%</span></span></div></div>`;}).join('');
 $('gantt').innerHTML=`<div class="gantt-scroll">
  <div class="gantt-header"><div class="gantt-label">작업</div>
  <div class="gantt-track gantt-scale">${scale}</div></div>${rows||'<p class="muted">작업 없음</p>'}</div>`;}
function openTaskForm(t){state.editingTaskId=t?t.id:null;
 $('t-code').value=t?t.code||'':'';$('t-name').value=t?t.name||'':'';
 $('t-trade').value=t?t.trade||'':'';$('t-duration').value=t?num(t.duration_days):1;
 $('t-progress').value=t?num(t.progress_pct):0;$('t-status').value=t?t.status||'planned':'planned';
 $('t-assignee').value=t?t.assignee||'':'';$('t-note').value=t?t.note||'':'';
 $('task-form-wrap').hidden=false;$('t-code').focus();}
function openDepForm(){const codes=(state.schedule&&state.schedule.tasks||[]).map(t=>t.code);
 const opts=codes.map(c=>`<option value="${esc(c)}">${esc(c)}</option>`).join('');
 $('d-pred').innerHTML=opts;$('d-succ').innerHTML=opts;
 $('d-type').value='FS';$('d-lag').value=0;$('dep-form-wrap').hidden=false;}

/* 5) VO / risks */
const voBadge={approved:'badge-ok',submitted:'badge-warn',deferred:'badge-warn',
 rejected:'badge-danger',draft:'badge-muted'};
function renderVo(){const s=state.voSummary||{};
 const delta=s.delta_pct;
 $('vo-summary').innerHTML=
  [['기준 계약',fmtKRW(s.baseline_supply)],['승인 누적',fmtKRW(s.approved_subtotal)],
   ['변경 후 계약',fmtKRW(s.revised_supply)],
   ['증감률',delta===null||delta===undefined?'-':fmtPct(delta)]]
  .map(m=>`<div class="vo-metric"><div class="kpi-label">${m[0]}</div>
   <div class="kpi-value">${esc(m[1])}</div></div>`).join('')+
  `<div class="vo-metric"><div class="kpi-label">계약 대비 ${delta??'-'}% / 10%</div>
   <div class="gauge${num(delta)>10?' is-over':''}">
   <div class="gauge-fill" style="width:${Math.min(100,Math.abs(num(delta))/10*100)}%"></div></div></div>`;
 $('vo-alerts').innerHTML=(s.alerts||[]).map(a=>
  `<div class="alert alert-${esc(a.level||'info')}">${esc(a.message||'')}</div>`).join('');
 $('vo-list').innerHTML=state.vos.map(v=>{
  const items=(v.items||[]).map(i=>`<li>${esc({add:'추가',delete:'삭제',modify:'변경'}[i.kind]||i.kind)}
   ${esc(i.name)} ${fmtNum(i.qty)}×${fmtKRW(i.unit_price)} = ${fmtKRW(i.amount)}</li>`).join('');
  const decide=!['approved','rejected'].includes(v.status)?
   `<button class="btn btn-sm btn-primary btn-decide" data-decision="approved" type="button">승인</button>
    <button class="btn btn-sm btn-danger btn-decide" data-decision="rejected" type="button">거절</button>
    ${v.status==='submitted'?'<button class="btn btn-sm btn-decide" data-decision="deferred" type="button">보류</button>':''}`:'';
  return `<article class="vo-item" data-vo-id="${v.id}">
   <div class="vo-item-head"><span class="vo-item-title">${esc(v.vo_no)} ${esc(v.title)}</span>
   ${badge(v.status,voBadge[v.status])}</div>
   <div class="vo-item-meta">${esc(v.reason)} · 요청자 ${esc(v.requested_by||'-')} ·
   제출 ${fmtDate(v.submitted_date)} · 결정 ${fmtDate(v.decided_date)} ·
   공기 영향 ${num(v.schedule_impact_days)}일</div>
   <div class="row">직접 증감 ${fmtKRW(v.direct_delta)} · 일반관리비 ${fmtKRW(v.overhead_cost)} ·
   이윤 ${fmtKRW(v.profit_cost)} · 공급가액 ${fmtKRW(v.subtotal)} ·
   부가세 ${fmtKRW(v.vat)} · 합계 <strong>${fmtKRW(v.total_amount)}</strong></div>
   ${items?`<ul>${items}</ul>`:''}
   <div class="vo-item-actions">${decide}
   <button class="btn btn-sm btn-edit-vo" type="button">수정</button>
   <button class="btn btn-sm btn-danger btn-del-vo" type="button">삭제</button></div></article>`;}).join('')
  ||'<p class="muted">변경계약 없음</p>';
 $('risk-tbody').innerHTML=state.risks.map(r=>`<tr data-risk-id="${r.id}">
  <td>${esc(r.name)}</td><td>${esc(r.category)}</td><td>${esc(r.vo_no||'-')}</td>
  <td class="num">${fmtPct(num(r.probability)*100)}</td>
  <td class="num">${fmtKRW(r.cost_impact)}</td>
  <td class="num">${num(r.schedule_impact_days)}</td>
  <td class="num">${fmtKRW(r.exposure)}</td>
  <td>${badge(r.tier||r.risk_level||'-',tierCls(r.tier))}</td>
  <td>${esc(r.owner)} <span class="muted">${esc(r.status)}</span>
  <button class="btn btn-sm btn-edit-risk" type="button">수정</button>
  <button class="btn btn-sm btn-danger btn-del-risk" type="button">삭제</button></td></tr>`).join('')
  ||'<tr><td colspan="9" class="muted">리스크 없음</td></tr>';
 renderReport();}
function renderReport(){const rep=state.report||{},mc=rep.monte_carlo||{};
 const cost=mc.cost||{},days=mc.days||{},rec=mc.contingency_recommendation||{};
 $('mc-result').innerHTML=[['P50',fmtKRW(cost.p50)],['P80',fmtKRW(cost.p80)],
  ['P90',fmtKRW(cost.p90)],['평균',fmtKRW(cost.mean)],
  ['P80 지연',num(days.p80)+'일'],['우발비 권장',fmtKRW(rec.cost_p80)]]
  .map(m=>`<div class="vo-metric"><div class="kpi-label">${m[0]}</div>
   <div class="kpi-value">${esc(m[1])}</div></div>`).join('');
 const hist=cost.histogram||[],max=Math.max(1,...hist.map(h=>num(h.count)));
 $('mc-histogram').innerHTML=hist.map(h=>`<div class="hist-col">
  <div class="hist-bar" style="height:${num(h.count)/max*100}%"></div>
  <div class="hist-label">${esc(compactKRW(h.x0))}</div></div>`).join('')
  ||'<p class="muted">분석 결과 없음</p>';
 const recCls=r=>({'승인 권장':'badge-ok','조건부 승인':'badge-info',
  '보류·검토':'badge-warn','반대·재협의':'badge-danger'}[r]||'badge-muted');
 $('decision-matrix').innerHTML=(rep.vo_decisions||[]).length?
  `<div class="table-scroll"><table><thead><tr><th>VO</th><th class="num">원가</th>
   <th class="num">일정</th><th class="num">리스크</th><th class="num">긴급도</th>
   <th class="num">가중점수</th><th>권고</th></tr></thead><tbody>
   ${rep.vo_decisions.map(d=>`<tr><td>${esc(d.vo_no)} ${esc(d.title)}</td>
   <td class="num">${fmtNum(d.criteria&&d.criteria.cost)}</td>
   <td class="num">${fmtNum(d.criteria&&d.criteria.schedule)}</td>
   <td class="num">${fmtNum(d.criteria&&d.criteria.risk)}</td>
   <td class="num">${fmtNum(d.criteria&&d.criteria.urgency)}</td>
   <td class="num">${fmtNum(d.weighted_score)}</td>
   <td>${badge(d.recommendation,recCls(d.recommendation))}</td></tr>`).join('')}
   </tbody></table></div>`:'<p class="muted">결정 대상 없음</p>';}
function voItemsAmount(items){return items.reduce((sum,i)=>{
 const amt=num(i.qty)*num(i.unit_price);
 if(i.kind==='add')return sum+amt;
 if(i.kind==='delete')return sum-amt;
 return sum+amt-num(i.baseline_qty)*num(i.baseline_unit_price);},0);}
function updateVoPreview(){let items;
 try{items=JSON.parse($('v-items').value||'[]');}
 catch(e){$('v-preview').textContent='JSON 형식 오류';return;}
 const direct=voItemsAmount(Array.isArray(items)?items:[]);
 const p=state.project||{},oh=Math.round(direct*num(p.overhead_rate));
 const profit=Math.round((direct+oh)*num(p.profit_rate));
 const supply=direct+oh+profit,vat=Math.round(supply*num(p.vat_rate));
 $('v-preview').textContent=`직접 증감 ${fmtKRW(direct)} · 공급가액 ${fmtKRW(supply)} · 총액 ${fmtKRW(supply+vat)}`;}
function openVoForm(v){state.editingVoId=v?v.id:null;
 $('v-no').value=v?v.vo_no||'':'';$('v-title').value=v?v.title||'':'';
 $('v-reason').value=v?v.reason||'':'';$('v-requested-by').value=v?v.requested_by||'':'';
 $('v-status').value=v?v.status||'submitted':'submitted';
 $('v-schedule-impact').value=v?num(v.schedule_impact_days):0;
 $('v-submitted-date').value=v?v.submitted_date||'':'';
 $('v-decided-date').value=v?v.decided_date||'':'';
 $('v-items').value=JSON.stringify(v?v.items||[]:[],null,2);
 $('vo-form-wrap').hidden=false;updateVoPreview();}
function openRiskForm(r){state.editingRiskId=r?r.id:null;
 $('r-name').value=r?r.name||'':'';$('r-category').value=r?r.category||'cost':'cost';
 $('r-vo').value=r?r.vo_no||'':'';$('r-probability').value=r?num(r.probability):0;
 $('r-cost-impact').value=r?num(r.cost_impact):0;
 $('r-schedule-impact').value=r?num(r.schedule_impact_days):0;
 $('r-owner').value=r?r.owner||'':'';$('r-status').value=r?r.status||'open':'open';
 $('r-mitigation').value=r?r.mitigation||'':'';
 $('risk-form-wrap').hidden=false;$('r-name').focus();}

/* 6) Exports */
function ensureDatalist(id,inputId,values){let dl=$(id);
 if(!dl){dl=document.createElement('datalist');dl.id=id;document.body.appendChild(dl);}
 dl.innerHTML=values.map(v=>`<option value="${esc(v)}"></option>`).join('');
 $(inputId).setAttribute('list',id);}
function updatePoPreview(){const trade=$('p-trade').value.trim();
 const items=state.bom.filter(i=>!trade||i.trade===trade);
 $('po-form-preview').textContent=
  `대상 ${items.length}건 · 합계 ${fmtKRW(items.reduce((s,i)=>s+num(i.amount),0))}`;}
function renderExports(){
 ensureDatalist('vendor-datalist','p-vendor',state.vendors.map(v=>v.name).filter(Boolean));
 ensureDatalist('trade-datalist','p-trade',
  [...new Set(state.bom.map(i=>i.trade).filter(Boolean))].sort());
 updatePoPreview();
 $('po-suggestions').innerHTML=state.suggestions.map((s,i)=>
  `<div class="po-item"><span class="main">${esc(s.vendor||'벤더 미지정')} · ${esc(s.trade||'전체')} · ${num(s.item_count)}건</span>
   <span class="side">${fmtKRW(s.subtotal)}
   <button class="btn btn-sm btn-use-suggestion" data-index="${i}" type="button">사용</button></span></div>`).join('')
  ||'<p class="muted">제안 없음</p>';
 $('po-warnings').innerHTML=state.warnings.map(w=>
  `<div class="alert alert-${w.level==='high'?'high':'warn'}">${esc(w.message)}</div>`).join('');
 $('po-tbody').innerHTML=state.pos.map(po=>`<tr data-po-id="${po.id}">
  <td>${esc(po.po_no)}</td><td>${esc(po.vendor)}</td><td>${esc(po.trade||'')}</td>
  <td class="num">${fmtKRW(po.total)}</td><td>${fmtDate(po.due_date)}</td>
  <td>${badge(po.status,po.status==='issued'||po.status==='received'?'badge-ok':
    po.status==='cancelled'?'badge-danger':'badge-muted')}</td>
  <td>${fmtDate(po.issue_date)}</td>
  <td>${po.status==='draft'?`<button class="btn btn-sm btn-issue-po" data-id="${po.id}" type="button">발행</button>`:''}
  <a class="btn btn-sm" href="/api/projects/${state.projectId}/export?type=purchase_order&format=html&po_id=${po.id}" target="_blank" rel="noopener">발주서</a>
  <button class="btn btn-sm btn-danger btn-del-po" data-id="${po.id}" type="button">삭제</button></td></tr>`).join('')
  ||'<tr><td colspan="8" class="muted">발주서 없음</td></tr>';
 const links=[['내역서 HTML','estimate','html'],['BOM CSV','bom','csv'],
  ['BOM XLSX','bom','xlsx'],['일위대가표 HTML','unit_price','html'],
  ['공정표 HTML','schedule','html'],['변경계약 CSV','change_orders','csv'],
  ['변경계약 HTML','change_orders','html'],['리스크 리포트 HTML','risk_report','html'],
  ['통합 XLSX','workbook','xlsx'],['전체 JSON','json','json']];
 $('export-links').innerHTML=links.map(l=>
  `<a class="btn btn-sm" href="/api/projects/${state.projectId}/export?type=${encodeURIComponent(l[1])}&format=${encodeURIComponent(l[2])}">${esc(l[0])}</a>`).join('');}

/* 7) Data */
function renderData(){
 $('sample-cards').innerHTML=state.samples.map(s=>{const c=s.counts||{};
  return `<article class="sample-card"><h3>${esc(s.name)}</h3>
   <p>${esc(s.description)}</p>
   <p class="muted">BOM ${num(c.bom_items)}건 · 일위대가 ${num(c.unit_prices)}건 · 공정 ${num(c.schedule_tasks)}건</p>
   <button class="btn btn-primary btn-load-sample" data-sample="${esc(s.key)}" type="button">불러오기</button></article>`;}).join('')
  ||'<p class="muted">샘플 없음</p>';
 $('audit-list').innerHTML=state.audit.map(a=>`<div class="audit-row">
  <span>${esc(a.ts||'')}</span><span>${esc(a.action||'')}</span>
  <span>${esc(a.entity||'')} ${esc(a.entity_id??'')} ${esc(typeof a.detail==='string'?a.detail:JSON.stringify(a.detail||''))}</span></div>`).join('')
  ||'<p class="muted">기록 없음</p>';}
async function loadSample(key){const r=await post('/api/samples/'+encodeURIComponent(key)+'/load',{});
 await loadProjects();await selectProject(r.project_id);
 state.tab='overview';renderTab();showToast('샘플을 불러왔습니다');}

/* Events */
function on(id,ev,fn){const el=$(id);if(el)el.addEventListener(ev,fn);}
function bind(){
 on('theme-toggle','click',()=>{state.theme=state.theme==='dark'?'light':'dark';
  try{localStorage.setItem('siteledger.theme',state.theme);}catch(e){}
  applyTheme();});
 on('project-select','change',e=>selectProject(Number(e.target.value)).catch(fail));
 $('nav-tabs').addEventListener('click',e=>{
  const b=e.target.closest('button[data-tab]');if(b)setTab(b.dataset.tab);});
 on('btn-confirm-ok','click',()=>closeConfirm(true));
 on('btn-confirm-cancel','click',()=>closeConfirm(false));
 $('overview-vo-list').addEventListener('click',()=>setTab('vo'));
 $('overview-risk-list').addEventListener('click',()=>setTab('vo'));
 /* BOM */
 ['bom-search','bom-filter-trade','bom-filter-zone'].forEach(id=>{
  on(id,'input',applyBomFilter);on(id,'change',applyBomFilter);});
 $('bom-tbody').addEventListener('click',e=>{const tr=e.target.closest('tr[data-id]');
  if(tr)openBomDrawer(state.bom.find(i=>i.id===Number(tr.dataset.id)));});
 on('btn-bom-add','click',()=>openBomDrawer(null));
 on('btn-close-drawer','click',closeBomDrawer);
 on('drawer-backdrop','click',closeBomDrawer);
 ['f-calc-type','f-length','f-width','f-height','f-count','f-waste','f-unit','f-unit-price']
  .forEach(id=>{on(id,'input',updateBomPreview);on(id,'change',updateBomPreview);});
 on('btn-save-bom','click',()=>saveBom().catch(fail));
 on('btn-delete-bom','click',async()=>{if(!state.editingBomId)return;
  if(!await confirmDialog('이 항목을 삭제할까요?'))return;
  try{await del('/api/bom/'+state.editingBomId);closeBomDrawer();
   await refreshAfterMutation();showToast('삭제했습니다');}catch(e){fail(e);}});
 on('btn-bom-recalc','click',async()=>{try{
  const r=await post(`/api/projects/${state.projectId}/bom/recalc`,{});
  await refreshAfterMutation();showToast(`재계산 완료 (${num(r.updated)}건 갱신)`);}catch(e){fail(e);}});
 on('btn-bom-export-csv','click',()=>{const a=document.createElement('a');
  a.href=`/api/projects/${state.projectId}/export?type=bom&format=csv`;
  document.body.appendChild(a);a.click();a.remove();});
 on('btn-bom-simulate','click',async()=>{try{
  const r=await post(`/api/projects/${state.projectId}/bom/simulate`,
   {extra_waste:num($('sim-extra-waste').value)/100,
    multiplier:num($('sim-multiplier').value),
    trade:$('sim-trade').value||null});
  $('bom-sim-result').textContent=
   `현재 합계 ${fmtKRW(r.current_total)} · 시뮬레이션 합계 ${fmtKRW(r.simulated_total)} · 증감 ${fmtKRW(r.delta)} (${fmtPct(r.delta_pct)})`;
 }catch(e){fail(e);}});
 /* Unit price */
 $('unitprice-list').addEventListener('click',e=>{
  const row=e.target.closest('.up-row');if(!row)return;
  const lib=row.dataset.library==='1';
  const u=(lib?state.upLibrary:state.unitPrices).find(x=>x.id===Number(row.dataset.id));
  if(u)loadUp(u,lib);});
 on('btn-up-add','click',resetUpForm);on('btn-up-reset','click',resetUpForm);
 ['u-code','u-name','u-trade','u-unit','u-material','u-labor','u-equipment',
  'u-expense','u-overhead','u-profit','u-breakdown'].forEach(id=>on(id,'input',previewUp));
 on('btn-up-save','click',async()=>{try{const payload=upPayload();
  if(state.editingUpId)await put('/api/unit-prices/'+state.editingUpId,payload);
  else await post(`/api/projects/${state.projectId}/unit-prices`,payload);
  await refreshAfterMutation();showToast('저장했습니다');}catch(e){fail(e);}});
 /* Schedule */
 on('btn-task-add','click',()=>openTaskForm(null));
 on('btn-task-cancel','click',()=>{$('task-form-wrap').hidden=true;});
 on('btn-dep-add','click',openDepForm);
 on('btn-dep-cancel','click',()=>{$('dep-form-wrap').hidden=true;});
 on('btn-task-save','click',async()=>{try{
  const payload={code:$('t-code').value.trim(),name:$('t-name').value.trim(),
   trade:$('t-trade').value.trim(),duration_days:num($('t-duration').value),
   progress_pct:num($('t-progress').value),status:$('t-status').value,
   assignee:$('t-assignee').value.trim(),crew_size:1,note:$('t-note').value.trim()};
  if(state.editingTaskId)await put('/api/schedule/tasks/'+state.editingTaskId,payload);
  else await post(`/api/projects/${state.projectId}/schedule/tasks`,payload);
  $('task-form-wrap').hidden=true;await refreshAfterMutation();
  showToast('저장했습니다');}catch(e){fail(e);}});
 on('btn-dep-save','click',async()=>{try{
  await post(`/api/projects/${state.projectId}/schedule/deps`,
   {pred_code:$('d-pred').value,succ_code:$('d-succ').value,
    dep_type:$('d-type').value,lag_days:num($('d-lag').value)});
  $('dep-form-wrap').hidden=true;await refreshAfterMutation();
  showToast('저장했습니다');}catch(e){fail(e);}});
 $('schedule-tbody').addEventListener('click',async e=>{
  const tr=e.target.closest('tr[data-task-id]');if(!tr)return;
  const t=(state.schedule.tasks||[]).find(x=>x.id===Number(tr.dataset.taskId));
  if(e.target.closest('.btn-edit-task'))openTaskForm(t);
  else if(e.target.closest('.btn-del-task')){
   if(!await confirmDialog('이 작업을 삭제할까요?'))return;
   try{await del('/api/schedule/tasks/'+tr.dataset.taskId);
    await refreshAfterMutation();showToast('삭제했습니다');}catch(err){fail(err);}}});
 $('dep-list').addEventListener('click',async e=>{
  const li=e.target.closest('[data-dep-id]');
  if(!li||!e.target.closest('.btn-del-dep'))return;
  if(!await confirmDialog('이 의존성을 삭제할까요?'))return;
  try{await del('/api/schedule/deps/'+li.dataset.depId);
   await refreshAfterMutation();showToast('삭제했습니다');}catch(err){fail(err);}});
 /* VO */
 on('btn-vo-add','click',()=>openVoForm(null));
 on('btn-vo-cancel','click',()=>{$('vo-form-wrap').hidden=true;});
 on('v-items','input',updateVoPreview);
 on('btn-vo-save','click',async()=>{let items;
  try{items=JSON.parse($('v-items').value||'[]');}
  catch(e){showToast('변경 항목 JSON 형식 오류','error');return;}
  try{const payload={vo_no:$('v-no').value.trim()||undefined,
    title:$('v-title').value.trim(),reason:$('v-reason').value.trim(),
    requested_by:$('v-requested-by').value.trim(),status:$('v-status').value,
    schedule_impact_days:num($('v-schedule-impact').value),
    submitted_date:$('v-submitted-date').value||null,
    decided_date:$('v-decided-date').value||null,items,note:''};
   if(state.editingVoId)await put('/api/change-orders/'+state.editingVoId,payload);
   else await post(`/api/projects/${state.projectId}/change-orders`,payload);
   $('vo-form-wrap').hidden=true;await refreshAfterMutation();
   showToast('저장했습니다');}catch(e){fail(e);}});
 $('vo-list').addEventListener('click',async e=>{
  const item=e.target.closest('[data-vo-id]');if(!item)return;
  const id=Number(item.dataset.voId);
  const v=state.vos.find(x=>x.id===id);
  const decideBtn=e.target.closest('.btn-decide');
  try{
   if(decideBtn){const decision=decideBtn.dataset.decision;
    if(decision!=='deferred'&&!await confirmDialog(
      decision==='approved'?'이 VO를 승인할까요?':'이 VO를 거절할까요?'))return;
    await post(`/api/change-orders/${id}/decide`,{decision});
    await refreshAfterMutation();showToast('결정을 반영했습니다');}
   else if(e.target.closest('.btn-edit-vo'))openVoForm(v);
   else if(e.target.closest('.btn-del-vo')){
    if(!await confirmDialog('이 VO를 삭제할까요?'))return;
    await del('/api/change-orders/'+id);await refreshAfterMutation();
    showToast('삭제했습니다');}
  }catch(err){fail(err);}});
 /* Risk */
 on('btn-risk-add','click',()=>openRiskForm(null));
 on('btn-risk-cancel','click',()=>{$('risk-form-wrap').hidden=true;});
 on('btn-risk-save','click',async()=>{try{
  let prob=num($('r-probability').value);if(prob>1)prob=prob/100;
  const payload={name:$('r-name').value.trim(),category:$('r-category').value,
   vo_no:$('r-vo').value.trim()||null,probability:prob,
   cost_impact:num($('r-cost-impact').value),
   schedule_impact_days:num($('r-schedule-impact').value),
   owner:$('r-owner').value.trim(),status:$('r-status').value,
   mitigation:$('r-mitigation').value.trim(),note:''};
  if(state.editingRiskId)await put('/api/risks/'+state.editingRiskId,payload);
  else await post(`/api/projects/${state.projectId}/risks`,payload);
  $('risk-form-wrap').hidden=true;await refreshAfterMutation();
  showToast('저장했습니다');}catch(e){fail(e);}});
 $('risk-tbody').addEventListener('click',async e=>{
  const tr=e.target.closest('tr[data-risk-id]');if(!tr)return;
  const r=state.risks.find(x=>x.id===Number(tr.dataset.riskId));
  if(e.target.closest('.btn-edit-risk'))openRiskForm(r);
  else if(e.target.closest('.btn-del-risk')){
   if(!await confirmDialog('이 리스크를 삭제할까요?'))return;
   try{await del('/api/risks/'+tr.dataset.riskId);
    await refreshAfterMutation();showToast('삭제했습니다');}catch(err){fail(err);}}});
 on('btn-risk-report-refresh','click',async()=>{try{
  state.report=await api(`/api/projects/${state.projectId}/risk-report`);
  renderVo();showToast('분석을 새로고침했습니다');}catch(e){fail(e);}});
 /* Exports */
 ['p-vendor','p-trade'].forEach(id=>on(id,'input',updatePoPreview));
 on('btn-po-create','click',async()=>{
  const vendor=$('p-vendor').value.trim(),due=$('p-due').value;
  if(!vendor||!due){showToast('벤더와 납기일을 입력하세요','error');return;}
  try{await post(`/api/projects/${state.projectId}/purchase-orders`,
   {vendor,due_date:due,trade:$('p-trade').value.trim()||null,
    note:$('p-note').value.trim()});
   await refreshAfterMutation();showToast('발주서를 생성했습니다');}catch(e){fail(e);}});
 $('po-suggestions').addEventListener('click',e=>{
  const b=e.target.closest('.btn-use-suggestion');if(!b)return;
  const s=state.suggestions[Number(b.dataset.index)];if(!s)return;
  $('p-vendor').value=s.vendor||'';$('p-trade').value=s.trade||'';updatePoPreview();});
 async function issuePo(id){await post('/api/purchase-orders/'+id+'/issue',{});
  await refreshAfterMutation();showToast('발행했습니다');}
 on('btn-po-issue','click',async()=>{const po=state.pos.find(p=>p.status==='draft');
  if(!po){showToast('발행할 발주서가 없습니다','error');return;}
  try{await issuePo(po.id);}catch(e){fail(e);}});
 $('po-tbody').addEventListener('click',async e=>{
  const issue=e.target.closest('.btn-issue-po');
  const delBtn=e.target.closest('.btn-del-po');
  try{if(issue)await issuePo(issue.dataset.id);
   else if(delBtn){if(!await confirmDialog('이 발주서를 삭제할까요?'))return;
    await del('/api/purchase-orders/'+delBtn.dataset.id);
    await refreshAfterMutation();showToast('삭제했습니다');}}
  catch(err){fail(err);}});
 /* Data */
 $('sample-cards').addEventListener('click',e=>{
  const b=e.target.closest('.btn-load-sample');
  if(b)loadSample(b.dataset.sample).catch(fail);});
 on('btn-empty-load-sample','click',async()=>{try{
  if(!state.samples.length){const d=await api('/api/samples');state.samples=d.samples||[];}
  const first=state.samples.find(s=>s.key==='cafe_interior')||state.samples[0];
  if(first)await loadSample(first.key);}catch(e){fail(e);}});
 on('import-file','change',async e=>{const f=e.target.files[0];if(!f)return;
  const buf=await f.arrayBuffer();let text;
  try{text=new TextDecoder('utf-8',{fatal:true}).decode(buf);}
  catch(err){text=new TextDecoder('euc-kr').decode(buf);}
  $('import-text').value=text;});
 on('btn-import','click',async()=>{try{
  const r=await post(`/api/projects/${state.projectId}/import`,
   {kind:$('import-kind').value,format:'csv',content:$('import-text').value});
  const errs=(r.errors||[]).map(x=>
   `<tr><td>${esc(x.row)}</td><td>${esc(x.field||'')}</td><td>${esc(x.message||'')}</td></tr>`).join('');
  $('import-result').innerHTML=
   `<p>성공 ${num(r.inserted)}건 · 건너뜀 ${num(r.skipped)}건 · 오류 ${(r.errors||[]).length}건</p>`+
   (errs?`<div class="table-scroll"><table><thead><tr><th>행</th><th>필드</th><th>메시지</th></tr></thead><tbody>${errs}</tbody></table></div>`:'');
  await refreshAfterMutation();showToast('가져오기를 완료했습니다');}catch(e){fail(e);}});
 on('btn-backup','click',async()=>{try{
  const data=await api(`/api/projects/${state.projectId}/backup`);
  const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);
  a.download=`siteledger-${state.project?state.project.code:'project'}-backup.json`;
  document.body.appendChild(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);}catch(e){fail(e);}});
 on('import-backup-file','change',async e=>{const f=e.target.files[0];
  if(f)state.backupText=await f.text();});
 on('btn-import-backup','click',async()=>{let payload;
  try{payload=JSON.parse(state.backupText);}
  catch(e){showToast('백업 JSON 형식 오류','error');return;}
  if(!await confirmDialog('백업을 가져와 새 프로젝트를 만들까요?'))return;
  try{const r=await post('/api/projects/import-backup',{payload});
   await loadProjects();await selectProject(r.project_id);
   showToast('백업을 가져왔습니다');}catch(e){fail(e);}});
 document.addEventListener('keydown',e=>{if(e.key!=='Escape')return;
  if(!$('confirm-modal').hidden)closeConfirm(false);
  else if(!$('drawer').hidden)closeBomDrawer();
  ['task-form-wrap','dep-form-wrap','vo-form-wrap','risk-form-wrap']
   .forEach(id=>{const el=$(id);if(el)el.hidden=true;});});
}
async function init(){
 try{state.theme=localStorage.getItem('siteledger.theme')||'dark';}catch(e){}
 if(!['dark','light'].includes(state.theme))state.theme='dark';
 applyTheme();bind();
 try{const d=await api('/api/samples');state.samples=d.samples||[];}catch(e){}
 try{await loadProjects();
  if(state.projects.length)await selectProject(state.projects[0].id);
  else{$('view').hidden=true;$('empty-state').hidden=false;updateHeader();}
 }catch(e){fail(e);$('view').hidden=true;$('empty-state').hidden=false;}
}
if(document.readyState==='loading')
 document.addEventListener('DOMContentLoaded',init);
else init();
})();
