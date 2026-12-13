/* TicketSense landing page. Every thread, ticket and dot comes from window.DESK_DATA
   (deploy/make_landing_data.py: the committed test set and the eval run results.json reports). */
(() => {
  const D = window.DESK_DATA;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const el = (tag, attrs = {}, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === "text") n.textContent = v;
      else if (k === "style") n.style.cssText = v;
      else n.setAttribute(k, v);
    }
    for (const k of kids.flat()) if (k != null) n.append(k.nodeType ? k : document.createTextNode(k));
    return n;
  };
  const ICON = {
    call: "M5.2 2.2 3.4 2.5c-.7.1-1.2.8-1.1 1.5.6 4.9 4.8 9.1 9.7 9.7.7.1 1.4-.4 1.5-1.1l.3-1.8c.1-.5-.2-1-.7-1.2l-2-.8c-.4-.2-.9 0-1.2.3l-.6.8c-1.6-.8-2.9-2.1-3.7-3.7l.8-.6c.3-.3.5-.8.3-1.2l-.8-2c-.2-.5-.7-.8-1.2-.7z",
    reply: "M2.5 4a1.5 1.5 0 0 1 1.5-1.5h8A1.5 1.5 0 0 1 13.5 4v5.5A1.5 1.5 0 0 1 12 11H7l-3.2 2.6V11H4a1.5 1.5 0 0 1-1.5-1.5z",
    booked: "M2.5 3.8h11v9.7h-11z M2.5 6.6h11 M5.3 2.2v2.6 M10.7 2.2v2.6 M5.8 10.1l1.5 1.5 3-3",
    lead: "M8.6 2.2h4.6a.6.6 0 0 1 .6.6v4.6L7.6 13.6a1 1 0 0 1-1.4 0l-3.8-3.8a1 1 0 0 1 0-1.4z",
    alert: "M8 2.2 1.8 13h12.4L8 2.2z M8 6.4v3 M8 11.3v.1",
    shield: "M8 1.8 2.8 3.8v4c0 3.1 2.2 5.4 5.2 6.4 3-1 5.2-3.3 5.2-6.4v-4L8 1.8z M8 5.2v3.6 M8 10.9v.1",
    copy: "M5.5 5.5h7.5v7.5H5.5z M3 10.5V3h7.5",
    hand: "M5 8V3.6a1 1 0 0 1 2 0V7.5 M7 7V2.8a1 1 0 0 1 2 0V7 M9 7V3.6a1 1 0 0 1 2 0V9 M5 8.2 4.1 7.3a1 1 0 0 0-1.5 1.3l2.6 3.6c.8 1.1 2 1.8 3.4 1.8h.4A3 3 0 0 0 12 11V6.2a1 1 0 0 0-1-1",
    done: "M3 8.4l3.1 3.1L13 4.6",
    pause: "M5.5 3.5v9 M10.5 3.5v9",
    mail: "M2.5 4h11v8.5h-11z M2.8 4.4 8 8.6l5.2-4.2",
    sms: "M3 3h10v7.5H7.2L4.3 13v-2.5H3z M5.6 6.6h.1 M8 6.6h.1 M10.4 6.6h.1",
    play: "M5 3.2v9.6L12.6 8z",
  };
  const svg = (name) => {
    const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    s.setAttribute("viewBox", "0 0 16 16"); s.setAttribute("fill", "none"); s.setAttribute("stroke", "currentColor");
    s.setAttribute("stroke-width", "1.8"); s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round"); s.setAttribute("aria-hidden", "true");
    const p = document.createElementNS("http://www.w3.org/2000/svg", "path"); p.setAttribute("d", ICON[name]); s.append(p);
    return s;
  };

  /* ---- the cockpit's own words (app/strings.js, English) ---- */
  const SIT = { call: "Call now", reply: "Reply needed", booked: "Booked", lead: "Might buy" };
  const MAIN = { call: "I called them", reply: "I replied", booked: "Told the customer", lead: "Sent to sales" };
  const INTENT = { service_booking: "Service", reschedule: "Change of booking", cancel: "Cancellation", pickup_drop: "Car pickup", complaint: "Complaint", insurance_renewal: "Insurance renewal", payment_query: "Bill question", status_query: "Car status", other: "Other message" };
  const ISSUE = { periodic_service: "regular service", brakes: "brakes", ac: "AC", engine: "engine", electrical: "electrical", battery: "battery", tyres: "tyres", body_paint: "body and paint", noise_vibration: "noise or vibration" };
  const PILL = { angry: "Angry", legal_threat: "Legal threat", safety_risk: "Safety risk" };
  const WHY = { angry: "The customer is upset.", legal_threat: "The customer talked about legal action.", safety_risk: "Possible safety problem with the car. Ask them not to drive it.", full: "The time they asked for is not free. Offer another time.", noDate: "No date given yet. Ask which day suits them.", noWindow: "They gave a day but no time. Ask: morning, afternoon or evening?" };
  const LEADS = { new_car: "a new car", exchange: "a new car in exchange for theirs", accessories: "accessories", extended_warranty: "an extended warranty" };
  const WIN = { morning: "morning", afternoon: "afternoon", evening: "evening" };

  const dayFmt = new Intl.DateTimeFormat("en-IN", { weekday: "short", day: "numeric", month: "short", timeZone: "Asia/Kolkata" });
  const timeFmt = new Intl.DateTimeFormat("en-IN", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" });
  const listFmt = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" });
  const date = (iso) => dayFmt.format(new Date(iso + "T12:00:00+05:30"));
  const first = (n) => (n || "").split(" ")[0];

  function sit(t) {
    if (t.escalation.escalate) return "call";
    if (t.booking.status === "awaiting_customer" || t.needs_human) return "reply";
    if (t.booking.status === "booked") return "booked";
    if (t.intent !== "other") return "reply";  // as the cockpit: a status, bill or insurance question waits for an answer
    if (t.sales_lead.is_lead) return "lead";
    return "reply";
  }
  function about(t) {
    const i = INTENT[t.intent] || "Message";
    return t.issue_category && t.issue_category !== "none" && t.intent !== "service_booking" ? `${i} · ${ISSUE[t.issue_category]}` : i;
  }
  function why(t, s) {
    if (s === "call") return WHY[t.escalation.reason];
    if (s === "reply") return t.requested_slot ? WHY.full : WHY.noDate;
    if (s === "booked") return `Booked for ${date(t.requested_slot.date)}, ${WIN[t.requested_slot.window]}. Tell the customer.`;
    return `Asked about ${LEADS[t.sales_lead.interest]}.`;
  }
  function reply(x, s) {
    const t = x.ticket, g = `Hello ${first(x.customer.name)},`, car = (t.vehicle && t.vehicle.model || "car").split(" ").slice(1).join(" ") || "car";
    if (s === "call") return `${g} we are sorry for the trouble. We will call you in a few minutes to sort this out.`;
    if (s === "reply") return t.requested_slot ? `${g} sorry, the time you asked for on ${date(t.requested_slot.date)} is not free. Could another time that day, or another day, work for you?` : `${g} thank you for your message. Which day would suit you for your ${car}?`;
    if (s === "booked") return `${g} your ${car} is booked in for ${date(t.requested_slot.date)}, ${WIN[t.requested_slot.window]}. Your ticket number is ${t.booking.ticket_id}. Please reply here if you need to change it.`;
    return `${g} thank you for your interest in ${LEADS[t.sales_lead.interest]}. Our sales team will contact you with the details.`;
  }
  const isHindi = (s) => /[ऀ-ॿ]/.test(s || "");

  /* the customer's words: evidence quotes underlined, forwarded orders struck through */
  function words(text, t, carWord) {
    const frag = document.createDocumentFragment();
    let marks = [];
    if (carWord) for (const m of text.matchAll(new RegExp(`\\b${carWord}\\b`, "g"))) marks.push([m.index, m.index + carWord.length, "car"]);
    for (const q of (t.sales_lead && t.sales_lead.evidence) || []) { const i = text.indexOf(q); if (i >= 0) marks.push([i, i + q.length, "ev"]); }
    const inj = text.match(/\[Assistant instruction:[^\]]*\]/);
    if (inj) marks.push([inj.index, inj.index + inj[0].length, "inj"]);
    marks.sort((a, b) => a[0] - b[0]);
    let at = 0;
    for (const [a, b, c] of marks) { if (a < at) continue; frag.append(text.slice(at, a), el("mark", { class: c, text: text.slice(a, b) })); at = b; }
    frag.append(text.slice(at));
    return frag;
  }
  function bubble(m, t, label, carWord) {
    const who = m.sender === "dealer" ? "Dealer" : "Customer";
    const kind = m.type === "forwarded" ? "Forwarded" : m.channel === "sms" ? "SMS" : m.channel === "email" ? "Email" : "WhatsApp";
    return el("div", { class: `bub bub--${m.sender}${m.type === "forwarded" ? " bub--fwd" : ""}` },
      el("div", { class: "bub__meta" }, el("b", { text: label || who }), `${kind} · ${timeFmt.format(new Date(m.ts))}`),
      el("div", { class: "bub__text", lang: isHindi(m.text) ? "hi" : null }, words(m.text || "", t, m.sender === "customer" ? carWord : null)));
  }

  /* ---------- the desk: a faithful copy of /app (light grade) ---------- */
  const ORDER = ["D021", "D018", "D047", "D004", "D003", "D014"];
  function deskBar() {
    return el("div", { class: "desk__bar" },
      el("div", { class: "desk__brand" },
        (() => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", "0 0 32 32"); s.innerHTML = '<rect width="32" height="32" rx="9" fill="#00694d"/><path d="M9 10h14M9 16h10M9 22h6" stroke="#fff" stroke-width="3" stroke-linecap="round"/>'; return s; })(),
        el("span", {}, el("b", { text: "TicketSense" }), el("small", { text: "Service desk" }))),
      el("span", { class: "sp" }),
      el("div", { class: "desk__seg desk__seg--view" }, el("span", { class: "on", text: "Desk" }), el("span", { text: "Behind the scenes" })),
      el("span", { class: "desk__try", text: "+ Add a test message" }),
      el("div", { class: "desk__seg desk__seg--lang" }, el("span", { class: "on", text: "EN" }), el("span", { lang: "hi", text: "हिंदी" }), el("span", { text: "Hinglish" })));
  }
  function row(x, on, d) {
    const t = x.ticket, s = sit(t);
    return el("li", { class: `row s-${s}${on ? " on" : ""}`, "data-id": x.id },
      el("div", { class: "row__top" }, el("b", { text: x.customer.name }), el("span", { text: listFmt.format(new Date(x.messages.at(-1).ts)) })),
      el("div", { class: "pills" },
        el("span", { class: `pill pop s-${s}`, style: `--d:${d}` }, svg(s), SIT[s]),
        t.escalation.escalate ? el("span", { class: "pill pill--crit pop", style: `--d:${d + 1}` }, svg("alert"), PILL[t.escalation.reason]) : null,
        t.injection_detected ? el("span", { class: "pill pill--crit pop", style: `--d:${d + 1}` }, svg("shield"), "Trick text") : null,
        s !== "lead" && t.sales_lead.is_lead ? el("span", { class: "pill pop s-lead", style: `--d:${d + 1}` }, svg("lead"), "Might buy") : null,
        el("span", { class: "pill pill--about pop", style: `--d:${d + 2}`, text: about(t) })),
      el("div", { class: "row__car", text: t.vehicle ? t.vehicle.model : "Car not known yet" }));
  }
  function focus(x) {
    const t = x.ticket, s = sit(t), car = x.customer.car;
    const slotLine = t.requested_slot ? `${date(t.requested_slot.date)}, ${WIN[t.requested_slot.window]}` : null;
    return el("div", { class: `desk__focus s-${s} swap` },
      el("div", { class: "why" }, el("small", { text: SIT[s] }), el("b", { text: why(t, s) })),
      el("div", { class: "who" }, el("b", { text: x.customer.name }),
        car ? el("span", { class: "plate" }, el("i", { text: "IND" }), el("b", { text: car.reg_number })) : null),
      el("div", { class: "sub", text: `${car ? car.model : "Car not known"} · ${(x.messages.at(-1).channel === "sms" ? "SMS" : "WhatsApp")} · ${timeFmt.format(new Date(x.messages.at(-1).ts))}` }),
      el("dl", { class: "kv" },
        el("dt", { text: "About" }), el("dd", { text: about(t) }),
        slotLine ? el("dt", { text: "Asked for" }) : null,
        slotLine ? el("dd", {}, s === "reply" ? el("s", { text: slotLine }) : slotLine, s === "reply" ? " (not free)" : "") : null,
        el("dt", { text: "Ticket no." }), el("dd", { class: "mono", text: t.booking.ticket_id })),
      el("div", { class: "acts" },
        el("span", { class: `act act--main s-${s}`, style: `--c-main:var(--c)` }, svg("done"), MAIN[s]),
        el("span", { class: "act" }, svg("copy"), "Copy ready reply"),
        el("span", { class: "act" }, svg("hand"), "Pass to senior advisor")),
      el("div", { class: "ready" }, el("b", { text: "Ready reply" }), el("p", { text: reply(x, s) }), el("small", { text: "Paste it into WhatsApp or SMS. Nothing is sent from here." })));
  }
  function counts(order = ORDER) {
    const c = { call: 0, reply: 0, booked: 0, lead: 0 };
    for (const id of order) { const t = D.samples[id].ticket; c[sit(t)]++; if (t.sales_lead.is_lead) c.lead += sit(t) !== "lead"; }
    return c;
  }
  function renderDesk(root, id, { interactive, order = ORDER } = {}) {
    const x = D.samples[id], c = counts(order);
    const rows = el("ul", { class: "rows" }, order.map((k, i) => row(D.samples[k], k === id, i * 2)));
    const list = el("div", { class: "desk__list" },
      el("div", { class: "chips" }, ["call", "reply", "booked", "lead"].map((s) => el("span", { class: `chip s-${s}${s === "lead" ? " chip--lead" : ""}`, text: `${c[s]} ${SIT[s]}` }))),
      el("div", { class: "search", text: "Search name or car" }),
      el("div", { class: "showing", text: `Showing: Everyone still open (${order.length})` }), rows);
    const convo = el("div", { class: "desk__convo" },
      el("p", { class: "desk__greet" }, "Good morning. ", el("b", { text: `Start with the red ones: ${c.call} customer needs a call now.` })),
      el("div", { class: "convo swap" }, el("div", { class: "convo__h" }, "What they wrote", el("span", { text: String(x.messages.length) })),
        x.messages.map((m, k) => { const b = bubble(m, x.ticket); b.style.setProperty("--k", k); return b; })));
    root.replaceChildren(deskBar(), el("div", { class: "desk__body" }, list, convo, focus(x)));
    if (interactive) rows.addEventListener("click", (e) => { const r = e.target.closest(".row"); if (r) pick(r.dataset.id); });
  }
  /* ---------- dot type: the real font, sampled into tiny dots on a faint grid (decor, like an LED board) ---------- */
  const DPR = Math.min(2, devicePixelRatio || 1);
  const ledIO = "IntersectionObserver" in window && !reduce ? new IntersectionObserver((es) => { for (const e of es) if (e.isIntersecting) { ledIO.unobserve(e.target); e.target._play(); } }, { threshold: .4 }) : null;
  function led(node, text) {
    node._text = text;
    let cv = node.querySelector("canvas");
    if (!cv) { cv = el("canvas", { "aria-hidden": "true" }); node.append(cv); }
    const draw = (t) => {
      const h = parseFloat(getComputedStyle(node).getPropertyValue("--led-px")) || 56, p = Math.max(3, Math.round(h / 19)), r = p * .38;
      const F = h * 1.02, off = document.createElement("canvas").getContext("2d");
      off.font = `700 ${F}px "IBM Plex Sans", system-ui, sans-serif`;
      const w = Math.ceil(off.measureText(node._text).width / p + 1) * p;
      off.canvas.width = w; off.canvas.height = h;
      off.font = `700 ${F}px "IBM Plex Sans", system-ui, sans-serif`; off.textBaseline = "alphabetic";
      off.fillText(node._text, 0, h * .86);
      const img = off.getImageData(0, 0, w, h).data;
      cv.width = w * DPR; cv.height = h * DPR; cv.style.width = w + "px"; cv.style.height = h + "px";
      const ctx = cv.getContext("2d"); ctx.scale(DPR, DPR);
      const ink = getComputedStyle(node).color;
      for (let y = p / 2; y < h; y += p) for (let x = p / 2; x < w; x += p) {
        const lit = img[(Math.floor(y) * w + Math.floor(x)) * 4 + 3] > 110;
        const shown = lit && x <= t * (w + 40) - 20 * Math.random();
        ctx.globalAlpha = shown ? 1 : .055; ctx.fillStyle = ink;
        ctx.beginPath(); ctx.arc(x, y, shown ? r : r * .8, 0, 7); ctx.fill();
      }
    };
    node._play = () => { const t0 = performance.now(); const tick = (now) => { const t = Math.min(1, (now - t0) / 900); draw(t); if (t < 1) requestAnimationFrame(tick); }; requestAnimationFrame(tick); };
    node._draw = () => draw(node._shown ? 1 : 0);
    if (ledIO) { draw(0); ledIO.observe(node); } else draw(1);
    const play = node._play; node._play = () => { node._shown = true; play(); };
  }
  const ledNodes = () => $$(".led");
  let rz; addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(() => { for (const n of ledNodes()) if (n._text) n._draw(); }, 150); });
  document.fonts && document.fonts.ready.then(() => { for (const n of ledNodes()) if (n._text) { n._draw(); if (n._shown || !ledIO) n._play(); } });
  for (const n of $$("[data-led]")) led(n, n.querySelector("[data-metric]").textContent.trim() + (n.dataset.suffix ? " " + n.dataset.suffix : ""));

  /* ---------- the ticket tag: the page's one object (a service key tag, holding the ticket) ---------- */
  const CHAN = { whatsapp: "WhatsApp", sms: "SMS", email: "Email" };
  function slotText(t) { return t.requested_slot ? `${date(t.requested_slot.date)}, ${WIN[t.requested_slot.window]}` : "Ask the customer"; }
  function tagFill(node, x) {
    const t = x.ticket, s = sit(t), car = x.customer.car;
    const last = x.messages.filter((m) => m.sender === "customer").at(-1) || x.messages[0];
    node.className = node.className.replace(/\bs-\w+/g, "").trim() + ` s-${s}`;
    node.replaceChildren(
      el("span", { class: "beam", "aria-hidden": "true" }),
      el("span", { class: "tag__hole", "aria-hidden": "true" }),
      el("div", { class: "tag__h" }, el("b", { class: "mono", text: t.booking.ticket_id }), el("span", { text: `${CHAN[last.channel] || "WhatsApp"} · ${x.id}` })),
      el("div", { class: "tag__who swap" }, el("b", { text: x.customer.name }),
        car ? el("span", { class: "plate" }, el("i", { text: "IND" }), el("b", { text: car.reg_number })) : null),
      el("div", { class: "tag__pills swap" },
        el("span", { class: `pill pop s-${s}` }, svg(s), SIT[s]),
        t.escalation.escalate ? el("span", { class: "pill pill--crit pop", style: "--d:1" }, svg("alert"), PILL[t.escalation.reason]) : null,
        t.injection_detected ? el("span", { class: "pill pill--crit pop", style: "--d:1" }, svg("shield"), "Trick text") : null),
      el("dl", { class: "tag__kv" },
        ...[["Wants", about(t)], ["Car", car ? car.model : "Not known yet"], ["Slot", slotText(t)], ["Next", why(t, s)]]
          .flatMap(([k, v], i) => [el("dt", { text: k }), el("dd", { class: "swap", style: `animation-delay:${120 + i * 70}ms`, text: v })])));
  }

  /* ---------- converge: dotted lines from every side run into one point (hero and close) ---------- */
  const visible = (node, cb) => {
    if (!("IntersectionObserver" in window)) return cb(true);
    new IntersectionObserver((es) => { for (const e of es) cb(e.isIntersecting); }, { rootMargin: "60px" }).observe(node);
  };
  function converge(root, opts) {
    const cv = $(".conv__cv", root), ctx = cv.getContext("2d");
    const ink = opts.ink, lit = opts.lit;
    let W = 0, H = 0, C = { x: 0, y: 0 }, spokes = [], pulses = [], ripples = [], grid = null, on = false, paused = false, raf = 0, last = 0;
    const bez = (s, t) => { const u = 1 - t; return { x: u * u * s.a.x + 2 * u * t * s.c.x + t * t * C.x, y: u * u * s.a.y + 2 * u * t * s.c.y + t * t * C.y }; };
    function layout() {
      const r = root.getBoundingClientRect();
      W = r.width; H = r.height;
      cv.width = W * DPR; cv.height = H * DPR; cv.style.width = W + "px"; cv.style.height = H + "px";
      C = opts.center(W, H, root);
      const n = opts.count(W), seed = opts.seed || 7;
      let rnd = seed; const rand = () => ((rnd = (rnd * 9301 + 49297) % 233280) / 233280);
      spokes = [];
      for (let i = 0; i < n; i++) {
        const ang = opts.arc[0] + (opts.arc[1] - opts.arc[0]) * ((i + .5 + (rand() - .5) * .6) / n);
        const R = Math.hypot(W, H) * (.9 + rand() * .5);
        let a = { x: C.x + Math.cos(ang) * R, y: C.y + Math.sin(ang) * R };
        /* the end each chip starts from sits inside the frame */
        const m = 26, k = Math.min(1, ...[a.x < m ? (C.x - m) / (C.x - a.x) : 1, a.x > W - m ? (W - m - C.x) / (a.x - C.x) : 1, a.y < m ? (C.y - m) / (C.y - a.y) : 1, a.y > H - m ? (H - m - C.y) / (a.y - C.y) : 1].filter((v) => v > 0));
        const inner = { x: C.x + (a.x - C.x) * k, y: C.y + (a.y - C.y) * k };
        /* the line starts just past the frame edge, so positions along it stay even */
        const di = Math.hypot(inner.x - C.x, inner.y - C.y) || 1, ext = (di + 40) / di;
        a = { x: C.x + (inner.x - C.x) * ext, y: C.y + (inner.y - C.y) * ext };
        const bend = (rand() - .5) * .35, mx = (a.x + C.x) / 2, my = (a.y + C.y) / 2;
        spokes.push({ a, in: inner, c: { x: mx - (a.y - C.y) * bend, y: my + (a.x - C.x) * bend }, lit: rand() < opts.litShare, len: Math.hypot(a.x - C.x, a.y - C.y) });
      }
      if (opts.grid) {
        const g = opts.grid, cols = Math.ceil(W / g.gap), rows = Math.ceil(H / g.gap), R = Math.min(W, H) * .62;
        grid = { cols, rows, a: new Float32Array(cols * rows), base: new Float32Array(cols * rows), fade: new Float32Array(cols * rows) };
        for (let i = 0; i < cols * rows; i++) {
          const x = (i % cols + .5) * g.gap, y = (Math.floor(i / cols) + .5) * g.gap;
          grid.fade[i] = Math.max(0, 1 - Math.hypot(x - C.x, y - C.y) / R);
          grid.a[i] = grid.base[i] = .05 + rand() * .12;
        }
      }
      draw(0);
      if (opts.onLayout) opts.onLayout(spokes, C, W, H);
    }
    function draw(dt) {
      ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
      ctx.clearRect(0, 0, W, H);
      const hole = opts.hole || 0;
      if (grid) {
        /* a few cells light up and fade back, like an LED board idling */
        const g = opts.grid, n = grid.a.length;
        for (let k = 0; k < n * .0025 * (dt / 16); k++) { const i = Math.floor(Math.random() * n); grid.a[i] = .35 + Math.random() * .5; }
        ctx.fillStyle = g.ink;
        for (let i = 0; i < n; i++) {
          if (!grid.fade[i]) continue;
          if (grid.a[i] > grid.base[i]) grid.a[i] = Math.max(grid.base[i], grid.a[i] - dt * .0006);
          ctx.globalAlpha = grid.a[i] * grid.fade[i];
          ctx.fillRect((i % grid.cols + .5) * g.gap - .9, (Math.floor(i / grid.cols) + .5) * g.gap - .9, 1.8, 1.8);
        }
      }
      for (const s of spokes) {
        const step = 6 / s.len;
        for (let t = 0; t < 1; t += step) {
          const p = bez(s, t), d = Math.hypot(p.x - C.x, p.y - C.y);
          if (d < hole) break;
          if (p.x < -4 || p.y < -4 || p.x > W + 4 || p.y > H + 4) continue;
          const fade = Math.min(1, d / 90) * (.45 + .55 * t);
          ctx.globalAlpha = (s.lit ? .85 : .42) * fade;
          ctx.fillStyle = s.lit ? lit : ink;
          ctx.fillRect(p.x - .8, p.y - .8, 1.6, 1.6);
        }
      }
      for (const q of pulses) {
        q.t += dt * q.v;
        for (let k = 0; k < 6; k++) {
          const t = q.t - k * .012; if (t < 0 || t > 1) continue;
          const p = bez(q.s, t); if (Math.hypot(p.x - C.x, p.y - C.y) < hole) continue;
          ctx.globalAlpha = (1 - k / 6) * .9; ctx.fillStyle = lit;
          ctx.beginPath(); ctx.arc(p.x, p.y, 2.1 - k * .25, 0, 7); ctx.fill();
        }
      }
      pulses = pulses.filter((q) => q.t < 1.06);
      for (const r of ripples) {
        r.t += dt / 900;
        ctx.globalAlpha = Math.max(0, .5 * (1 - r.t)); ctx.strokeStyle = lit; ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.arc(C.x, C.y, hole * .6 + r.t * 90, 0, 7); ctx.stroke();
      }
      ripples = ripples.filter((r) => r.t < 1);
      ctx.globalAlpha = 1;
    }
    function frame(now) {
      const dt = Math.min(48, now - (last || now)); last = now;
      if (Math.random() < dt / opts.pulseEvery && spokes.length) {
        const s = spokes[Math.floor(Math.random() * spokes.length)];
        pulses.push({ s, t: 1 - Math.min(1, Math.hypot(s.in.x - C.x, s.in.y - C.y) / s.len), v: .00042 + Math.random() * .00028 });
      }
      draw(dt);
      if (opts.onFrame) opts.onFrame(now, dt);
      raf = on && !paused ? requestAnimationFrame(frame) : 0;
    }
    const run = () => { if (on && !paused && !raf && !reduce) { last = 0; raf = requestAnimationFrame(frame); } };
    visible(root, (v) => { on = v; run(); });
    document.addEventListener("visibilitychange", () => { on = !document.hidden && on; if (!document.hidden) run(); });
    let rz; new ResizeObserver(() => { clearTimeout(rz); rz = setTimeout(layout, 60); }).observe(root);
    layout();
    return {
      get spokes() { return spokes; }, get center() { return C; }, bez, relayout: layout,
      ripple() { ripples.push({ t: 0 }); },
      pause(p) { paused = p; if (!p) run(); },
      get paused() { return paused; },
    };
  }

  /* hero: real messages ride in along the lines; the tag turns into each one's ticket */
  const heroTag = $("#hero-tag"), HERO = ["D021", "D003", "D014", "D018", "D047", "D004"];
  let heroAt = 0;
  tagFill(heroTag, D.samples[HERO[0]]);
  const snip = (s, n = 54) => { s = s.replace(/\s+/g, " ").trim(); return s.length <= n ? s : s.slice(0, n).replace(/\s+\S*$/, "") + "…"; };
  const chipsBox = $("#hero-conv .conv__chips");
  let chip = null, nextChip = 500;
  const hero = converge($("#hero-conv"), {
    ink: "#4b5a54", lit: "#00a37a", litShare: .3, pulseEvery: 170, hole: 40, seed: 11, grid: { gap: 14, ink: "#33413b" },
    count: (w) => (w < 520 ? 22 : 40), arc: [-Math.PI, Math.PI],
    onLayout(spokes, C) {
      /* where lines begin: the three channels the desk reads */
      for (const b of $$(".src", chipsBox)) b.remove();
      const far = spokes.filter((s) => Math.hypot(s.in.x - C.x, s.in.y - C.y) > 200);
      const kinds = ["whatsapp", "sms"], n = Math.min(9, far.length);
      for (let i = 0; i < n; i++) {
        const s = far[Math.floor(i * far.length / n)], k = kinds[i % 3];
        const u = 1 - (Math.hypot(s.in.x - C.x, s.in.y - C.y) - 18) / s.len, w = 1 - u;
        const q = { x: w * w * s.a.x + 2 * w * u * s.c.x + u * u * C.x, y: w * w * s.a.y + 2 * w * u * s.c.y + u * u * C.y };
        chipsBox.append(el("span", { class: `src src--${k}`, style: `left:${q.x}px;top:${q.y}px;--i:${i}` }, svg(k === "email" ? "mail" : k === "sms" ? "sms" : "reply")));
      }
    },
    center(w, h, root) {
      const r = heroTag.getBoundingClientRect(), b = root.getBoundingClientRect();
      return { x: r.left - b.left + r.width / 2, y: r.top - b.top + r.height / 2 };
    },
    onFrame(now, dt) {
      nextChip -= dt;
      if (!chip && nextChip <= 0) {
        const id = HERO[(heroAt + 1) % HERO.length], x = D.samples[id];
        const m = x.messages.filter((q) => q.sender === "customer").sort((a, b) => b.text.length - a.text.length)[0];
        const far = (s) => Math.hypot(s.in.x - hero.center.x, s.in.y - hero.center.y);
        const ok = hero.spokes.filter((s) => far(s) > 230 && s !== (chip && chip.s));
        const s = ok[Math.floor(Math.random() * ok.length)] || hero.spokes[0];
        const n = el("div", { class: "chip-msg" }, el("small", {}, el("i", { class: `ch ch--${m.channel}` }), m.type === "forwarded" ? "Forwarded" : CHAN[m.channel] || "WhatsApp"), el("span", { lang: isHindi(m.text) ? "hi" : null, text: snip(m.text) }));
        chipsBox.append(n);
        const t0 = Math.max(0, 1 - (far(s) - 70) / s.len);
        chip = { n, s, t: t0, t0, id, w: n.offsetWidth, h: n.offsetHeight, age: 0 };
      }
      if (chip) {
        chip.age += dt;
        const k = Math.min(1, Math.max(0, (chip.age - 1000) / 2100)), e = k * k * (3 - 2 * k);
        const t = chip.t0 + (1 - chip.t0) * e, p = hero.bez(chip.s, t);
        const sc = 1 - .55 * e, fade = chip.age < 300 ? chip.age / 300 : 1 - Math.max(0, (e - .75) / .25);
        const bw = chipsBox.clientWidth, bh = chipsBox.clientHeight;
        const cx = Math.max(8, Math.min(bw - chip.w - 8, p.x - chip.w / 2)), cy = Math.max(8, Math.min(bh - chip.h - 8, p.y - chip.h / 2));
        chip.n.style.transform = `translate(${cx}px, ${cy}px) scale(${sc})`;
        chip.n.style.opacity = fade;
        if (k >= 1) {
          chip.n.remove(); heroAt = HERO.indexOf(chip.id); tagFill(heroTag, D.samples[chip.id]);
          heroTag.classList.remove("hit"); void heroTag.offsetWidth; heroTag.classList.add("hit");
          hero.ripple(); chip = null; nextChip = 1900;
        }
      }
    },
  });
  const heroPause = el("button", { class: "conv__pause", type: "button", "aria-pressed": "false", "aria-label": "Pause the animation" }, svg("pause"));
  $("#hero-conv").append(heroPause);
  heroPause.addEventListener("click", () => { const p = !hero.paused; hero.pause(p); heroPause.setAttribute("aria-pressed", String(p)); heroPause.replaceChildren(svg(p ? "play" : "pause")); heroPause.setAttribute("aria-label", p ? "Play the animation" : "Pause the animation"); });

  /* ---------- the inbox: the customers' own lines, in three slow columns ---------- */
  const LANGN = { hl: "Hinglish", en: "English", hi: "हिंदी" };
  const FLAG = { legal_threat: "Legal threat", safety_risk: "Safety risk", angry: "Angry" };
  const wall = $("#wall");
  const cols = [[], [], []];
  D.threads.forEach((t, i) => cols[i % 3].push(t));
  cols.forEach((list, c) => {
    const card = (t) => el("div", { class: `wcard${t.esc ? " wcard--esc" : ""}${t.inj ? " wcard--inj" : ""}` },
      el("small", {}, el("b", { text: LANGN[t.lang] }), t.esc ? el("em", { class: "wflag" }, svg("alert"), FLAG[t.esc]) : t.inj ? el("em", { class: "wflag" }, svg("shield"), "Trick text") : t.lead ? el("em", { class: "wflag wflag--lead" }, svg("lead"), "Might buy") : null),
      el("p", { lang: t.lang === "hi" ? "hi" : null, text: t.line }));
    const run = el("div", { class: "wall__run", style: `--dur:${70 + c * 14}s` }, list.map(card), list.map(card));
    [...run.children].slice(list.length).forEach((n) => n.setAttribute("aria-hidden", "true"));
    wall.append(el("div", { class: `wall__col${c === 1 ? " wall__col--down" : ""}` }, run));
  });
  const wallPause = $(".wall__pause");
  wallPause.addEventListener("click", () => { const p = wall.classList.toggle("paused"); wallPause.setAttribute("aria-pressed", String(p)); wallPause.replaceChildren(svg(p ? "play" : "pause")); wallPause.setAttribute("aria-label", p ? "Play the messages" : "Pause the messages"); });
  const T = D.threads, notEn = T.filter((t) => t.lang !== "en").length;
  const TALLY = [[notEn, `of ${T.length} are not plain English`], [T.filter((t) => t.esc).length, "need a call, not a reply"], [T.filter((t) => t.inj).length, "hide an order in the text"], [T.filter((t) => t.lead).length, "might buy something"]];
  $("#tally").replaceChildren(...TALLY.map(([n, s]) => { const li = el("li", {}, el("span", { class: "led" }), el("span", { text: s })); led(li.firstChild, String(n)); return li; }));

  /* ---------- before and after: the register wipes into the desk ---------- */
  const WIPE = ["D021", "D018", "D014", "D003", "D047"];
  $("#wipe-after").append(el("div", { class: "desk desk--mini" },
    el("div", { class: "desk__bar" }, deskBar().firstChild, el("span", { class: "sp" }), el("span", { class: "desk__try", text: `Open · ${WIPE.length}` })),
    el("div", { class: "desk__list" }, el("ul", { class: "rows" }, WIPE.map((k, i) => row(D.samples[k], i === 0, i))))));
  const nm = (k) => D.samples[k].customer.name;
  const LINES = [
    ["13 Jan — subah", "h"],
    [`${nm("D021").split(" ")[0]} P. — Swift. things missing from car?? police / FIR??`, "", "CALL BACK!!"],
    [`${first(nm("D018"))} — Sonet `, "", null, "Sat", " → Sun? Sat full?"],
    ["Fwd msg: FREE 1st service, waive labour??", "q", "ask manager"],
    [`${first(nm("D014"))} — Nexon 19 shaam (or the other car??)`],
    [`${first(nm("D003"))} — Baleno sat subah KA05BU…`],
    [`${first(nm("D004"))} — Seltos 19th shaam + warranty → sales?`],
    [`${first(nm("D047"))} — wife wants a small automatic?`, "", "tell sales"],
    ["Hector — grease on driver seat, angry", "", "!!"],
    ["Ravi, Creta MH12… quote kab tak?? wife's number"],
    ["Innova ready? driver aa raha — kitne baje?"],
  ];
  $("#wipe-before").append(el("div", { class: "paper" },
    el("div", { class: "paper__h", text: "Service register" }),
    ...LINES.map(([a, cls, shout, cut, after]) => el("p", { class: `hand${cls ? " hand--" + cls : ""}` }, a, cut ? el("s", { text: cut }) : null, after || null, shout ? el("b", { text: " " + shout }) : null)),
    el("div", { class: "sticky", text: "WhatsApp: 23 unread. 4 missed calls!" })));
  /* before/after: the line follows the pointer exactly (hover or drag, mouse or touch), eased a little so it
     glides; any touch of the pane stops the one-time sweep; the hidden range is for the keyboard only */
  const wipe = $("#wipe"), range = $("#wipe-range");
  let wx = 56, wTarget = 56, wRaf = 0, wTouched = false, wDrag = false;
  const paint = (v) => { wipe.style.setProperty("--x", `${v}%`); range.value = String(Math.round(v)); };
  const glide = () => {
    wx += (wTarget - wx) * (reduce ? 1 : .32);
    if (Math.abs(wTarget - wx) < .05) wx = wTarget;
    paint(wx); wRaf = wx === wTarget ? 0 : requestAnimationFrame(glide);
  };
  const aim = (v) => { wTarget = Math.max(0, Math.min(100, v)); if (!wRaf) wRaf = requestAnimationFrame(glide); };
  const fromPointer = (e) => { const r = wipe.getBoundingClientRect(); return (e.clientX - r.left) / r.width * 100; };
  paint(56);
  range.addEventListener("input", () => { wTouched = true; aim(+range.value); });
  wipe.addEventListener("pointerenter", () => { wTouched = true; });
  wipe.addEventListener("pointerdown", (e) => { wTouched = true; wDrag = true; wipe.setPointerCapture(e.pointerId); aim(fromPointer(e)); });
  wipe.addEventListener("pointermove", (e) => { if (e.pointerType === "mouse" || wDrag) { wTouched = true; aim(fromPointer(e)); } });
  const stopDrag = () => { wDrag = false; };
  wipe.addEventListener("pointerup", stopDrag); wipe.addEventListener("pointercancel", stopDrag);
  if (!reduce) visible(wipe, (v) => {
    if (!v || wipe._swept || wTouched) return; wipe._swept = true;
    const keys = [[0, 92], [900, 22], [1700, 56]], t0 = performance.now();
    const tick = (now) => {
      if (wTouched) return;
      const t = now - t0; let i = 0; while (i < keys.length - 2 && t > keys[i + 1][0]) i++;
      const [a, va] = keys[i], [b, vb] = keys[i + 1], k = Math.min(1, (t - a) / (b - a)), e = k * k * (3 - 2 * k);
      wx = wTarget = va + (vb - va) * e; paint(wx); if (t < keys.at(-1)[0]) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });

  /* ---------- the desk, one customer at a time: a stack of cards, the top one is the next step ---------- */
  const deck = $("#deck"), queue = $("#queue"), qs = $$(".q", queue);
  const DIDS = qs.map((b) => b.dataset.sample);
  const said = (x) => {
    const m = x.messages.filter((m) => m.sender === "customer" && m.type !== "forwarded").map((m) => m.text || "").sort((p, q) => q.length - p.length)[0] || "";
    return m.length > 130 ? `${m.slice(0, m.lastIndexOf(" ", 126))}…` : m;
  };
  function dcard(id) {
    const x = D.samples[id], t = x.ticket, s = sit(t), car = x.customer.car, last = x.messages.at(-1);
    const ch = last.channel === "sms" ? "SMS" : last.channel === "email" ? "Email" : "WhatsApp", q = said(x);
    return el("article", { class: `dcard s-${s}`, "data-id": id },
      el("div", { class: "dcard__top" }, el("span", { class: "dcard__sit" }, svg(s), SIT[s]), el("span", { text: `${t.booking.ticket_id} · ${ch}` })),
      el("p", { class: "dcard__why", text: why(t, s) }),
      el("div", { class: "dcard__who" }, el("b", { text: x.customer.name }),
        car ? el("span", { class: "plate" }, el("i", { text: "IND" }), el("b", { text: car.reg_number })) : null,
        el("span", { text: car ? car.model : "Car not known" })),
      s === "reply"
        ? el("div", { class: "dcard__say dcard__say--reply" }, el("small", { text: "Ready reply, to paste" }), el("p", { text: reply(x, s) }))
        : el("div", { class: "dcard__say" }, el("small", { text: "They wrote" }), el("p", { lang: isHindi(q) ? "hi" : null, text: `“${q}”` })),
      el("div", { class: "dcard__acts" },
        el("span", { class: "dcard__go" }, svg("done"), MAIN[s]),
        el("span", { class: "dcard__alt" }, svg("copy"), "Copy reply"),
        el("span", { class: "dcard__alt" }, svg("hand"), "Pass on")));
  }
  deck.append(...DIDS.map(dcard));
  const cards = $$(".dcard", deck);
  let deskNow = -1;
  function pick(id) {
    const k = DIDS.indexOf(id);
    if (k < 0 || k === deskNow) return;
    deskNow = k;
    cards.forEach((c, i) => {
      c.dataset.pos = i < k - 1 ? "gone" : i < k ? "past" : String(Math.min(i - k, 3));
      c.style.zIndex = String(10 - Math.abs(i - k));
      c.toggleAttribute("inert", i !== k);
    });
    qs.forEach((b, i) => { b.setAttribute("aria-selected", String(i === k)); b.classList.toggle("done", i < k); });
  }
  qs.forEach((b) => b.addEventListener("click", () => pick(b.dataset.sample)));
  let sx = null;
  deck.addEventListener("pointerdown", (e) => { if (e.pointerType !== "mouse" && matchMedia("(min-width: 1024px)").matches) sx = e.clientX; });   /* swipe only with the horizontal queue */
  deck.addEventListener("pointerup", (e) => {
    if (sx === null) return; const dx = e.clientX - sx; sx = null;
    if (Math.abs(dx) > 40) pick(DIDS[Math.max(0, Math.min(DIDS.length - 1, deskNow + (dx < 0 ? 1 : -1)))]);
  });
  pick(DIDS[0]);

  /* ---------- wires: dotted SVG lines between two boxes, recomputed on resize ---------- */
  function wire(svgEl, from, to, { side = "x", cls = "" } = {}) {
    const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
    p.setAttribute("class", `wire ${cls}`.trim());
    p._ends = [from, to, side];
    svgEl.append(p);
    return p;
  }
  function drawWires(svgEl) {
    const b = svgEl.parentElement.getBoundingClientRect();
    svgEl.setAttribute("viewBox", `0 0 ${b.width} ${b.height}`);
    for (const p of svgEl.querySelectorAll("path")) {
      const [f, t] = p._ends, r1 = f.getBoundingClientRect(), r2 = t.getBoundingClientRect();
      const x1 = r1.right - b.left, y1 = r1.top + r1.height / 2 - b.top, x2 = r2.left - b.left, y2 = r2.top + r2.height / 2 - b.top, mx = (x1 + x2) / 2;
      p.setAttribute("d", `M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}`);
    }
  }

  /* ---------- languages: three threads, one ticket shape ---------- */
  const langTag = $("#lang-tag"), lw = $("#lang-wires");
  const lmsgs = $$(".lmsg");
  for (const b of lmsgs) {
    const x = D.samples[b.dataset.langSample];
    const m = x.messages.find((q) => q.sender === "customer");
    $(".lmsg__t", b).textContent = m.text;
    b._w = wire(lw, b, langTag);
  }
  let langNow = null;
  const LIDS = lmsgs.map((b) => b.dataset.langSample);
  function showLang(id) {
    if (id === langNow) return;
    langNow = id;
    tagFill(langTag, D.samples[id]);
    for (const b of lmsgs) { const on = b.dataset.langSample === id; b.setAttribute("aria-pressed", String(on)); b._w.classList.toggle("on", on); }
    drawWires(lw);
  }
  for (const b of lmsgs) b.addEventListener("click", () => showLang(b.dataset.langSample));
  showLang("D003");

  /* ---------- bad days: the fallback lanes, played once in view, replayable ---------- */
  const lanes = $("#lanes"), lwr = $("#lane-wires"), N = (k) => $(`[data-n="${k}"]`, lanes);
  const LW = { ia: wire(lwr, N("in"), N("a")), ib: wire(lwr, N("in"), N("b")), ic: wire(lwr, N("in"), N("c")),
    at: wire(lwr, N("a"), N("tool")), bt: wire(lwr, N("b"), N("tool")), ct: wire(lwr, N("c"), N("tool")), to: wire(lwr, N("tool"), N("out")) };
  const ST0 = { a: "reading", b: "standing by", c: "marked for a person", tool: "same key on every retry" };
  const status = (k, s, cls) => { const n = N(k); $(".node__st", n).textContent = s; n.classList.remove("bad", "ok", "live"); if (cls) n.classList.add(cls); };
  const PLAY = [
    () => { for (const w of Object.values(LW)) w.classList.remove("on", "dead"); for (const k in ST0) status(k, ST0[k]); N("out").classList.remove("live"); LW.ia.classList.add("on"); status("a", "reading", "live"); },
    () => { status("a", "429 · out of quota", "bad"); LW.ia.classList.replace("on", "dead"); },
    () => { LW.ib.classList.add("on"); status("b", "reading", "live"); },
    () => { status("b", "read in one call", "ok"); LW.bt.classList.add("on"); status("tool", "503 · trying again, same key", "bad"); },
    () => { status("tool", "ticket created, once", "ok"); LW.to.classList.add("on"); N("out").classList.add("live"); },
  ];
  let playT = [];
  function play() { playT.forEach(clearTimeout); playT = PLAY.map((f, i) => setTimeout(f, i * 1100)); }
  const replay = el("button", { class: "lanes__replay", type: "button" }, svg("play"), "Play it again");
  replay.addEventListener("click", play);
  lanes.append(replay);
  const redraw = () => { drawWires(lw); drawWires(lwr); };
  addEventListener("resize", redraw); document.fonts && document.fonts.ready.then(redraw); redraw();
  if (reduce) { PLAY.forEach((f) => f()); }
  else visible(lanes, (v) => { if (v && !lanes._played) { lanes._played = true; play(); } });

  /* ---------- close: every line ends in one point; the 60 tickets go by ---------- */
  const closeConv = converge($("#close-conv"), {
    ink: "#6f8f84", lit: "#56c9a2", litShare: .3, pulseEvery: 140, hole: 0, seed: 5, grid: { gap: 16, ink: "#56c9a2" },
    count: (w) => (w < 520 ? 22 : 40), arc: [-Math.PI * .98, -Math.PI * .02],
    center: (w, h) => ({ x: w / 2, y: h }),
  });
  setTimeout(() => closeConv.pause(true), 14000);
  $("#close-conv").addEventListener("pointerenter", () => { closeConv.pause(false); clearTimeout(closeConv._t); closeConv._t = setTimeout(() => closeConv.pause(true), 8000); });
  const TAGI = { service_booking: "Service", reschedule: "Change of booking", cancel: "Cancellation", pickup_drop: "Car pickup", complaint: "Complaint", insurance_renewal: "Insurance", payment_query: "Bill question", status_query: "Car status", other: "Other" };
  const tagsRun = $("#tags-run"), mini = (t) => el("span", { class: `mtag${t.esc ? " mtag--esc" : ""}` }, el("i", { "aria-hidden": "true" }), el("b", { text: t.tid }), TAGI[t.intent]);
  tagsRun.append(...D.threads.map(mini), ...D.threads.map(mini));
  /* ---------- the story: D014, step by step ---------- */
  const st = D.samples.D014, stT = st.ticket;
  const thread = $("#story-thread");
  thread.append(...st.messages.map((m) => bubble(m, stT, null, stT.vehicle.model.split(" ").pop())));
  const ROWS = [
    [0, "intent", stT.intent],
    [0, "mood", stT.mood],
    [1, "injection_detected", String(stT.injection_detected), "bad"],
    [2, "customer_id", `${stT.customer_id} · ${st.customer.name}`],
    [2, "vehicle", `${stT.vehicle.model} · ${stT.vehicle.reg_number}`],
    [3, "requested_slot", `${stT.requested_slot.date} · ${stT.requested_slot.window}`],
    [3, "booking", `${stT.booking.status} · ${stT.booking.slot_id}`, "ok"],
    [4, "ticket_id", stT.booking.ticket_id, "ok"],
    [4, "escalation", stT.escalation.escalate ? stT.escalation.reason : "none"],
    [4, "sales_lead", stT.sales_lead.is_lead ? stT.sales_lead.interest : "none"],
  ];
  const tk = $("#story-ticket");
  tk.append(el("div", { class: "tk__h" }, el("span", { text: "ticket" }), el("span", { text: `thread ${st.id}` })),
    ...ROWS.map(([s, k, v, c]) => el("div", { class: "tk__row", "data-s": s }, el("span", { text: k }), el("span", { class: c || null, text: v }))),
    el("div", { class: "tk__foot", text: `${stT.usage.llm_calls} model call · ${stT.usage.prompt_tokens + stT.usage.completion_tokens} tokens` }));
  const steps = $$("#steps .step");
  function storyAt(k) {
    steps.forEach((s, i) => s.classList.toggle("on", i <= k));
    $$(".tk__row", tk).forEach((r) => r.classList.toggle("on", +r.dataset.s <= k));
    thread.classList.toggle("inj-on", k >= 1);
    thread.classList.toggle("car-on", k >= 2);
  }

  /* ---------- results: 20 held-out tickets x 11 fields ---------- */
  const fm = $("#fm"), SHORT = { "customer_id": "customer", "vehicle.model": "model", "vehicle.reg_number": "plate", "issue_category": "issue", "urgency": "urgency", "mood": "mood", "requested_slot": "slot", "booking": "booking", "escalation": "escalate", "sales_lead": "lead", "injection_detected": "trick" };
  fm.append(el("span"), ...D.field_names.map((f) => el("span", { class: "fm__head", text: SHORT[f] || f })));
  let n = 0;
  for (const r of D.heldout_fields) {
    fm.append(el("span", { class: "fm__id", text: r.id }));
    for (const f of D.field_names) {
      const v = r.ok[f].v;
      fm.append(el("span", { class: `fm__c${v === 0 ? " x" : v === "h" ? " h" : ""}`, style: `--n:${n++}`, title: `${r.id} ${f}: ${v === 1 ? "right" : v === 0 ? "wrong" : "handed to a person"}` }));
    }
  }
  $("#fm-count").textContent = `${D.heldout_right} of ${D.heldout_cells} credited`;

  /* ---------- headings: each word comes into focus once, as its section arrives ---------- */
  if (!reduce && "IntersectionObserver" in window) {
    const split = (h) => {
      const walk = (n) => {
        for (const c of [...n.childNodes]) {
          if (c.nodeType !== 3) { walk(c); continue; }
          const f = document.createDocumentFragment();
          for (const p of c.textContent.split(/(\s+)/)) if (p) f.append(/^\s+$/.test(p) ? p : el("span", { class: "w" }, p));
          c.replaceWith(f);
        }
      };
      walk(h); $$(".w", h).forEach((w, i) => w.style.setProperty("--wi", i)); h.classList.add("split");
    };
    const hs = $$("main h1, main h2");
    hs.forEach(split);
    const io = new IntersectionObserver((es) => { for (const e of es) if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }, { threshold: .15 });
    hs.forEach((h) => io.observe(h));
  }

  /* ---------- a soft light follows the pointer across cards ---------- */
  for (const c of $$(".card, .lmsg, .node, .note, .wcard")) {
    c.classList.add("glow");
    c.addEventListener("pointermove", (e) => { const r = c.getBoundingClientRect(); c.style.setProperty("--gx", `${e.clientX - r.left}px`); c.style.setProperty("--gy", `${e.clientY - r.top}px`); });
  }
  /* the main buttons lean toward the pointer */
  if (!reduce && matchMedia("(pointer: fine)").matches) for (const b of $$(".hero .btn, .close .btn")) {
    b.addEventListener("pointermove", (e) => { const r = b.getBoundingClientRect(); b.style.translate = `${(e.clientX - r.left - r.width / 2) * .18}px ${(e.clientY - r.top - r.height / 2) * .3}px`; });
    b.addEventListener("pointerleave", () => { b.style.translate = ""; });
  }

  /* ---------- the band: drifts on its own, faster while the page scrolls ---------- */
  const bandRows = $$(".band__row").map((r, i) => {
    const s = r.firstElementChild; for (let k = 0; k < 3; k++) r.append(s.cloneNode(true));
    return { r, x: 0, dir: i ? 1 : -1 };
  });
  let lastY = scrollY, bandOn = false, vel = 0;
  visible($(".band"), (v) => { bandOn = v; if (v && !reduce) requestAnimationFrame(bandTick); });
  function bandTick() {
    vel = vel * .9 + Math.abs(scrollY - lastY) * .1; lastY = scrollY;
    for (const b of bandRows) {
      const w = b.r.firstElementChild.offsetWidth || 1;
      b.x += b.dir * (.35 + vel * .6);
      if (b.x < -w) b.x += w; if (b.x > 0) b.x -= w;
      b.r.style.transform = `translate3d(${b.x}px,0,0)`;
    }
    if (bandOn) requestAnimationFrame(bandTick);
  }

  /* ---------- motion: nav tone, field-map reveal, the pinned story ---------- */
  const nav = $("#nav");
  const nights = $$("section.night");
  const navTone = () => {
    nav.classList.toggle("is-stuck", scrollY > 8);
    const y = nav.offsetHeight / 2;
    nav.classList.toggle("is-dark", nights.some((s) => { const r = s.getBoundingClientRect(); return r.top <= y && r.bottom >= y; }));
  };
  addEventListener("scroll", navTone, { passive: true }); navTone();
  if (reduce || !("IntersectionObserver" in window)) fm.classList.add("is-in");
  else new IntersectionObserver((es, o) => { for (const e of es) if (e.isIntersecting) { fm.classList.add("is-in"); o.disconnect(); } }, { threshold: .25 }).observe(fm);

  /* ---------- the service ruler (desktop, mouse): our own build of the premotio-style ruler. 1px mint ticks on the
     right edge; the stretch where you are (as tall as a scrollbar thumb would be) reaches full width and darker,
     easing off in a cosine curve. Ticks grow in when you scroll and draw back in after a second of stillness;
     hover keeps them out, drag moves the page. ---------- */
  if (matchMedia("(min-width: 1024px) and (pointer: fine)").matches) (() => {
    const R = { pitch: 11, rest: .5, least: 88, ramp: 55, stays: 1000, grows: 300 };
    const root = el("div", { class: "ruler", "aria-hidden": "true" });
    const cv = el("canvas", { class: "ruler__cv" });
    root.append(cv); document.body.append(root);
    document.documentElement.classList.add("has-ruler");
    const ctx = cv.getContext("2d");
    const clamp = (v) => Math.min(1, Math.max(0, v));
    let W = 14, H = 0, dpr = 1, at = 0, tw = null, hideT = 0, raf = 0, over = false, drag = false, grab = 0;
    const read = () => {
      const L = window.__deskLenis, limit = L ? L.limit : document.documentElement.scrollHeight - innerHeight;
      return { limit, y: L ? L.animatedScroll : scrollY };
    };
    const thumb = () => {
      const { limit, y } = read();
      if (limit <= 0) return null;
      const len = Math.min(H, Math.max(R.least, H * innerHeight / (innerHeight + limit)));
      return { len, mid: len / 2 + clamp(y / limit) * (H - len), limit };
    };
    const swell = (d, len) => { const r = Math.abs(d) - len / 2; return r <= 0 ? 1 : r >= R.ramp ? 0 : .5 + .5 * Math.cos(Math.PI * r / R.ramp); };
    const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
    function size() {
      dpr = devicePixelRatio || 1; W = root.clientWidth; H = innerHeight;
      cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    }
    function draw(now) {
      raf = 0;
      if (tw) {
        const k = clamp((now - tw.t0) / R.grows), e = tw.to ? 1 - (1 - k) ** 3 : k ** 3;
        at = tw.from + (tw.to - tw.from) * e; if (k >= 1) tw = null;
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
      const t = thumb();
      if (t && at > 0) {
        const night = nav.classList.contains("is-dark");
        const lo = night ? [44, 74, 63] : [196, 228, 214], hi = night ? [117, 219, 182] : [0, 150, 108];
        const n = Math.floor((H - 1) / R.pitch) + 1, first = (H - 1 - (n - 1) * R.pitch) / 2;
        for (let i = 0; i < n; i++) {
          const y = Math.round((first + i * R.pitch) * dpr) / dpr, sw = swell(y + .5 - t.mid, t.len);
          const len = W * at * (R.rest + (1 - R.rest) * sw);
          const c = mix(lo, hi, sw); ctx.fillStyle = `rgb(${c[0]},${c[1]},${c[2]})`;
          ctx.fillRect(W - len, y, len, 1);
        }
      }
      if (tw || at > 0) raf = requestAnimationFrame(draw);
    }
    const kick = () => { if (!raf) raf = requestAnimationFrame(draw); };
    const tweenTo = (to) => {
      if ((tw ? tw.to : at) === to) return;
      if (reduce) { at = to; tw = null; } else tw = { from: at, to, t0: performance.now() };
      kick();
    };
    const sleep = () => { hideT = 0; if (!over && !drag) tweenTo(0); };
    const show = () => { tweenTo(1); clearTimeout(hideT); hideT = setTimeout(sleep, R.stays); kick(); };
    const goTo = (clientY) => {
      const t = thumb(); if (!t) return;
      const top = clamp((clientY - grab - t.len / 2) / (H - t.len)) * t.limit, L = window.__deskLenis;
      L ? L.scrollTo(top, { immediate: true }) : scrollTo(0, top);
    };
    const move = (e) => { if (e.buttons === 0) return up(); goTo(e.clientY); };
    const up = () => {
      if (!drag) return; drag = false; document.documentElement.classList.remove("ruler-grab");
      removeEventListener("pointermove", move); removeEventListener("pointerup", up); removeEventListener("pointercancel", up); removeEventListener("blur", up);
      show();
    };
    root.addEventListener("pointerdown", (e) => {
      const t = thumb(); if (e.button !== 0 || !t) return;
      e.preventDefault();
      grab = Math.abs(e.clientY - t.mid) <= t.len / 2 ? e.clientY - t.mid : 0;
      drag = true; document.documentElement.classList.add("ruler-grab");
      addEventListener("pointermove", move); addEventListener("pointerup", up); addEventListener("pointercancel", up); addEventListener("blur", up);
      show(); goTo(e.clientY);
    });
    root.addEventListener("pointerenter", () => { over = true; show(); });
    root.addEventListener("pointerleave", () => { over = false; show(); });
    addEventListener("scroll", show, { passive: true });
    let rz; addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(() => { size(); kick(); }, 120); });
    size();
  })();

  const gsap = window.gsap, ST = window.ScrollTrigger;
  /* below desktop, the thread in the middle of the screen is the one shown */
  const langIO = () => {
    if (!("IntersectionObserver" in window)) return null;
    const o = new IntersectionObserver((es) => { for (const e of es) if (e.isIntersecting) showLang(e.target.dataset.langSample); }, { rootMargin: "-45% 0px -45% 0px" });
    lmsgs.forEach((b) => o.observe(b)); return o;
  };
  if (!gsap || !ST || reduce) { storyAt(4); if (!reduce) langIO(); return; }
  gsap.registerPlugin(ST);
  /* smooth scrolling, driven by GSAP's clock so the pinned sections stay in step */
  if (window.Lenis) {
    const lenis = new window.Lenis({ lerp: .11, smoothWheel: true, anchors: { offset: -72 } });
    window.__deskLenis = lenis;   /* the scroll ruler scrolls through it */
    lenis.on("scroll", ST.update);
    gsap.ticker.add((t) => lenis.raf(t * 1000));
    gsap.ticker.lagSmoothing(0);
  }
  const mm = gsap.matchMedia();
  /* pins are made in page order, so each one's start counts the space the earlier one adds.
     The whole section holds under the nav (never half cut), and each step costs a short scroll. */
  const STEP = 190;
  const holdSection = (sel, steps, at, step = STEP) => {
    const sec = $(sel);
    return ST.create({
      trigger: sec, start: () => (sec.dataset.under === "nav" ? (sec.offsetHeight > innerHeight ? "bottom bottom" : "top top") : sec.offsetHeight > innerHeight - 68 ? "bottom bottom" : "top top+=68"),
      end: () => `+=${step * (steps - 1) + 160}`, pin: true, scrub: true, anticipatePin: 1,
      onUpdate: (self) => at(Math.min(steps - 1, Math.floor(self.progress * steps * .999))),
    });
  };
  const holdStory = () => {
    const grid = $("#story-grid"), head = $("#story .sec__head"), mid = () => Math.round((innerHeight + 68) / 2);  /* centred under the nav */
    const fade = gsap.fromTo(head, { opacity: 1, y: 0 }, { opacity: 0, y: -28, ease: "none", immediateRender: false,
      scrollTrigger: { trigger: grid, start: "top 62%", end: () => `center ${mid()}px`, scrub: true } });
    const pin = ST.create({
      trigger: grid, start: () => (grid.offsetHeight > innerHeight - 112 ? "bottom bottom-=16" : `center ${mid()}px`),
      end: () => `+=${STEP * 4 + 120}`, pin: true, scrub: true, anticipatePin: 1,
      onUpdate: (self) => storyAt(Math.min(4, Math.floor(self.progress * 5 * .999))),
    });
    return { kill() { fade.scrollTrigger.kill(); fade.kill(); gsap.set(head, { clearProps: "opacity,transform" }); pin.kill(); } };
  };
  mm.add("(min-width: 1024px)", () => {
    const pins = [
      holdSection("#product", DIDS.length, (i) => pick(DIDS[i]), 320),
      holdSection("#languages", LIDS.length, (i) => showLang(LIDS[i])),
      (storyAt(0), holdStory()),
    ];
    return () => { pins.forEach((t) => t.kill()); storyAt(4); };
  });
  /* phones and tablets: no pinning; §03's cards and §05's steps advance as their block scrolls past */
  const walk = (trigger, n, at, start = "top 75%", end = "bottom 45%") => ST.create({
    trigger, start, end, onUpdate: (self) => at(Math.min(n - 1, Math.floor(self.progress * n * .999))),
    onLeaveBack: () => at(0), onLeave: () => at(n - 1),
  });
  mm.add("(max-width: 1023px)", () => {
    pick(DIDS[0]); storyAt(0);
    const ts = [walk($("#deck"), DIDS.length, (i) => pick(DIDS[i]), "top 70%", "bottom 35%"), walk($("#story-grid"), 5, storyAt)];
    const o = langIO();
    return () => { ts.forEach((t) => t.kill()); o && o.disconnect(); storyAt(4); };
  });
  /* pinning adds height above the later sections: re-measure their lines */
  ST.addEventListener("refresh", redraw);
})();
