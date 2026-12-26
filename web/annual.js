"use strict";
const el = id => document.getElementById(id);
const escapeText = s => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const PHASE_LABEL = { identified: "定论", uncertain: "待确认", followup: "初步" };

let imported, guide, sample, source = null;
const approved = new Set();

function frequency(rows, col) {
  const days = new Map();
  for (const row of rows) {
    if (!days.has(row[col])) days.set(row[col], new Set());
    days.get(row[col]).add(row[0]);
  }
  return [...days].map(([key,set]) => [key,set.size]).sort((a,b) => b[1]-a[1]);
}

async function ensureGuide() {
  if (!guide) {
    guide = new Map((await (await fetch("/species")).json()).map(b => [b.id, b]));
  }
  return guide;
}

function refreshIntro() {
  const n = window.BirdJournal?.count() || 0;
  const btn = el("auto-open");
  const desc = el("auto-desc");
  if (!btn || !desc) return;
  if (n > 0) {
    btn.hidden = false;
    btn.textContent = `生成我的识鸟年报（${n} 条记录）`;
    desc.textContent = `本机已自动记录 ${n} 条校园识鸟对话（同一场对话自动去重更新）。无需上传文件，点下方即可直接浏览年度报告。`;
  } else {
    btn.hidden = true;
    desc.textContent = "在识别页与智能体完成识鸟对话后，结果会自动保存在当前浏览器中（同一场对话自动去重更新）。下次点开年度报告将直接展示，无需上传文件。";
  }
}

function activeRows() {
  const base = imported?.rows || [];
  if (source === "file" && el("merge-journal")?.checked && window.BirdJournal) {
    return base.concat(window.BirdJournal.toAnnualRows(guide));
  }
  return base;
}

function syncYearOptions(allRows, keepYear) {
  const select = el("years");
  select.replaceChildren();
  const years = [...new Set(allRows.map(r => r[0].slice(0, 4)))].sort().reverse();
  for (const y of years) select.add(new Option(y, y));
  if (keepYear && years.includes(keepYear)) {
    select.value = keepYear;
  } else {
    select.value = allRows.filter(r => r[5] === "in").map(r => r[0].slice(0, 4)).sort().pop() || years[0] || "";
  }
}

function renderJournalManager() {
  const box = el("journal-box");
  const listEl = el("journal-list");
  if (!box || !listEl) return;
  const records = window.BirdJournal?.list() || [];
  const show = source === "journal" && records.length > 0;
  box.hidden = !show;
  listEl.replaceChildren();
  if (!show) return;
  el("journal-title").textContent = `我的自动识鸟记录（${records.length} 条）`;
  for (const rec of [...records].reverse()) {
    const row = document.createElement("div");
    row.className = "journal-row";
    const meta = document.createElement("span");
    meta.className = "journal-meta";
    meta.textContent = `${rec.date} · ${rec.place}`;
    const spWrap = document.createElement("span");
    spWrap.className = "journal-species";
    const candidates = (rec.candidates || []).filter(c => !guide || guide.has(c.id));
    if (candidates.length > 1) {
      const sel = document.createElement("select");
      sel.setAttribute("aria-label", `${rec.date} 切换候选鸟种`);
      for (const c of candidates) {
        const label = guide?.get(c.id)?.name_cn || c.name_cn;
        sel.add(new Option(label, c.id));
      }
      sel.value = rec.speciesId;
      sel.onchange = () => {
        const chosen = guide?.get(sel.value)?.name_cn || sel.selectedOptions[0]?.textContent || sel.value;
        window.BirdJournal.updateSpecies(rec.sid, sel.value, chosen);
        loadJournal({ silent: true, keepYear: el("years").value, keepDialog: true });
      };
      spWrap.appendChild(sel);
    } else {
      const name = document.createElement("b");
      name.textContent = guide?.get(rec.speciesId)?.name_cn || rec.speciesName;
      spWrap.appendChild(name);
    }
    const tag = document.createElement("span");
    tag.className = "journal-tag" + (rec.phase === "identified" || rec.manual ? "" : " tentative");
    tag.textContent = rec.manual ? "已核对" : (PHASE_LABEL[rec.phase] || "待确认");
    spWrap.appendChild(tag);
    const del = document.createElement("button");
    del.type = "button";
    del.className = "journal-del";
    del.textContent = "删除";
    del.setAttribute("aria-label", `删除 ${rec.date} ${rec.speciesName}`);
    del.onclick = () => {
      window.BirdJournal.remove(rec.sid);
      refreshIntro();
      if (window.BirdJournal.count() > 0) {
        loadJournal({ silent: true, keepYear: el("years").value, keepDialog: true });
      } else {
        reset();
      }
    };
    row.append(meta, spWrap, del);
    listEl.appendChild(row);
  }
}

function draw() {
  const year = el("years").value;
  const rows = activeRows().filter(r => r[0].startsWith(year) && (r[5]==="in" || approved.has(r[1])))
    .sort((a,b) => a[0].localeCompare(b[0]));
  const report = el("report");
  report.replaceChildren();
  el("reader").hidden = !rows.length;
  document.body.classList.toggle("reading", !!rows.length);
  el("close").disabled = !rows.length;
  el("status").hidden = !!rows.length;
  const prefix = sample ? "示例 · " : (source === "journal" ? "识鸟记录 · " : "");
  el("edition").textContent = prefix + year + " 观鸟手记";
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
  const credit = sample ? "模拟数据 · " : (source === "journal" ? "对话自动记录 · " : "");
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
  const eventUnit = source === "journal" ? "次识鸟对话" : "份清单";
  const pages = [
    ["序章", "hero", species.at(-1)[0], `
      <h1>这一年，在清华园<br>遇见 <strong>${species.length}</strong> 种鸟</h1>
      <p>${days.size} 天，你为飞鸟停下脚步。<br>${events.size} ${eventUnit}，留下 ${rows.length} 条鸟种记录。</p>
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
      <small>${source==="journal"?"0 表示当月暂无自动识鸟记录":"0 表示当月没有导入的校内记录"}</small>`],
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
el("settings").onclick = ()=>{
  renderJournalManager();
  el("controls").showModal();
};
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

function reset({ keepDialog = false } = {}) {
  imported = null;
  source = null;
  sample = false;
  approved.clear();
  el("report").replaceChildren();
  el("places").replaceChildren();
  el("years").replaceChildren();
  el("journal-list").replaceChildren();
  el("journal-box").hidden = true;
  el("merge-wrap").hidden = true;
  el("merge-journal").checked = false;
  if (!keepDialog) el("controls").close();
  document.body.classList.remove("reading");
  el("reader").hidden = true;
  el("status").hidden = false;
  el("intro").hidden = false;
  el("file").value = el("status").textContent = el("summary").textContent = "";
  refreshIntro();
}

async function loadJournal({ silent = false, keepYear = "", keepDialog = false } = {}) {
  const saved = window.BirdJournal?.list() || [];
  if (!saved.length) {
    if (!silent) {
      reset();
      el("status").textContent = "本机暂无自动识鸟记录，请先在识别页与智能体对话。";
    } else {
      refreshIntro();
    }
    return;
  }
  reset({ keepDialog });
  el("file").disabled = el("demo").disabled = el("auto-open").disabled = true;
  el("status").textContent = "正在读取本机自动识鸟记录…";
  try {
    await ensureGuide();
    const rows = window.BirdJournal.toAnnualRows(guide);
    if (!rows.length) throw Error("本机识鸟记录未能匹配到当前校园图鉴。");
    source = "journal";
    sample = false;
    imported = { rows, stats: { total: rows.length } };
    el("summary").textContent = `已自动读取本机保存的 ${rows.length} 条校园识鸟记录（仅保存在当前浏览器，不上传聊天原文）。可在下方切换候选鸟种或删除测试记录。`;
    el("check").hidden = true;
    syncYearOptions(rows, keepYear);
    renderJournalManager();
    el("intro").hidden = true;
    draw();
  } catch (err) {
    reset();
    if (!silent) el("status").textContent = err.message;
  } finally {
    el("file").disabled = el("demo").disabled = el("auto-open").disabled = false;
  }
}

async function load(file) {
  reset();
  sample = !file;
  source = file ? "file" : "sample";
  el("file").disabled = el("demo").disabled = el("auto-open").disabled = true;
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
    await ensureGuide();
    imported = data;
    el("summary").textContent = note;
    syncYearOptions(data.rows);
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
    const localCount = window.BirdJournal?.count() || 0;
    if (source === "file" && localCount > 0) {
      el("merge-count").textContent = String(localCount);
      el("merge-wrap").hidden = false;
    }

    el("intro").hidden = true;
    draw();
  } catch (err) {
    reset();
    el("status").textContent = err.message;
  } finally {
    el("file").disabled = el("demo").disabled = el("auto-open").disabled = false;
  }
}

el("file").onchange = e=>{if(e.target.files.length)load(e.target.files[0])};
el("demo").onclick = ()=>load(null);
el("auto-open").onclick = ()=>loadJournal();
el("years").onchange = draw;
el("clear").onclick = ()=>reset();
el("print").onclick = ()=>{el("controls").close();window.print()};
el("merge-journal").onchange = ()=>{
  const keep = el("years").value;
  syncYearOptions(activeRows(), keep);
  draw();
};
el("export-csv").onclick = ()=>{
  if (!window.BirdJournal?.count()) return;
  const csv = window.BirdJournal.toCsv(guide);
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  const now = new Date();
  const stamp = `${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,"0")}-${String(now.getDate()).padStart(2,"0")}`;
  a.download = `THUWhatBird-识鸟记录-${stamp}.csv`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
el("wipe-journal").onclick = ()=>{
  if (!window.BirdJournal?.count()) return;
  if (confirm("确定清空本机保存的所有自动识鸟记录吗？此操作不可撤销。")) {
    window.BirdJournal.clear();
    reset();
  }
};

window.addEventListener("storage", e => {
  if (e.key && e.key !== window.BirdJournal?.STORAGE_KEY) return;
  refreshIntro();
  if (source === "journal") {
    if (window.BirdJournal?.count()) {
      loadJournal({ silent: true, keepYear: el("years").value, keepDialog: el("controls").open });
    } else {
      reset();
    }
  }
});

refreshIntro();
if (window.BirdJournal?.count() > 0) {
  loadJournal({ silent: true });
}
