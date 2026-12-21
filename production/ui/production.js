// Loaded after the existing frontend, only in the production container.
// Original demonstration files remain untouched on the deployment branch.
(() => {
  let token=null, actor=null, config=null, locked=true, intake=null, extracting=false;
  const host=document.createElement('div');
  host.id='production-auth';
  host.style.cssText='position:fixed;inset:0;background:#f2f6fa;display:grid;place-items:center;z-index:1000;padding:20px';
  const safe=s=>esc(s);
  const selector=()=>'<label class="language-picker" style="display:inline-flex;align-items:center;gap:6px;white-space:nowrap"><span>'+L('Language')+'</span><select data-angkasa-language aria-label="'+L('Language')+'" style="max-width:138px;padding:6px;border:1px solid #b4c9da;border-radius:6px;background:#fff;color:#0a3154">'+globalThis.AngkasaI18n.options()+'</select></label>';
  function localizeShell(){
    document.documentElement.lang=globalThis.AngkasaI18n.lang==='zh'?'zh-Hans':globalThis.AngkasaI18n.lang;
    document.querySelectorAll('.nav[data-page]').forEach(b=>{
      const symbol=b.querySelector('.symbol');
      b.replaceChildren(...(symbol?[symbol]:[]),document.createTextNode(tr(names[b.dataset.page])));
    });
    const heads=document.querySelectorAll('.navhead');
    if(heads[0])heads[0].textContent=tr('WORKSPACE');if(heads[1])heads[1].textContent=tr('ADMINISTRATION');
    const breadcrumb=document.querySelector('.breadcrumb');
    if(breadcrumb?.firstChild)breadcrumb.firstChild.textContent=tr('Membership Management')+' / ';
    if(document.querySelector('#crumb'))document.querySelector('#crumb').textContent=tr(names[page]);
    const mode=document.querySelector('.demo');if(mode)mode.textContent=tr('AUTHENTICATED WORKSPACE');
    document.querySelector('.sidebar .bottom').textContent='ANGKASA · '+tr('Membership Services');
    if(document.querySelector('#dev-language'))document.querySelector('#dev-language').innerHTML=selector();
    if(document.querySelector('#dev-signout'))document.querySelector('#dev-signout').textContent=tr('Sign out');
  }

  const normalRender=render;
  const localRecords=()=>{records=[];form=blank();editing=null;tab=0;intake=null;extracting=false};
  localRecords();
  const fail=e=>toast(e?.message||'Request failed');
  async function request(path,options={}){
    if(!token)throw Error('Sign in first.');
    const response=await fetch('/api'+path,{...options,cache:'no-store',headers:{'Content-Type':'application/json','X-Angkasa-Session':'Bearer '+token,...options.headers}});
    if(response.status===401){logout('Your session has expired. Sign in again.');throw Error('Session expired.')}
    if(!response.ok){
      const body=await response.json().catch(()=>({}));
      throw Error(body.error||(response.status===403?'Not authorised for this operation.':'Request failed ('+response.status+')'));
    }
    return response.json();
  }
  function syncMaster(k,data){
    const mapped=data[k]?.map(x=>x.label);
    return Array.isArray(mapped)?mapped:[];
  }
  async function refresh(){
    const [result,me,lookups]=await Promise.all([request('/applications'),request('/me'),request('/lookups')]);
    actor=me;
    records=result;
    for(const [key,target] of [['sector',sectors],['function',functions],['activity',activities],['target_group',groups],['category',categories],['cluster',clusters],['state_zone',states],['designation',roles]]){
      target.splice(0,target.length,...syncMaster(key,lookups));
    }
  }
  function makeLogin(message=''){
    locked=true;host.style.display='grid';
    host.innerHTML='<section class="card" style="width:min(440px,100%);padding:28px"><div style="display:flex;justify-content:flex-end;margin-bottom:12px">'+selector()+'</div><div class="brand" style="color:#0a3154;padding:0 0 18px"><img src="logo.webp" alt="ANGKASA logo" style="border:1px solid #dce6ef"><div><b>ANGKASA</b><small style="color:#65778b">Membership 360</small></div></div><h1>' + L("Officer sign in") + '</h1><p class="sub">' + L("Sign in using your authorised ANGKASA account.") + '</p><form id="production-login"><div class="field"><label for="p-email">' + L("Email address") + '</label><input id="p-email" type="email" autocomplete="username" required></div><div class="field" style="margin-top:15px"><label for="p-password">' + L("Password") + '</label><input id="p-password" type="password" autocomplete="current-password" required></div><p id="p-error" role="alert" class="sub" style="color:#a92b48">'+L(message)+'</p><button class="primary" style="width:100%" type="submit">' + L("Sign in") + '</button></form><div class="notice warn">' + L("Restricted production workspace. Do not use real applicant data until the security and data handling controls have been accepted.") + '</div></section>';
    host.querySelector('form').onsubmit=async e=>{
      e.preventDefault();
      const error=host.querySelector('#p-error'),button=e.currentTarget.querySelector('button');
      const email=host.querySelector('#p-email').value,password=host.querySelector('#p-password').value;
      button.disabled=true;error.textContent=tr('Signing in...');
      try{
        if(!config) config=await fetch('/api/config',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('Server configuration unavailable.');return r.json()});
        const response=await fetch('https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key='+encodeURIComponent(config.firebaseWebApiKey),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email,password,returnSecureToken:true})});
        if(!response.ok)throw Error('Sign-in failed. Check credentials or contact your administrator.');
        token=(await response.json()).idToken;
        await refresh();
        host.querySelector('#p-password').value='';
        locked=false;host.style.display='none';go('dashboard');
      }catch(ex){token=null;error.textContent=tr(ex.message||'Sign-in failed.')}
      finally{button.disabled=false}
    };
  }
  function logout(msg='Signed out.'){
    globalThis.AngkasaDashboard?.reset();
    token=null;actor=null;localRecords();normalRender();closeModal();makeLogin(msg);
  }
  document.body.appendChild(host);
  const demo=document.querySelector('.demo');demo.textContent='AUTHENTICATED WORKSPACE';
  document.querySelector('.sidebar .bottom').textContent='ANGKASA · Membership Services';
  const langHolder=document.createElement('span');langHolder.id='dev-language';document.querySelector('.user').prepend(langHolder);
  const signout=document.createElement('button');signout.id='dev-signout';signout.className='compact';signout.textContent=tr('Sign out');signout.onclick=()=>logout();document.querySelector('.user').appendChild(signout);
  localizeShell();
  const originalGo=go;go=p=>{
    if(locked)return;
    if(p==='ocr'&&!['officer','admin'].includes(actor?.role)){toast('Officer privileges required.');return;}
    if(p==='new'&&!editing&&!['officer','admin'].includes(actor?.role)){toast('Officer privileges required.');return;}
    originalGo(p);
  };
  const ocrLabels={"name": "Full Name of Cooperative *", "short": "Short Name", "reg": "SKM Registration No. *", "regdate": "SKM Registration Date *", "status": "Status", "category": "Cooperative Category", "cluster": "Cooperative Cluster (Kluster)", "basicCount": "Basic Member Cooperatives", "mediumCount": "Medium Member Cooperatives", "mm": "Male Members", "mf": "Female Members", "bm": "ALK – Men", "bf": "ALK – Women", "em": "Employees – Men", "ef": "Employees – Women", "address": "Registered Address", "postcode": "Postal Code", "city": "City", "state": "State / Zone", "district": "District (Daerah)", "email": "Cooperative Email", "manager": "Cooperative Management Name", "phone": "Cooperative Telephone", "mobile": "Mobile Phone", "mailaddress": "Correspondence Address", "mailpostcode": "Postal Code", "mailcity": "City", "mailstate": "State / Zone", "shares": "Total Member Shares (RM) *", "assets": "Total Assets (RM)", "entryfees": "Total Entry Fees (RM) *", "cooperativeType": "Cooperative Type", "paymentMethod": "Payment Method", "paymentReference": "Payment Reference", "paymentAmount": "Payment Amount (RM)", "paymentDate": "Payment Date", "signer": "Authorised Representative", "signerRole": "Designation", "signDate": "Date", "activities": "Related Activities", "groups": "Target Group", "functions": "Function", "sectors": "Sector"};
  function renderIntake(){
    main.innerHTML=title('Document AI / OCR','Extract handwriting from the aligned ANGKASA three-page PDF')+
      '<div class="grid2"><section class="card"><h2>' + L("Source document") + '</h2><div class="upload"><b>' + L("Upload scanned application") + '</b><p class="sub">' + L("Three-page blue-ink ANGKASA 2023 PDF · maximum 12 MB") + '</p><input id="prod-pdf" type="file" accept="application/pdf" '+(extracting?'disabled':'')+'><p><button id="prod-run" class="primary" '+(extracting?'disabled':'')+'>' +L(extracting?'Extracting…':'Run actual OCR')+'</button></p></div><div class="notice warn">' + L("The original PDF is processed temporarily, not retained as attachment evidence. Review all fields before saving. Use only approved test data in this development environment.") + '</div></section>'+
      '<section class="card"><h2>' + L("Extraction review") + '</h2>'+(intake?'<p class="sub">'+L('Review flags')+': '+intake.reviewFlags.length+' · '+L('evidence regions')+': '+Object.keys(intake.evidence||{}).length+'</p>'+
        '<div class="notice warn">' + L("The parser uses fixed coordinates and blue ink. Missing or uncertain values require manual correction.") + '</div>'+
        '<div class="tablewrap"><table><thead><tr><th>' + L("Field") + '</th><th>' + L("Suggested value") + '</th></tr></thead><tbody>'+
        Object.entries(intake.fields).filter(([k,v])=>!["board","documents"].includes(k)&&v!==null&&v!=="").map(([k,v])=>'<tr><td>'+L(ocrLabels[k]||k)+'</td><td>'+safe(Array.isArray(v)?v.join(", "):v)+'</td></tr>').join("")+
        '</tbody></table></div><p class="sub">'+intake.fields.board.length+' '+L('committee rows extracted.')+'</p><details><summary>' + L("Review flags") + '</summary><ul>'+
        intake.reviewFlags.map(flag=>'<li>'+safe(flag)+'</li>').join("")+'</ul></details><button id="prod-review" class="primary">' + L("Review in membership form") + '</button>':
        '<div class="empty">' +L(extracting?'OCR is processing. This can take several minutes.':'Upload a PDF to populate extraction suggestions.')+'</div>')+'</section></div>';
    document.querySelector('#prod-run').onclick=async()=>{
      const pdf=document.querySelector('#prod-pdf').files[0];
      if(!pdf||pdf.type!=='application/pdf'||pdf.size>12*1024*1024){toast('Select a PDF of up to 12 MB.');return}
      const session=token;
      extracting=true;intake=null;renderIntake();
      try{
        const result=await request('/ocr/intake',{method:'POST',headers:{'Content-Type':'application/pdf'},body:pdf});
        if(session===token){intake=result;toast('OCR extraction complete. Review the suggestions.')}
      }catch(e){if(session===token)fail(e)}
      finally{if(session===token){extracting=false;if(page==='ocr')renderIntake()}}
    };
    const review=document.querySelector('#prod-review');
    if(review)review.onclick=()=>{
      const confirmed=window.confirm(tr("Review all extracted suggestions against the source PDF. Continue to the four-tab form?"));
      if(!confirmed)return;
      form={...blank(),...structuredClone(intake.fields),ocrIntakeId:intake.intakeId};editing=null;tab=0;intake=null;go('new');
    };
  }
  render=()=>{
    if(page==='ocr'&&!locked){renderIntake();return;}
    normalRender();
    if(locked)return;
    document.querySelectorAll('[data-action=sample],[data-action=ocr],[data-action=ocrReview],[data-action=extract]').forEach(el=>el.remove());
    if(page==='new'){
      if(form.source==='OCR'&&!editing){
        const n=document.createElement('div');n.className='notice warn';n.textContent=tr('OCR draft: compare all four tabs and lookup selections with the original scanned form before saving.');main.prepend(n);
      }
      document.querySelectorAll('[data-document],[data-action^="later:"]').forEach(el=>el.disabled=true);
      if(tab===3){
        const notice=document.createElement('div');notice.className='notice warn';notice.textContent=tr('Verified document upload is not available in this build. Drafts may be saved; submission remains blocked until evidence is registered by the trusted upload service.');main.prepend(notice);
      }
      if(actor?.role==='approver'||(editing&&records.find(r=>r.id===editing)?.workflow!=='Draft')){
        main.querySelectorAll('input,textarea,select,[data-action=submit],[data-action=draft],[data-action^="board:"],[data-action^="removeboard:"],[data-action^="pick:"]').forEach(el=>el.disabled=true);
      }
    }
    if(actor&&document.querySelector('.user b'))document.querySelector('.user b').textContent='ANGKASA '+tr(actor.role);
    const navOCR=document.querySelector('[data-page=ocr]');if(navOCR)navOCR.disabled=!['officer','admin'].includes(actor?.role);
    if(page==='dashboard'&&!globalThis.AngkasaDashboard){const n=main.querySelector('.notice');if(n)n.textContent=tr('Authenticated applications are persisted in PostgreSQL. OCR intake uses the actual Python extractor when enabled.')}
  };
  save=async workflow=>{
    if(locked)return;
    if(!form.name.trim()||!form.reg.trim()){toast('Enter cooperative name and SKM registration number.');tab=0;render();return;}
    if(form.source==='OCR'&&!editing){
      if(!window.confirm(tr("Confirm you verified and corrected the extracted data against the scanned form. Save this reviewed draft?")))return;
      form.ocrReviewed=true;
    }
    try{
      const response=await request('/applications'+(editing?'/'+encodeURIComponent(editing):''),{method:editing?'PUT':'POST',body:JSON.stringify({data:form,version:form.version??null,submit:workflow==='Pending approval'})});
      editing=response.id;form.version=response.version;await refresh();
      toast('Application saved to the server.');go('applications');
    }catch(e){fail(e)}
  };
  document.addEventListener('click',async e=>{
    const b=e.target.closest('button');
    if(!b||locked)return;
    const a=b.dataset.action;
    if(!a)return;
    const [cmd,id]=a.split(':');
    if(cmd==='ocr'){e.preventDefault();e.stopImmediatePropagation();go('ocr');return;}
    if(!['approve','reject','sample','extract','ocrReview'].includes(cmd))return;
    e.preventDefault();e.stopImmediatePropagation();
    if(!['approve','reject'].includes(cmd)){toast('Demo and simulated processing are disabled.');return}
    const rec=records.find(r=>r.id===id);if(!rec)return;
    try{
      await request('/applications/'+encodeURIComponent(id)+'/decision',{method:'POST',body:JSON.stringify({action:cmd,version:rec.version})});
      closeModal();await refresh();render();toast('Decision saved to server.');
    }catch(error){fail(error)}
  },true);
  document.addEventListener('change',e=>{
    if(!e.target.matches('[data-angkasa-language]'))return;
    if(!globalThis.AngkasaI18n.set(e.target.value))return;
    localizeShell();
    if(locked){
      const email=host.querySelector('#p-email')?.value||'';
      const password=host.querySelector('#p-password')?.value||'';
      makeLogin();host.querySelector('#p-email').value=email;host.querySelector('#p-password').value=password;
    } else { render(); }
  });
  makeLogin();
})();
