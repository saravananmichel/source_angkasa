const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const path = require('node:path');
const nodes = new Map();
const ctx = vm.createContext({
  document: {
    querySelector(s) {
      if (!nodes.has(s)) nodes.set(s, { innerHTML: '', addEventListener() {} });
      return nodes.get(s);
    },
    addEventListener() {}
  },
  localStorage: { getItem() { return null; }, setItem() {} },
  console
});
vm.runInContext(fs.readFileSync(path.join(__dirname, '../web/app.js'), 'utf8'), ctx);
const run = js => vm.runInContext(js, ctx);
assert.match(nodes.get('#main').innerHTML, /Membership Operations Centre/);
assert.equal(run('activities.length'), 69);
assert.equal(run('groups.length'), 68);
assert.equal(run('sectors.length'), 8);
assert.equal(run('sample().board.length'), 10);
assert.equal(run('sample().mm + sample().mf'), 100);
assert.match(run('form = sample(); tab1()'), /KOPERASI DEMO DIGITAL BERHAD/);
assert.match(run('form.category=categories[2]; tab1()'), /Medium Member Cooperatives/);
assert.match(run('tab2()'), /Related Activities/);
assert.equal(run('form.cooperativeType="School"; rate()'), 100);
assert.match(run('tab3()'), /Payment Certificate/);
assert.match(run('tab4()'), /SKM Registration Certificate/);
assert.match(run('master="Activity"; masterTable()'), /AR-RAHNU/);
console.log('ANGKASA demo smoke checks passed');
