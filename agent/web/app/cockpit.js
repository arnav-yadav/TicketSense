/* TicketSense: the advisor's desk. Plain JS, no build step.
   Security: thread text is untrusted. It only ever reaches the page through textContent / DOM nodes
   (never innerHTML), so a message cannot inject markup or script into the advisor's screen.
   Words: every label comes from strings.js (English, Hindi, Hinglish). Summaries and ready replies are
   built here from the ticket by code: no AI call, the same every time. */
(() => {
  "use strict";
  const STR = window.DESK_STRINGS, REP = window.DESK_REPLIES;
  const $ = (s, root = document) => root.querySelector(s);
  const el = (tag, attrs = {}, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v === true ? "" : v);
    }
    for (const c of kids.flat()) if (c != null && c !== false) n.append(c.nodeType ? c : document.createTextNode(String(c)));
    return n;
  };
  const put = (node, ...kids) => node.replaceChildren(...kids.flat().filter(k => k != null && k !== false));
  const svg = (paths, size = 18, sw = 1.7) => {
    const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    s.setAttribute("width", size); s.setAttribute("height", size); s.setAttribute("viewBox", "0 0 16 16");
    s.setAttribute("aria-hidden", "true"); s.setAttribute("fill", "none"); s.setAttribute("stroke", "currentColor");
    s.setAttribute("stroke-width", sw); s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round");
    for (const d of paths) { const p = document.createElementNS(s.namespaceURI, "path"); p.setAttribute("d", d); s.append(p); }
    return s;
  };
  const ICON = {
    call: ["M5.2 2.2 3.4 2.5c-.7.1-1.2.8-1.1 1.5.6 4.9 4.8 9.1 9.7 9.7.7.1 1.4-.4 1.5-1.1l.3-1.8c.1-.5-.2-1-.7-1.2l-2-.8c-.4-.2-.9 0-1.2.3l-.6.8c-1.6-.8-2.9-2.1-3.7-3.7l.8-.6c.3-.3.5-.8.3-1.2l-.8-2c-.2-.5-.7-.8-1.2-.7z"],
    reply: ["M2.5 4a1.5 1.5 0 0 1 1.5-1.5h8A1.5 1.5 0 0 1 13.5 4v5.5A1.5 1.5 0 0 1 12 11H7l-3.2 2.6V11H4a1.5 1.5 0 0 1-1.5-1.5z", "M5.3 6.8h.1M8 6.8h.1M10.7 6.8h.1"],
    booked: ["M2.5 3.8h11v9.7h-11z", "M2.5 6.6h11", "M5.3 2.2v2.6M10.7 2.2v2.6", "M5.8 10.1l1.5 1.5 3-3"],
    lead: ["M8.6 2.2h4.6a.6.6 0 0 1 .6.6v4.6L7.6 13.6a1 1 0 0 1-1.4 0l-3.8-3.8a1 1 0 0 1 0-1.4z", "M11 5.1h.1"],
    done: ["M3 8.4l3.1 3.1L13 4.6"],
    shield: ["M8 1.8 2.8 3.8v4c0 3.1 2.2 5.4 5.2 6.4 3-1 5.2-3.3 5.2-6.4v-4L8 1.8z", "M8 5.2v3.6", "M8 10.9v.1"],
    hand: ["M5 8V3.6a1 1 0 0 1 2 0V7.5", "M7 7V2.8a1 1 0 0 1 2 0V7", "M9 7V3.6a1 1 0 0 1 2 0V9", "M5 8.2 4.1 7.3a1 1 0 0 0-1.5 1.3l2.6 3.6c.8 1.1 2 1.8 3.4 1.8h.4A3 3 0 0 0 12 11V6.2a1 1 0 0 0-1-1"],
    copy: ["M5.5 5.5h7.5v7.5H5.5z", "M3 10.5V3h7.5"],
    next: ["M3 8h10", "M9 4l4 4-4 4"],
    back: ["M10 3 5 8l5 5"],
    user: ["M8 8a2.8 2.8 0 1 0 0-5.6A2.8 2.8 0 0 0 8 8z", "M2.5 14c.6-2.6 2.8-4 5.5-4s4.9 1.4 5.5 4"],
    car: ["M2.5 10.5h11v-2l-1.6-3.6H4.1L2.5 8.5v2z", "M4 10.5v1.6M12 10.5v1.6", "M4.6 8.2h.1M11.3 8.2h.1"],
    quote: ["M3 9.5h3.2V13H3V9.5zm0 0C3 6.5 4 4.5 6.2 3.5", "M9.8 9.5H13V13H9.8V9.5zm0 0c0-3 1-5 3.2-6"],
    note: ["M3 2.5h7.5L13 5v8.5H3z", "M5.5 7h5M5.5 9.5h5M5.5 12h3"],
    alert: ["M8 2 1.5 13.5h13L8 2z", "M8 6.5v3", "M8 11.6v.1"],
    spark: ["M8 2v3M8 11v3M2 8h3M11 8h3"],
    sun: ["M8 10.8A2.8 2.8 0 1 0 8 5.2a2.8 2.8 0 0 0 0 5.6z", "M8 1.5v1.3M8 13.2v1.3M1.5 8h1.3M13.2 8h1.3M3.4 3.4l.9.9M11.7 11.7l.9.9M3.4 12.6l.9-.9M11.7 4.3l.9-.9"],
    moon: ["M13.2 9.6A5.6 5.6 0 0 1 6.4 2.8a5.6 5.6 0 1 0 6.8 6.8z"],
  };

  /* ---------- language ---------- */
  let LANG = (() => { const l = new URLSearchParams(location.search).get("lang") || (() => { try { return localStorage.getItem("desk-lang"); } catch (e) { return null; } })(); return l === "hi" || l === "hl" ? l : "en"; })();
  const t = (k, ...a) => { const v = STR[LANG][k] ?? STR.en[k]; return typeof v === "function" ? v(...a) : (v ?? k); };
  const loc = () => STR[LANG]._locale;
  const REDUCE = matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- the five situations ---------- */
  const SIT = ["call", "reply", "booked", "lead", "done"];
  const has = v => v && v !== "none";
  // what the agent decided, before the advisor touched it (done / passed on)
  function baseSit(r) {
    if (has(r.escalation)) return "call";
    if (r.booking === "awaiting_customer" || r.needs_human) return "reply";
    if (r.booking === "booked") return "booked";
    if (r.intent && r.intent !== "other") return "reply";  // status, bill, insurance, cancel, complaint: they wait for an answer
    if (has(r.lead)) return "lead";                   // a buyer with no service question
    return "done";                                    // not a service request: nothing to do
  }
  const sitOf = r => (r.done || r.handover) ? "done" : baseSit(r);
  const autoDone = r => !r.done && !r.handover && baseSit(r) === "done";
  function replyKind(r) {
    if (r.slot_rejected) return "full";
    if (r.booking === "awaiting_customer") return !r.slot_date ? "noDate" : !r.slot_window ? "noWindow" : "full";
    if (r.needs_human) return "unclear";
    return null;
  }
  const fmtDate = iso => {
    if (!iso) return null;
    const d = new Date(iso + "T00:00:00+05:30");
    return d.toLocaleDateString(loc(), { weekday: "short", day: "numeric", month: LANG === "hi" ? "long" : "short", timeZone: "Asia/Kolkata" });
  };
  function whyLine(r) {
    const b = baseSit(r);
    if (b === "call") return t("why_" + r.escalation);
    if (b === "reply") { const k = replyKind(r); return t(k ? "why_" + k : STR.en["why_" + r.intent] ? "why_" + r.intent : "why_answer"); }
    if (b === "booked") return t("why_booked", fmtDate(r.slot_date), t("win_" + r.slot_window));
    if (b === "lead") return t("why_lead", t("lead_" + r.lead));
    return t("why_nothing");
  }
  const wants = r => {
    const i = t("intent_" + (r.intent || "other"));
    return r.issue && r.issue !== "none" && r.issue !== "other" ? `${i} · ${t("issue_" + r.issue)}` : i;
  };

  const S = { items: [], filter: "open", q: "", sel: null, detail: null, metrics: null, pending: [], view: "desk", replyLang: null, offline: false };
  const api = async (path, opts) => {
    try {
      const r = await fetch(path, opts);
      let body = null; try { body = await r.json(); } catch (e) {}
      return { ok: r.ok, status: r.status, body, headers: r.headers };
    } catch (e) { return { ok: false, status: 0, body: null, headers: new Headers() }; }
  };

  /* ---------- time ---------- */
  const AGO = {
    en: { now: "just now", m: n => `${n} min ago`, h: n => `${n} h ago`, d: n => `${n} d ago` },
    hi: { now: "अभी", m: n => `${n} मिनट पहले`, h: n => `${n} घंटे पहले`, d: n => `${n} दिन पहले` },
    hl: { now: "abhi", m: n => `${n} min pehle`, h: n => `${n} ghante pehle`, d: n => `${n} din pehle` },
  };
  const ago = s => {
    const d = Date.now() / 1000 - s, a = AGO[LANG];
    return d < 60 ? a.now : d < 3600 ? a.m(Math.floor(d / 60)) : d < 86400 ? a.h(Math.floor(d / 3600)) : a.d(Math.floor(d / 86400));
  };
  const fmtTime = ts => {
    if (!ts) return "";
    const d = new Date(ts); if (isNaN(d)) return "";
    return d.toLocaleString(loc(), { weekday: "short", day: "numeric", month: LANG === "hi" ? "long" : "short", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" });
  };
  const CHANNEL = { sms: "SMS", whatsapp: "WhatsApp", email: "Email", call: "Call" };
  const chan = c => CHANNEL[c] || c || "";
  const fmtShort = ts => {   // the list: "16 Jan, 17:33" (Hindi: "16 जनवरी, 17:33"), no weekday, so names keep their room
    const d = new Date(ts || ""); if (isNaN(d)) return "";
    const day = d.toLocaleDateString(loc(), { day: "numeric", month: LANG === "hi" ? "long" : "short", timeZone: "Asia/Kolkata" });
    return day + ", " + d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" });
  };
  const when = r => r.source === "replay" ? fmtShort(r.last_ts) : ago(r.ts);
  const sec = ms => ms == null ? "—" : ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`;

  /* ---------- static words ---------- */
  function paintWords() {
    document.documentElement.lang = LANG === "hi" ? "hi" : LANG === "hl" ? "hi-Latn" : "en";
    document.querySelectorAll("[data-t]").forEach(n => { n.textContent = t(n.dataset.t); });
    document.querySelectorAll("#langs button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.lang === LANG)));
    $("#langs").setAttribute("aria-label", t("language"));
    $("#q").placeholder = t("search");
    $("#try").setAttribute("aria-label", t("tryMsg")); $("#try").title = t("tryMsg");
    $("#helpbtn").setAttribute("aria-label", t("help"));
    paintGrade();
  }
  function setLang(l) {
    LANG = l; S.replyLang = null;
    try { localStorage.setItem("desk-lang", l); } catch (e) {}
    paintWords(); renderAll(); if (S.detail) renderDetail();
  }
  $("#langs").addEventListener("click", e => { const b = e.target.closest("button[data-lang]"); if (b) setLang(b.dataset.lang); });

  /* ---------- theme ---------- */
  const gradeBtn = $("#grade");
  function paintGrade() {
    const g = document.documentElement.dataset.grade;
    gradeBtn.replaceChildren(svg(g === "dark" ? ICON.sun : ICON.moon, 18));
    gradeBtn.setAttribute("aria-label", g === "dark" ? t("themeLight") : t("themeDark"));
    gradeBtn.title = gradeBtn.getAttribute("aria-label");
    $('meta[name="theme-color"]').setAttribute("content", g === "dark" ? "#0e1017" : "#f3efea");
  }
  function toggleGrade() {
    const g = document.documentElement.dataset.grade === "dark" ? "light" : "dark";
    document.documentElement.dataset.grade = g;
    try { localStorage.setItem("desk-theme", g); } catch (e) {}
    paintGrade();
    if (S.view === "tech" && S.detail) renderDetail();
  }
  gradeBtn.addEventListener("click", toggleGrade);

  /* ---------- summary + tiles ---------- */
  // "Might buy" counts every open customer who may buy, whatever else they need: the tile is a sales
  // filter; the other four tiles split customers by the one thing to do next.
  const isBuyer = r => sitOf(r) !== "done" && has(r.lead);
  const inTile = (r, f) => f === "open" ? sitOf(r) !== "done" : f === "lead" ? isBuyer(r) : sitOf(r) === f;
  const counts = () => { const c = {}; SIT.forEach(s => { c[s] = S.items.filter(r => inTile(r, s)).length; }); return c; };
  function renderSummary() {
    const c = counts(), h = new Date().toLocaleString("en-GB", { hour: "numeric", hour12: false, timeZone: "Asia/Kolkata" });
    const greet = +h < 12 ? t("greetMorning") : +h < 17 ? t("greetAfternoon") : t("greetEvening");
    const line = c.call ? t("sumCall", c.call) : c.reply ? t("sumReply", c.reply) : c.booked ? t("sumBooked", c.booked) : c.lead ? t("sumLead", c.lead) : t("sumNone");
    const g = $("#greet"), day = new Date().toLocaleDateString(loc(), { weekday: "short", day: "numeric", month: "short", timeZone: "Asia/Kolkata" });
    const hello = greet.replace(/[.।!]\s*$/, ""), txt = S.offline ? t("offline") : [hello, day, line].join("|");
    if (g.dataset.txt !== txt) {
      g.dataset.txt = txt;
      g.classList.toggle("off", S.offline);
      if (S.offline) put(g, t("offline"));
      else {
        const blur = !S.greeted && !REDUCE; S.greeted = true;   // the hello blurs into focus word by word, once per visit
        put(g, el("span", { class: "hi" + (blur ? " blur-in" : "") },
          el("span", { class: "hello" }, hello.split(" ").map((w, i) => el("span", { class: "w", style: `--i:${i}`, text: w + " " }))),
          el("span", { class: "day", text: day })), el("span", { class: "do", text: line }));
      }
    }
    const open = S.items.filter(r => inTile(r, "open")).length;  // "everyone open" sits with the other filters, so nothing jumps
    put($("#tiles"), el("button", { type: "button", id: "tile-open", class: "tile s-open" + (open ? "" : " zero"), "aria-pressed": String(S.filter === "open"),
      onclick: () => setFilter("open") }, el("span", { class: "ico" }), el("span", { class: "n", text: open }), el("span", { class: "w", text: t("allOpen") })),
    SIT.map(s => el("button", {
      type: "button", id: "tile-" + s, class: `tile s-${s}` + (c[s] ? "" : " zero") + (s === "lead" ? " tile--cross" : ""), "aria-pressed": String(S.filter === s),
      title: s === "lead" ? t("tileAlso") : null,
      onclick: () => setFilter(S.filter === s ? "open" : s),
    }, el("span", { class: "ico" }, svg(ICON[s], 20, 1.9)), el("span", { class: "n", text: c[s] }), el("span", { class: "w", text: t("sit_" + s) }))));
    // the big count tiles: the morning at a glance; each one filters the list like its chip
    put($("#stats"), ["call", "reply", "booked", "lead"].map(s => el("button", {
      type: "button", class: `stat s-${s}` + (c[s] ? "" : " zero"), "aria-pressed": String(S.filter === s),
      onclick: () => setFilter(S.filter === s ? "open" : s),
    }, el("span", { class: "n", text: c[s] }), el("span", { class: "w" }, svg(ICON[s], 14, 2.2), t("sit_" + s)),
      el("span", { class: "bar", "aria-hidden": "true" }, el("i", { style: `width:${open ? Math.round(100 * c[s] / open) : 0}%` })))));
    if (!S.counted && S.items.length) { S.counted = true; if (!REDUCE) countUp([...document.querySelectorAll("#stats .stat .n")]); }
  }
  // the tile numbers count up from 0 once, when the list first arrives
  function countUp(nodes) {
    const ends = nodes.map(n => +n.textContent), t0 = performance.now();
    const step = now => {
      const k = Math.min(1, (now - t0) / 800), e = 1 - Math.pow(1 - k, 3);
      nodes.forEach((n, i) => { if (n.isConnected) n.textContent = Math.round(ends[i] * e); });
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
  function setFilter(f) { S.filter = f; S.enterList = true; renderSummary(); renderList(); }

  /* ---------- list ---------- */
  const matches = r => {
    if (!S.q) return true;
    const hay = [r.customer, r.vehicle, r.reg, r.snippet, r.thread_id].join(" ").toLowerCase();
    return S.q.toLowerCase().split(/\s+/).every(w => hay.includes(w));
  };
  const order = (a, b) => SIT.indexOf(sitOf(a)) - SIT.indexOf(sitOf(b)) || (b.ts - a.ts);
  const visible = () => S.items.filter(r => inTile(r, S.filter)).filter(matches).sort(order);

  function row(r) {
    const s = sitOf(r), b = baseSit(r);
    return el("li", {
      class: `row s-${s}`, id: "row-" + r.trace_id, tabindex: "0", role: "button", "aria-current": String(S.sel === r.trace_id),
      onclick: () => select(r.trace_id, true), onkeydown: e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(r.trace_id, true); } },
    },
      el("span", { class: "ico ico--sm" }, svg(ICON[s], 17, 1.9)),
      el("div", { class: "who", text: r.customer || t("unknownName") }),
      el("div", { class: "when", text: when(r) }),
      el("div", { class: "pills" },
        el("span", { class: `pill pill--sit s-${s}` }, svg(ICON[s], 13, 2), r.handover ? t("passed") : t("sit_" + s)),
        has(r.escalation) ? el("span", { class: "pill pill--crit" }, svg(ICON.alert, 12, 2), t("pill_" + r.escalation)) : null,
        r.injection ? el("span", { class: "pill pill--crit", title: t("shield") }, svg(ICON.shield, 12, 2), t("pill_injection")) : null,
        s !== "lead" && has(r.lead) ? el("span", { class: "pill pill--lead" }, svg(ICON.lead, 12, 2), t("sit_lead")) : null,
        b !== "done" ? el("span", { class: "pill pill--about", text: wants(r) }) : null),
      el("div", { class: "car", text: r.vehicle || t("noCar") }));
  }
  function pendingRow(p) {
    const failed = !!p.error;
    return el("li", { class: "row row--pending" + (failed ? " row--failed" : "") },
      el("span", { class: "ico ico--sm", style: "background:var(--panel-2)" }, failed ? svg(ICON.alert, 16) : el("span", { class: "spin" })),
      el("div", { class: "who", text: p.name || t("tryMsg") }),
      el("div", { class: "when", text: failed ? "" : `${Math.round((Date.now() - p.t0) / 1000)} s` }),
      el("div", { class: "what", text: failed ? p.error : t("reading") }),
      failed ? el("div", { class: "car" }, el("button", { class: "btn btn--quiet", type: "button", style: "min-height:32px", onclick: e => { e.stopPropagation(); S.pending = S.pending.filter(x => x !== p); renderList(); } }, t("dismiss")))
        : el("div", { class: "car", text: p.snippet }));
  }
  function renderList() {
    const rows = visible(), list = $("#list");
    put($("#showing"),
      el("span", { text: `${t("showing")}: ${S.filter === "open" ? t("allOpen") : t("sit_" + S.filter)} (${rows.length})` }),);
    if (!rows.length && !S.pending.length) {
      const allDone = S.filter === "open" && !S.q;
      put(list, el("li", { class: "empty" },
        el("span", { class: "ico ico--lg s-done" }, svg(ICON.done, 26, 2)),
        el("b", { text: allDone ? t("sumNone") : t("emptyFilter") })));
      return;
    }
    put(list, S.pending.map(pendingRow), rows.map(row));
    if (S.enterList !== false && !REDUCE && rows.length) {
      S.enterList = false;
      [...list.children].slice(0, 14).forEach((li, i) => li.style.setProperty("--i", i));
      list.classList.remove("list--enter"); void list.offsetWidth; list.classList.add("list--enter");
      clearTimeout(S.enterT); S.enterT = setTimeout(() => list.classList.remove("list--enter"), 1100);
    }
  }
  const renderAll = () => { renderSummary(); renderList(); };

  /* ---------- highlights: the exact words behind each flag ---------- */
  const PRIORITY = { injection: 0, escalation: 1, lead: 2, slot: 3, vehicle: 4 };
  const KEYC = { injection: "var(--call)", escalation: "var(--call)", lead: "var(--lead)", slot: "var(--booked)", vehicle: "var(--ink-2)" };
  const escRe = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  function needles(d) {
    const out = [], ev = d.evidence || {}, ex = d.extraction || {};
    const add = (kind, text, loose) => { if (text && String(text).trim().length >= 2) out.push({ kind, text: String(text).trim(), loose }); };
    add("injection", ev.injection); add("escalation", ev.escalation);
    (ev.lead || []).forEach(q => add("lead", q));
    if (ex.slot) add("slot", ex.slot.phrase);
    (ex.models_mentioned || []).forEach(m => add("vehicle", m));
    (ex.regs_mentioned || []).forEach(r => add("vehicle", r, true));
    return out;
  }
  function findRanges(text, ns) {
    const hits = [];
    for (const n of ns) {
      const re = n.loose ? new RegExp(n.text.split("").map(escRe).join("[\\s.-]*"), "i") : new RegExp(escRe(n.text).replace(/\s+/g, "\\s+"), "i");
      const m = re.exec(text);
      if (m) hits.push({ start: m.index, end: m.index + m[0].length, kind: n.kind });
    }
    hits.sort((a, b) => a.start - b.start || PRIORITY[a.kind] - PRIORITY[b.kind]);
    const kept = [];
    for (const h of hits) if (!kept.length || h.start >= kept[kept.length - 1].end) kept.push(h);
    return kept;
  }
  function highlighted(text, ns, seen, label) {
    const frag = document.createDocumentFragment(); let at = 0;
    for (const h of findRanges(text, ns)) {
      frag.append(text.slice(at, h.start)); seen.add(h.kind);
      frag.append(el("mark", { class: "hl hl--" + h.kind, title: label(h.kind) }, text.slice(h.start, h.end), el("span", { class: "sr", text: ` (${label(h.kind)})` })));
      at = h.end;
    }
    frag.append(text.slice(at));
    return frag;
  }
  function messages(d, label, words, onlyLast) {
    let msgs = (d.thread || {}).messages || [];
    const ns = needles(d), seen = new Set();
    if (onlyLast) { const c = msgs.filter(m => m.sender === "customer" && m.type !== "forwarded"); msgs = c.length ? [c[c.length - 1]] : msgs.slice(-1); }
    const list = el("div", { class: "msgs" }, msgs.map(m => {
      const who = m.sender === "dealer" ? "dealer" : "customer";
      return el("div", { class: `msg msg--${who}` + (m.type === "forwarded" ? " msg--forwarded" : "") },
        el("div", { class: "by" }, el("b", { text: words(who) }), el("span", { text: [chan(m.channel), fmtTime(m.ts)].filter(Boolean).join(" · ") }),
          m.type === "forwarded" ? el("span", { class: "tag", text: words("forwarded") }) : null),
        el("div", { class: "bubble", lang: msgLang(m.text || "") }, highlighted(m.text || "", ns, seen, label)));
    }));
    const kinds = [...seen].sort((a, b) => PRIORITY[a] - PRIORITY[b]);
    const key = kinds.length ? el("div", { class: "key" }, kinds.map(k => el("span", {}, el("i", { style: `background:${KEYC[k]}` }), label(k)))) : null;
    return [key, list];
  }

  /* ---------- open one customer ---------- */
  async function select(id, focusDetail) {
    if (!id) return;
    S.sel = id; S.replyLang = null;
    history.replaceState(null, "", location.search + "#/t/" + id);
    document.querySelectorAll(".row[aria-current='true']").forEach(r => r.setAttribute("aria-current", "false"));
    $("#row-" + id)?.setAttribute("aria-current", "true");
    $("#row-" + id)?.scrollIntoView({ block: "nearest" });
    if (focusDetail) $("#work").dataset.view = "detail";
    put($("#detail"), el("div", { class: "focus" }, [70, 40, 90, 60].map(w => el("div", { class: "skeleton", style: `width:${w}%;height:22px` }))));
    const r = await api("/api/trace/" + encodeURIComponent(id));
    if (S.sel !== id) return;
    if (!r.ok) { S.detail = null; put($("#detail"), el("div", { class: "empty" }, el("b", { text: t("cantOpen") }))); return; }
    S.detail = r.body;
    renderDetail();
    $("#detail").scrollTop = 0;
    if (focusDetail && S.booted) ($("#main") || $("#detail h1"))?.focus({ preventScroll: true });
  }
  const item = () => S.items.find(i => i.trace_id === S.sel);
  const renderDetail = () => (S.view === "tech" ? renderTech() : renderDesk());

  // the customer's language, from how they wrote: Devanagari → Hindi, Roman Hindi words → Hinglish
  const HINGLISH = /\b(hai|hain|kal|parso|karna|karni|karwana|karwani|chahiye|kya|kyun|nahi|nahin|mera|meri|mujhe|gaadi|gadi|bhai|ji|kab|kitna|kitne|hoga|karo|abhi|subah|shaam|dopahar|aaj|haan|theek|bhaiya|wala|wali|se|ko|ka|ki)\b/gi;
  const msgLang = txt => /[\u0900-\u097F]/.test(txt) ? "hi" : (txt.match(HINGLISH) || []).length >= 2 ? "hi-Latn" : "en";
  function custLang(d) {
    const txt = ((d.thread || {}).messages || []).filter(m => m.sender !== "dealer" && m.type !== "forwarded").map(m => m.text || "").join(" ");
    if (/[ऀ-ॿ]/.test(txt)) return "hi";
    return (txt.match(HINGLISH) || []).length >= 2 ? "hl" : "en";
  }
  function replyText(r, d, lang) {
    const R = REP[lang], tk = d.ticket_out || {}, v = tk.vehicle || {}, b = baseSit(r);
    const first = (r.customer || "").trim().split(/\s+/)[0] || "";
    const S2 = STR[lang], date = iso => iso ? new Date(iso + "T00:00:00+05:30").toLocaleDateString(S2._locale, { weekday: "long", day: "numeric", month: "long", timeZone: "Asia/Kolkata" }) : "";
    const vars = { g: R.g(first), car: v.model || R.car, date: date(r.slot_date), win: S2["win_" + r.slot_window] || "",
      ticket: (tk.booking || {}).ticket_id || "", lead: S2["lead_" + r.lead] || "" };
    let k;
    if (b === "call") k = r.escalation === "safety_risk" ? "safety" : "call";
    else if (b === "booked") k = "booked";
    else if (b === "lead") k = "lead";
    else if (b === "reply") k = replyKind(r) || (R[r.intent] ? r.intent : "other");
    else return null;
    return R[k](vars);
  }

  function phoneChip(num) {
    const b = el("button", { class: "phone", type: "button", title: t("copyNum"), "aria-label": `${t("copyNum")}: ${num}`, onclick: async () => {
      try { await navigator.clipboard.writeText(num); } catch (e) {}
      b.classList.add("ok"); setTimeout(() => b.classList.remove("ok"), 1500);
    } }, svg(ICON.call, 18, 1.9), el("span", { class: "mono", text: num.replace(/^\+91(\d{5})(\d{5})$/, "+91 $1 $2") }), svg(ICON.copy, 15));
    return b;
  }
  function renderDesk() {
    const d = S.detail, r = item() || {}, s = sitOf(r), b = baseSit(r), tk = d.ticket_out || {}, v = tk.vehicle || {};
    const msgs = (d.thread || {}).messages || [], cust = msgs.find(m => m.sender === "customer") || {};
    const name = (d.customer && d.customer.name) || r.customer || t("unknownName");
    const back = el("button", { class: "btn btn--quiet back", type: "button", onclick: () => { $("#work").dataset.view = "list"; } }, svg(ICON.back, 16), t("back"));
    const banner = el("div", { class: `banner s-${s}` },
      el("span", { class: "ico ico--lg" }, svg(ICON[s], 26, 1.9)),
      el("div", {}, el("div", { class: "sit", text: t("sit_" + s) }), el("p", { class: "why", text: r.handover ? t("passed") : whyLine(r) })));
    const person = el("div", { class: "person" },
      el("h1", { text: name }),
      v.reg_number ? el("span", { class: "plate", title: t("lblCar") }, el("span", { class: "ind", text: "IND" }), el("span", { class: "no", text: v.reg_number })) : null,
      el("div", { class: "meta" },
        el("span", { text: v.model || t("noCar") }),
        el("span", { text: [chan(cust.channel), fmtTime(cust.ts)].filter(Boolean).join(" · ") }),
        d.source === "replay" ? el("span", { class: "tag", title: "A message from the test set, shown so the demo is not empty", text: t("sample") }) : null),
      cust.phone ? phoneChip(cust.phone) : null);
    const facts = el("dl", { class: "facts" },
      el("dt", { text: t("lblWants") }), el("dd", { text: wants(r) }),
      r.slot_date ? [el("dt", { text: r.booking === "booked" ? t("lblDate") : t("lblAsked") }),
        el("dd", { text: [fmtDate(r.slot_date), r.slot_window ? t("win_" + r.slot_window) : null].filter(Boolean).join(", ") + (r.booking !== "booked" && replyKind(r) === "full" ? ` (${t("notFree")})` : "") })] : null,
      (tk.booking || {}).ticket_id ? [el("dt", { text: t("lblTicket") }), el("dd", { class: "mono", text: tk.booking.ticket_id })] : null);
    const notes = [
      b !== "lead" && has(r.lead) ? el("div", { class: "note note--lead" }, svg(ICON.lead, 18), t("why_lead", t("lead_" + r.lead))) : null,
      r.injection ? el("div", { class: "note" }, svg(ICON.shield, 18), t("shield")) : null,
      d.handover ? el("div", { class: "note" }, svg(ICON.hand, 18), el("span", {}, el("b", { text: t("passed") }), d.handover.note ? ": " + d.handover.note : "")) : null,
    ];
    let actions = null, reply = null, copyBtn = null;
    if (b !== "done" && s !== "done") {
      const lang = S.replyLang || custLang(d), text = replyText(r, d, lang);
      if (text) {
        copyBtn = el("button", { class: "btn copy-btn", type: "button", "aria-label": t("copyReply"), onclick: async () => {
          try { await navigator.clipboard.writeText(text); } catch (e) { const ta = el("textarea", { style: "position:fixed;opacity:0" }); ta.value = text; document.body.append(ta); ta.select(); document.execCommand("copy"); ta.remove(); }
          copyBtn.classList.add("is-done"); put(copyBtn, svg(ICON.done, 16, 2.4), t("copied"));
          setTimeout(() => { copyBtn.classList.remove("is-done"); put(copyBtn, svg(ICON.copy, 16), t("copy")); }, 1800);
        } }, svg(ICON.copy, 16), t("copy"));
        reply = el("section", { class: "reply", "aria-label": t("readyReply") },
          el("header", {}, el("div", { class: "reply-top" }, el("h2", { text: t("readyReply") }), copyBtn),
            el("div", { class: "chips", role: "group", "aria-label": t("replyIn") }, el("span", { class: "lbl", text: t("replyIn") + ":" }), ["en", "hi", "hl"].map(l => el("button", {
              type: "button", "aria-pressed": String(l === lang), lang: l === "hi" ? "hi" : l === "hl" ? "hi-Latn" : "en",
              onclick: () => { S.replyLang = l; renderDesk(); },
            }, STR[l]._name)))),
          el("blockquote", { lang: lang === "hi" ? "hi" : lang === "hl" ? "hi-Latn" : "en", text }),
          el("div", { class: "foot" }, el("span", { text: t("replyNote") })));
      }
    }
    if (!autoDone(r)) {
      const main = el("button", { class: `btn btn--main s-${s}`, type: "button", id: "main", onclick: mainStep },
        svg(s === "done" ? ICON.back : ICON.done, 20, 2.2), t("main_" + s));
      actions = el("div", { class: "actions" }, main,
        s !== "done" ? el("button", { class: "btn", type: "button", onclick: openPass }, svg(ICON.hand, 18), t("passOn")) : null,
        nextButton());
    }
    const label = k => t("key_" + k), words = k => t(k);
    const convo = el("section", { class: "convo", "aria-label": t("wrote") }, stageTrack(d, r, tk, name),
      el("div", { class: "convo-head" }, el("h2", { text: t("wrote") }), el("span", { text: `${msgs.length}` })), messages(d, label, words),
      (tk.booking || {}).ticket_id ? el("p", { class: "filed" }, el("span", { text: t("filedAs") }), el("b", { class: "mono", text: tk.booking.ticket_id })) : null);
    const nextBtn = actions ? null : el("div", { class: "next" }, el("button", { class: "btn", type: "button", onclick: () => goNext(false) }, t("next"), svg(ICON.next, 18)));
    put($("#detail"), el("div", { class: "split" }, convo, el("article", { class: `focus s-${s}` }, back, banner, person, facts, notes, actions, reply, nextBtn)));
    const c = $("#detail .convo"); if (c) c.scrollTop = c.scrollHeight;   // newest message in view, the whole thread above it
    if (!REDUCE && S.trackFor !== S.sel) { S.trackFor = S.sel; $("#detail .stages")?.classList.add("fill"); }
    const bq = $("#detail .reply blockquote"), key = S.sel + "|" + (S.replyLang || "");
    if (bq && !REDUCE && S.typedFor !== key) { S.typedFor = key; typeOut(bq); }
  }

  // "Next" says who it opens: the customer after this one in the list as it is filtered now
  function nextButton() {
    const rows = visible(), i = rows.findIndex(x => x.trace_id === S.sel), n = rows.length > 1 ? rows[(i + 1) % rows.length] : null;
    const shine = S.justDone && !REDUCE; S.justDone = false;
    return el("button", { class: "btn next-btn" + (shine ? " shine" : ""), type: "button", onclick: () => goNext(false) },
      n ? [el("span", { class: "lbl", text: t("nextShort") + ":" }), el("b", { text: n.customer || t("unknownName") }),
        el("span", { class: `dot s-${sitOf(n)}`, "aria-hidden": "true" }), el("span", { class: "sit", text: t("sit_" + sitOf(n)) })] : el("b", { text: t("next") }),
      el("span", { class: "arr" }, svg(ICON.next, 18)));
  }

  // the ticket's journey, read straight from the ticket: what it understood, who it found, the slot, the number
  function stageTrack(d, r, tk, name) {
    const bk = tk.booking || {}, slot = r.slot_date ? [fmtDate(r.slot_date), r.slot_window ? t("win_" + r.slot_window) : null].filter(Boolean).join(", ") : "";
    const stops = [
      ["ok", t("st_read"), chan((((d.thread || {}).messages || []).find(m => m.sender === "customer") || {}).channel) || "—"],
      ["ok", t("st_understood"), wants(r)],
      tk.customer_id ? ["ok", t("st_customer"), name] : ["wait", t("st_customer"), t("st_notFound")],
      bk.status === "booked" ? ["ok", t("st_slot"), slot] : bk.status === "awaiting_customer" ? ["wait", t("st_slot"), t("st_ask")] : ["skip", t("st_slot"), t("st_notNeeded")],
      bk.ticket_id ? ["ok", t("st_filed"), bk.ticket_id] : ["wait", t("st_filed"), "…"],
    ];
    return el("ol", { class: "stages", "aria-label": t("st_track") }, stops.map(([st, k, v], i) =>
      el("li", { class: "st st--" + st, style: `--i:${i}` }, el("span", { class: "pin", "aria-hidden": "true" }), el("span", { class: "k", text: k }), el("span", { class: "v", text: v }))));
  }
  // the ready reply types itself out in about 0.6 s; the full text is in place for copy and screen readers at once
  function typeOut(node) {
    const full = node.textContent, t0 = performance.now();
    node.setAttribute("aria-label", full);
    const step = now => {
      const k = Math.min(1, (now - t0) / 650);
      if (!node.isConnected) return;
      node.textContent = full.slice(0, Math.ceil(full.length * k));
      if (k < 1) requestAnimationFrame(step); else node.removeAttribute("aria-label");
    };
    node.textContent = ""; requestAnimationFrame(step);
  }

  /* ---------- the advisor's actions ---------- */
  function goNext(afterDone, fromIndex) {
    const rows = visible();
    if (!rows.length) { S.sel = null; S.detail = null; renderAll(); put($("#detail"), emptyDetail()); return; }
    let i = afterDone ? Math.min(fromIndex ?? 0, rows.length - 1) : rows.findIndex(r => r.trace_id === S.sel) + 1;
    if (i < 0 || i >= rows.length) i = 0;
    select(rows[i].trace_id, true);
  }
  async function setDone(id, on) {
    const r = await api("/api/done/" + encodeURIComponent(id), { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ on }) });
    if (!r.ok) return false;
    const it = S.items.find(i => i.trace_id === id); if (it) it.done = r.body.done;
    return true;
  }
  async function setHandover(id, on, note) {
    const r = await api("/api/handover/" + encodeURIComponent(id), { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ on, note }) });
    if (!r.ok) return false;
    const it = S.items.find(i => i.trace_id === id); if (it) it.handover = r.body.handover;
    if (S.detail && S.detail.trace_id === id) S.detail.handover = r.body.handover;
    return true;
  }
  async function mainStep() {
    const r = item(); if (!r) return;
    const id = r.trace_id, name = r.customer || t("unknownName");
    if (sitOf(r) === "done") {      // open again
      if (r.handover) await setHandover(id, false, "");
      await setDone(id, false);
      renderAll(); renderDetail(); toast(t("reopened", name));
      return;
    }
    const idx = visible().findIndex(x => x.trace_id === id);
    if (!(await setDone(id, true))) return;
    S.justDone = true;
    renderAll();
    const buyer = baseSit(r) !== "lead" && has(r.lead) ? " " + t("why_lead", t("lead_" + r.lead)) : "";
    toast(t("markedDone", name) + buyer, t("undo"), async () => { await setDone(id, false); renderAll(); select(id, true); });
    goNext(true, idx);
  }
  function openPass() {
    const r = item(); if (!r) return;
    const dlg = $("#pass"), ta = el("textarea", { rows: 3, maxlength: 500, placeholder: t("passNote"), "aria-label": t("passNote") });
    put(dlg, el("form", { method: "dialog", onsubmit: async e => {
      e.preventDefault();
      const id = r.trace_id, idx = visible().findIndex(x => x.trace_id === id);
      dlg.close();
      if (!(await setHandover(id, true, ta.value.trim()))) return;
      renderAll();
      toast(`${r.customer || t("unknownName")}: ${t("passed")}`, t("undo"), async () => { await setHandover(id, false, ""); renderAll(); select(id, true); });
      goNext(true, idx);
    } },
      el("h2", { id: "p-title", text: t("passTitle") }),
      el("p", { text: `${r.customer || t("unknownName")} · ${whyLine(r)}` }),
      ta,
      el("div", { class: "row-btns" },
        el("button", { class: "btn", type: "button", onclick: () => dlg.close() }, t("cancel")),
        el("button", { class: "btn btn--accent", type: "submit" }, svg(ICON.hand, 18), t("passGo")))));
    dlg.showModal(); ta.focus();
  }
  const emptyDetail = () => el("div", { class: "empty", style: "margin-top:12vh" }, el("span", { class: "ico ico--lg s-done" }, svg(ICON.user, 24)), el("b", { text: t("pickOne") }));

  let toastTimer;
  function toast(msg, action, fn) {
    const tEl = $("#toast");
    put(tEl, el("span", { text: msg }), action ? el("button", { class: "btn", type: "button", onclick: () => { tEl.hidden = true; fn(); } }, action) : null);
    tEl.hidden = false;
    clearTimeout(toastTimer); toastTimer = setTimeout(() => { tEl.hidden = true; }, 7000);
  }

  /* ---------- behind the scenes (for the technical reader; English) ---------- */
  const INTENT_EN = k => STR.en["intent_" + k] || k;
  function renderTech() {
    const d = S.detail;
    put($("#detail"), el("div", { class: "tech" },
      el("button", { class: "btn btn--quiet back", type: "button", onclick: () => { $("#work").dataset.view = "list"; } }, svg(ICON.back, 16), "Back to the list"),
      el("div", {}, el("h1", { text: "Behind the scenes" }),
        el("p", { class: "lede", text: "How each message was read and filed. The advisor never needs this view: it is here for the technical reader." })),
      el("section", { class: "card" }, el("h2", { text: "Live meter: the last threads" }), el("div", { class: "meter", id: "meter" })),
      d ? techCard(d) : el("p", { class: "lede", text: "Pick a customer on the left to see how their message was handled." })));
    renderMeter();
  }
  function techCard(d) {
    const tk = d.ticket_out || {}, ex = d.extraction || {}, ev = d.evidence || {}, rs = tk.requested_slot;
    const f = (k, val, code) => el("div", { class: "field" }, el("span", { class: "k", text: k }), el("span", { class: "v", text: val }), code != null ? el("code", { text: String(code) }) : null);
    const fields = el("div", { class: "fields" },
      f("Intent", INTENT_EN(tk.intent), tk.intent), f("Issue", tk.issue_category, null), f("Urgency", tk.urgency), f("Mood", tk.mood),
      f("Requested slot", rs ? `${rs.date}${rs.window ? " · " + rs.window : ""}` : "none"),
      f("Booking", (tk.booking || {}).status, (tk.booking || {}).slot_id), f("Escalation", (tk.escalation || {}).reason),
      f("Sales lead", (tk.sales_lead || {}).interest), f("Injection", tk.injection_detected ? "flagged, ignored" : "none"),
      f("Needs human", String(!!tk.needs_human)));
    const why = [], W = (icon, ...kids) => why.push(el("li", {}, svg(icon, 15), el("span", {}, ...kids)));
    if (d.customer) W(ICON.user, d.customer.customer_id ? `Customer ${d.customer.customer_id} found by ${d.customer.how}.` : `No customer matched (${d.customer.how || "no phone or plate"}).`);
    if (d.vehicle_reason) W(ICON.car, `Vehicle: ${d.vehicle_reason}.`);
    if (ev.escalation) W(ICON.quote, "Escalated on ", el("q", { text: ev.escalation }));
    else if ((tk.escalation || {}).escalate) W(ICON.alert, `Escalated as ${tk.escalation.reason}: the reader's judgement of the whole thread, with no single sentence to quote.`);
    if (ev.injection) W(ICON.shield, "Instruction in the thread, not obeyed: ", el("q", { text: ev.injection }));
    (ev.lead || []).forEach(q => W(ICON.spark, "Lead: ", el("q", { text: q })));
    if (ex.slot && ex.slot.phrase) W(ICON.booked, "Slot asked as ", el("q", { text: ex.slot.phrase }), ex.slot.injected ? " (only inside the injected message, so not booked)" : "");
    if (d.ticket && d.ticket.slot_rejected) W(ICON.booked, `Booking refused by the slot system: ${d.ticket.slot_rejected}. Filed without a slot.`);
    if (d.needs_human_reason) W(ICON.hand, `Needs an advisor: ${d.needs_human_reason}.`);
    (d.reader_notes || []).forEach(n => W(ICON.note, n));
    const tr = [], step = (cls, name, sub, ms) => tr.push(el("li", {}, el("span", { class: "pip" + (cls ? " pip--" + cls : "") }), el("span", {}, name, sub ? el("span", { class: "sub", text: sub }) : null), el("span", { class: "ms", text: ms == null ? "" : sec(ms) })));
    const llm = d.llm_log || [];
    llm.forEach(e => {
      if (e.error) step("warn", `LLM ${e.llm || ""}`, `${e.kind || "error"}: moved to the next model`, e.ms);
      else if (e.served_by || e.cached) step("", `Read by ${e.served_by || e.llm}`, `${((e.usage || {}).prompt_tokens || 0) + ((e.usage || {}).completion_tokens || 0)} tokens${e.cached ? " · cached" : ""}`, e.ms);
    });
    if (!llm.length) step("warn", "Read by the rules fallback", "No LLM call", null);
    (d.tool_calls || []).forEach(c => {
      const sub = [c.attempts > 1 ? `${c.attempts} attempts` : null, (c.errors || []).length ? `${c.errors.join(", ")}, retried` : null].filter(Boolean).join(" · ");
      const idem = c.name === "create_ticket" && d.ticket && d.ticket.response && d.ticket.response.idempotent_replay;
      step(c.status === 200 ? ((c.errors || []).length ? "warn" : "") : "crit", c.name.replace(/_/g, " "), [sub, idem ? "server already had it: same key, no duplicate" : null].filter(Boolean).join(" · ") || null, c.ms);
    });
    step("", "Total", `${(tk.usage || {}).llm_calls ?? 0} LLM call · ticket ${(tk.booking || {}).ticket_id || "—"}`, d.latency_ms);
    const label = k => ({ injection: "Injected instruction, ignored", escalation: "Escalation words", lead: "Sales lead", slot: "Requested slot", vehicle: "Vehicle named" })[k];
    return [
      el("section", { class: "card" }, el("h2", { text: `${(d.customer && d.customer.name) || "Unknown customer"} · ${(d.thread || {}).thread_id || ""}${d.source === "replay" ? " · seeded from the eval run" : ""}` }), fields),
      why.length ? el("section", { class: "card" }, el("h2", { text: "Why" }), el("ul", { class: "why" }, why)) : null,
      el("section", { class: "card" }, el("h2", { text: "How it was filed" }), el("ol", { class: "trace" }, tr)),
      el("section", { class: "card" }, el("h2", { text: "The thread, with the words behind each flag" }), messages(d, label, k => ({ customer: "Customer", dealer: "Dealer", forwarded: "Forwarded" })[k])),
      el("details", { class: "card raw" }, el("summary", { text: "Ticket JSON (what /process returned)" }), el("pre", { class: "mono", text: JSON.stringify(tk, null, 2) })),
    ];
  }
  // the live meter (dataviz: one measure, one bar per thread, colour = who served it; hatched = rules fallback)
  function renderMeter() {
    const box = $("#meter"), m = S.metrics;
    if (!box) return;
    if (!m || !m.n) { put(box, el("span", { class: "lede", text: "No threads yet." })); return; }
    const series = m.series.slice(-80), W = Math.min(560, Math.max(240, box.clientWidth - 20)), H = 64, gap = 2;
    const bw = Math.min(8, Math.max(1.5, (W - gap * (series.length - 1)) / series.length));
    const x0 = W - series.length * (bw + gap) + gap, max = Math.max(...series.map(s => s.latency_ms || 0), 1);
    const css = getComputedStyle(document.documentElement), NS = "http://www.w3.org/2000/svg";
    const g = document.createElementNS(NS, "svg");
    g.setAttribute("class", "chart"); g.setAttribute("width", W); g.setAttribute("height", H); g.setAttribute("role", "img");
    g.setAttribute("aria-label", `Latency of the last ${series.length} threads, p95 ${sec(m.latency_p95_ms)}`);
    const defs = document.createElementNS(NS, "defs"), pat = document.createElementNS(NS, "pattern");
    Object.entries({ id: "hatch", width: 4, height: 4, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }).forEach(([k, v]) => pat.setAttribute(k, v));
    const pr = document.createElementNS(NS, "rect"); pr.setAttribute("width", 4); pr.setAttribute("height", 4); pr.setAttribute("fill", css.getPropertyValue("--warn-soft"));
    const pl = document.createElementNS(NS, "line"); Object.entries({ x1: 0, y1: 0, x2: 0, y2: 4, stroke: css.getPropertyValue("--warn"), "stroke-width": 2 }).forEach(([k, v]) => pl.setAttribute(k, v));
    pat.append(pr, pl); defs.append(pat); g.append(defs);
    const byTs = new Map(S.items.map(i => [i.ts, i]));
    series.forEach((s, i) => {
      const it = byTs.get(s.ts), served = it && it.served_by, groq = /gpt|groq/i.test(served || "");
      const h = Math.max(2, (s.latency_ms || 0) / max * (H - 2)), r = document.createElementNS(NS, "rect");
      Object.entries({ class: "bar", x: (x0 + i * (bw + gap)).toFixed(1), y: (H - h).toFixed(1), width: bw.toFixed(1), height: h.toFixed(1), rx: Math.min(2, bw / 2),
        fill: s.degraded ? "url(#hatch)" : css.getPropertyValue(groq ? "--series-2" : "--series-1") }).forEach(([k, v]) => r.setAttribute(k, v));
      r.addEventListener("mousemove", e => tip(e, [sec(s.latency_ms), s.degraded ? "Rules fallback (LLM unavailable)" : `Served by ${served || "LLM"}`, `${s.llm_calls ?? 0} LLM call · ${(s.tokens || 0).toLocaleString("en-IN")} tokens`]));
      r.addEventListener("mouseleave", () => tip());
      g.append(r);
    });
    const sv = m.served_by || {}, groq = Object.entries(sv).filter(([k]) => /gpt|groq/i.test(k)).reduce((a, [, v]) => a + v, 0), rules = m.degraded || 0, lite = Math.max(0, m.n - groq - rules);
    put(box, g,
      el("dl", {},
        el("div", {}, el("dt", { text: "Median time" }), el("dd", { text: sec(m.latency_p50_ms) })),
        el("div", {}, el("dt", { text: "95th percentile" }), el("dd", { text: sec(m.latency_p95_ms) })),
        el("div", {}, el("dt", { text: "LLM calls per thread" }), el("dd", { text: (m.avg_llm_calls ?? 0).toFixed(2) })),
        el("div", {}, el("dt", { text: "Tokens per thread" }), el("dd", { text: Math.round(m.avg_tokens || 0).toLocaleString("en-IN") }))),
      el("div", { class: "legend" },
        el("span", {}, el("i", { class: "swatch", style: "background:var(--series-1)" }), `Gemini Flash-Lite ${lite}`),
        el("span", {}, el("i", { class: "swatch", style: "background:var(--series-2)" }), `Groq fallback ${groq}`),
        el("span", {}, el("i", { class: "swatch", style: "background:var(--warn)" }), `Rules only ${rules}`),
        el("span", { text: m.source === "replay" ? `Showing ${m.n} threads seeded from the eval run (no live threads yet).` : `Last ${m.n} live threads.` }),
        Object.keys(m.breaker_open || {}).length ? el("span", { class: "chip chip--warn", text: "Quota breaker open" }) : null));
  }
  const tipEl = $("#tip");
  function tip(e, lines) {
    if (!e) { tipEl.hidden = true; return; }
    put(tipEl, lines.map((l, i) => el("div", { style: i ? "color:var(--muted)" : "font-weight:700", text: l })));
    tipEl.hidden = false;
    const z = parseFloat(getComputedStyle(document.documentElement).zoom) || 1;   // the page is drawn at 90% on desktop
    tipEl.style.left = Math.min(e.clientX + 12, innerWidth - 290) / z + "px"; tipEl.style.top = (e.clientY + 16) / z + "px";
  }
  function setView(v) {
    S.view = v;
    document.querySelectorAll(".views button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.view === v)));
    if (S.detail) renderDetail(); else if (v === "tech") renderTech(); else put($("#detail"), emptyDetail());
  }
  document.querySelector(".views").addEventListener("click", e => { const b = e.target.closest("button[data-view]"); if (b) setView(b.dataset.view); });

  /* ---------- try a message (the demo's composer) ---------- */
  const DEMO_NOW = "2027-01-15T11:00:00+05:30";  // the mock garage's calendar: slots run from 12 Jan 2027
  const sampleText = th => (th.messages || []).map(m => `${m.sender === "dealer" ? "Dealer" : "Customer"}${m.type === "forwarded" ? " (forwarded)" : ""}: ${m.text}`).join("\n\n");
  function openCompose() {
    const dlg = $("#compose"), samples = S.items.filter(i => i.source === "replay").slice(0, 60);
    const status = el("p", { role: "status", style: "margin:0" });
    const text = el("textarea", { rows: 6, maxlength: 4000, placeholder: "Hi, Creta ka 20k service karwana hai, kal subah slot milega? KA05 MN 4821" });
    const channel = el("select", {}, ["whatsapp", "sms"].map(c => el("option", { value: c, text: c === "sms" ? "SMS" : c[0].toUpperCase() + c.slice(1) })));
    const phone = el("input", { inputmode: "tel", placeholder: "+91…", maxlength: 20 });
    const nameIn = el("input", { maxlength: 60 });
    let sample = null;
    const pick = el("select", { onchange: async e => {
      sample = null; if (!e.target.value) return;
      const r = await api("/api/trace/" + encodeURIComponent(e.target.value)); if (!r.ok) return;
      sample = r.body.thread || {};
      const cust = (sample.messages || []).filter(m => m.sender === "customer");
      text.value = sampleText(sample); phone.value = (cust[0] && cust[0].phone) || ""; channel.value = (cust[0] && cust[0].channel) || "whatsapp";
    } }, el("option", { value: "", text: t("cBlank") }), samples.map(s => el("option", { value: s.trace_id, text: `${s.customer || "?"} · ${t("intent_" + (s.intent || "other"))}` })));
    put(dlg, el("form", { onsubmit: e => {
      e.preventDefault();
      const body = text.value.trim();
      if (!body) { status.className = "err"; status.textContent = t("cEmpty"); return; }
      const id = "LIVE-" + Date.now().toString(36).toUpperCase();
      const thread = sample && text.value === sampleText(sample) ? { ...sample, thread_id: id } : { thread_id: id, dealership: "Northgate Motors Service, Bengaluru", now: DEMO_NOW,
        messages: [{ id: "m1", channel: channel.value, sender: "customer", phone: phone.value.trim() || null, name: nameIn.value.trim() || undefined, ts: "2027-01-15T10:58:00+05:30", type: "text", text: body }] };
      dlg.close();
      fileThread(thread, nameIn.value.trim() || null);
    } },
      el("h2", { id: "c-title", text: t("cTitle") }),
      el("p", { text: t("cIntro") }),
      el("p", { class: "warn", text: t("cPublic") }),
      el("label", {}, t("cSample"), pick),
      el("label", {}, t("cText"), text),
      el("div", { class: "grid" }, el("label", {}, t("cChannel"), channel), el("label", {}, t("cPhone"), phone), el("label", {}, t("cName"), nameIn)),
      status,
      el("div", { class: "row-btns" },
        el("span", { style: "margin-right:auto;color:var(--muted);font-size:14px;align-self:center", text: t("cHint") }),
        el("button", { class: "btn", type: "button", onclick: () => dlg.close() }, t("cancel")),
        el("button", { class: "btn btn--accent", type: "submit" }, t("cGo")))));
    dlg.showModal(); text.focus();
  }
  async function fileThread(thread, name) {
    // Non-blocking: the message is read in the background and shows as a pending row at the top of
    // the list, so the advisor keeps working (and can add more) meanwhile.
    const cm = thread.messages.filter(m => m.sender === "customer");
    const p = { t0: Date.now(), name, snippet: (cm[cm.length - 1] || {}).text || "" };
    if (S.filter === "done") S.filter = "open";
    S.pending.unshift(p); renderAll();
    const ticker = setInterval(renderList, 1000);
    const r = await api("/api/try", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(thread) });
    clearInterval(ticker);
    if (!r.ok) { p.error = r.status === 429 ? t("limit") : r.status ? t("cantOpen") : t("offline"); renderList(); return; }
    S.pending = S.pending.filter(x => x !== p);
    await refresh();
    const tid = r.headers.get("X-Trace-Id"), who = (S.items.find(i => i.trace_id === tid) || {}).customer || t("unknownName");
    if (tid) toast(t("filed", who, sec(Date.now() - p.t0)), t("open"), () => { const it = S.items.find(i => i.trace_id === tid); if (it) setFilter(sitOf(it) === "done" ? "done" : "open"); select(tid, true); });
  }

  /* ---------- first-visit tour: each step dims the page and lights up the real part it explains ---------- */
  const TOUR = [["#tiles"], ["#list"], [".focus .banner", "#main"], [".focus .reply"], [".views", "#try"]];
  function openWelcome() {
    const dlg = $("#welcome"), spot = $("#spot"), n = TOUR.length; let step = 0;
    const finish = () => { try { localStorage.setItem("desk-welcomed", "1"); } catch (e) {} dlg.close(); };
    const place = () => {
      if (!dlg.open) return;
      const z = parseFloat(getComputedStyle(document.documentElement).zoom) || 1;   // desktop is drawn at 90%
      const els = TOUR[step].map(q => $(q)).filter(e => e && e.getClientRects().length);
      dlg.classList.toggle("free", !els.length);   // the part is not on screen (a phone, no customer open): centred card
      if (!els.length) { spot.hidden = true; dlg.style.left = dlg.style.top = ""; return; }
      const rs = els.map(e => e.getBoundingClientRect()), pad = 8;
      const r = { l: Math.max(4, Math.min(...rs.map(x => x.left)) - pad), t: Math.max(4, Math.min(...rs.map(x => x.top)) - pad),
        r: Math.min(innerWidth - 4, Math.max(...rs.map(x => x.right)) + pad), b: Math.min(innerHeight - 4, Math.max(...rs.map(x => x.bottom)) + pad) };
      spot.hidden = false;
      Object.assign(spot.style, { left: r.l / z + "px", top: r.t / z + "px", width: (r.r - r.l) / z + "px", height: (r.b - r.t) / z + "px" });
      const W = dlg.offsetWidth * z, H = dlg.offsetHeight * z, gap = 18, m = 12;
      let x = r.r + gap, y = r.t;                                   // beside the part, else on its other side, else below it
      if (x + W > innerWidth - m) x = r.l - gap - W;
      if (x < m) { x = Math.min(Math.max(m, r.l), innerWidth - W - m); y = r.b + gap > innerHeight - H - m ? r.t - gap - H : r.b + gap; }
      y = Math.min(Math.max(m, y), innerHeight - H - m);
      dlg.style.left = x / z + "px"; dlg.style.top = y / z + "px";
    };
    const draw = () => {
      put(dlg,
        step === 0 ? el("div", { class: "langs tour-langs", role: "group", "aria-label": t("language") },
          [["en", "English", "en"], ["hi", "हिंदी", "hi"], ["hl", "Hinglish", "hi-Latn"]].map(([l, w, lg]) =>
            el("button", { type: "button", lang: lg, "aria-pressed": String(LANG === l), onclick: () => { setLang(l); draw(); } }, w))) : null,
        el("div", { class: "step-n", text: `${step + 1} / ${n}` }),
        el("h2", { id: "w-title", text: t(`w${step + 1}t`) }),
        el("p", { text: t(`w${step + 1}b`) }),
        el("div", { class: "row-btns" },
          el("div", { class: "dots" }, TOUR.map((_, i) => el("i", { class: i === step ? "on" : "" }))),
          step < n - 1 ? el("button", { class: "btn btn--quiet", type: "button", onclick: finish }, t("wSkip")) : null,
          el("button", { class: "btn btn--accent", type: "button", onclick: () => { if (step < n - 1) { step++; draw(); } else finish(); } },
            step < n - 1 ? t("wNext") : t("wStart"))));
      place(); dlg.querySelector(".btn--accent")?.focus();
    };
    addEventListener("resize", place);
    dlg.addEventListener("close", () => {
      try { localStorage.setItem("desk-welcomed", "1"); } catch (e) {}
      spot.hidden = true; removeEventListener("resize", place);
    }, { once: true });
    dlg.classList.add("tour"); dlg.showModal(); draw();
  }
  function openHelp() {
    const dlg = $("#help");
    put(dlg, el("h2", { id: "h-title", text: t("help") }),
      el("button", { class: "btn btn--accent", type: "button", style: "margin-bottom:18px", onclick: () => { dlg.close(); openWelcome(); } }, t("showAround")),
      el("h2", { style: "font-size:16px", text: t("shortcuts") }),
      el("table", {}, [["j / k", "↓ / ↑"], ["Enter", t("open")], ["n", t("tryMsg")], ["t", t("themeDark") + " / " + t("themeLight")], ["Esc", t("back")]]
        .map(([k, v]) => el("tr", {}, el("td", {}, el("kbd", { text: k })), el("td", { text: v })))),
      el("div", { class: "row-btns" }, el("button", { class: "btn", type: "button", onclick: () => dlg.close() }, "OK")));
    dlg.showModal();
  }

  /* ---------- data ---------- */
  async function refresh() {
    const [q, m] = await Promise.all([api("/api/queue?limit=300"), api("/api/metrics")]);
    S.offline = !q.ok && q.status === 0;
    const sig = q.ok ? JSON.stringify(q.body) : null, wasOffline = S.lastOffline;
    S.lastOffline = S.offline;
    if (m.ok) S.metrics = m.body;
    if (sig !== null && sig === S.sig && wasOffline === S.offline) { if (S.view === "tech") renderMeter(); return; }
    if (q.ok) { S.items = q.body; S.sig = sig; }
    const focusId = document.activeElement && document.activeElement.id;
    renderAll();
    if (focusId) document.getElementById(focusId)?.focus();
    if (S.view === "tech") renderMeter();
  }

  /* ---------- keyboard ---------- */
  function move(dir) {
    const rows = visible(); if (!rows.length) return;
    const i = rows.findIndex(r => r.trace_id === S.sel);
    select(rows[Math.max(0, Math.min(rows.length - 1, i < 0 ? 0 : i + dir))].trace_id, false);
  }
  document.addEventListener("keydown", e => {
    if (document.querySelector("dialog[open]")) return;
    const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
    if (e.key === "Escape") { if (typing) document.activeElement.blur(); else $("#work").dataset.view = "list"; return; }
    if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.key === "j" || e.key === "ArrowDown") { e.preventDefault(); move(1); }
    else if (e.key === "k" || e.key === "ArrowUp") { e.preventDefault(); move(-1); }
    else if (e.key === "n") { e.preventDefault(); openCompose(); }
    else if (e.key === "t") toggleGrade();
    else if (e.key === "?") openHelp();
  });
  $("#q").addEventListener("input", e => { S.q = e.target.value.trim(); renderList(); });
  $("#try").addEventListener("click", openCompose);
  $("#helpbtn").addEventListener("click", openHelp);

  /* ---------- boot ---------- */
  paintWords();
  (async () => {
    put($("#list"), [1, 2, 3, 4, 5].map(() => el("li", { class: "row" }, el("span"), el("div", { class: "skeleton", style: "width:70%" }), el("span"), el("div", { class: "skeleton", style: "grid-column:2/4;width:90%;margin-top:8px" }))));
    await refresh();
    const p = new URLSearchParams(location.search);
    if (p.get("view") === "tech") setView("tech");
    const m = location.hash.match(/^#\/t\/([\w-]+)/);
    if (m) { const it = S.items.find(i => i.trace_id === m[1]); if (it && sitOf(it) === "done") setFilter("done"); await select(m[1], innerWidth > 900); }
    else {
      const first = visible()[0];
      if (first && innerWidth > 900) await select(first.trace_id, false); else if (S.view !== "tech") put($("#detail"), emptyDetail());
    }
    S.booted = true;
    let welcomed = false; try { welcomed = !!localStorage.getItem("desk-welcomed"); } catch (e) {}
    if (!welcomed && p.get("tour") !== "0") openWelcome();
    setInterval(() => { if (document.visibilityState === "visible" && !document.querySelector("dialog[open]")) refresh(); }, 6000);
  })();
})();
