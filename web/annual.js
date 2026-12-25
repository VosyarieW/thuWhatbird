"use strict";
const el = id => document.getElementById(id);
const escapeText = s => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let imported, guide, sample;
const approved = new Set();

function frequency(rows, col) {
  const days = new Map();
  for (const row of rows) {
    if (!days.has(row[col])) days.set(row[col], new Set());
    days.get(row[col]).add(row[0]);
  }
  return [...days].map(([key,set]) => [key,set.size]).sort((a,b) => b[1]-a[1]);
}

function draw() {
  const year = el("years").value;
  const rows = imported.rows.filter(r => r[0].startsWith(year) && (r[5]==="in" || approved.has(r[1])))
    .sort((a,b) => a[0].localeCompare(b[0]));
  const report = el("report");
  report.replaceChildren();
  report.hidden = !rows.length;
  el("print").disabled = !rows.length;
  el("status").textContent = rows.length ? "" : "该年暂无可统计的校内明细，请核实待确认地点或切换年份。";
  if (!rows.length) return;
  const species = frequency(rows,2), sites = frequency(rows,1);
  const days = new Set(rows.map(r=>r[0])), events = new Set(rows.map(r=>r[4]));
  const counts = rows.filter(r=>r[3]!=null);
  const total = counts.reduce((sum,r)=>sum+r[3],0);
  const top = guide.get(species[0][0]);
  const months = Array.from({length:12},()=>new Set());
  const first = new Map();
  for (const [d,,id] of rows) {
    months[Number(d.slice(5,7))-1].add(id);
    if (!first.has(id)) first.set(id,d);
  }
  const peak = Math.max(...months.map(s=>s.size));
  const busy = months.flatMap((s,i)=>s.size===peak?[i+1]:[]).join("、");
  const names = id => escapeText(guide.get(id).name_cn);
  const photo = id => "images/"+encodeURIComponent(id)+".jpg";
  const credit = sample ? "模拟数据 · " : "";
  report.innerHTML = `
    <div class="hero"><img src="${photo(top.id)}" alt="${names(top.id)}">
    <small>${credit}${year} / 清华园观鸟手记</small>
    <h1>这一年，<br>遇见 ${species.length} 种鸟</h1>
    <p>从 ${rows[0][0].slice(5)} 到 ${rows.at(-1)[0].slice(5)}，你有 ${days.size} 天留下了观鸟记录。</p>
    <p>${names(top.id)} 出现在其中 ${species[0][1]} 天，是你最常记录的鸟之一。</p></div>
    <div class="cards">${[[events.size,"份清单"],[rows.length,"条鸟种记录"],[sites.length,"个地点标签"],[counts.length?total:"—","只次 · 已填数量"]].map(([v,k])=>`<div><strong>${v}</strong>${k}</div>`).join("")}</div>
    <section class="paper"><em>01　/　十二个月</em><h2>${busy} 月，记录最丰富</h2>
      <p>每月分别统计不同鸟种，同一种鸟在当月只算一次。零表示没有导入记录。</p>
      <div class="chart">${months.map((s,i)=>`<div>${s.size}<i class="${s.size===peak?"high":""}" style="height:${s.size/peak*103}px"></i>${i+1}月</div>`).join("")}</div>
    </section>
    <div class="pair"><section class="paper"><em>02　/　熟悉的身影</em><h2>常遇见的鸟</h2>
      <ol>${species.slice(0,5).map(([id,n])=>`<li><img alt="" src="${photo(id)}"><b>${names(id)}</b>${n} 天</li>`).join("")}</ol></section>
    <section class="paper"><em>03　/　校园足迹</em><h2>常去的观鸟地</h2>
      ${sites.slice(0,5).map(([site,n])=>`<div class="rank"><b>${escapeText(site)}</b>${n} 天</div>`).join("")}
      <p>地点及鸟种均按不同日期计数。相同天数按首次记录排序。</p></section></div>
    <section class="paper"><em>04　/　年度名录</em><h2>今年第一次记录它们</h2>
      <div class="list">${[...first].map(([id,d])=>`<div>${d.slice(5)}　${names(id)}</div>`).join("")}</div>
      <p>${rows.length-counts.length} 条缺少明确数量，仅计入鸟种和清单。只次可能重复包含同一个体。</p>
      <p>同日同地点按清单编号区分，无编号用时间，再缺失则合为一次。同一清单同一鸟种保留首行。</p>
    </section>`;
}

function reset() {
  imported = null;
  approved.clear();
  el("report").replaceChildren();
  el("places").replaceChildren();
  el("years").replaceChildren();
  el("report").hidden = el("controls").hidden = true;
  el("intro").hidden = false;
  el("file").value = el("status").textContent = el("summary").textContent = "";
}

async function load(file) {
  reset();
  sample = !file;
  el("file").disabled = el("demo").disabled = true;
  el("status").textContent = "正在核对日期、校园地点与鸟名…";
  try {
    if (file && !/\.(csv|xls)$/i.test(file.name)) throw Error("请选择 CSV 或 Excel 97–2003 XLS 文件。");
    if (file && file.size > 5242880) throw Error("文件不能超过 5 MB。");
    const body = file || await (await fetch("annual-sample.csv")).blob();
    const res = await fetch("/annual/import",{method:"POST",body,headers:{"Content-Type":"application/octet-stream"}});
    const data = await res.json();
    if (!res.ok) throw Error(data.detail || "文件读取失败");
    const s = data.stats;
    const note = `${sample?"示例 · ":""}全文件共 ${s.total||0} 行，校外或未识别地点 ${s.outside||0} 行，未匹配或冲突鸟名 ${s.unknown||0} 行，无效日期或零数量 ${s.invalid||0} 行，重复 ${s.duplicates||0} 行。仅统计校园图鉴可匹配的记录。`;
    if (!data.rows.length) throw Error("没有可统计的校内记录。"+note);
    guide ||= new Map((await (await fetch("/species")).json()).map(b=>[b.id,b]));
    imported = data;
    el("summary").textContent = note;
    const years = [...new Set(data.rows.map(r=>r[0].slice(0,4)))].sort().reverse();
    for (const y of years) el("years").add(new Option(y,y));
    el("years").value = data.rows.filter(r=>r[5]==="in").map(r=>r[0].slice(0,4)).sort().pop() || years[0];
    const pending = data.rows.filter(r=>r[5]==="review");
    el("check").hidden = !pending.length;
    el("check").open = pending.length===data.rows.length;
    el("checkTitle").textContent = `有 ${pending.length} 条地点待确认，默认排除。仅勾选确属北京校内的地点（适用所有年份）`;
    for (const place of new Set(pending.map(r=>r[1]))) {
      const label = document.createElement("label"), box = document.createElement("input");
      box.type = "checkbox";
      box.onchange = ()=>{if(box.checked) approved.add(place); else approved.delete(place);draw()};
      label.append(box,document.createTextNode(place));
      el("places").append(label);
    }
    el("controls").hidden = false;
    el("intro").hidden = true;
    draw();
  } catch (err) {
    reset();
    el("status").textContent = err.message;
  } finally {
    el("file").disabled = el("demo").disabled = false;
  }
}
el("file").onchange = e=>{if(e.target.files.length)load(e.target.files[0])};
el("demo").onclick = ()=>load(null);
el("years").onchange = draw;
el("clear").onclick = reset;
el("print").onclick = ()=>window.print();
