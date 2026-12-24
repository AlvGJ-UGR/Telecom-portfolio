/* ============================================================
   app.js — lógica de la UI (vanilla JS, sin dependencias)
   Conecta con la API REST y el stream SSE del backend local.
   ============================================================ */
"use strict";

const $ = (id) => document.getElementById(id);

const state = {
  satellites: [],
  selected: null,
  tracking: false,
  demo: true,
  history: [],       // [{t, az_deg, el_deg, distance_km, visible}]
  passes: [],
  logs: [],
  logKeys: new Set(),
};

/* ---------- utilidades ---------- */

async function api(path, opts = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error || `HTTP ${res.status}`);
  return body;
}

function fmtHz(hz) {
  if (hz == null) return "—";
  return (hz / 1e6).toFixed(6) + " MHz";
}

function fmtUTC(iso) {
  if (!iso) return "—";
  return iso.replace("T", " ").replace(/\+\d{2}:\d{2}$/, "");
}

/* ---------- render: KPIs ---------- */

function renderKPIs(snap) {
  const p = snap.position;
  const d = snap.doppler;
  $("kpi-az").textContent = p ? p.az_deg.toFixed(2) + "°" : "—";
  $("kpi-el").textContent = p ? p.el_deg.toFixed(2) + "°" : "—";
  $("kpi-dist").textContent = p ? p.distance_km.toFixed(0) + " km" : "—";
  $("kpi-doppler").textContent = d ? (d.shift_hz >= 0 ? "+" : "") + d.shift_hz.toFixed(0) + " Hz" : "—";
  $("kpi-freq").textContent = d ? fmtHz(d.corrected_hz) : fmtHz(snap.sdr_freq_hz);
  const vis = $("kpi-vis");
  if (p) {
    vis.textContent = p.visible ? "VISIBLE" : "bajo horizonte";
    vis.className = "kpi-value " + (p.visible ? "success" : "error");
  } else {
    vis.textContent = "sin señal";
    vis.className = "kpi-value error";
  }
}

/* ---------- render: badges y cabecera ---------- */

function renderHeader(snap) {
  const mb = $("mode-badge");
  mb.textContent = snap.demo ? "DEMO" : "ROTCTLD";
  mb.className = "badge " + (snap.demo ? "info" : "ok");

  const rb = $("rotor-badge");
  const rotor = snap.rotor;
  if (rotor.connected) {
    rb.textContent = "rotor: conectado" + (rotor.az_deg != null ? ` ${rotor.az_deg.toFixed(0)}°/${rotor.el_deg.toFixed(0)}°` : "");
    rb.className = "badge ok";
  } else if (rotor.error) {
    rb.textContent = "rotor: error";
    rb.className = "badge err";
  } else {
    rb.textContent = "rotor: desconectado";
    rb.className = "badge warn";
  }

  $("utc-clock").textContent = fmtUTC(snap.utc) + " UTC";
  $("tick-info").textContent = "tick " + snap.tick;
  $("track-info").textContent = snap.tracking ? "● activo" : "detenido";
  $("track-info").style.color = snap.tracking ? "var(--success)" : "var(--fg-faint)";

  const btn = $("btn-tracking");
  btn.textContent = snap.tracking ? "■ Detener" : "▶ Seguir";
  btn.className = "btn " + (snap.tracking ? "btn-danger" : "btn-primary");

  $("hist-count").textContent = snap.history.length + " muestras";
}

/* ---------- render: selector de satélites ---------- */

function renderSatellites(snap) {
  const sel = $("sat-select");
  const names = snap.satellites.map((s) => s.name);
  // Reconstruir solo si cambió la lista
  const current = Array.from(sel.options).map((o) => o.value);
  if (JSON.stringify(current) !== JSON.stringify(names)) {
    sel.innerHTML = "";
    for (const name of names) {
      const opt = document.createElement("option");
      opt.value = name;
      opt.textContent = name;
      sel.appendChild(opt);
    }
  }
  if (snap.selected && snap.selected !== sel.value) sel.value = snap.selected;
  state.selected = snap.selected;
}

/* ---------- render: tabla de pases ---------- */

function renderPasses(snap) {
  const tbody = $("passes-body");
  if (!snap.passes.length) {
    tbody.innerHTML = '<tr><td colspan="7" class="empty">sin datos — selecciona un satélite</td></tr>';
    return;
  }
  tbody.innerHTML = snap.passes.map((p) => `
    <tr>
      <td>${fmtUTC(p.aos)}</td>
      <td>${fmtUTC(p.max_el)}</td>
      <td>${fmtUTC(p.los)}</td>
      <td class="num">${p.max_elevation_deg.toFixed(1)}°</td>
      <td class="num">${p.duration_min.toFixed(1)} min</td>
      <td class="num">${p.aos_az_deg.toFixed(1)}°</td>
      <td class="num">${p.los_az_deg.toFixed(1)}°</td>
    </tr>`).join("");
}

/* ---------- render: log ---------- */

function renderLogs(snap) {
  const console_ = $("log-console");
  // Añadir solo líneas nuevas (el backend envía las últimas 100)
  for (const entry of snap.logs) {
    const key = entry.ts + "|" + entry.msg;
    if (state.logKeys.has(key)) continue;
    state.logKeys.add(key);
    const div = document.createElement("div");
    div.className = "log-line " + entry.level;
    div.innerHTML = `<span class="t">${fmtUTC(entry.ts)}</span>${escapeHtml(entry.msg)}`;
    console_.appendChild(div);
  }
  // Limitar tamaño del DOM
  while (console_.childElementCount > 300) console_.removeChild(console_.firstChild);
  console_.scrollTop = console_.scrollHeight;
}

function escapeHtml(s) {
  return s.replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

/* ---------- render: gráficas canvas ---------- */

function fitCanvas(canvas) {
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth, h = canvas.clientHeight || 220;
  if (canvas.width !== w * dpr || canvas.height !== h * dpr) {
    canvas.width = w * dpr;
    canvas.height = h * dpr;
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return ctx;
}

const GRID = "rgba(139, 148, 158, 0.15)";
const AXIS = "rgba(139, 148, 158, 0.6)";

function drawSeriesChart(canvas, history) {
  const ctx = fitCanvas(canvas);
  const W = canvas.clientWidth, H = canvas.clientHeight || 220;
  ctx.clearRect(0, 0, W, H);

  // Cuadrícula: 4 divisiones horizontales (0/90° EL) y verticales por tiempo
  ctx.strokeStyle = GRID;
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const y = (H / 4) * i + 0.5;
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
  }
  for (let i = 1; i < 8; i++) {
    const x = (W / 8) * i + 0.5;
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke();
  }

  if (history.length < 2) return;

  // Serie: azimut (cian) y elevación (violeta); EL se dibuja centrada
  const n = history.length;
  const line = (get, color, wrap) => {
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    for (let i = 0; i < n; i++) {
      const v = get(history[i]);
      const x = (W * i) / (n - 1);
      const y = wrap(v) * H;
      i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    }
    ctx.stroke();
  };
  // AZ 0-360 -> y invertido (0° arriba); colores = tokens --cyan/--violet
  line((h) => h.az_deg, "#39c5cf", (v) => 1 - v / 360);
  // EL -90..90 -> mapeada a todo el alto, 90° arriba
  line((h) => h.el_deg, "#ab7df6", (v) => 1 - (v + 90) / 180);
}

function drawSkyplot(canvas, position) {
  const ctx = fitCanvas(canvas);
  const W = canvas.clientWidth, H = canvas.clientHeight || 220;
  ctx.clearRect(0, 0, W, H);
  const cx = W / 2, cy = H / 2;
  const R = Math.min(W, H) / 2 - 12;

  // Anillos de elevación (90° centro, 0° borde)
  ctx.strokeStyle = GRID;
  for (const frac of [0.25, 0.5, 0.75, 1.0]) {
    ctx.beginPath(); ctx.arc(cx, cy, R * frac, 0, Math.PI * 2); ctx.stroke();
  }
  // Cruces N-S / E-O
  ctx.strokeStyle = AXIS;
  ctx.beginPath(); ctx.moveTo(cx - R, cy); ctx.lineTo(cx + R, cy); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(cx, cy - R); ctx.lineTo(cx, cy + R); ctx.stroke();

  // Etiquetas cardinales
  ctx.fillStyle = AXIS;
  ctx.font = "11px monospace";
  ctx.textAlign = "center";
  ctx.fillText("N", cx, cy - R - 3);
  ctx.fillText("S", cx, cy + R + 11);
  ctx.fillText("E", cx + R + 8, cy + 4);
  ctx.fillText("O", cx - R - 8, cy + 4);

  if (!position) return;

  // Posición: az desde Norte (horario), el=90 en el centro
  const r = R * (1 - Math.max(0, position.el_deg) / 90);
  const theta = (position.az_deg * Math.PI) / 180;
  const x = cx + r * Math.sin(theta);
  const y = cy - r * Math.cos(theta);

  // Rastro: estela de las últimas muestras (solo si visible)
  if (position.visible && state.history.length > 1) {
    ctx.strokeStyle = "rgba(57, 197, 207, 0.4)";
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    let started = false;
    for (const h of state.history) {
      if (!h.visible) { started = false; continue; }
      const rr = R * (1 - Math.max(0, h.el_deg) / 90);
      const th = (h.az_deg * Math.PI) / 180;
      const px = cx + rr * Math.sin(th), py = cy - rr * Math.cos(th);
      started ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
      started = true;
    }
    ctx.stroke();
  }

  // Punto actual con halo
  const color = position.visible ? "#3fb950" : "#f85149";
  ctx.fillStyle = color;
  ctx.globalAlpha = 0.25;
  ctx.beginPath(); ctx.arc(x, y, 10, 0, Math.PI * 2); ctx.fill();
  ctx.globalAlpha = 1;
  ctx.beginPath(); ctx.arc(x, y, 4.5, 0, Math.PI * 2); ctx.fill();
}

/* ---------- render general ---------- */

function render(snap) {
  state.history = snap.history;
  renderHeader(snap);
  renderKPIs(snap);
  renderSatellites(snap);
  renderPasses(snap);
  renderLogs(snap);
  drawSeriesChart($("chart-timeseries"), snap.history);
  drawSkyplot($("chart-skyplot"), snap.position);
}

/* ---------- SSE ---------- */

function connectSSE() {
  const es = new EventSource("/api/stream");
  es.addEventListener("state", (ev) => {
    try {
      render(JSON.parse(ev.data));
    } catch (e) {
      console.error("snapshot inválido:", e);
    }
  });
  es.onerror = () => {
    // EventSource reintenta solo; nada que hacer aquí
  };
}

/* ---------- acciones ---------- */

async function withError(fn) {
  try {
    await fn();
  } catch (e) {
    // Mostrar en el log local del navegador si falla una acción
    const console_ = $("log-console");
    const div = document.createElement("div");
    div.className = "log-line error";
    div.textContent = "[UI] " + e.message;
    console_.appendChild(div);
  }
}

function bindActions() {
  $("sat-select").addEventListener("change", (e) =>
    withError(() => api(`/api/satellites/${encodeURIComponent(e.target.value)}/select`, { method: "POST" })));

  $("btn-demo").addEventListener("click", () =>
    withError(() => api("/api/demo", { method: "POST" })));

  $("btn-add-tle").addEventListener("click", () => {
    $("tle-name").value = ""; $("tle-line1").value = ""; $("tle-line2").value = "";
    $("tle-modal-error").textContent = "";
    $("tle-modal").showModal();
  });

  $("tle-form").addEventListener("submit", (e) => {
    e.preventDefault();
    api("/api/satellites", {
      method: "POST",
      body: JSON.stringify({
        name: $("tle-name").value.trim(),
        line1: $("tle-line1").value.trim(),
        line2: $("tle-line2").value.trim(),
      }),
    }).then(() => $("tle-modal").close())
      .catch((err) => { $("tle-modal-error").textContent = err.message; });
  });

  const toggleTracking = () =>
    withError(() => api(state.tracking ? "/api/tracking/stop" : "/api/tracking/start", { method: "POST" }));
  $("btn-tracking").addEventListener("click", toggleTracking);
  $("btn-start").addEventListener("click", () => withError(() => api("/api/tracking/start", { method: "POST" })));
  $("btn-stop").addEventListener("click", () => withError(() => api("/api/tracking/stop", { method: "POST" })));

  $("btn-freq").addEventListener("click", () =>
    withError(() => api("/api/frequency", {
      method: "POST",
      body: JSON.stringify({ hz: parseFloat($("sdr-freq").value) }),
    })));
  document.querySelectorAll(".presets .btn").forEach((b) =>
    b.addEventListener("click", () => {
      $("sdr-freq").value = b.dataset.freq;
      $("btn-freq").click();
    }));

  $("btn-rotor-connect").addEventListener("click", () => withError(() => api("/api/rotor/connect", { method: "POST" })));
  $("btn-rotor-disconnect").addEventListener("click", () => withError(() => api("/api/rotor/disconnect", { method: "POST" })));
  $("btn-point").addEventListener("click", () =>
    withError(() => api("/api/rotor/point", {
      method: "POST",
      body: JSON.stringify({ az: parseFloat($("rotor-az").value) || 0, el: parseFloat($("rotor-el").value) || 0 }),
    })));
  $("btn-home").addEventListener("click", () => withError(() => api("/api/rotor/home", { method: "POST" })));
  $("btn-rotor-stop").addEventListener("click", () => withError(() => api("/api/rotor/stop", { method: "POST" })));

  $("btn-observer").addEventListener("click", () =>
    withError(() => api("/api/observer", {
      method: "POST",
      body: JSON.stringify({
        lat: parseFloat($("obs-lat").value),
        lon: parseFloat($("obs-lon").value),
        elev: parseFloat($("obs-elev").value) || 0,
      }),
    }));
}

/* ---------- arranque ---------- */

window.addEventListener("resize", () => {
  drawSeriesChart($("chart-timeseries"), state.history);
  // El skyplot se redibuja en cada evento SSE; forzar uno aquí no es necesario
});

bindActions();
connectSSE();