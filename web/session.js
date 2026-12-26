const notice = document.getElementById("notice");
const facts = document.getElementById("facts");
const choices = document.getElementById("choices");
const journalBadge = document.getElementById("journal-count");
const storageKey = "thuwhatbird.session:" + API_BASE;
const welcome = chatEl.innerHTML;
let revision = 0, busy = false, pending = false, blockedUntil = 0;
let firstMessage = "";

function updateJournalBadge() {
  if (!journalBadge || !window.BirdJournal) return;
  const n = window.BirdJournal.count();
  journalBadge.textContent = String(n);
  journalBadge.hidden = n === 0;
}

function syncJournal(data) {
  if (!sessionId || !window.BirdJournal) return;
  window.BirdJournal.syncSession(sessionId, data);
  updateJournalBadge();
}

function remember() {
  try {
    if (sessionId) localStorage.setItem(storageKey, JSON.stringify({sessionId, revision}));
  } catch { notice.textContent = "浏览器存储不可用，刷新后无法恢复。"; }
}

function button(row, label, click) {
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = label;
  b.onclick = click;
  row.appendChild(b);
}

function controls(data, undo) {
  facts.replaceChildren();
  choices.replaceChildren();
  if (undo) button(facts, "↶ 回退", () => run("undo"));
  for (const [token, label] of Object.entries(data?.observations || {})) {
    button(facts, label + " ×", () => run("remove", label, token));
  }
  const options = data ? data.choices : ["在树上", "在水面", "在地面", "黑白相间", "麻雀大小"];
  if (data && !options.length && !Object.keys(data.observations).length)
    options.push("在树上", "在水面", "在地面", "黑白相间", "麻雀大小");
  for (const answer of options) {
    button(choices, answer, () => {
      if (answer === "其他地方") {
        input.placeholder = "请描述具体位置…";
        input.focus();
      } else sendMessage(answer);
    });
  }
  facts.scrollLeft = choices.scrollLeft = choices.scrollTop = 0;
  scrollToBottom();
}

function refreshButtons() {
  const locked = busy || Date.now() < blockedUntil;
  resetBtn.disabled = locked || pending;
  sendBtn.disabled = locked || pending;
  input.disabled = pending;
  for (const b of document.querySelectorAll(".input-area button:not(#send-btn)"))
    b.disabled = locked || (pending && !notice.contains(b));
}

function offer(message) {
  pending = true;
  notice.textContent = message;
  button(notice, "恢复最新会话", () => run("restore"));
  button(notice, "清除会话", () => run("clear"));
  refreshButtons();
}

function resetLocal() {
  try {
    if (JSON.parse(localStorage.getItem(storageKey))?.sessionId === sessionId)
      localStorage.removeItem(storageKey);
  } catch {}
  sessionId = null;
  pending = false;
  revision = 0;
  firstMessage = input.value = "";
  chatEl.innerHTML = welcome;
  resultsPanel.hidden = true;
  resultsCards.replaceChildren();
  controls(null, false);
updateJournalBadge();
window.addEventListener("storage", e => {
  if (!e.key || e.key === window.BirdJournal?.STORAGE_KEY) updateJournalBadge();
});
}

function restore(detail) {
  pending = false;
  revision = detail.revision;
  firstMessage = detail.history[0]?.user || "";
  chatEl.innerHTML = welcome;
  for (const h of detail.history) {
    appendMessage("user", h.user);
    appendMessage("bot", h.assistant);
  }
  updateResults(detail.latest || {});
  syncJournal(detail.latest || {});
  controls(detail.latest, detail.can_undo);
  remember();
}

async function request(path, method = "GET", payload) {
  const r = await fetch(API_BASE + path, {
    method, cache: "no-store", signal: AbortSignal.timeout(45000),
    headers: payload ? {"Content-Type":"application/json"} : {},
    body: payload ? JSON.stringify(payload) : undefined
  });
  if (r.status === 429) {
    blockedUntil = Date.now() + (Number(r.headers.get("Retry-After")) || 60) * 1000;
  }
  if (!r.ok) throw Object.assign(new Error(), {status:r.status});
  return r.json();
}

function countdown() {
  const left = Math.ceil((blockedUntil - Date.now()) / 1000);
  notice.textContent = left > 0 ? "请求频繁，" + left + " 秒后可重试" : "现在可以重试。";
  if (left > 0) setTimeout(countdown, 1000);
  else if (pending) offer("请选择会话操作。");
  refreshButtons();
}

function sendMessage(text) {
  if (!pending) return run("chat", text);
}

async function run(action, text, remove) {
  if (busy || Date.now() < blockedUntil) return;
  busy = true;
  refreshButtons();
  notice.textContent = "处理中…";
  const path = "/session/" + encodeURIComponent(sessionId);
  const query = "?revision=" + revision;
  try {
    if (action === "clear") {
      if (sessionId) await request(path + query, "DELETE");
      resetLocal();
    } else if (action === "restore") {
      restore(await request(path));
    } else if (action === "undo") {
      restore(await request(path + "/undo" + query, "POST"));
    } else {
      if (!sessionId) {
        sessionId = (await request("/session/new", "POST")).session_id;
        remember();
      }
      const data = await request("/chat", "POST", {session_id:sessionId, revision, message:text, remove});
      revision = data.revision;
      remember();
      if (!firstMessage) firstMessage = text;
      if (!remove && input.value.trim() === text) input.value = "";
      input.placeholder = "描述你看到的鸟…";
      appendMessage("user", remove ? "移除观察：" + text : text);
      renderResponse(data);
      syncJournal(data);
      controls(data, true);
    }
    if (notice.textContent === "处理中…") notice.replaceChildren();
  } catch (e) {
    if (e.status === 404) {
      const draft = input.value || firstMessage || (action === "chat" ? text : "") || "";
      resetLocal();
      if (action !== "clear") input.value = draft;
      notice.textContent = "会话已过期或被清除，请重新描述。";
    } else if (e.status === 409) {
      offer("会话已在其他页面更新，请先恢复最新记录。");
    } else if (e.status === 429) countdown();
    else if (pending) offer("暂时无法连接，请重试。");
    else {
      notice.textContent = "请求未完成，请检查网络。";
      button(notice, "重试", () => run(action, text, remove));
    }
  } finally {
    busy = false;
    refreshButtons();
    scrollToBottom();
  }
}

resetBtn.onclick = () => {
  if (!sessionId || confirm("清除本次观察和对话，开始新会话？")) run("clear");
};
controls(null, false);
updateJournalBadge();
window.addEventListener("storage", e => {
  if (!e.key || e.key === window.BirdJournal?.STORAGE_KEY) updateJournalBadge();
});
try {
  const saved = JSON.parse(localStorage.getItem(storageKey));
  if (saved?.sessionId) {
    sessionId = saved.sessionId;
    revision = saved.revision;
    offer("发现上次识别记录。");
  }
} catch { notice.textContent = "无法读取上次会话。"; }

window.visualViewport?.addEventListener("resize", () => {
  document.body.style.setProperty("--screen", window.visualViewport.height + "px");
  scrollToBottom();
});
