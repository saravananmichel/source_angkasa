const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const prefs=new Map(),nodes=new Map();
const ctx=vm.createContext({document:{querySelector(s){if(!nodes.has(s))nodes.set(s,{innerHTML:'',addEventListener(){}});return nodes.get(s)},addEventListener(){}},localStorage:{getItem:k=>prefs.get(k),setItem:(k,v)=>prefs.set(k,v)},console});
const run=js=>vm.runInContext(js,ctx),load=f=>run(fs.readFileSync(path.join(__dirname,'..',f),'utf8'));
load('web/i18n.js');load('web/dashboard.js');load('web/app.js');
run(`records=[
  {...blank(),id:'1',name:'[DEMO] A',state:'Selangor',workflow:'Approved',source:'Online',date:'2026-12-20',category:'Basic Cooperative',sectors:['Financial Services','Community Development'],mm:40,mf:60,shares:10000,assets:50000},
  {...blank(),id:'2',name:'[DEMO] B',state:'Johor',workflow:'Pending approval',source:'OCR',date:'2026-11-20',category:'Medium Cooperative',sectors:['Community Development','Community Development'],mm:20,mf:30,shares:20000,assets:60000},
  {...blank(),id:'3',name:'<script>test</script>',state:'Johor',workflow:'Rejected',source:'OCR',date:'2026-10-01',category:'Top Cooperative',sectors:[],mm:'bad',mf:10,shares:-2,assets:0}
];render()`);
const original=run('JSON.stringify(records)');
let html=nodes.get('#main').innerHTML;
assert.equal((html.match(/class="card dash-panel"/g)||[]).length,6);
assert.match(html,/Application pipeline/);assert.match(html,/Application momentum/);assert.match(html,/Geographic reach/);assert.match(html,/Cooperative portfolio/);assert.match(html,/Sector footprint/);assert.match(html,/Channel performance/);
assert.match(html,/Members represented/);assert.match(html,/>160<\/strong>/);assert.match(html,/Rejected/);assert.match(html,/&lt;script&gt;test/);assert.doesNotMatch(html,/<script>test/);
assert.equal(run('AngkasaDashboard.count(records,"sector").find(x=>x[0]==="Community Development")[1]'),2);
assert.equal(run('AngkasaDashboard.filterRows(records,{...AngkasaDashboard.filters,state:"Johor"}).length'),2);
assert.equal(run('AngkasaDashboard.filterRows(records,{...AngkasaDashboard.filters,state:"Johor",source:"OCR",workflow:"Rejected"}).length'),1);
assert.equal(run('AngkasaDashboard.filterRows(records,{...AngkasaDashboard.filters,period:"30"},new Date("2026-12-21T12:00:00")).length'),1);
assert.equal(run('AngkasaDashboard.filterRows(records,{...AngkasaDashboard.filters,sector:"Financial Services"}).length'),1);
assert.equal(run('AngkasaDashboard.monthSeries(records,new Date("2026-12-21T12:00:00")).at(-1).total'),1);
assert.equal(run('AngkasaDashboard.onChange({dataset:{dashFilter:"state"},value:"Johor"},render)'),true);
assert.match(nodes.get('#main').innerHTML,/value="Johor" selected/);
run('AngkasaDashboard.filters.state="bad";render()');assert.match(nodes.get('#main').innerHTML,/No matching applications/);
run('AngkasaDashboard.reset();render()');
for(const lang of ['ms','ta','zh']){run('AngkasaI18n.set('+JSON.stringify(lang)+');render()');assert.equal((nodes.get('#main').innerHTML.match(/class="card dash-panel"/g)||[]).length,6);assert.doesNotMatch(nodes.get('#main').innerHTML,/>Application momentum</);}
assert.equal(run('JSON.stringify(records)'),original);
console.log('Management dashboard: 6 panels, filters, totals, safe labels, localization and read-only records passed');
