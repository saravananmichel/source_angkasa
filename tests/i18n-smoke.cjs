const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const path = require('node:path');
const nodes = new Map(), prefs = new Map();
const ctx = vm.createContext({
  document: { querySelector(s) { if (!nodes.has(s)) nodes.set(s,{innerHTML:'',addEventListener(){}});return nodes.get(s); },addEventListener(){} },
  localStorage:{getItem:k=>prefs.get(k)??null,setItem:(k,v)=>prefs.set(k,v)},console
});
const load=f=>vm.runInContext(fs.readFileSync(path.join(__dirname,'../',f),'utf8'),ctx);
const run=s=>vm.runInContext(s,ctx);
load('web/i18n.js');load('web/app.js');
const baseline=run('form=sample(); JSON.stringify(form)');
for(const lang of ['en','ms','ta','zh']){
  assert.equal(run('AngkasaI18n.set('+JSON.stringify(lang)+')'),true);
  assert.equal(prefs.get('angkasa_ui_language'),lang);
  assert.match(run('AngkasaI18n.options()'),new RegExp('value="'+lang+'" selected'));
  const tab1=run('tab1()');
  assert.ok(tab1.includes(run('L("Full Name of Cooperative *")')));
  assert.match(tab1,/value="Basic Cooperative" selected/);
  assert.match(tab1,/KOPERASI DEMO DIGITAL BERHAD/);
  assert.match(tab1,/value="Consumer" checked/);
  assert.ok(run('tab2()').includes(run('L("Related Activities")')));
  assert.ok(run('tab3()').includes(run('L("Payment Certificate")')));
  assert.ok(run('tab4()').includes(run('L("SKM Registration Certificate")')));
  assert.match(run('master="Activity";masterTable()'),/AR-RAHNU/);
  assert.equal(run('JSON.stringify(form)'),baseline);
  if(lang!=='ms'){
    assert.equal(run('[...activities,...groups].filter(x=>tr(x).endsWith(x)).length'),137);
  }
  if(lang!=='en')assert.notEqual(run('tr("Full Name of Cooperative *")'),'Full Name of Cooperative *');
}
assert.equal(run('AngkasaI18n.set("unknown")'),false);
load('web/i18n.js');assert.equal(run('AngkasaI18n.lang'),'zh');
console.log('ANGKASA four-language UI and canonical mapping checks passed');
