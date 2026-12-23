// THUWhatBird Web client (vanilla JS, no build step).
const API_BASE = window.THUWHATBIRD_API ?? window.THUWHABBIRD_API ?? "";

// ---- identify view ----
const chatEl = document.getElementById("chat");
const form = document.getElementById("form");
const input = document.getElementById("input");
const sendBtn = document.getElementById("send-btn");
const resetBtn = document.getElementById("reset-btn");
const resultsPanel = document.getElementById("results");
const resultsTitle = document.getElementById("results-title");
const resultsCards = document.getElementById("results-cards");

// ---- guide view ----
const identifyView = document.getElementById("identify-view");
const guideView = document.getElementById("guide-view");
const guideEl = document.getElementById("guide");
const guideSearch = document.getElementById("guide-search");
const guidePhotos = document.getElementById("guide-photos");
const guideGroup = document.getElementById("guide-group");
const guideCommonness = document.getElementById("guide-commonness");
const guideResidency = document.getElementById("guide-residency");

let sessionId = null;
let speciesList = [];       // raw guide entries
let speciesMap = {};        // id -> entry

const COMMONNESS_ORDER = { "极常见": 0, "常见": 1, "偶见": 2, "罕见": 3 };
const GROUP_LABEL = { wild: "野生鸟类", domestic_or_introduced: "家禽 / 非自然分布" };

// ===================== identify =====================
function scrollToBottom() {
  chatEl.scrollTop = chatEl.scrollHeight;
}

function escapeHtml(value) {
  const entities = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  return String(value ?? "").replace(/[&<>"']/g, ch => entities[ch]);
}

function appendMessage(role, text) {
  const div = document.createElement("div");
  div.className = "msg " + role;
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;
  div.appendChild(bubble);
  chatEl.appendChild(div);
  scrollToBottom();
  return bubble;
}

function resultPhoto(c) {
  const src = /^[A-Za-z0-9_-]+$/.test(c.id) ? c.id + ".jpg" : "placeholder.svg";
  return `<button class="result-photo" aria-label="放大${escapeHtml(c.name_cn)}照片">
    <img src="images/${src}" alt="${escapeHtml(c.name_cn)}"
      onerror="this.onerror=null;this.src='images/placeholder.svg'"></button>`;
}

function renderCards(candidates, allowChoice = false) {
  if (!candidates || !candidates.length) return "";
  return candidates
    .map((c, i) => {
      const pct = Math.round(c.probability * 100);
      const reasons = (c.reasons || []).slice(0, 2).join("；");
      const tags = [];
      if (c.protected) tags.push(`<span class="tag">国家保护</span>`);
      if (["VU", "EN", "CR", "NT"].includes(c.iucn)) tags.push(`<span class="tag">IUCN ${escapeHtml(c.iucn)}</span>`);
      return `
        <div class="candidate" data-id="${escapeHtml(c.id)}">
          ${resultPhoto(c)}
          <div class="top">
            <button class="name">${escapeHtml(c.name_cn)}${c.name_sci ? ' <small style="color:#9ca3af">' + escapeHtml(c.name_sci) + "</small>" : ""}</button>
            <span class="prob">${pct}%</span>
          </div>
          <div class="bar"><i style="width:${pct}%"></i></div>
          ${reasons ? `<div class="reasons">${escapeHtml(reasons)}${tags.join("")}</div>` : ""}
          ${allowChoice && i < 3 ? `<button type="button" class="photo-vote">更像第${"一二三"[i]}张</button>` : ""}
          <div class="jump-hint">查看图鉴 ↗</div>
        </div>`;
    })
    .join("");
}

function updateResults(data) {
  if (data.candidates && data.candidates.length) {
    const title = { identified: "识别结果", uncertain: "候选待确认" }[data.phase] || "初步候选";
    resultsTitle.textContent = title + " · 相对匹配分数";
    const allowChoice = data.phase !== "identified";
    resultsCards.innerHTML = renderCards(data.candidates, allowChoice);
    const actions = document.getElementById("photo-actions");
    actions.hidden = !allowChoice;
    actions.onclick = e => {
      if (e.target.matches("button")) sendMessage(e.target.textContent);
    };
    resultsCards.scrollLeft = 0;
    const compare = document.getElementById("compare-results");
    const top = data.candidates.slice(0,3);
    compare.hidden = top.length < 2;
    compare.textContent = top.length === 3 ? "对比前三名" : "对比两种";
    compare.onclick = () => compareResults(top);
    resultsPanel.hidden = identifyView.hidden === true;
    resultsCards.querySelectorAll(".candidate").forEach((el) => {
      el.addEventListener("click", e => {
        if (e.target.closest(".photo-vote")) sendMessage(e.target.textContent);
        else if (e.target.closest(".result-photo")) enlarge(el.querySelector("img"));
        else jumpToSpecies(el.dataset.id);
      });
    });
  }
}

function renderResponse(data) {
  if (data.phase === "unknown" || !data.candidates?.length) {
    resultsCards.replaceChildren();
    resultsPanel.hidden = true;
  } else {
    updateResults(data);
  }
  appendMessage("bot", data.question ? "🔍 " + data.question : data.message);
}

function checkQuota(response) {
  if (response.status === 429) {
    const seconds = response.headers.get("Retry-After") || "60";
    throw new Error("请求较频繁，请在 " + seconds + " 秒后重试。");
  }
}

async function newSession() {
  const r = await fetch(`${API_BASE}/session/new`, { method: "POST" });
  checkQuota(r);
  if (!r.ok) throw new Error("无法创建会话");
  const data = await r.json();
  sessionId = data.session_id;
  return sessionId;
}

async function sendMessage(text) {
  if (sendBtn.disabled) return;
  appendMessage("user", text);
  input.value = "";
  sendBtn.disabled = resetBtn.disabled = true;

  const typing = appendMessage("bot", "识别中…");
  try {
    if (!sessionId) await newSession();
    const r = await fetch(`${API_BASE}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId, message: text }),
    });
    const data = await r.json();
    checkQuota(r);
    if (r.status === 404) {
      sessionId = null;
      resultsCards.replaceChildren();
      resultsPanel.hidden = true;
      throw new Error("会话已失效，请重新发送完整描述");
    }
    if (!r.ok) throw new Error(data.detail || "服务异常");
    typing.remove();
    renderResponse(data);
  } catch (err) {
    typing.remove();
    if (!input.value) input.value = text;
    appendMessage("bot", "请求失败：" + err.message);
  } finally {
    sendBtn.disabled = resetBtn.disabled = false;
    input.focus();
  }
}

// ===================== guide =====================
async function loadGuide() {
  if (speciesList.length) return;
  try {
    const r = await fetch(`${API_BASE}/species`);
    speciesList = await r.json();
    speciesList.sort((a, b) => {
      if (a.group !== b.group) return a.group === "wild" ? -1 : 1;
      const ca = COMMONNESS_ORDER[a.commonness] ?? 9;
      const cb = COMMONNESS_ORDER[b.commonness] ?? 9;
      return ca - cb || a.name_cn.localeCompare(b.name_cn, "zh");
    });
    speciesMap = {};
    speciesList.forEach((s) => (speciesMap[s.id] = s));
  } catch (err) {
    guideEl.innerHTML = `<div class="guide-empty">图鉴加载失败：${escapeHtml(err.message)}</div>`;
  }
}

function badgesOf(s) {
  const b = [];
  if (s.commonness) b.push(`<span class="badge">${escapeHtml(s.commonness)}</span>`);
  if (s.nfga) b.push(`<span class="badge protected">国家${escapeHtml(s.nfga)}级保护</span>`);
  if (["VU", "EN", "CR", "NT"].includes(s.iucn)) b.push(`<span class="badge iucn">IUCN ${escapeHtml(s.iucn)}</span>`);
  return b.join("");
}

function detailOf(s) {
  const f = s.features || {};
  const line = (k, v) => (v && v.length ? `<div class="row"><span class="k">${k}</span>：${escapeHtml(Array.isArray(v) ? v.join("、") : v)}</div>` : "");
  return `
    <div class="detail">
      ${line("体型", f.size)}
      ${line("主色", f.colors)}
      ${line("行为", f.behavior)}
      ${line("栖息地", f.habitat)}
      ${line("食性", f.diet)}
      ${line("叫声", f.voice)}
      ${line("辨识特征", f.marks)}
      ${line("居留型", s.residency)}
    </div>`;
}

function renderSpeciesCard(s) {
  const el = document.createElement("div");
  el.className = "species-card";
  el.id = "sp-" + s.id;
  el.dataset.id = s.id;
  el.innerHTML = `
    <img class="thumb" src="images/${escapeHtml(s.id)}.jpg"
         onerror="this.onerror=null;this.src='images/placeholder.svg'"
         alt="${escapeHtml(s.name_cn)}" loading="lazy" />
    <div class="card-body">
      <div class="name-row">
        <span class="cn">${escapeHtml(s.name_cn)}</span>
        <span class="badges">${badgesOf(s)}</span>
      </div>
      <div class="sci">${escapeHtml(s.name_sci || "")}</div>
      <div class="meta">${escapeHtml([s.residency, (s.features || {}).size].filter(Boolean).join(" · "))}</div>
    </div>`;
  const detail = document.createElement("div");
  attachGallery(el, s);
  detail.innerHTML = detailOf(s);
  detail.hidden = true;
  el.appendChild(detail);
  el.addEventListener("click", () => {
    detail.hidden = !detail.hidden;
  });
  return el;
}

function filteredSpecies() {
  const q = guideSearch.value.trim().toLowerCase();
  const g = guideGroup.value;
  const c = guideCommonness.value;
  const r = guideResidency.value;
  return speciesList.filter((s) => {
    if (guidePhotos.value !== "all" && !hasPhotos(s.id,guidePhotos.value)) return false;
    if (g !== "all" && s.group !== g) return false;
    if (c !== "all" && s.commonness !== c) return false;
    if (r !== "all" && s.residency !== r) return false;
    if (q) {
      const hay = `${s.name_cn} ${s.name_sci} ${s.name_en} ${(s.aliases || []).join(" ")}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

function renderGuide() {
  if (!speciesList.length) {
    guideEl.innerHTML = `<div class="guide-empty">加载中…</div>`;
    return;
  }
  const list = filteredSpecies();
  if (!list.length) {
    guideEl.innerHTML = `<div class="guide-empty">没有符合条件的鸟种</div>`;
    return;
  }
  guideEl.innerHTML = "";
  const groups = Object.create(null);
  list.forEach((s) => {
    (groups[s.group] = groups[s.group] || []).push(s);
  });
  Object.keys(groups).forEach((g) => {
    const section = document.createElement("div");
    section.className = "guide-section";
    const h = document.createElement("h2");
    h.textContent = GROUP_LABEL[g] || g;
    section.appendChild(h);
    const grid = document.createElement("div");
    grid.className = "guide-grid";
    groups[g].forEach((s) => grid.appendChild(renderSpeciesCard(s)));
    section.appendChild(grid);
    guideEl.appendChild(section);
  });
}

// ===================== view switching & jump =====================
function showView(name) {
  const identify = name === "identify";
  identifyView.hidden = !identify;
  guideView.hidden = identify;
  resultsPanel.hidden = !identify || resultsCards.children.length === 0;
  document.querySelectorAll(".nav-item").forEach((t) => {
    t.classList.toggle("active", t.dataset.view === name);
  });
  if (!identify) scrollToBottom();
}

async function jumpToSpecies(id) {
  document.querySelectorAll(".nav-item").forEach((t) => {
    t.classList.toggle("active", t.dataset.view === "guide");
  });
  identifyView.hidden = true;
  guideView.hidden = false;
  resultsPanel.hidden = true;
  await loadGuide();
  // reset filters so the target is definitely visible
  guideSearch.value = "";
  guidePhotos.value = "all";
  guideGroup.value = "all";
  guideCommonness.value = "all";
  guideResidency.value = "all";
  renderGuide();
  const card = document.getElementById("sp-" + id);
  if (card) {
    card.scrollIntoView({ behavior: "smooth", block: "center" });
    card.querySelector(".detail").parentElement.hidden = false;
    card.classList.add("highlight");
    setTimeout(() => card.classList.remove("highlight"), 1600);
  }
}

// ===================== events =====================
form.addEventListener("submit", (e) => {
  e.preventDefault();
  const text = input.value.trim();
  if (text) sendMessage(text);
});

resetBtn.addEventListener("click", async () => {
  chatEl.innerHTML = "";
  resultsCards.innerHTML = "";
  resultsPanel.hidden = true;
  sessionId = null;
  appendMessage("bot", "新会话已开始。描述你看到的鸟，我帮你认出来～");
});

document.querySelectorAll(".nav-item").forEach((t) => {
  t.addEventListener("click", () => {
    if (t.dataset.view === "guide") {
      Promise.all([loadGuide(),readyAlbums]).then(renderGuide);
    }
    showView(t.dataset.view);
  });
});

[guideSearch, guidePhotos, guideGroup, guideCommonness, guideResidency].forEach((el) => {
  el.addEventListener("input", renderGuide);

});
