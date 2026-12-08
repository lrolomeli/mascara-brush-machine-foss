// Interfaz web del nucleo Ma1.
//
// Solo habla con /api/v1 y /ws/state. No conoce Modbus ni las reglas de
// seguridad: el servidor es quien decide si un comando es valido.

const $ = (id) => document.getElementById(id);

let estado = null;
let clientId = null;
let operador = false;
let reconexion = null;
let temporizadorToast = null;

const leds = { sensors: new Map(), outputs: new Map() };

// ---------------------------------------------------------------------------
// Utilidades
// ---------------------------------------------------------------------------
function toast(mensaje) {
  const el = $("toast");
  el.textContent = mensaje;
  el.classList.remove("hidden");
  clearTimeout(temporizadorToast);
  temporizadorToast = setTimeout(() => el.classList.add("hidden"), 5000);
}

async function api(ruta, opciones = {}) {
  const opcionesFetch = { credentials: "same-origin", ...opciones };
  if (opcionesFetch.body) {
    opcionesFetch.headers = {
      "Content-Type": "application/json",
      ...(opcionesFetch.headers || {}),
    };
  }
  const respuesta = await fetch(ruta, opcionesFetch);
  if (!respuesta.ok) {
    let detalle = `${respuesta.status} ${respuesta.statusText}`;
    try {
      const cuerpo = await respuesta.json();
      if (cuerpo && cuerpo.detail) detalle = cuerpo.detail;
    } catch (_error) {
      // respuesta sin JSON
    }
    throw new Error(detalle);
  }
  if (respuesta.status === 204) return null;
  return respuesta.json();
}

async function comando(accion, params = {}) {
  try {
    await api(`/api/v1/commands/${accion}`, {
      method: "POST",
      body: JSON.stringify({ params }),
    });
  } catch (error) {
    toast(error.message);
  }
}

function puedeMandar() {
  return Boolean(operador && estado && estado.control.holder === clientId);
}

// ---------------------------------------------------------------------------
// Sesion y mando
// ---------------------------------------------------------------------------
async function cargarSesion() {
  try {
    const sesion = await api("/api/v1/session");
    clientId = sesion.client_id;
    operador = true;
    $("who").textContent = "operario";
    $("pin").value = "";
  } catch (_error) {
    clientId = null;
    operador = false;
    $("who").textContent = "solo lectura";
  }
  pintar();
  cargarHistorial();
}

async function entrar() {
  const pin = $("pin").value.trim();
  if (!pin) {
    toast("Escribe el PIN");
    return;
  }
  try {
    const sesion = await api("/api/v1/login", {
      method: "POST",
      body: JSON.stringify({ pin }),
    });
    clientId = sesion.client_id;
    operador = true;
    $("pin").value = "";
    $("who").textContent = "operario";
    pintar();
  } catch (error) {
    toast(error.message);
  }
}

async function salir() {
  try {
    await api("/api/v1/logout", { method: "POST" });
  } catch (_error) {
    // aunque falle, olvidamos la sesion local
  }
  clientId = null;
  operador = false;
  $("who").textContent = "solo lectura";
  pintar();
  cargarHistorial();
}

async function tomarControl() {
  try {
    await api("/api/v1/control/take", {
      method: "POST",
      body: JSON.stringify({ local: false }),
    });
  } catch (error) {
    toast(error.message);
  }
}

async function soltarControl() {
  try {
    await api("/api/v1/control/release", { method: "POST" });
  } catch (error) {
    toast(error.message);
  }
}

// ---------------------------------------------------------------------------
// Pintado
// ---------------------------------------------------------------------------
function pintar() {
  if (!estado) return;
  const maquina = estado.machine;
  const control = estado.control;

  $("conn").textContent = maquina.connected ? "PLC EN LÍNEA" : "PLC SIN CONEXIÓN";
  $("conn").className = "pill " + (maquina.connected ? "ok" : "bad");
  $("mode").textContent = maquina.mode;
  $("steps").textContent =
    `paso ${maquina.steps.wire}/${maquina.steps.grip}/${maquina.steps.sub3}` +
    ` · sub ${maquina.steps.sub}`;
  $("servo").textContent = `servo ${maquina.servo.position}`;
  $("servo-pos").textContent = maquina.servo.position;

  pintarAlarmas(maquina.alarms);
  pintarMando(control);

  const mando = puedeMandar();
  const automatico = maquina.mode === "AUTOMATIC";

  $("start").disabled = !(mando && automatico);
  $("stop").disabled = false; // parar siempre esta permitido
  $("reset").disabled = !mando;
  $("step").disabled = !(mando && automatico);
  $("mode-auto").disabled = !(mando && maquina.in_reset);
  $("mode-manual").disabled = !(mando && maquina.in_reset);
  $("continuous").disabled = !(mando && automatico);
  $("debug").disabled = !(mando && maquina.mode === "MANUAL");
  $("continuous").checked = Boolean(maquina.continuous);
  $("debug").checked = Boolean(maquina.debug);
  $("move").disabled = !(mando && maquina.in_reset && !maquina.servo_fault);
  $("servo-stop").disabled = !mando;
  $("servo-reset").disabled = !mando;

  pintarLeds("sensors", maquina.sensors, false);
  pintarLeds("outputs", maquina.outputs, true);
}

function pintarAlarmas(alarmas) {
  const contenedor = $("alarms");
  if (!alarmas.length) {
    contenedor.classList.add("hidden");
    contenedor.innerHTML = "";
    return;
  }
  contenedor.classList.remove("hidden");
  contenedor.innerHTML = alarmas
    .map((alarma) => `<span>⚠ ${escapeHtml(alarma.label)} <em>${alarma.time}</em></span>`)
    .join("");
}

function pintarMando(control) {
  const texto = [];
  if (!control.holder) {
    texto.push("Mando libre.");
  } else if (control.holder === clientId) {
    texto.push(`Tienes el mando (${Math.ceil(control.expires_in || 0)} s).`);
  } else {
    texto.push(`Mando en ${control.holder}${control.holder_is_local ? " (panel local)" : ""}.`);
  }
  if (control.pending) {
    texto.push(`Aviso: ${control.pending} solicita el control (${Math.ceil(control.pending_seconds || 0)} s).`);
  }
  $("lease").textContent = texto.join(" ");
}

function pintarLeds(id, items, interactivo) {
  const contenedor = $(id);
  const cache = leds[id];

  for (const item of items) {
    let nodo = cache.get(item.tag);
    if (!nodo) {
      nodo = document.createElement(interactivo ? "button" : "div");
      nodo.className = "led";
      nodo.innerHTML = '<span class="dot"></span><span class="label"></span>';
      nodo.querySelector(".label").textContent = item.label;
      if (interactivo) {
        nodo.addEventListener("click", () => alternarSalida(item.tag));
      }
      cache.set(item.tag, nodo);
      contenedor.appendChild(nodo);
    }
    nodo.classList.toggle("on", Boolean(item.on));
    if (interactivo) {
      nodo.classList.toggle("real", Boolean(item.actual));
      nodo.disabled = !(puedeMandar() && estado.machine.mode === "MANUAL");
    }
  }
}

function alternarSalida(tag) {
  if (!estado) return;
  const salida = estado.machine.outputs.find((item) => item.tag === tag);
  if (!salida) return;
  comando("force_output", { tag, state: !salida.on });
}

function escapeHtml(texto) {
  return String(texto)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

// ---------------------------------------------------------------------------
// Historial
// ---------------------------------------------------------------------------
async function cargarHistorial() {
  const nota = $("history-note");
  const contenedor = $("history-rows");
  if (!operador) {
    nota.textContent = "Inicia sesión para ver el historial.";
    nota.classList.remove("hidden");
    contenedor.innerHTML = "";
    return;
  }
  const tabla = $("history-table").value;
  $("history-csv").href = `/api/v1/export?table=${tabla}`;
  try {
    const datos = await api(`/api/v1/history/${tabla}?limit=25`);
    nota.classList.add("hidden");
    contenedor.innerHTML = tabla === "cycles"
      ? tablaCiclos(datos.rows)
      : tablaEventos(datos.rows);
  } catch (error) {
    nota.textContent = error.message.includes("desactivada")
      ? "Recolección desactivada (telemetry.enabled=false)."
      : `No se pudo cargar el historial: ${error.message}`;
    nota.classList.remove("hidden");
    contenedor.innerHTML = "";
  }
}

function tablaEventos(filas) {
  if (!filas.length) return '<p class="muted">Sin eventos.</p>';
  const cuerpo = filas.map((fila) => (
    `<tr><td>${escapeHtml(fila.ts_utc || "")}</td>` +
    `<td>${escapeHtml(fila.kind || "")}</td>` +
    `<td>${escapeHtml(fila.target || "")}</td>` +
    `<td>${escapeHtml(fila.detail || "")}</td></tr>`
  )).join("");
  return "<table><thead><tr><th>Hora (UTC)</th><th>Tipo</th>" +
    "<th>Objetivo</th><th>Detalle</th></tr></thead><tbody>" +
    cuerpo + "</tbody></table>";
}

function tablaCiclos(filas) {
  if (!filas.length) return '<p class="muted">Sin ciclos.</p>';
  const cuerpo = filas.map((fila) => (
    `<tr><td>${escapeHtml(fila.start_utc || "")}</td>` +
    `<td>${escapeHtml(fila.end_utc || "abierto")}</td>` +
    `<td>${fila.max_step_wire}/${fila.max_step_grip}</td>` +
    `<td>${fila.alarm_count}</td>` +
    `<td>${fila.completed ? "sí" : "no"}</td></tr>`
  )).join("");
  return "<table><thead><tr><th>Inicio</th><th>Fin</th><th>Pasos</th>" +
    "<th>Alarmas</th><th>Completo</th></tr></thead><tbody>" +
    cuerpo + "</tbody></table>";
}

// ---------------------------------------------------------------------------
// WebSocket
// ---------------------------------------------------------------------------
function conectar() {
  clearTimeout(reconexion);
  const protocolo = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${protocolo}://${location.host}/ws/state`);

  ws.onmessage = (evento) => {
    try {
      estado = JSON.parse(evento.data);
      pintar();
    } catch (_error) {
      // mensaje incompleto: se ignora
    }
  };
  ws.onclose = () => {
    reconexion = setTimeout(conectar, 1000);
  };
}

// ---------------------------------------------------------------------------
// Cableado
// ---------------------------------------------------------------------------
$("login").addEventListener("click", entrar);
$("logout").addEventListener("click", salir);
$("pin").addEventListener("keydown", (evento) => {
  if (evento.key === "Enter") entrar();
});
$("take").addEventListener("click", tomarControl);
$("release").addEventListener("click", soltarControl);
$("start").addEventListener("click", () => comando("start"));
$("stop").addEventListener("click", () => comando("stop"));
$("reset").addEventListener("click", () => comando("reset"));
$("step").addEventListener("click", () => comando("step"));
$("mode-auto").addEventListener("click", () => comando("set_mode", { mode: "AUTOMATIC" }));
$("mode-manual").addEventListener("click", () => comando("set_mode", { mode: "MANUAL" }));
$("continuous").addEventListener("change", (evento) =>
  comando("set_continuous", { active: evento.target.checked }));
$("debug").addEventListener("change", (evento) =>
  comando("set_debug", { active: evento.target.checked }));
$("move").addEventListener("click", () => {
  const delta = Number.parseInt($("delta").value, 10);
  if (!Number.isFinite(delta) || delta === 0) {
    toast("Indica cuántos pulsos mover");
    return;
  }
  if (!window.confirm(`¿Mover el servo ${delta} pulsos?`)) return;
  comando("servo_move_relative", { delta });
});
$("servo-stop").addEventListener("click", () => comando("servo_stop"));
$("servo-reset").addEventListener("click", () => comando("servo_reset_fault"));
$("history-refresh").addEventListener("click", cargarHistorial);
$("history-table").addEventListener("change", cargarHistorial);

// Renovacion del mando mientras lo tengamos.
setInterval(async () => {
  if (!operador || !estado || estado.control.holder !== clientId) return;
  try {
    await api("/api/v1/control/renew", { method: "POST" });
  } catch (_error) {
    toast("Has perdido el mando");
    await cargarSesion();
  }
}, 4000);

setInterval(cargarHistorial, 5000);

conectar();
cargarSesion();
