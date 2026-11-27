/* Skywave Intercept front end. Plain JavaScript, no build step.
   All decoded radio text is inserted with textContent (never innerHTML). */
"use strict";

const S = { info: null, modes: {}, devices: [], views: {}, maps: {}, rows: {}, markers: {}, current: null };
const MAX_ROWS = 500;

// ---------- helpers ----------
function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v;
    else if (k === "text") e.textContent = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v);
  }
  for (const k of kids) if (k != null) e.append(k);
  return e;
}
async function api(path, opts = {}) {
  const r = await fetch(path, opts);
  const ct = r.headers.get("content-type") || "";
  const body = ct.includes("json") ? await r.json() : await r.text();
  if (!r.ok) throw new Error(body.error || r.statusText);
  return body;
}
const post = (path, data) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data || {}) });
const fmt = v => (v === null || v === undefined) ? "" : (typeof v === "number" ? String(Math.round(v * 10000) / 10000) : String(v));
const ago = ts => { const s = Math.round(Date.now() / 1000 - ts); return s < 60 ? `${s}s` : `${Math.round(s / 60)}m`; };

// ---------- navigation ----------
function addNav(id, label, withDot = false) {
  const a = el("a", { "data-view": id, onclick: () => show(id) }, el("span", { text: label }));
  if (withDot) a.append(el("span", { class: "dot", id: `dot-${id}` }));
  document.getElementById("nav").append(a);
}
function show(id) {
  S.current = id;
  for (const [k, v] of Object.entries(S.views)) v.classList.toggle("hidden", k !== id);
  document.querySelectorAll("#nav a").forEach(a => a.classList.toggle("active", a.dataset.view === id));
  if (S.maps[id]) setTimeout(() => S.maps[id].invalidateSize(), 50);
  if (id === "dashboard") renderDashboard();
  if (id === "space") loadSpace();
  if (id === "tools") loadTools();
  location.hash = id;
}
function addView(id, node) {
  node.classList.add("hidden");
  document.getElementById("views").append(node);
  S.views[id] = node;
}

// ---------- mode views ----------
function deviceSelect(def) {
  const sel = el("select", { name: "device" });
  const list = S.devices.length ? S.devices : [{ index: 0, name: "Device 0 (none detected)" }];
  for (const d of list) sel.append(el("option", { value: d.index, text: `#${d.index} ${d.name}${d.serial ? " SN " + d.serial : ""}` }));
  sel.value = def;
  return sel;
}
function buildField(f) {
  let input;
  if (f.name === "device") input = deviceSelect(f.default);
  else if (f.type === "select") {
    input = el("select", { name: f.name });
    for (const o of f.options) input.append(el("option", { value: o, text: o }));
    input.value = f.default;
  } else {
    input = el("input", { name: f.name, type: f.type === "number" ? "number" : "text", value: f.default });
    if (f.name === "freqs") input.style.minWidth = "330px";
  }
  if (f.name === "gain") input.value = S.info.settings.default_gain;
  if (f.name === "ppm") input.value = S.info.settings.default_ppm;
  return el("label", {}, f.label, input);
}
function formValues(form) {
  const out = {};
  form.querySelectorAll("input,select").forEach(i => out[i.name] = i.value);
  return out;
}

function buildModeView(m) {
  const v = el("section");
  v.append(el("h2", { text: m.title }), el("p", { class: "desc", text: m.description }));
  if (m.missing_tools.length && !S.info.demo)
    v.append(el("div", { class: "warnbox", text: `Not installed: ${m.missing_tools.join(", ")} - see the Tools page.` }));

  const form = el("div", { class: "form" });
  m.fields.forEach(f => form.append(buildField(f)));
  const startBtn = el("button", { class: "primary", text: m.name === "listen" ? "▶ Listen" : "▶ Start" });
  const stopBtn = el("button", { class: "danger", text: "■ Stop", disabled: "" });
  form.append(startBtn, stopBtn);
  const status = el("div", { class: "statusline", id: `status-${m.name}`, text: "Stopped" });
  const card = el("div", { class: "card" }, form, status);
  v.append(card);

  if (m.name === "listen") {
    setupListen(m, form, startBtn, stopBtn);
  } else {
    startBtn.onclick = async () => {
      startBtn.disabled = true;
      try { await post(`/api/modes/${m.name}/start`, formValues(form)); }
      catch (e) { setStatusErr(m.name, e.message); startBtn.disabled = false; }
    };
    stopBtn.onclick = () => post(`/api/modes/${m.name}/stop`);
    const tools = el("div", { class: "form", style: "margin-top:10px" },
      el("button", { text: "Export CSV", onclick: () => location.href = `/api/modes/${m.name}/export.csv` }),
      el("button", { text: "Clear", onclick: async () => { await post(`/api/modes/${m.name}/clear`); clearRows(m.name); } }));
    card.append(tools);
  }

  if (m.has_map) {
    const mapDiv = el("div", { class: "map", id: `map-${m.name}` });
    v.append(mapDiv);
  }
  if (m.columns.length) {
    const thead = el("tr", {}, el("th", { text: "Time" }), ...m.columns.map(c => el("th", { text: c[1] })));
    const tbody = el("tbody", { id: `tbody-${m.name}` });
    v.append(el("div", { class: "tablewrap" }, el("table", {}, el("thead", {}, thead), tbody)));
  }
  const log = el("div", { class: "log", id: `log-${m.name}` });
  v.append(el("details", {}, el("summary", { text: "Decoder log" }), log));
  m._start = startBtn; m._stop = stopBtn;
  addView(m.name, v);
  if (m.has_map) initMap(m.name);
}

function setStatusErr(name, msg) {
  const s = document.getElementById(`status-${name}`);
  s.textContent = "";
  s.append(el("span", { class: "err", text: "⚠ " + msg }));
}
function updateStatus(name, st) {
  const m = S.modes[name];
  if (!m) return;
  m.status = st;
  m._start.disabled = st.running;
  m._stop.disabled = !st.running;
  const dot = document.getElementById(`dot-${name}`);
  if (dot) dot.classList.toggle("on", st.running);
  const s = document.getElementById(`status-${name}`);
  if (st.running) s.textContent = `Running${st.demo ? " (demo)" : ""} on SDR #${st.device ?? "-"} · ${st.count} decoded`;
  else if (st.last_error) setStatusErr(name, st.last_error);
  else s.textContent = "Stopped";
}

// ---------- tables ----------
function rowFor(m, data, ts) {
  const tr = el("tr", { class: "new" });
  tr.append(el("td", { text: new Date(ts * 1000).toLocaleTimeString() }));
  for (const [k] of m.columns) tr.append(el("td", { class: (k === "message" || k === "text" || k === "comment" || k === "summary") ? "msg" : "", text: fmt(data[k]) }));
  tr._ts = ts;
  return tr;
}
function addEvent(name, msg, live = true) {
  const m = S.modes[name];
  if (!m || !m.columns.length) return;
  const tbody = document.getElementById(`tbody-${name}`);
  const rows = S.rows[name] = S.rows[name] || new Map();
  const tr = rowFor(m, msg.data, msg.ts);
  if (m.key) {
    const id = msg.data[m.key];
    const old = rows.get(id);
    if (old) old.replaceWith(tr); else tbody.prepend(tr);
    rows.set(id, tr);
    updateMarker(name, id, msg.data);
  } else {
    tbody.prepend(tr);
    while (tbody.children.length > MAX_ROWS) tbody.lastChild.remove();
  }
  if (live && m.status) { m.status.count = (m.status.count || 0) + 1; updateStatus(name, m.status); }
}
function clearRows(name) {
  document.getElementById(`tbody-${name}`).textContent = "";
  if (S.rows[name]) S.rows[name].clear();
  const mk = S.markers[name];
  if (mk) { for (const x of mk.values()) x.remove(); mk.clear(); }
}
// aircraft disappear from the table/map after 60 s without updates
setInterval(() => {
  const rows = S.rows.adsb; if (!rows) return;
  const now = Date.now() / 1000;
  for (const [id, tr] of rows) if (now - tr._ts > 60) {
    tr.remove(); rows.delete(id);
    const mk = S.markers.adsb && S.markers.adsb.get(id); if (mk) { mk.remove(); S.markers.adsb.delete(id); }
  }
}, 5000);

// ---------- maps ----------
function initMap(name) {
  if (typeof L === "undefined") {
    document.getElementById(`map-${name}`).textContent = "Map library failed to load.";
    return;
  }
  const st = S.info.settings;
  const map = L.map(`map-${name}`).setView([st.station_lat, st.station_lon], 8);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
    { maxZoom: 18, attribution: "© OpenStreetMap contributors" }).addTo(map);
  L.marker([st.station_lat, st.station_lon], { icon: L.divIcon({ className: "", html: '<div class="home-pin"></div>', iconSize: [12, 12] }) })
    .addTo(map).bindTooltip("My station");
  S.maps[name] = map;
  S.markers[name] = new Map();
}
function updateMarker(name, id, d) {
  const map = S.maps[name];
  if (!map || d.lat == null || d.lon == null) return;
  const markers = S.markers[name];
  let html, label;
  if (name === "adsb") {
    html = `<div class="plane" style="transform:rotate(${(d.track || 0) - 45}deg)">✈</div>`;
    label = `${d.callsign || d.icao} ${d.altitude ?? ""} ft`;
  } else if (name === "ais") {
    html = `<div class="ship" style="transform:rotate(${d.course || 0}deg)">▲</div>`;
    label = d.name || d.mmsi;
  } else {
    html = '<div class="aprs-pin"></div>';
    label = d.callsign;
  }
  const icon = L.divIcon({ className: "", html, iconSize: [18, 18], iconAnchor: [9, 9] });
  let mk = markers.get(id);
  if (!mk) {
    mk = L.marker([d.lat, d.lon], { icon }).addTo(map);
    markers.set(id, mk);
  } else {
    mk.setLatLng([d.lat, d.lon]); mk.setIcon(icon);
  }
  mk.unbindTooltip(); mk.bindTooltip(el("span", { text: String(label) }));   // element, so radio text is never parsed as HTML
}

// ---------- listen ----------
function setupListen(m, form, startBtn, stopBtn) {
  let ctx = null, ctrl = null;
  const vol = el("input", { type: "range", min: "0", max: "2", step: "0.05", value: "1" });
  form.append(el("label", {}, "Volume", vol));
  let gainNode = null;
  vol.oninput = () => { if (gainNode) gainNode.gain.value = vol.value; };
  const stop = () => {
    if (ctrl) ctrl.abort();
    if (ctx) ctx.close();
    ctx = ctrl = gainNode = null;
    updateStatus("listen", { running: false, count: 0 });
  };
  stopBtn.onclick = stop;
  startBtn.onclick = async () => {
    stop();
    const p = new URLSearchParams(formValues(form));
    ctrl = new AbortController();
    try {
      ctx = new AudioContext({ sampleRate: 24000 });
      gainNode = ctx.createGain(); gainNode.gain.value = vol.value; gainNode.connect(ctx.destination);
      const r = await fetch(`/api/listen/audio?${p}`, { signal: ctrl.signal });
      if (!r.ok) throw new Error((await r.json()).error);
      updateStatus("listen", { running: true, device: p.get("device"), count: 0, demo: S.info.demo });
      document.getElementById("status-listen").textContent = `Listening to ${p.get("freq")} MHz ${p.get("mod").toUpperCase()}`;
      const reader = r.body.getReader();
      let t = ctx.currentTime + 0.3, left = new Uint8Array(0);
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        const buf = new Uint8Array(left.length + value.length); buf.set(left); buf.set(value, left.length);
        const n = Math.floor(buf.length / 2);
        left = buf.slice(n * 2);
        if (!n) continue;
        const dv = new DataView(buf.buffer, 0, n * 2);
        const ab = ctx.createBuffer(1, n, 24000), ch = ab.getChannelData(0);
        for (let i = 0; i < n; i++) ch[i] = dv.getInt16(i * 2, true) / 32768;
        const src = ctx.createBufferSource(); src.buffer = ab; src.connect(gainNode);
        if (t < ctx.currentTime) t = ctx.currentTime + 0.15;      // recover after squelch gaps
        if (t - ctx.currentTime > 1.5) t = ctx.currentTime + 0.3; // don't drift behind
        src.start(t); t += ab.duration;
      }
    } catch (e) {
      if (e.name !== "AbortError") setStatusErr("listen", e.message);
    }
  };
}

// ---------- dashboard ----------
function buildDashboard() {
  const v = el("section", {}, el("h2", { text: "Dashboard" }),
    el("p", { class: "desc", text: "Choose a mode on the left. One SDR can run one mode at a time." }),
    el("div", { class: "card" }, el("h3", { text: "SDR devices" }), el("div", { id: "dash-devices" }),
      el("button", { text: "Re-scan devices", onclick: async () => { S.devices = await api("/api/devices?refresh=1"); renderDashboard(); } })),
    el("div", { class: "grid", id: "dash-modes" }));
  addView("dashboard", v);
}
function renderDashboard() {
  const dv = document.getElementById("dash-devices"); dv.textContent = "";
  if (!S.devices.length) dv.append(el("p", { class: "small", text: "No RTL-SDR found. Check the USB cable, the driver (Zadig on Windows), and that rtl_test is installed." }));
  for (const d of S.devices) dv.append(el("p", { text: `#${d.index}  ${d.name}  ${d.serial ? "SN " + d.serial : ""}  ${d.in_use_by ? "- in use by " + d.in_use_by : "- free"}` }));
  const g = document.getElementById("dash-modes"); g.textContent = "";
  for (const m of Object.values(S.modes)) {
    const st = m.status || {};
    g.append(el("div", { class: "card", style: "cursor:pointer", onclick: () => show(m.name) },
      el("div", { class: "small", text: m.title }),
      el("div", { class: "stat", text: st.running ? `${st.count}` : "-" }),
      el("div", { class: "small", text: st.running ? "running · decoded" : (m.missing_tools.length && !S.info.demo ? "tools missing" : "stopped") })));
  }
}

// ---------- space weather ----------
function buildSpace() {
  addView("space", el("section", {}, el("h2", { text: "Space weather / HF propagation" }),
    el("p", { class: "desc", text: "Live from NOAA Space Weather Prediction Center. Needs internet." }),
    el("div", { id: "space-body" }, "Loading…"),
    el("button", { text: "Refresh", onclick: () => loadSpace(true) })));
}
async function loadSpace(force) {
  const b = document.getElementById("space-body");
  try {
    const d = await api(`/api/spaceweather${force ? "?refresh=1" : ""}`);
    b.textContent = "";
    const kp = d.kp || [];
    const last = kp.length ? kp[kp.length - 1] : null;
    const scales = d.scales || {};
    const names = { R: "Radio blackouts", S: "Solar radiation", G: "Geomagnetic storms" };
    const grid = el("div", { class: "grid" },
      el("div", { class: "card" }, el("div", { class: "small", text: "Planetary Kp (latest)" }),
        el("div", { class: "stat", text: last ? last.kp.toFixed(2) : "n/a" }),
        el("div", { class: "small", text: last ? last.time + " UTC" : "" })),
      el("div", { class: "card" }, el("div", { class: "small", text: "10.7 cm solar flux" }),
        el("div", { class: "stat", text: d.flux ? fmt(d.flux.flux) : "n/a" }),
        el("div", { class: "small", text: d.flux ? String(d.flux.time) : "" })));
    for (const k of ["R", "S", "G"]) if (scales[k])
      grid.append(el("div", { class: "card" }, el("div", { class: "small", text: names[k] }),
        el("div", { class: "stat", text: `${k}${scales[k].scale ?? "?"}` }), el("div", { class: "small", text: scales[k].text || "" })));
    b.append(grid);
    if (kp.length) {
      const bars = el("div", { class: "kpbars" });
      for (const r of kp) bars.append(el("div", { class: "kpbar" + (r.kp >= 7 ? " k7" : r.kp >= 5 ? " k5" : ""), title: `${r.time}: Kp ${r.kp}`, style: `height:${Math.max(3, r.kp / 9 * 100)}%` }));
      b.append(el("div", { class: "card" }, el("div", { class: "small", text: "Kp, last 24 readings (3-hour steps). Kp 5+ = storm, HF often degraded." }), bars));
    }
    for (const e of d.errors || []) b.append(el("div", { class: "warnbox", text: e }));
  } catch (e) { b.textContent = "Could not load: " + e.message; }
}

// ---------- tools & settings ----------
function buildTools() {
  const st = S.info.settings;
  const f = (name, label, value, type = "text") => el("label", {}, label, el("input", { name, value, type }));
  const form = el("div", { class: "form" },
    f("default_gain", "Default gain", st.default_gain), f("default_ppm", "Default PPM", st.default_ppm, "number"),
    f("station_lat", "Station latitude", st.station_lat, "number"), f("station_lon", "Station longitude", st.station_lon, "number"),
    f("port", "Web port (restart needed)", st.port, "number"), f("acars_template", "ACARS command template", st.acars_template));
  form.querySelector("[name=acars_template]").style.minWidth = "380px";
  const logChk = el("input", { type: "checkbox", name: "log_to_disk" });
  logChk.checked = st.log_to_disk;
  form.append(el("label", {}, "Save decodes to data/logs", logChk));
  const msg = el("span", { class: "small" });
  form.append(el("button", { class: "primary", text: "Save settings", onclick: async () => {
    const data = {};
    form.querySelectorAll("input").forEach(i => data[i.name] = i.type === "checkbox" ? i.checked : i.value);
    try { const r = await post("/api/settings", data); S.info.settings = r.settings; msg.textContent = "Saved. Reload the page for map/default changes."; }
    catch (e) { msg.textContent = "Error: " + e.message; }
  } }), msg);
  addView("tools", el("section", {}, el("h2", { text: "Tools & settings" }),
    el("p", { class: "desc", text: `${S.info.platform} · Python ${S.info.python}` }),
    el("div", { class: "card" }, el("h3", { text: "Settings" }), form),
    el("div", { class: "card" }, el("h3", { text: "External decoder programs" }), el("div", { id: "tools-body" }))));
}
async function loadTools() {
  const b = document.getElementById("tools-body");
  const list = await api("/api/tools");
  const tb = el("tbody");
  for (const t of list) tb.append(el("tr", {}, el("td", { text: t.found ? "✅" : "❌" }), el("td", { text: t.tool }),
    el("td", { text: t.used_by }), el("td", { class: "msg", text: t.found ? t.path : t.install })));
  b.textContent = "";
  b.append(el("div", { class: "tablewrap" }, el("table", {}, el("thead", {}, el("tr", {},
    el("th", { text: "" }), el("th", { text: "Program" }), el("th", { text: "Used by" }), el("th", { text: "Path / how to install" }))), tb)));
}

// ---------- live stream ----------
function connect() {
  const conn = document.getElementById("conn");
  const es = new EventSource("/api/stream");
  es.onopen = () => { conn.textContent = "live"; conn.className = "badge ok"; };
  es.onerror = () => { conn.textContent = "reconnecting…"; conn.className = "badge bad"; };
  es.onmessage = ev => {
    const msg = JSON.parse(ev.data);
    if (msg.kind === "event") addEvent(msg.mode, msg);
    else if (msg.kind === "status") updateStatus(msg.mode, msg.data);
    else if (msg.kind === "log") {
      const lg = document.getElementById(`log-${msg.mode}`);
      if (lg) { lg.append(msg.data + "\n"); if (lg.childNodes.length > 300) lg.firstChild.remove(); lg.scrollTop = lg.scrollHeight; }
    }
  };
}

// ---------- boot ----------
async function boot() {
  S.info = await api("/api/info");
  if (S.info.demo) document.getElementById("demo-badge").classList.remove("hidden");
  try { S.devices = await api("/api/devices"); } catch { S.devices = []; }
  const modes = await api("/api/modes");
  addNav("dashboard", "Dashboard");
  buildDashboard();
  document.getElementById("nav").append(el("div", { class: "sep" }));
  for (const m of modes) {
    S.modes[m.name] = m;
    addNav(m.name, m.title, true);
    buildModeView(m);
    updateStatus(m.name, m.status);
    for (const msg of await api(`/api/modes/${m.name}/recent?limit=200`)) addEvent(m.name, msg, false);
  }
  document.getElementById("nav").append(el("div", { class: "sep" }));
  addNav("space", "Space weather"); buildSpace();
  addNav("tools", "Tools & settings"); buildTools();
  connect();
  const start = location.hash.slice(1);
  show(S.views[start] ? start : "dashboard");
}
boot().catch(e => { document.getElementById("views").textContent = "Failed to start UI: " + e.message; });
