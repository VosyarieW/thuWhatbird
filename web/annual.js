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
  el("reader").hidden = !rows.length;
  document.body.classList.toggle("reading", !!rows.length);
  el("close").disabled = !rows.length;
  el("status").hidden = !!rows.length;
  el("edition").textContent = (sample ? "示例 · " : "") + year + " 观鸟手记";
  el("settings").textContent = el("places").querySelector("input:not(:checked)") ? "核对地点 · 年份" : "年份与数据";
  el("print").disabled = !rows.length;
  el("warning").textContent = rows.length ? "" : "该年暂无可统计的校内明细，请核实待确认地点或切换年份。";
  if (!rows.length) {
    if (!el("controls").open) el("controls").showModal();
    return;
  }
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
  const byDate = new Map();
  for (const [d,,id] of rows) {
    if (!byDate.has(d)) byDate.set(d,new Set());
    byDate.get(d).add(id);
  }
  const [best, seen] = [...byDate].sort((a,b)=>b[1].size-a[1].size)[0];
  const date = d => Number(d.slice(5,7))+" 月 "+Number(d.slice(8))+" 日";
  const pictures = ids => ids.slice(0,4).map(id=>`<img src="${photo(id)}" alt="${names(id)}">`).join("");
  const start = rows[0][0], debut = [...byDate.get(start)];
  const local = rows.filter(r=>r[1]===sites[0][0]);
  const localBirds = frequency(local,2);
  const pages = [
    ["序章", "hero", species.at(-1)[0], `
      <h1>这一年，在清华园<br>遇见 <strong>${species.length}</strong> 种鸟</h1>
      <p>${days.size} 天，你为飞鸟停下脚步。<br>${events.size} 份清单，留下 ${rows.length} 条鸟种记录。</p>
      <small>滑动翻页　·　也可以用方向键</small>`],
    ["初遇", "dawn", debut[0], `
      <h1>${date(start)}<br>翻开第一份记录</h1>
      <p>在${escapeText(rows[0][1])}，你记下了${names(debut[0])}。</p>
      <p>这一天，${debut.length} 种鸟写进了你的年报。</p>`],
    ["丰收的一天", "gold", [...seen].at(-1), `
      <h1>一天遇见 <strong>${seen.size}</strong> 种鸟</h1>
      <p>${date(best)}，是你记录鸟种最多的日子${[...byDate.values()].filter(v=>v.size===seen.size).length>1?"之一":""}。</p>
      <div class="flock">${pictures([...seen])}</div>
      <p>${[...seen].slice(0,4).map(names).join("、")}${seen.size>4?"……":""}</p>`],
    ["十二个月", "season", [...months.find(m=>m.size===peak)][0], `
      <h1>${busy.split("、").length===12?"每个月，鸟种数都一样":busy+" 月，鸟种最丰富"}</h1>
      <p>单月最多记录 ${peak} 种鸟。每根柱子代表当月不同鸟种数。</p>
      <div class="chart">${months.map((m,i)=>`<div>${m.size}<i class="${m.size===peak?"high":""}" style="--bar:${m.size/peak}"></i>${i+1}月</div>`).join("")}</div>
      <small>0 表示当月没有导入的校内记录</small>`],
    ["校园足迹", "trail", (localBirds.find(([id])=>id!==top.id) || localBirds[0])[0], `
      <h1>在${escapeText(sites[0][0])}<br>留下 <strong>${sites[0][1]}</strong> 天记录</h1>
      <p>走过 ${sites.length} 个地点，这里是你最常记录的地方之一。<br>仅在这里，就遇见了 ${localBirds.length} 种鸟。</p>
      ${sites.slice(0,5).map(([site,n])=>`<div class="rank"><b>${escapeText(site)}</b>${n} 天</div>`).join("")}`],
    ["熟悉的身影", "friend", top.id, `
      <h1>${names(top.id)}，你好</h1>
      <p>${days.size} 个观鸟日里，有 ${species[0][1]} 天见过它。</p>
      <ol>${species.slice(0,5).map(([id,n])=>`<li><img alt="" src="${photo(id)}"><b>${names(id)}</b>${n} 天</li>`).join("")}</ol>`],
    ["年度名录", "end", (species.find(([id])=>id!==top.id && !debut.includes(id) && !seen.has(id)) || species.at(-1))[0], `
      <h1>把 ${species.length} 种相遇，留在 ${year}</h1>
      <p>按年内首次记录排列 · 截至 ${date(rows.at(-1)[0])}</p>
      <div class="list" tabindex="0" aria-label="年度鸟种名录">${[...first].map(([id,d])=>`<div>${d.slice(5)}　${names(id)}</div>`).join("")}</div>
      <small>${counts.length?"累计 "+total+" 只次，可能包含重复个体。":""}${rows.length-counts.length} 条未填明确数量。</small>
      <p>来年，清华园再见。</p><button id="save">保存 PDF</button>`]
  ];
  report.innerHTML = pages.map(([title,theme,id,content],i)=>`
    <section class="slide ${theme}" hidden>
      <img class="scene" src="${photo(id)}" alt="${names(id)}">
      <div class="copy"><em>${credit}${year}　/　0${i+1}　${title}</em>${content}</div>
      <span class="caption">图鉴　·　${names(id)}</span>
    </section>`).join("");
  el("progress").innerHTML = pages.map(([title],i)=>`<button aria-label="第 ${i+1} 页 ${title}" title="${title}"></button>`).join("");
  [...el("progress").children].forEach((b,i)=>b.onclick=()=>turn(i));
  el("save").onclick = ()=>window.print();
  turn(0);
}

let current = 0;
function turn(index) {
  const slides = el("report").children;
  if (index<0 || index>=slides.length) return;
  current = index;
  [...slides].forEach((slide,i)=>{
    slide.hidden = i!==index;
    el("progress").children[i].setAttribute("aria-current",String(i===index));
  });
  slides[index].scrollTop = 0;
  el("prev").disabled = index===0;
  el("next").textContent = index===slides.length-1 ? "重温 ↺" : "下一页 →";
  el("page").textContent = `0${index+1}　/　0${slides.length}`;
}
el("next").onclick = ()=>turn((current+1)%el("report").children.length);
el("prev").onclick = ()=>turn(current-1);
el("settings").onclick = ()=>el("controls").showModal();
el("close").onclick = ()=>el("controls").close();
el("controls").oncancel = e=>{if(el("reader").hidden)e.preventDefault()};
document.addEventListener("keydown",e=>{
  if (el("reader").hidden || el("controls").open || e.altKey || e.metaKey || e.ctrlKey) return;
  if (e.key==="ArrowRight") turn(current+1);
  if (e.key==="ArrowLeft") turn(current-1);
});
let touch;
el("report").addEventListener("touchstart",e=>{
  touch = e.touches.length===1 ? e.touches[0] : null;
},{passive:true});
el("report").addEventListener("touchend",e=>{
  if (!touch) return;
  const dx = touch.clientX-e.changedTouches[0].clientX;
  const dy = touch.clientY-e.changedTouches[0].clientY;
  touch = null;
  if (Math.abs(dx)>42 && Math.abs(dx)>Math.abs(dy)*1.4) turn(current+Math.sign(dx));
});

function reset() {
  imported = null;
  approved.clear();
  el("report").replaceChildren();
  el("places").replaceChildren();
  el("years").replaceChildren();
  el("controls").close();
  document.body.classList.remove("reading");
  el("reader").hidden = true;
  el("status").hidden = false;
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
el("print").onclick = ()=>{el("controls").close();window.print()};
