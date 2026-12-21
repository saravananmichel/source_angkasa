// Management analytics over exactly the application records the authenticated API returned.
// No network requests, stored applicant data, third-party libraries or authority changes.
(() => {
  'use strict';
  const palette=['#0b80b6','#0d9a85','#e7a33e','#8797ab','#d26270','#8469b9'];
  const workflows=['Approved','Pending approval','Draft','Rejected','Pending review'];
  const colors={'Approved':'#0d9a85','Pending approval':'#e7a33e','Draft':'#4c91c1','Rejected':'#d26270','Pending review':'#8469b9'};
  const labels={
    'Management overview':['Gambaran pengurusan','மேலாண்மை கண்ணோட்டம்','管理总览'],
    'Membership Operations Centre':['Pusat Operasi Keahlian','உறுப்பினர் செயல்பாட்டு மையம்','会员运营中心'],
    'Application trends, cooperative reach and financial profile':['Trend permohonan, capaian koperasi dan profil kewangan','விண்ணப்பப் போக்குகள், கூட்டுறவு பரவல் மற்றும் நிதி நிலை','申请趋势、合作社覆盖及财务概况'],
    'Visible applications':['Permohonan yang boleh dilihat','காணக்கூடிய விண்ணப்பங்கள்','可见申请'],
    'Showing':['Memaparkan','காட்டப்படுகிறது','显示'],
    'of':['daripada','இல்','共'],
    'Filter by':['Tapis mengikut','வடிகட்டு','筛选'],
    'Date range':['Julat tarikh','தேதி வரம்பு','日期范围'],
    'All dates':['Semua tarikh','அனைத்து தேதிகள்','全部日期'],
    'Last 30 days':['30 hari terakhir','கடந்த 30 நாட்கள்','最近30天'],
    'Last 90 days':['90 hari terakhir','கடந்த 90 நாட்கள்','最近90天'],
    'Last 180 days':['180 hari terakhir','கடந்த 180 நாட்கள்','最近180天'],
    'Reset filters':['Set semula penapis','வடிகட்டிகளை மீட்டமை','重置筛选'],
    'Members represented':['Anggota diwakili','பிரதிநிதித்துவ உறுப்பினர்கள்','涉及社员人数'],
    'Declared member shares':['Syer anggota diisytiharkan','அறிவிக்கப்பட்ட உறுப்பினர் பங்குகள்','申报社员股金'],
    'Declared assets':['Aset diisytiharkan','அறிவிக்கப்பட்ட சொத்துகள்','申报资产'],
    'Application pipeline':['Aliran permohonan','விண்ணப்ப நிலைகள்','申请流程'],
    'By current workflow status':['Mengikut status aliran kerja semasa','தற்போதைய செயல்முறை நிலைப்படி','按当前流程状态'],
    'Application momentum':['Trend permohonan','விண்ணப்பப் போக்கு','申请趋势'],
    'Recent months by record date':['Bulan terkini mengikut tarikh rekod','பதிவு தேதிப்படி சமீபத்திய மாதங்கள்','按记录日期统计近期月份'],
    'Geographic reach':['Capaian geografi','புவியியல் பரவல்','地区覆盖'],
    'Top states / zones by application count':['Negeri / zon teratas mengikut jumlah permohonan','விண்ணப்ப எண்ணிக்கையில் முன்னணி மாநிலங்கள் / மண்டலங்கள்','按申请量排名的州／区域'],
    'All states / zones':['Semua negeri / zon','அனைத்து மாநிலங்கள் / மண்டலங்கள்','全部州／区域'],
    'Top 7 states / zones':['7 negeri / zon teratas','முன்னணி 7 மாநிலங்கள் / மண்டலங்கள்','前7个州／区域'],
    'Cooperative portfolio':['Portfolio koperasi','கூட்டுறவு வகைகள்','合作社组合'],
    'Category and approval mix':['Campuran kategori dan kelulusan','வகை மற்றும் ஒப்புதல் கலவை','类别及审批构成'],
    'Sector footprint':['Taburan sektor','துறை பரவல்','行业分布'],
    'Multiple sectors may be selected per application':['Pelbagai sektor boleh dipilih bagi setiap permohonan','ஒரு விண்ணப்பத்தில் பல துறைகள் தேர்ந்தெடுக்கலாம்','每份申请可选择多个行业'],
    'Channel performance':['Prestasi saluran','சேனல் செயல்திறன்','渠道表现'],
    'Online vs OCR · current approval status':['Dalam talian lwn OCR · status kelulusan semasa','ஆன்லைன் மற்றும் OCR · தற்போதைய ஒப்புதல் நிலை','线上与OCR · 当前审批状态'],
    'Currently approved':['Diluluskan sekarang','தற்போது ஒப்புதல் பெற்றவை','当前已批准'],
    'Other statuses':['Status lain','பிற நிலைகள்','其他状态'],
    'Approval share':['Bahagian kelulusan','ஒப்புதல் விகிதம்','批准占比'],
    'No matching applications':['Tiada permohonan sepadan','பொருந்தும் விண்ணப்பங்கள் இல்லை','没有匹配的申请'],
    'Not specified':['Tidak dinyatakan','குறிப்பிடப்படவில்லை','未指定'],
    'Scope: accessible application records (up to 500). Member and financial totals cover the selected applications, not audited balances.':['Skop: rekod permohonan yang boleh diakses (sehingga 500). Jumlah anggota dan kewangan meliputi permohonan terpilih, bukan baki teraudit.','வரம்பு: அணுகக்கூடிய விண்ணப்பப் பதிவுகள் (500 வரை). உறுப்பினர் மற்றும் நிதி மொத்தங்கள் தேர்ந்தெடுத்த விண்ணப்பங்களுக்கானவை; தணிக்கை செய்யப்பட்ட இருப்பு அல்ல.','范围：可访问的申请记录（最多500条）。人数及财务合计仅涵盖所选申请，并非经审计余额。'],
    'Synthetic demo records are included':['Rekod demo sintetik disertakan','செயற்கை மாதிரி பதிவுகள் உள்ளடங்கும்','包含模拟演示记录'],
    'Source':['Sumber','மூலம்','来源'],
    'Sector':['Sektor','துறை','行业'],
    'Category':['Kategori','வகை','类别'],
    'Status':['Status','நிலை','状态'],
    'State / Zone':['Negeri / Zon','மாநிலம் / மண்டலம்','州／区域'],
    'Applications':['Permohonan','விண்ணப்பங்கள்','申请'],
    'Recent applications':['Permohonan terkini','சமீபத்திய விண்ணப்பங்கள்','近期申请'],
    'View all':['Lihat semua','அனைத்தையும் காண்க','查看全部'],
    'Other':['Lain-lain','பிற','其他'],
  };
  const locale=()=>({en:'en-MY',ms:'ms-MY',ta:'ta-MY',zh:'zh-CN'}[globalThis.AngkasaI18n?.lang]||'en-MY');
  const t=s=>labels[s]?.[['ms','ta','zh'].indexOf(globalThis.AngkasaI18n?.lang)]??globalThis.AngkasaI18n?.t(s)??s;
  const e=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const l=s=>e(t(s));
  const n=v=>Number.isFinite(Number(v))&&Number(v)>0?Number(v):0;
  const fmt=v=>Math.round(v).toLocaleString(locale());
  const rm=v=>'RM '+new Intl.NumberFormat(locale(),{notation:'compact',maximumFractionDigits:1}).format(v);
  const percent=(a,b)=>b?Math.round(100*a/b):0;
  const filters={period:'all',state:'',workflow:'',source:'',category:'',sector:''};
  let stateLimit=7;
  const reset=()=>{Object.assign(filters,{period:'all',state:'',workflow:'',source:'',category:'',sector:''});stateLimit=7;};
  const val=(r,k)=>r[k]||'Not specified';
  const filterRows=(rows,f=filters,now=new Date())=>{
    const cutoff=new Date(now);cutoff.setHours(0,0,0,0);
    if(f.period!=='all')cutoff.setDate(cutoff.getDate()-Number(f.period)+1);
    return rows.filter(r=>(f.period==='all'||(r.date&&/^\d{4}-\d{2}-\d{2}$/.test(r.date)&&new Date(r.date+'T00:00:00')>=cutoff&&new Date(r.date+'T00:00:00')<=now))&&
      ['state','workflow','source','category'].every(k=>!f[k]||val(r,k)===f[k])&&
      (!f.sector||(Array.isArray(r.sectors)?r.sectors:[]).includes(f.sector)));
  };
  const count=(rows,key)=>{const m=new Map();for(const r of rows){const vals=key==='sector'?[...new Set(Array.isArray(r.sectors)?r.sectors:[])]:[val(r,key)];for(const v of vals)m.set(v,(m.get(v)||0)+1);}return [...m].sort((a,b)=>b[1]-a[1]||String(a[0]).localeCompare(String(b[0])));};
  const monthSeries=(rows,now=new Date(),period='all')=>{
    // Last six calendar months normally, or a shorter period when selected.
    const months=period==='30'?2:period==='90'?4:6;
    const series=Array.from({length:months},(_,i)=>{const d=new Date(now.getFullYear(),now.getMonth()-(months-1-i),1);return {key:d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0'),label:d.toLocaleDateString(locale(),{month:'short'}),total:0,approved:0};});
    for(const r of rows){const m=series.find(x=>x.key===String(r.date||'').slice(0,7));if(m){m.total++;if(r.workflow==='Approved')m.approved++;}}
    return series;
  };
  const selection=(k,v)=>' data-dash-key="'+e(k)+'" data-dash-value="'+e(v)+'" aria-pressed="'+(filters[k]===v)+'"';
  const select=(key,title,arr)=>'<label class="dash-filter"><span>'+l(title)+'</span><select data-dash-filter="'+key+'"><option value="">'+l('All')+'</option>'+arr.map(x=>'<option value="'+e(x)+'"'+(filters[key]===x?' selected':'')+'>'+l(x)+'</option>').join('')+'</select></label>';
  const empty=()=>'<div class="dash-empty">'+l('No matching applications')+'</div>';
  const panel=(title,subtitle,content,extra='')=>'<section class="card dash-panel"><div class="dash-panel-head"><div><h2>'+l(title)+'</h2><p>'+l(subtitle)+'</p></div>'+extra+'</div>'+content+'</section>';
  const metric=(ico,label,value,detail,accent)=>'<div class="card dash-kpi"><span class="dash-kpi-icon" style="--accent:'+accent+'">'+ico+'</span><div><div class="dash-kpi-label">'+l(label)+'</div><strong title="'+e(detail||value)+'">'+e(value)+'</strong></div></div>';
  const legend=(key,x,c,number,share)=>'<button type="button" class="dash-legend"'+selection(key,x)+' title="'+l(x)+' · '+fmt(number)+'"><i style="background:'+c+'"></i><span>'+l(x)+'</span><b>'+fmt(number)+'</b>'+(share===undefined?'':'<small>'+share+'%</small>')+'</button>';
  function donut(rows){
    if(!rows.length)return empty();
    const map=new Map(count(rows,'workflow')), items=[...workflows,...[...map.keys()].filter(x=>!workflows.includes(x))].map(x=>[x,map.get(x)||0]).filter(x=>x[1]);
    let pos=0;const slices=items.map(([x,v],i)=>{const next=pos+100*v/rows.length;const seg=(colors[x]||palette[i%palette.length])+' '+pos+'% '+next+'%';pos=next;return seg;});
    const approved=map.get('Approved')||0;
    return '<div class="dash-donut-layout"><div class="dash-donut" role="img" aria-label="'+e(items.map(([k,v])=>t(k)+': '+v).join(', '))+'" style="background:conic-gradient('+slices.join(',')+')"><div><b>'+percent(approved,rows.length)+'%</b><small>'+l('Approval share')+'</small></div></div><div class="dash-legends">'+items.map(([x,v],i)=>legend('workflow',x,colors[x]||palette[i%palette.length],v,percent(v,rows.length))).join('')+'</div></div>';
  }
  function trend(rows){
    const data=monthSeries(rows,new Date(),filters.period), peak=Math.max(1,...data.map(x=>x.total));
    if(!rows.length)return empty();
    // Different columns for total cases and their currently approved subset, on a shared scale.
    return '<div class="dash-trend-key"><span><i style="background:#0b80b6"></i>'+l('Applications')+'</span><span><i style="background:#0d9a85"></i>'+l('Currently approved')+'</span></div><div class="dash-monthly"><div class="dash-yaxis"><span>'+fmt(peak)+'</span><span>'+fmt(Math.round(peak/2))+'</span><span>0</span></div><div class="dash-months">'+data.map(x=>'<div class="dash-month"><div class="dash-month-bars" title="'+e(x.label)+' · '+l('Applications')+': '+fmt(x.total)+' · '+l('Currently approved')+': '+fmt(x.approved)+'"><div style="height:'+(100*x.total/peak)+'%" class="dash-month-total">'+(x.total?'<b>'+fmt(x.total)+'</b>':'')+'</div><div style="height:'+(100*x.approved/peak)+'%" class="dash-month-approved"></div></div><small>'+e(x.label)+'</small></div>').join('')+'</div></div>';
  }
  function rank(rows,key,limit,color){
    const data=count(rows,key).slice(0,limit);if(!data.length)return empty();const max=data[0][1];
    return '<div class="dash-rank'+(key==='sector'?' dash-sector':'')+'">'+data.map(([x,v],i)=>'<button class="dash-rank-item"'+selection(key,x)+' title="'+l(x)+': '+fmt(v)+'"><span class="dash-rank-label"><span>'+l(x)+'</span><b>'+fmt(v)+'</b></span><span class="dash-track"><i style="width:'+100*v/max+'%;background:'+(color||palette[i%palette.length])+'"></i></span></button>').join('')+'</div>';
  }
  function category(rows){
    const all=count(rows,'category');if(!all.length)return empty();const max=Math.max(...all.map(x=>x[1]),1);
    return '<div class="dash-stacks">'+all.map(([x,v])=>{const group=rows.filter(r=>val(r,'category')===x), distribution=new Map(count(group,'workflow'));return '<button class="dash-stack-item"'+selection('category',x)+' title="'+l(x)+' · '+fmt(v)+' · '+[...distribution].map(([k,y])=>t(k)+': '+y).map(e).join('; ')+'"><span class="dash-rank-label"><span>'+l(x)+'</span><b>'+fmt(v)+'</b></span><span class="dash-stack-track">'+[...distribution].map(([k,y])=>'<i style="width:'+100*y/max+'%;background:'+(colors[k]||'#8797ab')+'"></i>').join('')+'</span></button>';}).join('')+'</div><div class="dash-trend-key dash-wrap">'+workflows.filter(x=>rows.some(r=>r.workflow===x)).map(x=>'<span><i style="background:'+colors[x]+'"></i>'+l(x)+'</span>').join('')+'</div>';
  }
  function channels(rows){
    const all=count(rows,'source');if(!all.length)return empty();const max=Math.max(...all.map(x=>x[1]),1);
    return '<div class="dash-channel-layout">'+all.map(([x,v])=>{const ok=rows.filter(r=>val(r,'source')===x&&r.workflow==='Approved').length;return '<button class="dash-channel"'+selection('source',x)+' title="'+l(x)+': '+fmt(v)+' · '+l('Currently approved')+': '+fmt(ok)+'"><div class="dash-channel-total"><b>'+fmt(v)+'</b><span>'+percent(v,rows.length)+'%</span></div><div class="dash-channel-chart"><div style="height:'+100*v/max+'%"><i style="height:'+100*(v-ok)/v+'%;background:#c1ddee"></i><i style="height:'+100*ok/v+'%;background:#0d9a85"></i></div></div><b>'+l(x)+'</b><small>'+percent(ok,v)+'% '+l('Currently approved')+'</small></button>';}).join('')+'</div><div class="dash-trend-key dash-wrap"><span><i style="background:#0d9a85"></i>'+l('Currently approved')+'</span><span><i style="background:#c1ddee"></i>'+l('Other statuses')+'</span></div>';
  }
  function render(records, helpers){
    const rows=filterRows(records), approved=rows.filter(r=>r.workflow==='Approved').length,pending=rows.filter(r=>r.workflow==='Pending approval').length, mem=rows.reduce((a,r)=>a+n(r.mm)+n(r.mf),0),shares=rows.reduce((a,r)=>a+n(r.shares),0),assets=rows.reduce((a,r)=>a+n(r.assets),0);
    const options=k=>count(records,k).map(([x])=>x).sort((a,b)=>String(a).localeCompare(String(b)));
    const range=['all','30','90','180'].map((key,i)=>'<option value="'+key+'"'+(filters.period===key?' selected':'')+'>'+l(['All dates','Last 30 days','Last 90 days','Last 180 days'][i])+'</option>').join('');
    const synthetic=rows.some(r=>r.synthetic||String(r.name||'').startsWith('[DEMO]'));
    const recent=[...rows].sort((a,b)=>String(b.updatedAt||b.date||'').localeCompare(String(a.updatedAt||a.date||''))).slice(0,5);
    return '<div class="dash"><div class="hero dash-hero"><div><div class="dash-eyebrow">'+l('Management overview')+'</div><h1>'+l('Membership Operations Centre')+'</h1><div class="sub">'+l('Application trends, cooperative reach and financial profile')+'</div></div><div class="actions">'+helpers.btn('＋ New Application','start',true)+'</div></div>'+
    '<section class="card dash-toolbar"><div class="dash-toolbar-head"><strong>'+l('Filter by')+'</strong><span>'+l('Showing')+' <b>'+fmt(rows.length)+'</b> '+l('of')+' '+fmt(records.length)+' '+l('Visible applications')+'</span><button type="button" data-dash-reset class="compact">'+l('Reset filters')+'</button></div><div class="dash-filters"><label class="dash-filter"><span>'+l('Date range')+'</span><select data-dash-filter="period">'+range+'</select></label>'+select('state','State / Zone',options('state'))+select('workflow','Status',options('workflow'))+select('source','Source',options('source'))+select('category','Category',options('category'))+select('sector','Sector',options('sector'))+'</div></section>'+
    '<div class="dash-kpis">'+metric('▤','Applications',fmt(rows.length),'','#0878b4')+metric('✓','Approved members',fmt(approved),'','#0d9a85')+metric('◷','Pending approval',fmt(pending),'','#c88a26')+metric('♟','Members represented',fmt(mem),'','#6f64b6')+metric('RM','Declared member shares',rm(shares),'RM '+fmt(shares),'#0b80b6')+metric('RM','Declared assets',rm(assets),'RM '+fmt(assets),'#0d9a85')+'</div>'+
    '<div class="dash-chart-grid">'+panel('Application pipeline','By current workflow status',donut(rows))+panel('Application momentum','Recent months by record date',trend(rows))+panel('Geographic reach','Top states / zones by application count',rank(rows,'state',stateLimit,'#0b80b6'),'<select class="dash-rank-select" data-dash-limit aria-label="'+l('State / Zone')+'"><option value="7"'+(stateLimit===7?' selected':'')+'>'+l('Top 7 states / zones')+'</option><option value="100"'+(stateLimit===100?' selected':'')+'>'+l('All states / zones')+'</option></select>')+panel('Cooperative portfolio','Category and approval mix',category(rows))+panel('Sector footprint','Multiple sectors may be selected per application',rank(rows,'sector',8,'#0d9a85'))+panel('Channel performance','Online vs OCR · current approval status',channels(rows))+'</div>'+
    '<p class="dash-scope">'+l('Scope: accessible application records (up to 500). Member and financial totals cover the selected applications, not audited balances.')+(synthetic?' · '+l('Synthetic demo records are included'):'')+'</p><section class="card"><div class="panel-title"><h2>'+l('Recent applications')+'</h2>'+helpers.btn('View all','applications')+'</div>'+helpers.rowTable(recent)+'</section></div>';
  }
  function onChange(el,rerender){if(el?.dataset?.dashFilter){const key=el.dataset.dashFilter;if(Object.hasOwn(filters,key)){filters[key]=el.value;rerender();return true;}}if(el?.hasAttribute?.('data-dash-limit')){stateLimit=el.value==='100'?100:7;rerender();return true;}return false;}
  function onClick(el,rerender){const b=el?.closest?.('[data-dash-key],[data-dash-reset]');if(!b)return false;if(b.hasAttribute('data-dash-reset'))reset();else{const k=b.dataset.dashKey;if(Object.hasOwn(filters,k))filters[k]=filters[k]===b.dataset.dashValue?'':b.dataset.dashValue;}rerender();return true;}
  globalThis.AngkasaDashboard={render,filterRows,count,monthSeries,filters,reset,onClick,onChange};
})();
