// Offline regression checks for the vanilla JS renderer.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const element = () => ({ addEventListener() {}, appendChild() {} });
const document = { getElementById: element, createElement: element, querySelectorAll: () => [] };
const ctx = vm.createContext({ window: {}, document });
vm.runInContext(fs.readFileSync(__dirname + "/../web/app.js", "utf8"), ctx);
assert.equal(vm.runInContext("API_BASE", ctx), "");
const sample = '<img src=x onerror=alert(1)>';
assert.equal(ctx.appendMessage("user", sample).textContent, sample);
const cards = ctx.renderCards([{id: '" data-test="', name_cn: sample,
  name_sci: sample, reasons: [sample], probability: 0.6}]);
assert(!cards.includes("<img") && !cards.includes('" data-test="'));
assert(cards.includes("&lt;img") && cards.includes("60%"));
assert(!ctx.detailOf({features: {marks: [sample]}}).includes("<img"));
console.log("Web renderer checks passed");
