/* AWDA core: storage, language, stall encoding, stamps, tickets, ledger.
   No server. The visitor's passport lives in their own browser; producers own
   their customer relationship through WhatsApp; results go in a public ledger. */
(function () {
  "use strict";
  const KEY = "awda.v1";
  const TEAM_WA = ""; // optional: team WhatsApp number (digits) for producer registration

  // ---------- language ----------
  const I = window.AWDA_I18N || { en: {}, ar: {} };
  function lang() {
    try { const s = localStorage.getItem("awda.lang"); if (s === "ar" || s === "en") return s; } catch (e) {}
    return (navigator.language || "en").slice(0, 2) === "ar" ? "ar" : "en";
  }
  let L = lang();
  function t(k, vars) {
    let s = (I[L] && I[L][k]) || I.en[k] || k;
    if (vars) for (const v in vars) s = s.split("{" + v + "}").join(vars[v]);
    return s;
  }
  function applyLang() {
    document.documentElement.lang = L;
    document.documentElement.dir = L === "ar" ? "rtl" : "ltr";
    document.querySelectorAll("[data-i18n]").forEach(el => { el.textContent = t(el.dataset.i18n); });
    document.querySelectorAll("[data-i18n-ph]").forEach(el => { el.placeholder = t(el.dataset.i18nPh); });
    const b = document.getElementById("langBtn");
    if (b) b.textContent = L === "ar" ? "English" : "العربية";
  }
  function setLang(x) {
    L = x;
    try { localStorage.setItem("awda.lang", x); } catch (e) {}
    applyLang();
    document.dispatchEvent(new CustomEvent("awda:lang"));
  }

  // ---------- storage ----------
  function load() {
    let s = null;
    try { s = JSON.parse(localStorage.getItem(KEY)); } catch (e) {}
    s = s || {};
    s.stamps = s.stamps || [];
    s.kept = s.kept || [];
    s.tickets = s.tickets || [];
    s.orders = s.orders || [];
    if (!s.visitor) s.visitor = "V-" + rand(4);
    return s;
  }
  function save(s) {
    try {
      // If saved state is unreadable, do not replace it with a fresh passport.
      localStorage.getItem(KEY);
      const raw = JSON.stringify(s);
      localStorage.setItem(KEY, raw);
      return localStorage.getItem(KEY) === raw;
    } catch (_) { return false; }
  }

  // ---------- helpers ----------
  const ALPH = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ";
  function rand(n) {
    const a = new Uint8Array(n);
    (window.crypto || window.msCrypto).getRandomValues(a);
    return Array.from(a, x => ALPH[x % ALPH.length]).join("");
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function digits(s) { return String(s || "").replace(/\D/g, ""); }
  function uaePhone(s) {
    let d = digits(s);
    if (d.startsWith("00")) d = d.slice(2);
    if (d.startsWith("0")) d = "971" + d.slice(1);
    if (d.length === 9 && d.startsWith("5")) d = "971" + d;
    return d;
  }
  function wa(number, text) {
    const n = uaePhone(number);
    return "https://wa.me/" + n + "?text=" + encodeURIComponent(text);
  }
  function fmtDate(d) {
    return new Date(d).toLocaleDateString(L === "ar" ? "ar-AE" : "en-GB", { day: "numeric", month: "short", year: "numeric" });
  }
  function aed(n, withFils = false) {
    const amount = Number(n || 0), fraction = withFils && !Number.isInteger(amount) ? 2 : 0;
    return (L === "ar" ? "" : "AED ") + amount.toLocaleString(L === "ar" ? "ar-AE" : "en-AE",
      { minimumFractionDigits: fraction, maximumFractionDigits: fraction }) + (L === "ar" ? " د.إ" : "");
  }

  // ---------- stall encoding: the stall lives inside its own QR link ----------
  // compact form: {n:name, nA:name ar, w:whatsapp, c:category, tw:town, s:story, i:[[item,price]], r:rafeeq, v:1}
  function b64u(str) {
    const bytes = new TextEncoder().encode(str);
    let bin = ""; bytes.forEach(b => bin += String.fromCharCode(b));
    return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }
  function unb64u(s) {
    s = s.replace(/-/g, "+").replace(/_/g, "/");
    while (s.length % 4) s += "=";
    const bin = atob(s);
    return new TextDecoder().decode(Uint8Array.from(bin, c => c.charCodeAt(0)));
  }
  function encodeStall(o) { return b64u(JSON.stringify(o)); }
  function decodeStall(s) { try { const o = JSON.parse(unb64u(s)); return o && o.n && o.w ? o : null; } catch (e) { return null; } }
  function stallId(o) {
    // stable id from name + number, so the same stall always gives the same stamp
    let h = 2166136261;
    const str = (o.n || "") + "|" + digits(o.w);
    for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); }
    return "x" + (h >>> 0).toString(36);
  }
  function base() { return location.href.replace(/[^/]*([?#].*)?$/, ""); }
  function stallURL(o) { return base() + "s.html#d=" + encodeStall(o); }

  async function json(path) {
    const r = await fetch(path, { cache: "no-cache" });
    if (!r.ok) throw new Error(path + " " + r.status);
    return r.json();
  }
  let _prod = null;
  async function producers() {
    if (!_prod) { try { _prod = await json("data/producers.json"); } catch (e) { _prod = []; } }
    return _prod;
  }

  // ---------- categories ----------
  const CATS = {
    dates: { en: "Dates", ar: "تمور", col: "#8a4b14", glyph: "M12 3c4 0 6 4 6 9s-2 9-6 9-6-4-6-9 2-9 6-9z" },
    honey: { en: "Honey", ar: "عسل", col: "#c97a12", glyph: "M12 2l8 5v10l-8 5-8-5V7z" },
    sadu: { en: "Sadu & crafts", ar: "سدو وحِرف", col: "#a3201c", glyph: "M3 20 12 4l9 16z" },
    food: { en: "Food & sweets", ar: "مأكولات وحلويات", col: "#7a3b8f", glyph: "M4 12a8 8 0 0 0 16 0z M3 11h18" },
    gahwa: { en: "Gahwa & spices", ar: "قهوة وبهارات", col: "#5a3a22", glyph: "M6 4h9l-1 4h3a3 3 0 0 1 0 6h-4l-1 6H8z" },
    perfume: { en: "Oud & perfume", ar: "عود وعطور", col: "#3f4a8a", glyph: "M9 2h6v4l3 3v13H6V9l3-3z" },
    camel: { en: "Camel milk & dairy", ar: "حليب الإبل", col: "#2f6b5a", glyph: "M4 18c2-8 5-11 8-11s4 4 6 4 2-3 2-3v10z" },
    experience: { en: "Experience", ar: "تجربة", col: "#1d6b47", glyph: "M2 20c4-6 7-9 10-9s6 3 10 9z M17 6a2 2 0 1 0 .1 0" },
    other: { en: "Local maker", ar: "منتج محلي", col: "#6e5b4b", glyph: "M12 3l9 9-9 9-9-9z" }
  };
  function cat(k) { const c = CATS[k] || CATS.other; return { key: k in CATS ? k : "other", name: c[L] || c.en, col: c.col, glyph: c.glyph }; }

  const TOWNS = {
    liwa: { en: "Liwa", ar: "ليوا" }, mz: { en: "Madinat Zayed", ar: "مدينة زايد" }, ruwais: { en: "Ruwais", ar: "الرويس" },
    mirfa: { en: "Mirfa", ar: "المرفأ" }, ghayathi: { en: "Ghayathi", ar: "غياثي" }, sila: { en: "Sila", ar: "السلع" },
    dalma: { en: "Dalma Island", ar: "جزيرة دلما" }, jd: { en: "Jebel Dhanna", ar: "جبل الظنة" }, other: { en: "Al Dhafra", ar: "الظفرة" }
  };
  function town(k) { const x = TOWNS[k] || TOWNS.other; return x[L] || x.en; }

  // ---------- passport stamp art (one per stall, deterministic) ----------
  function stampSVG(p, date, seedId) {
    const c = cat(p.c);
    let s = 0; const id = seedId || stallId(p);
    for (let i = 0; i < id.length; i++) s = (s * 31 + id.charCodeAt(i)) >>> 0;
    const shape = s % 3, rot = (s % 17) - 8;
    const raw = String((L === "ar" && p.nA) ? p.nA : p.n).replace(/^[^:]{0,14}:\s*/, "").slice(0, 30);
    const name = esc(raw);
    // wrap into at most two lines of ~14 characters
    const words = raw.split(/\s+/), lines = [""];
    words.forEach(w => { const cur = lines[lines.length - 1]; if ((cur + " " + w).trim().length > 14 && cur && lines.length < 2) lines.push(w); else lines[lines.length - 1] = (cur + " " + w).trim(); });
    const fsz = Math.max(11, Math.min(17, Math.floor(150 / Math.max(...lines.map(x => x.length), 6) * 1.1)));
    const tw = esc(town(p.tw)).toUpperCase();
    const d = esc(fmtDate(date || Date.now()));
    const col = c.col;
    let frame;
    if (shape === 0) frame = `<circle cx="100" cy="100" r="92" fill="none" stroke="${col}" stroke-width="6"/><circle cx="100" cy="100" r="80" fill="none" stroke="${col}" stroke-width="2"/>`;
    else if (shape === 1) frame = `<rect x="10" y="22" width="180" height="156" rx="18" fill="none" stroke="${col}" stroke-width="6"/><rect x="20" y="32" width="160" height="136" rx="12" fill="none" stroke="${col}" stroke-width="2" stroke-dasharray="4 4"/>`;
    else frame = `<path d="M62 12h76l50 50v76l-50 50H62L12 138V62Z" fill="none" stroke="${col}" stroke-width="6"/><path d="M68 26h64l42 42v64l-42 42H68l-42-42V68Z" fill="none" stroke="${col}" stroke-width="2"/>`;
    return `<svg viewBox="0 0 200 200" role="img" aria-label="${name}" style="transform:rotate(${rot}deg);transform-origin:50% 50%;transform-box:fill-box;overflow:visible">
      <defs><filter id="ink${id}"><feTurbulence baseFrequency=".9" numOctaves="1" seed="${s % 50}"/><feColorMatrix values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 -1.6 1.25"/><feComposite in="SourceGraphic" operator="in"/></filter></defs>
      <g filter="url(#ink${id})" fill="${col}">${frame}
      <g transform="translate(82 ${lines.length > 1 ? 36 : 44}) scale(1.5)"><path d="${c.glyph}" fill="${col}"/></g>
      ${lines.map((ln, i) => `<text x="100" y="${(lines.length > 1 ? 98 : 110) + i * (fsz + 3)}" text-anchor="middle" font-size="${fsz}" font-weight="700" font-family="Readex Pro,sans-serif">${esc(ln)}</text>`).join("")}
      <text x="100" y="146" text-anchor="middle" font-size="12" letter-spacing="1" font-family="Readex Pro,sans-serif">${tw}</text>
      <text x="100" y="164" text-anchor="middle" font-size="11" font-family="Readex Pro,sans-serif">${d}</text></g></svg>`;
  }

  // ---------- Awda tickets: rewards that only open off-season ----------
  const TIERS = [
    { need: 3, key: "t1" },
    { need: 5, key: "t2" },
    { need: 8, key: "t3" }
  ];
  // Festival season runs into early January; tickets open 1 Feb and close 31 Oct.
  function window_(from) {
    const d = new Date(from || Date.now());
    // Nov-Dec (festival season): next year's window. Jan-Oct: this year's window.
    const y = d.getFullYear() + (d.getMonth() >= 10 ? 1 : 0);
    return { opens: new Date(y, 1, 1), closes: new Date(y, 9, 31, 23, 59) };
  }
  function checksumRemainder(body) {
    let s = 0;
    for (let i = 0; i < body.length; i++) s = (s * 7 + ALPH.indexOf(body[i]) * (i + 3)) % 1021;
    return s;
  }
  function checksum(body) {
    // Normalize JavaScript's signed remainder only at output. Prior valid suffixes stay the same.
    const index = (checksumRemainder(body) + 1021) % 1021;
    return ALPH[index % 32] + ALPH[Math.floor(index / 32) % 32];
  }
  function newTicket(tierIdx) {
    const body = (tierIdx + 1) + rand(5);
    const w = window_();
    return { code: "AW-" + body + checksum(body), tier: tierIdx, t: Date.now(), opens: +w.opens, closes: +w.closes };
  }
  function checkTicket(code) {
    const m = String(code || "").toUpperCase().replace(/\s/g, "").match(/^AW-?([1-3][2-9A-HJ-NP-Z]{5})([2-9A-HJ-NP-Z]{2})$/);
    if (!m) return null;
    if (checksum(m[1]) !== m[2]) return null;
    return { tier: Number(m[1][0]) - 1 };
  }
  // Repair is only for a known local demo artifact. It is not part of ticket code checking.
  const repairStalls = new Set(["demo-honey", "demo-dates", "demo-sadu"]);
  function planSampleCodeRepair(s) {
    if (!s || !Array.isArray(s.stamps) || !Array.isArray(s.tickets)) return null;
    const found = new Set();
    for (const stamp of s.stamps) {
      if (!repairStalls.has(stamp?.id)) continue;
      if (found.has(stamp.id) || stamp.p?.id !== stamp.id || ![1, true].includes(stamp.p.demo)) return null;
      found.add(stamp.id);
    }
    if (found.size !== repairStalls.size) return null;
    const indexes = [];
    s.tickets.forEach((ticket, index) => { if (ticket?.tier === 0) indexes.push(index); });
    if (indexes.length !== 1) return null;
    const index = indexes[0], ticket = s.tickets[index];
    if (![ticket.t, ticket.opens, ticket.closes].every(Number.isFinite) || ticket.opens > ticket.closes) return null;
    const match = typeof ticket.code === "string" && /^AW-(1[2-9A-HJ-NP-Z]{5})(NaN|2undefined|undefined2)$/.exec(ticket.code);
    if (!match || match[0] !== ticket.code) return null;
    const body = match[1], signed = checksumRemainder(body);
    if (signed >= 0) return null;
    const legacySuffix = String(ALPH[signed % 32] + ALPH[Math.floor(signed / 32) % 32]);
    if (legacySuffix !== match[2]) return null;
    return { index, before: ticket.code, after: "AW-" + body + checksum(body) };
  }

  function repairStoredSampleCode(expected) {
    try {
      // Read the current JSON, not the rendered or normalized Passport snapshot.
      const raw = localStorage.getItem(KEY);
      const state = raw === null ? null : JSON.parse(raw);
      const plan = planSampleCodeRepair(state);
      if (!plan || plan.before !== expected) return { status: "changed" };
      state.tickets[plan.index].code = plan.after;
      const next = JSON.stringify(state);
      if (localStorage.getItem(KEY) !== raw) return { status: "changed" };
      localStorage.setItem(KEY, next);
      if (localStorage.getItem(KEY) !== next) return { status: "failed" };
      return { status: "repaired", code: plan.after };
    } catch (e) {
      return { status: "failed" };
    }
  }

  function syncTickets(s) {
    const n = new Set(s.stamps.map(x => x.id)).size;
    const added = [];
    TIERS.forEach((tr, i) => {
      if (n >= tr.need && !s.tickets.some(k => k.tier === i)) { const k = newTicket(i); s.tickets.push(k); added.push(k); }
    });
    return added;
  }

  // ---------- ledger: the public record of what really happened ----------
  function parseCSV(text, { strict = false } = {}) {
    const rows = []; let row = [], f = "", q = false, endedQuote = false;
    for (let i = 0; i < text.length; i++) {
      const ch = text[i];
      if (q) { if (ch === '"') { if (text[i + 1] === '"') { f += '"'; i++; } else { q = false; endedQuote = true; } } else f += ch; }
      else if (ch === ",") { row.push(f); f = ""; endedQuote = false; }
      else if (ch === "\n" || ch === "\r") { if (ch === "\r" && text[i + 1] === "\n") i++; row.push(f); rows.push(row); row = []; f = ""; endedQuote = false; }
      else if (strict && endedQuote) throw new Error("Unexpected text after quoted CSV field");
      else if (ch === '"') {
        if (strict && f) throw new Error("Unexpected quote in CSV field");
        q = true;
      }
      else f += ch;
    }
    if (strict && q) throw new Error("Unclosed quoted CSV field");
    if (f || row.length || (strict && endedQuote)) { row.push(f); rows.push(row); }
    const head = rows.shift() || [];
    const entries = rows.filter(r => r.some(x => x.trim()) || (strict && r.length > 1));
    if (strict && entries.some(r => r.length !== head.length)) throw new Error("Unexpected CSV row width");
    return entries.map(r => Object.fromEntries(head.map((h, i) => [h.trim(), (r[i] || "").trim()])));
  }
  const FIELD_VALUE_TYPES = ["reorder", "ticket_redeemed", "experience_booked"];
  const TYPES = new Set([...FIELD_VALUE_TYPES, "producer_joined", "keep", "rafeeq_joined"]);
  const fieldDate = s => {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) return false;
    const d = new Date(s + "T00:00:00Z");
    return Number.isFinite(d.getTime()) && d.toISOString().slice(0, 10) === s;
  };
  function validEntry(r) {
    if (!TYPES.has(r.type) || !fieldDate(r.date)) return false;
    if (!r.producer && !(r.type === "rafeeq_joined" && r.rafeeq)) return false;
    if (r.aed && (!/^\d+(?:\.\d{1,2})?$/.test(r.aed) || !Number.isFinite(Number(r.aed)))) return false;
    if (r.type === "reorder") return Number(r.aed) > 0 && Boolean(r.evidence);
    if (r.type === "ticket_redeemed") return Boolean(r.evidence);
    return true;
  }
  function recordedValueRows(rows) {
    return rows.filter(r => FIELD_VALUE_TYPES.includes(r.type) && r.aed !== "");
  }

  async function fieldLedger() {
    const res = await fetch("data/ledger.csv", { cache: "no-cache" });
    if (!res.ok) throw new Error("Ledger unavailable");
    const csv = new TextDecoder("utf-8", { fatal: true }).decode(await res.arrayBuffer());
    const header = csv.split(/\r\n|[\r\n]/, 1)[0].trim();
    if (header !== "date,type,producer,town,rafeeq,aed,evidence,note") throw new Error("Unexpected ledger format");
    const rows = parseCSV(csv, { strict: true });
    if (!rows.every(validEntry)) throw new Error("Incomplete ledger entry");
    return rows;
  }

  async function ledger() {
    try {
      const r = await fetch("data/ledger.csv", { cache: "no-cache" });
      return r.ok ? parseCSV(await r.text()) : [];
    } catch (e) { return []; }
  }

  // ---------- shell: header, footer, toast ----------
  const NAV = [["index.html", "nav.home"], ["passport.html", "nav.passport"], ["explore.html", "nav.explore"], ["join.html", "nav.join"], ["rafeeq.html", "nav.rafeeq"], ["impact.html", "nav.impact"]];
  function shell() {
    const here = location.pathname.split("/").pop() || "index.html";
    const head = document.createElement("header");
    head.className = "noprint";
    head.innerHTML = `<div class="top"><a class="brand" href="index.html"><svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="#a3201c"/><path d="M6 24 16 7l10 17z" fill="#f4ebdd"/><path d="M11 24l5-8.5 5 8.5z" fill="#1d1512"/></svg><span>AWDA <span style="font-weight:400;opacity:.8">عودة</span></span></a>
      <nav aria-label="Main">${NAV.map(([h, k]) => `<a href="${h}"${h === here ? ' aria-current="page"' : ""} data-i18n="${k}"></a>`).join("")}</nav>
      <button class="lang" id="langBtn" type="button"></button></div><div class="sadu"></div>`;
    document.body.prepend(head);
    const foot = document.createElement("footer");
    foot.className = "noprint";
    foot.innerHTML = `<div class="in"><span data-i18n="foot.made"></span><span><a href="verify.html" data-i18n="nav.verify"></a> · <a href="pitch.html">Pitch</a> · <a href="https://github.com/" id="repoLink" data-i18n="foot.code"></a></span></div>`;
    document.body.append(foot);
    const toast = document.createElement("div");
    toast.className = "toast"; toast.id = "toast"; toast.setAttribute("role", "status");
    document.body.append(toast);
    document.getElementById("langBtn").addEventListener("click", () => setLang(L === "ar" ? "en" : "ar"));
    const repo = document.querySelector('meta[name="awda-repo"]');
    if (repo) document.getElementById("repoLink").href = repo.content;
    applyLang();
  }
  let tt;
  function toast(msg) {
    const el = document.getElementById("toast"); if (!el) return;
    el.textContent = msg; el.classList.add("on");
    clearTimeout(tt); tt = setTimeout(() => el.classList.remove("on"), 3200);
  }

  if ("serviceWorker" in navigator && location.protocol === "https:") {
    navigator.serviceWorker.register("sw.js").catch(() => {});
  }

  window.AWDA = {
    t, get lang() { return L; }, setLang, applyLang, load, save, esc, wa, uaePhone, digits, fmtDate, aed, rand,
    encodeStall, decodeStall, stallId, stallURL, base, producers, json, cat, CATS, town, TOWNS, stampSVG,
    TIERS, window: window_, newTicket, checkTicket, planSampleCodeRepair, repairStoredSampleCode, syncTickets, ledger, parseCSV, fieldLedger, recordedValueRows, shell, toast, TEAM_WA
  };
})();
