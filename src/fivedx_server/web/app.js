/* 5Dx Control Server: operator console (vanilla JS, no external dependencies). */
"use strict";

const ROLES = { VIEWER: 10, OPERATOR: 20, TECHNICIAN: 30, ADMIN: 40 };
const S = {
  token: localStorage.getItem("fivedx.token") || "",
  user: JSON.parse(localStorage.getItem("fivedx.user") || "null"),
  ws: null, wsRetry: 0, pollTimer: null,
  show: null, devices: null, clockOffset: 0,
  programmes: [], selected: null,
  auditOffset: 0,
};

/* ------------------------------------------------------------ helpers */
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "text") el.textContent = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}
function fmtTime(sec) {
  if (sec === null || sec === undefined || Number.isNaN(sec)) return "--:--.-";
  const neg = sec < 0; sec = Math.abs(sec);
  const m = Math.floor(sec / 60), s = sec - m * 60;
  return (neg ? "-" : "") + String(m).padStart(2, "0") + ":" + s.toFixed(1).padStart(4, "0");
}
function fmtBytes(n) {
  if (!n) return "0 B";
  const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0;
  while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
  return n.toFixed(i ? 1 : 0) + " " + u[i];
}
function roleAtLeast(role) { return S.user && ROLES[S.user.role] >= ROLES[role]; }
function toast(msg, bad = false) {
  const t = $("#toast"); t.textContent = msg; t.className = "toast" + (bad ? " bad" : ""); t.hidden = false;
  clearTimeout(toast._t); toast._t = setTimeout(() => (t.hidden = true), bad ? 7000 : 3500);
}
function modal(content, { ok = null } = {}) {
  const d = $("#modal"); const c = $("#modal-content"); c.replaceChildren(content);
  const okBtn = $("#modal-ok"); okBtn.hidden = !ok; if (ok) okBtn.textContent = ok;
  d.showModal();
  return new Promise((resolve) => d.addEventListener("close", () => resolve(d.returnValue === "ok"), { once: true }));
}

async function api(method, path, body, raw = false) {
  const opts = { method, headers: {} };
  if (S.token) opts.headers.Authorization = "Bearer " + S.token;
  if (body !== undefined) { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body); }
  const res = await fetch(path, opts);
  if (res.status === 401 && path !== "/api/v1/auth/login") { logout(true); throw new Error("session expired"); }
  const data = raw ? res : await res.json().catch(() => ({}));
  if (!res.ok) {
    let d = data && data.detail;
    if (d && typeof d === "object") d = d.detail || d.message || JSON.stringify(d);
    const err = new Error(d || res.statusText); err.status = res.status; err.data = data; throw err;
  }
  return data;
}

/* --------------------------------------------------------------- auth */
async function login(ev) {
  ev.preventDefault();
  const f = new FormData(ev.target);
  $("#login-error").textContent = "";
  try {
    const r = await api("POST", "/api/v1/auth/login", { username: f.get("username"), password: f.get("password") });
    S.token = r.token; S.user = { username: r.username, role: r.role };
    localStorage.setItem("fivedx.token", S.token); localStorage.setItem("fivedx.user", JSON.stringify(S.user));
    ev.target.reset(); start();
  } catch (e) { $("#login-error").textContent = e.message; }
}
function logout(expired = false) {
  if (S.token && !expired) fetch("/api/v1/auth/logout", { method: "POST", headers: { Authorization: "Bearer " + S.token } }).catch(() => {});
  S.token = ""; S.user = null; localStorage.removeItem("fivedx.token"); localStorage.removeItem("fivedx.user");
  if (S.ws) { S.ws.onclose = null; S.ws.close(); S.ws = null; }
  clearInterval(S.pollTimer);
  $("#app-view").hidden = true; $("#login-view").hidden = false;
  if (expired) $("#login-error").textContent = "Session expired — please sign in again.";
}

/* ------------------------------------------------------------- routing */
function applyRoleGates() {
  $$("[data-min-role]").forEach((el) => (el.hidden = !roleAtLeast(el.dataset.minRole)));
}
function route() {
  let view = (location.hash || "#show").slice(1);
  const link = $(`#nav a[data-view="${view}"]`);
  if (!link || link.hidden) view = "show";
  $$(".view").forEach((v) => (v.hidden = v.id !== "view-" + view));
  $$("#nav a").forEach((a) => a.classList.toggle("active", a.dataset.view === view));
  ({ programmes: loadProgrammes, devices: loadDevices, audit: loadAudit, users: loadUsers, system: loadSystem }[view] || (() => {}))();
}

/* --------------------------------------------------------- live state */
function connectLive() {
  if (S.ws) { S.ws.onclose = null; S.ws.close(); }
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  const ws = new WebSocket(`${proto}//${location.host}/ws/v1/operator?token=${encodeURIComponent(S.token)}`);
  S.ws = ws;
  ws.onopen = () => { S.wsRetry = 0; $("#link-state").classList.add("live"); clearInterval(S.pollTimer); };
  ws.onmessage = (ev) => { const m = JSON.parse(ev.data); if (m.type === "state") applyState(m.show, m.devices); };
  ws.onclose = (ev) => {
    $("#link-state").classList.remove("live");
    if (ev.code === 4401) { logout(true); return; }
    S.wsRetry = Math.min(S.wsRetry + 1, 6);
    clearInterval(S.pollTimer); S.pollTimer = setInterval(poll, 1500);
    setTimeout(() => S.token && connectLive(), 500 * 2 ** S.wsRetry);
  };
}
async function poll() {
  try {
    const [show, devices] = await Promise.all([api("GET", "/api/v1/playback/state"), api("GET", "/api/v1/devices")]);
    applyState(show, devices);
  } catch (e) { /* shown by link indicator */ }
}
function applyState(show, devices) {
  const progChanged = !S.show || S.show.timeline.programme_id !== show.timeline.programme_id;
  S.show = show; S.devices = devices; S.clockOffset = show.server_time - Date.now() / 1000;
  renderStatus(); renderDevices();
  if (progChanged) renderProgrammeButtons();
}
function masterNow() { return Date.now() / 1000 + S.clockOffset; }
function currentPosition() {
  const tl = S.show && S.show.timeline; if (!tl) return null;
  if (tl.state === "PLAYING" && tl.epoch !== null) {
    let p = masterNow() - tl.epoch;
    if (p >= 0 && tl.duration_s > 0) p = tl.loop ? p % tl.duration_s : Math.min(p, tl.duration_s);
    return p;
  }
  return tl.position_s;
}
function renderStatus() {
  const sh = S.show; if (!sh) return;
  const tl = sh.timeline;
  $("#st-programme").textContent = tl.programme_id ? `${tl.programme_id} · ${sh.programme_name || ""}` : "—";
  const st = $("#st-state");
  let state = tl.state;
  if (state === "PLAYING" && currentPosition() < 0) state = "SCHEDULED";
  st.textContent = state; st.className = "state " + state;
  $("#st-black").hidden = !sh.black_screen;
  $("#btn-black").classList.toggle("on", !!sh.black_screen);
  $("#st-loop").textContent = tl.state === "PLAYING" && tl.loop ? `loop ${sh.loop_count + 1}` : "";
  $("#st-phase").textContent = sh.phase_detail || "";
  const lc = sh.last_command;
  const last = $("#st-last"); last.replaceChildren();
  if (lc) last.append(h("span", { class: lc.result === "error" || lc.result === "rejected" ? "bad" : "" },
    `Last command: ${lc.action} ${lc.programme_id ?? ""} by ${lc.user} — ${lc.result}: ${lc.detail}`));
  tick();
}
function tick() {
  if (!S.show) return;
  $("#st-clock").textContent = new Date(masterNow() * 1000).toLocaleTimeString([], { hour12: false });
  const tl = S.show.timeline; const pos = currentPosition();
  $("#st-position").textContent = `${fmtTime(pos)} / ${fmtTime(tl.duration_s || null)}`;
  const pct = tl.duration_s > 0 && pos > 0 ? Math.min(100, (pos / tl.duration_s) * 100) : 0;
  $("#st-progress").style.width = pct + "%";
}

function stateClass(dev) {
  if (dev.connection === "OFFLINE") return "s-off";
  const s = (dev.state || "").toUpperCase();
  if (["ERROR", "FAULT"].includes(s) || (dev.errors && dev.errors.length && s === "ERROR")) return "s-bad";
  if (["PLAYING", "RUNNING"].includes(s)) return "s-ok";
  if (["READY", "IDLE", "STOPPED", "CONNECTED"].includes(s)) return "s-ready";
  return "s-warn";
}
function driftClass(ms) { if (ms === null || ms === undefined) return ""; const a = Math.abs(ms); return a > 100 ? "drift-bad" : a > 40 ? "drift-warn" : ""; }
function tile(dev) {
  const conn = dev.connection === "OFFLINE" ? "DISCONNECTED" : dev.state;
  const t = h("button", { class: `tile ${stateClass(dev)}`, type: "button", onclick: () => showDevice(dev.device_id) },
    h("div", { class: "id" }, h("span", {}, dev.device_id), h("span", { class: "state " + conn, text: conn })),
    h("div", { class: "row2" }, "prog ", h("b", {}, dev.programme_id ?? "—"), "pos ", h("b", {}, fmtTime(dev.position_s))),
    h("div", { class: "row2" }, "drift ", h("b", { class: driftClass(dev.drift_ms) }, dev.drift_ms ?? "—", " ms"),
      "rtt ", h("b", {}, dev.latency_ms ?? "—", " ms")),
    h("div", { class: "row2" }, "heartbeat ", h("b", {}, dev.last_heartbeat_s !== undefined ? dev.last_heartbeat_s + " s" : "—")));
  if (dev.label) t.title = dev.label;
  if (dev.errors && dev.errors.length) t.append(h("div", { class: "err", title: dev.errors.join("\n") }, "⚠ " + dev.errors[dev.errors.length - 1]));
  return t;
}
function summarise(list) {
  const conn = list.filter((d) => d.connection !== "OFFLINE");
  const playing = conn.filter((d) => ["PLAYING", "RUNNING"].includes((d.state || "").toUpperCase()));
  const drifts = conn.map((d) => d.drift_ms).filter((x) => x !== null && x !== undefined).map(Math.abs);
  const errors = conn.filter((d) => stateClass(d) === "s-bad").length;
  return `${conn.length}/${list.length} connected · ${playing.length} running` +
    (drifts.length ? ` · max |drift| ${Math.max(...drifts).toFixed(1)} ms` : "") + (errors ? ` · ${errors} error` : "");
}
function renderDevices() {
  const d = S.devices; if (!d) return;
  $("#vr-grid").replaceChildren(...d.vr_players.map(tile));
  $("#mc-grid").replaceChildren(...d.motion_platforms.map(tile));
  $("#vr-summary").textContent = summarise(d.vr_players);
  $("#mc-summary").textContent = summarise(d.motion_platforms);
}
function showDevice(id) {
  const all = [...(S.devices.vr_players || []), ...(S.devices.motion_platforms || [])];
  const dev = all.find((d) => d.device_id === id); if (!dev) return;
  const kv = h("div", { class: "kv" });
  const add = (k, v) => kv.append(h("div", { class: "key" }, k), h("div", { class: "mono" }, v === undefined || v === null ? "—" : typeof v === "object" ? JSON.stringify(v, null, 1) : String(v)));
  ["device_id", "label", "device_type", "connection", "state", "programme_id", "timeline_id", "position_s", "expected_position_s",
    "drift_ms", "latency_ms", "clock_offset_ms", "last_heartbeat_s", "status_age_s", "app_version", "address"].forEach((k) => add(k, dev[k]));
  for (const [k, v] of Object.entries(dev.details || {})) add(k, v);
  add("errors", (dev.errors || []).join("\n"));
  modal(h("div", {}, h("h3", {}, dev.device_id), kv));
}

/* ----------------------------------------------------------- commands */
async function refreshProgrammeList() {
  try { S.programmes = await api("GET", "/api/v1/programmes?published=true"); } catch (e) { S.programmes = []; }
  renderProgrammeButtons();
}
function renderProgrammeButtons() {
  const box = $("#programme-buttons"); const cur = S.show && S.show.timeline.programme_id;
  if (S.selected === null && cur) S.selected = cur;
  box.replaceChildren(...S.programmes.map((p) =>
    h("button", { class: "btn prog-btn" + (S.selected === p.programme_id ? " selected" : "") + (cur === p.programme_id ? " current" : ""),
      type: "button", title: p.name, onclick: () => { S.selected = p.programme_id; renderProgrammeButtons(); } },
      String(p.programme_id), h("small", {}, p.name))));
  if (!S.programmes.length) box.append(h("span", { class: "muted" }, "No published programmes."));
}
async function sendCommand(cmd) {
  const tl = S.show ? S.show.timeline : {};
  const body = {};
  if (cmd === "PLAY") {
    if (!S.selected) { toast("Select a programme first", true); return; }
    body.programme_id = S.selected;
    if (["PLAYING", "PAUSED"].includes(tl.state) && tl.programme_id && tl.programme_id !== S.selected) {
      const ok = await modal(h("p", {}, `Switch from programme ${tl.programme_id} to programme ${S.selected}? All headsets and platforms will stop, prepare and start together.`), { ok: "Switch" });
      if (!ok) return;
    }
  }
  if (cmd === "STOP" && tl.state === "PLAYING") {
    const ok = await modal(h("p", {}, "Stop the programme on all headsets and platforms? Platforms return to neutral."), { ok: "Stop" });
    if (!ok) return;
  }
  if (cmd === "BLACK_SCREEN") body.enabled = !(S.show && S.show.black_screen);
  try {
    const r = await api("POST", "/api/v1/playback/" + cmd, body);
    toast(`${cmd}: ${r.result} — ${r.detail}`);
  } catch (e) { toast(`${cmd} failed: ${e.message}`, true); }
}

/* --------------------------------------------------------- programmes */
async function loadProgrammes() {
  let list = [];
  try { list = await api("GET", "/api/v1/programmes"); } catch (e) { toast(e.message, true); return; }
  const tb = $("#programme-table tbody");
  tb.replaceChildren(...list.map((p) => {
    const v = p.video, m = p.motion;
    const status = p.published ? h("span", { class: "pill ok" }, "PUBLISHED") : h("span", { class: "pill off" }, "draft");
    const valid = { passed: "pill ok", failed: "pill bad" }[p.validation.status] || "pill off";
    const actions = h("td", {},
      h("button", { class: "btn small", onclick: () => editProgramme(p) }, "Edit"),
      uploadButton(p, "video", ".mp4,.m4v,.mov,.ogv,.ogg"),
      uploadButton(p, "motion", ".motion"),
      h("button", { class: "btn small", onclick: () => validateProgramme(p.programme_id) }, "Validate"),
      p.published ? h("button", { class: "btn small", onclick: () => publish(p.programme_id, false) }, "Unpublish")
                  : h("button", { class: "btn small primary", onclick: () => publish(p.programme_id, true) }, "Publish"),
      roleAtLeast("ADMIN") ? h("button", { class: "btn small danger", onclick: () => deleteProgramme(p) }, "Delete") : null);
    return h("tr", {},
      h("td", { class: "mono" }, p.programme_id), h("td", {}, p.name),
      h("td", {}, `${p.projection === "flat" ? "2D/flat" : p.projection + "°"} ${p.stereo.toUpperCase()}`),
      h("td", { class: "mono" }, fmtTime(p.duration_s)),
      h("td", {}, v.sha256 ? `${v.filename} (v${v.version}, ${fmtBytes(v.size)}, ${v.width}×${v.height})` : h("span", { class: "muted" }, "none"), h("div", { class: "muted mono" }, v.sha256 ? v.sha256.slice(0, 12) + "…" : "")),
      h("td", {}, m.sha256 ? `${m.filename} (v${m.version}, ${m.sample_rate_hz} Hz)` : h("span", { class: "muted" }, "none"), h("div", { class: "muted mono" }, m.sha256 ? m.sha256.slice(0, 12) + "…" : "")),
      h("td", {}, h("span", { class: valid, onclick: () => showReport(p.programme_id), style: "cursor:pointer" }, p.validation.status)),
      h("td", {}, status), actions);
  }));
  if (!list.length) tb.append(h("tr", {}, h("td", { colspan: 9, class: "muted" }, "No programmes yet. Create one, upload its video and .motion, validate and publish.")));
}
function uploadButton(p, kind, accept) {
  const input = h("input", { type: "file", accept, hidden: true });
  const bar = h("div", { class: "upload-progress", hidden: true }, h("div"));
  input.addEventListener("change", () => {
    const file = input.files[0]; if (!file) return;
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", `/api/v1/programmes/${p.programme_id}/${kind}?filename=${encodeURIComponent(file.name)}`);
    xhr.setRequestHeader("Authorization", "Bearer " + S.token);
    bar.hidden = false;
    xhr.upload.onprogress = (e) => { if (e.lengthComputable) bar.firstChild.style.width = (100 * e.loaded / e.total).toFixed(1) + "%"; };
    xhr.onload = () => {
      bar.hidden = true;
      if (xhr.status >= 200 && xhr.status < 300) { toast(`${kind} uploaded`); loadProgrammes(); refreshProgrammeList(); }
      else { let d = xhr.responseText; try { d = JSON.parse(d).detail; } catch (e) {} toast(`${kind} upload failed: ${typeof d === "string" ? d : JSON.stringify(d)}`, true); }
    };
    xhr.onerror = () => { bar.hidden = true; toast(`${kind} upload failed (network)`, true); };
    xhr.send(file);
  });
  return h("span", {}, h("button", { class: "btn small", onclick: () => input.click() }, kind === "video" ? "Video…" : "Motion…"), input, bar);
}
function checksView(checks) {
  return h("div", { class: "checks" }, ...checks.map((c) =>
    h("div", { class: "check" }, h("b", { class: "s-" + c.status }, c.status.toUpperCase()), h("span", { class: "mono" }, c.check), h("span", { class: "detail" }, c.detail))));
}
async function validateProgramme(id) {
  try {
    const r = await api("POST", `/api/v1/programmes/${id}/validate`);
    await modal(h("div", {}, h("h3", {}, `Programme ${id}: validation ${r.passed ? "PASSED" : "FAILED"}`), checksView(r.checks)));
    loadProgrammes();
  } catch (e) { toast(e.message, true); }
}
async function showReport(id) {
  try { const r = await api("GET", `/api/v1/programmes/${id}/validation`);
    modal(h("div", {}, h("h3", {}, `Programme ${id}: ${r.status}`), checksView(r.checks))); } catch (e) { toast(e.message, true); }
}
async function publish(id, on) {
  try {
    await api("POST", `/api/v1/programmes/${id}/${on ? "publish" : "unpublish"}`);
    toast(`Programme ${id} ${on ? "published" : "unpublished"}`); loadProgrammes(); refreshProgrammeList();
  } catch (e) {
    if (e.data && e.data.detail && e.data.detail.checks) modal(h("div", {}, h("h3", {}, "Publish refused: validation failed"), checksView(e.data.detail.checks)));
    else toast(e.message, true);
  }
}
async function deleteProgramme(p) {
  if (!(await modal(h("p", {}, `Delete programme ${p.programme_id} “${p.name}” and its content? This cannot be undone.`), { ok: "Delete" }))) return;
  try { await api("DELETE", `/api/v1/programmes/${p.programme_id}`); toast("Deleted"); loadProgrammes(); refreshProgrammeList(); } catch (e) { toast(e.message, true); }
}
async function editProgramme(p) {
  const isNew = !p;
  p = p || { programme_id: "", name: "", description: "", projection: "360", stereo: "mono", loop: true };
  const sel = (name, opts, val) => h("select", { name }, ...opts.map(([v, t]) => h("option", { value: v, selected: v === val }, t)));
  const form = h("div", { class: "checks" },
    h("h3", {}, isNew ? "New programme" : `Edit programme ${p.programme_id}`),
    isNew ? h("label", {}, "Programme ID (blank = next free)", h("input", { name: "programme_id", type: "number", min: 1, max: 9999 })) : null,
    h("label", {}, "Name", h("input", { name: "name", value: p.name, maxlength: 128 })),
    h("label", {}, "Description", h("input", { name: "description", value: p.description || "", maxlength: 2000 })),
    h("label", {}, "Projection", sel("projection", [["flat", "2D / flat screen"], ["180", "180°"], ["360", "360°"]], p.projection)),
    h("label", {}, "Stereo", sel("stereo", [["mono", "Monoscopic"], ["sbs", "Side-by-side 3D"], ["ou", "Over-under 3D"]], p.stereo)),
    h("label", {}, "Loop", sel("loop", [["true", "Loop continuously"], ["false", "Play once"]], String(p.loop))));
  if (!(await modal(form, { ok: isNew ? "Create" : "Save" }))) return;
  const val = (n) => { const el = $(`[name="${n}"]`, form); return el ? el.value : undefined; };
  const body = { name: val("name"), description: val("description"), projection: val("projection"), stereo: val("stereo"), loop: val("loop") === "true" };
  try {
    if (isNew) { if (val("programme_id")) body.programme_id = Number(val("programme_id")); await api("POST", "/api/v1/programmes", body); }
    else await api("PATCH", `/api/v1/programmes/${p.programme_id}`, body);
    toast("Saved"); loadProgrammes(); refreshProgrammeList();
  } catch (e) { toast(e.message, true); }
}

/* ------------------------------------------------------------ devices */
async function loadDevices() {
  let list = [];
  try { list = await api("GET", "/api/v1/devices/registry"); } catch (e) { toast(e.message, true); return; }
  $("#device-table tbody").replaceChildren(...list.map((d) => h("tr", {},
    h("td", { class: "mono" }, d.device_id), h("td", {}, d.device_type), h("td", {}, d.label || ""),
    h("td", {}, d.app_version), h("td", {}, h("span", { class: d.connection === "CONNECTED" ? "pill ok" : "pill off" }, d.connection)),
    h("td", { class: "mono" }, d.last_seen || ""), h("td", { class: "mono" }, d.last_address || ""),
    h("td", {}, d.enabled ? "yes" : h("span", { class: "pill bad" }, "DISABLED")),
    h("td", {},
      h("button", { class: "btn small", onclick: () => devicePatch(d.device_id, { enabled: !d.enabled }) }, d.enabled ? "Disable" : "Enable"),
      h("button", { class: "btn small", onclick: async () => { const l = prompt("Label for " + d.device_id, d.label || ""); if (l !== null) devicePatch(d.device_id, { label: l }); } }, "Label"),
      h("button", { class: "btn small danger", onclick: async () => {
        if (await modal(h("p", {}, `Forget ${d.device_id}? It will re-register when it next connects.`), { ok: "Forget" })) {
          try { await api("DELETE", "/api/v1/devices/" + encodeURIComponent(d.device_id)); loadDevices(); } catch (e) { toast(e.message, true); } } } }, "Forget")))));
}
async function devicePatch(id, body) {
  try { await api("PATCH", "/api/v1/devices/" + encodeURIComponent(id), body); loadDevices(); } catch (e) { toast(e.message, true); }
}

/* -------------------------------------------------------------- audit */
async function loadAudit() {
  const action = $("#audit-filter").value.trim().toUpperCase();
  const q = `limit=50&offset=${S.auditOffset}` + (action ? "&action=" + encodeURIComponent(action) : "");
  let r; try { r = await api("GET", "/api/v1/audit?" + q); } catch (e) { toast(e.message, true); return; }
  $("#audit-table tbody").replaceChildren(...r.entries.map((a) => h("tr", {},
    h("td", { class: "mono" }, (a.timestamp || "").replace("T", " ").slice(0, 19)), h("td", {}, a.user), h("td", { class: "mono" }, a.action),
    h("td", {}, a.programme_id ?? ""), h("td", {}, h("span", { class: { ok: "pill ok", accepted: "pill ok", rejected: "pill warn", error: "pill bad" }[a.result] || "pill off" }, a.result)),
    h("td", {}, a.detail), h("td", { class: "mono muted" }, (a.request_id || "").slice(0, 12)))));
  $("#audit-page").textContent = `${S.auditOffset + 1}–${Math.min(S.auditOffset + 50, r.total)} of ${r.total}`;
  $("#audit-prev").disabled = S.auditOffset === 0; $("#audit-next").disabled = S.auditOffset + 50 >= r.total;
}

/* -------------------------------------------------------------- users */
async function loadUsers() {
  let list = []; try { list = await api("GET", "/api/v1/users"); } catch (e) { toast(e.message, true); return; }
  $("#user-table tbody").replaceChildren(...list.map((u) => h("tr", {},
    h("td", {}, u.username),
    h("td", {}, h("select", { onchange: (ev) => userPatch(u.id, { role: ev.target.value }) }, ...["VIEWER", "OPERATOR", "TECHNICIAN", "ADMIN"].map((r) => h("option", { selected: r === u.role }, r)))),
    h("td", {}, u.enabled ? "yes" : "no"), h("td", { class: "mono" }, u.last_login_at || "never"),
    h("td", {},
      h("button", { class: "btn small", onclick: () => userPatch(u.id, { enabled: !u.enabled }) }, u.enabled ? "Disable" : "Enable"),
      h("button", { class: "btn small", onclick: () => { const pw = prompt(`New password for ${u.username} (min 8 characters)`); if (pw) userPatch(u.id, { password: pw }); } }, "Reset password"),
      h("button", { class: "btn small danger", onclick: async () => { if (await modal(h("p", {}, `Delete user ${u.username}?`), { ok: "Delete" })) { try { await api("DELETE", "/api/v1/users/" + u.id); loadUsers(); } catch (e) { toast(e.message, true); } } } }, "Delete")))));
}
async function userPatch(id, body) { try { await api("PATCH", "/api/v1/users/" + id, body); toast("User updated"); loadUsers(); } catch (e) { toast(e.message, true); loadUsers(); } }

/* ------------------------------------------------------------- system */
async function loadSystem() {
  let r; try { r = await api("GET", "/api/v1/system"); } catch (e) { toast(e.message, true); return; }
  const box = $("#system-info"); box.replaceChildren();
  const add = (k, v) => box.append(h("div", { class: "key" }, k), h("div", { class: "mono" }, v));
  add("Product", `${r.product} ${r.version}`); add("Protocol", `${r.protocol.id} (${r.protocol.version})`);
  add("Master time", new Date(r.master_time * 1000).toISOString()); add("Uptime", `${Math.round(r.uptime_s)} s`);
  add("Database schema", r.database_schema); add("Data directory", r.data_dir); add("Config file", r.config_file);
  add("Content storage", `${fmtBytes(r.storage.content_bytes)} used, ${fmtBytes(r.storage.free_bytes)} free`);
  add("Devices", `${r.devices.expected_vr_players} VR players, ${r.devices.expected_platforms} platforms; heartbeat ${r.devices.heartbeat_interval_s}s, offline after ${r.devices.offline_timeout_s}s`);
  add("Playback", `start lead ${r.playback.start_lead_s}s, prepare timeout ${r.playback.prepare_timeout_s}s, policy ${r.playback.start_policy}`);
  add("API", h("a", { href: "/api/docs" }, "/api/docs (OpenAPI)"));
  add("Protocol schema", h("a", { href: "/api/v1/protocol/schema" }, "/api/v1/protocol/schema"));
}

/* -------------------------------------------------------------- start */
function start() {
  if (!S.token || !S.user) { $("#login-view").hidden = false; $("#app-view").hidden = true; return; }
  $("#login-view").hidden = true; $("#app-view").hidden = false;
  $("#who").textContent = `${S.user.username} · ${S.user.role}`;
  applyRoleGates(); route(); connectLive(); poll(); refreshProgrammeList();
}
document.addEventListener("DOMContentLoaded", () => {
  $("#login-form").addEventListener("submit", login);
  $("#logout").addEventListener("click", () => logout(false));
  $$(".cmd").forEach((b) => b.addEventListener("click", () => sendCommand(b.dataset.cmd)));
  $("#new-programme").addEventListener("click", () => editProgramme(null));
  $("#audit-refresh").addEventListener("click", () => { S.auditOffset = 0; loadAudit(); });
  $("#audit-prev").addEventListener("click", () => { S.auditOffset = Math.max(0, S.auditOffset - 50); loadAudit(); });
  $("#audit-next").addEventListener("click", () => { S.auditOffset += 50; loadAudit(); });
  $("#key-show").addEventListener("click", async () => {
    const id = $("#key-device").value.trim(); if (!id) return;
    try { const r = await api("GET", "/api/v1/devices/" + encodeURIComponent(id) + "/key"); $("#key-out").textContent = `${r.device_id}: ${r.device_key}`; }
    catch (e) { toast(e.message, true); }
  });
  $("#user-form").addEventListener("submit", async (ev) => {
    ev.preventDefault(); const f = new FormData(ev.target);
    try { await api("POST", "/api/v1/users", { username: f.get("username"), password: f.get("password"), role: f.get("role") }); ev.target.reset(); toast("User added"); loadUsers(); }
    catch (e) { toast(e.message, true); }
  });
  $("#password-form").addEventListener("submit", async (ev) => {
    ev.preventDefault(); const f = new FormData(ev.target);
    try { await api("POST", "/api/v1/auth/password", { current_password: f.get("current_password"), new_password: f.get("new_password") }); toast("Password changed — sign in again"); logout(true); }
    catch (e) { toast(e.message, true); }
  });
  window.addEventListener("hashchange", route);
  setInterval(tick, 200);
  setInterval(() => { if (S.token) refreshProgrammeList(); }, 15000);
  start();
});
