// Offline regression checks for the vanilla JS renderer.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const element = () => ({
  children: [], addEventListener() {}, querySelectorAll: () => [],
  appendChild(child) { this.children.push(child); },
  replaceChildren() { this.children = []; this.innerHTML = ""; }
});
const elements = {};
const document = { getElementById: id => elements[id] ??= element(),
  createElement: element, querySelectorAll: () => [] };
document.getElementById("guide-photos").value="all";
const ctx = vm.createContext({ window: {}, document });
vm.runInContext(fs.readFileSync(__dirname + "/../web/app.js", "utf8"), ctx);
assert.equal(vm.runInContext("API_BASE", ctx), "");
const sample = '<img src=x onerror=alert(1)>';
assert.equal(ctx.appendMessage("user", sample).textContent, sample);
const cards = ctx.renderCards([{id: '" data-test="', name_cn: sample,
  name_sci: sample, reasons: [sample], probability: 0.6}]);
assert(!cards.includes("<img src=x") && cards.includes("images/placeholder.svg") && !cards.includes('" data-test="'));
assert(cards.includes("&lt;img") && cards.includes("60%"));
assert(!ctx.detailOf({features: {marks: [sample]}}).includes("<img"));
const candidates = [{ id: "A", name_cn: "甲", probability: .2 }];
assert(ctx.renderCards(candidates).includes("images/A.jpg"));
const lastText = () => elements.chat.children.at(-1).children[0].textContent;
ctx.renderResponse({phase: "followup", candidates, question: "什么颜色？"});
assert(lastText().includes("什么颜色？"));
ctx.renderResponse({phase: "uncertain", candidates, message: "难以区分"});
assert(elements["results-title"].textContent.includes("候选待确认"));
assert.equal(lastText(), "难以区分");
assert.equal(elements.results.hidden, false);
ctx.renderResponse({phase: "identified", candidates, message: "最可能是甲"});
assert(elements["results-title"].textContent.includes("识别结果"));
assert.equal(lastText(), "最可能是甲");
ctx.renderResponse({phase: "unknown", candidates: [], message: "暂时无法识别"});
assert.equal(elements.results.hidden, true);
assert.equal(elements["results-cards"].innerHTML, "");
assert.equal(lastText(), "暂时无法识别");
assert.throws(() => ctx.checkQuota({status: 429, headers: {get: () => "23"}}), /23 秒/);
vm.runInContext('speciesList = [{name_cn:"普通𫛭", aliases:["普通鵟"]}, {name_cn:"旧数据"}]', ctx);
for (const id of ["guide-group", "guide-commonness", "guide-residency"]) elements[id].value = "all";
elements["guide-search"].value = "普通鵟";
assert.equal(ctx.filteredSpecies().length, 1);
assert.equal(ctx.filteredSpecies()[0].name_cn, "普通𫛭");
console.log("Web renderer checks passed");
const five = Array(5).fill(candidates[0]);
ctx.renderResponse({phase: "followup", candidates: five, question: "嘴是什么颜色？"});
assert.equal(elements["results-cards"].innerHTML.match(/更像第.张/g).length, 3);
assert.equal(elements["photo-actions"].hidden, false);
ctx.renderResponse({phase: "identified", candidates: five, message: "甲"});
assert(!elements["results-cards"].innerHTML.includes("更像第"));
assert.equal(elements["photo-actions"].hidden, true);
