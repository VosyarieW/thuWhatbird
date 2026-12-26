// Local automatic birding journal shared by identify (index.html) and annual report (annual.html).
// Stores minimal anonymized sighting records in browser localStorage; no chat text is stored.
(function (root) {
  "use strict";

  const STORAGE_KEY = "thuwhatbird.journal.v1";
  const MAX_RECORDS = 2000;
  const DEFAULT_PLACE = "清华大学";

  function localDate(now = new Date()) {
    const y = now.getFullYear();
    const m = String(now.getMonth() + 1).padStart(2, "0");
    const d = String(now.getDate()).padStart(2, "0");
    return `${y}-${m}-${d}`;
  }

  function extractPlace(observations) {
    if (!observations || typeof observations !== "object") return DEFAULT_PLACE;
    for (const [k, v] of Object.entries(observations)) {
      if (k.startsWith("places:") && typeof v === "string" && v.trim()) {
        return v.trim();
      }
    }
    return DEFAULT_PLACE;
  }

  function sanitizeRecord(item) {
    if (!item || typeof item !== "object") return null;
    const sid = typeof item.sid === "string" ? item.sid.trim() : "";
    const date = typeof item.date === "string" && /^\d{4}-\d{2}-\d{2}$/.test(item.date) ? item.date : "";
    const speciesId = typeof item.speciesId === "string" ? item.speciesId.trim() : "";
    if (!sid || !date || !speciesId) return null;
    const place = typeof item.place === "string" && item.place.trim() ? item.place.trim() : DEFAULT_PLACE;
    const speciesName = typeof item.speciesName === "string" && item.speciesName.trim() ? item.speciesName.trim() : speciesId;
    const phase = ["identified", "uncertain", "followup"].includes(item.phase) ? item.phase : "uncertain";
    const candidates = Array.isArray(item.candidates)
      ? item.candidates
          .filter(c => c && typeof c.id === "string" && c.id.trim())
          .slice(0, 5)
          .map(c => ({ id: c.id.trim(), name_cn: String(c.name_cn || c.id).trim() }))
      : [{ id: speciesId, name_cn: speciesName }];
    if (!candidates.some(c => c.id === speciesId)) {
      candidates.unshift({ id: speciesId, name_cn: speciesName });
    }
    return {
      sid,
      date,
      place,
      speciesId,
      speciesName,
      phase,
      candidates,
      manual: Boolean(item.manual),
      updatedAt: Number(item.updatedAt) || Date.now(),
    };
  }

  function read() {
    try {
      const raw = root.localStorage?.getItem(STORAGE_KEY);
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) return [];
      return parsed.map(sanitizeRecord).filter(Boolean);
    } catch {
      return [];
    }
  }

  function write(records) {
    try {
      const trimmed = records.slice(-MAX_RECORDS);
      root.localStorage?.setItem(STORAGE_KEY, JSON.stringify(trimmed));
      return true;
    } catch {
      return false;
    }
  }

  function list() {
    return read();
  }

  function count() {
    return read().length;
  }

  /**
   * Automatically sync the current conversation session into the local journal.
   * - Deduplicates by sessionId (updates the same entry as followups narrow down the species).
   * - Removes the entry if the session drops back to unknown / no candidates.
   * - Keeps existing records intact when starting a new session.
   */
  function syncSession(sessionId, data) {
    if (!sessionId || typeof sessionId !== "string") return null;
    const records = read();
    const idx = records.findIndex(r => r.sid === sessionId);
    const candidates = Array.isArray(data?.candidates) ? data.candidates : [];
    const phase = data?.phase;

    if (!candidates.length || phase === "unknown") {
      if (idx !== -1) {
        records.splice(idx, 1);
        write(records);
      }
      return null;
    }

    const top = candidates[0];
    if (!top?.id) return null;
    const prev = idx !== -1 ? records[idx] : null;
    const topChoices = candidates.slice(0, 3).map(c => ({
      id: String(c.id),
      name_cn: String(c.name_cn || c.id),
    }));

    const next = {
      sid: sessionId,
      date: prev?.date || localDate(),
      place: extractPlace(data.observations),
      speciesId: String(top.id),
      speciesName: String(top.name_cn || top.id),
      phase: ["identified", "uncertain", "followup"].includes(phase) ? phase : "uncertain",
      candidates: topChoices,
      manual: false,
      updatedAt: Date.now(),
    };

    if (idx !== -1) records[idx] = next;
    else records.push(next);
    write(records);
    return next;
  }

  function updateSpecies(sid, speciesId, speciesName) {
    const records = read();
    const rec = records.find(r => r.sid === sid);
    if (!rec || !speciesId) return false;
    rec.speciesId = speciesId;
    rec.speciesName = speciesName || rec.candidates.find(c => c.id === speciesId)?.name_cn || speciesId;
    rec.manual = true;
    rec.updatedAt = Date.now();
    return write(records);
  }

  function remove(sid) {
    const records = read();
    const next = records.filter(r => r.sid !== sid);
    if (next.length === records.length) return false;
    return write(next);
  }

  function clear() {
    try {
      root.localStorage?.removeItem(STORAGE_KEY);
      return true;
    } catch {
      return false;
    }
  }

  function toAnnualRows(guideMap) {
    return read()
      .filter(r => !guideMap || guideMap.has(r.speciesId))
      .map(r => [r.date, r.place, r.speciesId, null, "chat:" + r.sid, "in"]);
  }

  function toCsv(guideMap) {
    const esc = v => {
      const s = String(v ?? "");
      return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const header = ["观测日期", "观测地点", "鸟种中文名", "数量", "报告编号"];
    const lines = [header.join(",")];
    for (const r of read()) {
      const name = guideMap?.get(r.speciesId)?.name_cn || r.speciesName;
      lines.push([r.date, r.place, name, "", "CHAT-" + r.sid.slice(0, 8)].map(esc).join(","));
    }
    return "\ufeff" + lines.join("\r\n");
  }

  root.BirdJournal = {
    STORAGE_KEY,
    list,
    count,
    syncSession,
    updateSpecies,
    remove,
    clear,
    toAnnualRows,
    toCsv,
  };
})(typeof window !== "undefined" ? window : globalThis);
