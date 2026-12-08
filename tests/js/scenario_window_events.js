// Eventos de ventana — ISKG 0.4.54. Corre el JS emitido por una app real
// (BRIDGE_JS + init) bajo el DOM de mentira y comprueba que:
//   1. iskg_bind_window_event adjunta listeners de verdad (y solo para lo
//      enlazado: sin binding no hay tráfico al bridge);
//   2. el payload llega parseado a iskg_bridge_event con el id pseudo
//      "__iskg_window__";
//   3. los payloads de ratón/foco resuelven el widget más cercano.
// Imprime líneas PASS/FAIL; el runner de Python exige "ALL_OK".
var fails = 0;
function check(name, cond, extra) {
  if (cond) { console.log("PASS " + name); }
  else { fails++; console.log("FAIL " + name + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
// Solo los eventos de ventana: otros listeners del runtime pueden emitir
// por su cuenta (context menu, tooltips...) y no forman parte de esta prueba.
function drain() {
  var out = [];
  for (var i = 0; i < global.BridgeEvents.length; i++) {
    if (global.BridgeEvents[i].id === "__iskg_window__") out.push(global.BridgeEvents[i]);
  }
  global.BridgeEvents.length = 0;
  return out;
}

// ── 1. La página viene con resize + wheel habilitados (app.bind) ───────────
check("la página habilita resize", window._iskg_window_events.resize === true, window._iskg_window_events);
check("la página habilita wheel", window._iskg_window_events.wheel === true);
check("mousemove NO viene habilitado", !window._iskg_window_events.mousemove);

// ── 2. resize → {width, height} ────────────────────────────────────────────
global.innerWidth = 1280;
global.innerHeight = 720;
__fireDoc("resize", __mkEv({}));
var evs = drain();
check("resize emite __iskg_window__/resize",
      evs.length === 1 && evs[0].evt === "resize", evs);
check("resize lleva width/height",
      !!evs[0] && evs[0].data.width === 1280 && evs[0].data.height === 720,
      evs[0] && evs[0].data);

// ── 3. wheel → deltas + posición ───────────────────────────────────────────
__fireDoc("wheel", __mkEv({clientX: 5, clientY: 6, deltaX: 0, deltaY: 120}));
evs = drain();
check("wheel emite deltas y posición",
      evs.length === 1 && evs[0].evt === "wheel" &&
      evs[0].data.deltaY === 120 && evs[0].data.x === 5 && evs[0].data.y === 6,
      evs);

// ── 4. Sin binding no hay tráfico ──────────────────────────────────────────
__fireDoc("mousemove", __mkEv({clientX: 1, clientY: 2}));
__fireDoc("mousedown", __mkEv({clientX: 1, clientY: 2}));
__fireDoc("focusin", __mkEv({}));
check("eventos sin binding no emiten", drain().length === 0);

// ── 5. Habilitar en caliente (app.bind con la app corriendo) ───────────────
check("habilitar mousemove", window.iskg_bind_window_event("mousemove", true) === true);
__fireDoc("mousemove", __mkEv({clientX: 3, clientY: 4}));
evs = drain();
check("mousemove emite coalescido con x/y",
      evs.length === 1 && evs[0].evt === "mousemove" &&
      evs[0].data.x === 3 && evs[0].data.y === 4, evs);

// ── 6. Deshabilitar ────────────────────────────────────────────────────────
window.iskg_bind_window_event("mousemove", false);
__fireDoc("mousemove", __mkEv({clientX: 9, clientY: 9}));
check("mousemove deshabilitado deja de emitir", drain().length === 0);

// ── 7. Habilitar focus/blur/click/focusin/focusout (como app.bind) ─────────
window.iskg_bind_window_event("focus", true);
window.iskg_bind_window_event("blur", true);
window.iskg_bind_window_event("click", true);
window.iskg_bind_window_event("focusin", true);
window.iskg_bind_window_event("focusout", true);

// ── 7b. focus/blur → payload vacío ─────────────────────────────────────────
__fireDoc("focus", __mkEv({}));
evs = drain();
check("focus emite payload vacío",
      evs.length === 1 && evs[0].evt === "focus" &&
      Object.keys(evs[0].data).length === 0, evs);
__fireDoc("blur", __mkEv({}));
evs = drain();
check("blur emite", evs.length === 1 && evs[0].evt === "blur", evs);

// ── 8. Resolución de widget en payloads de ratón ───────────────────────────
var btn = document.getElementById(global.__BTN_ID);
__fireDoc("click", __mkEv({target: btn, clientX: 10, clientY: 20, button: 0}));
evs = drain();
check("click resuelve el widget",
      evs.length === 1 && evs[0].evt === "click" &&
      evs[0].data.widget === global.__BTN_ID, evs);
check("click lleva x/y/button",
      !!evs[0] && evs[0].data.x === 10 && evs[0].data.y === 20 &&
      evs[0].data.button === 0, evs[0] && evs[0].data);

__fireDoc("click", __mkEv({target: document.body, clientX: 1, clientY: 1}));
evs = drain();
check("click sobre chrome → widget vacío",
      evs.length === 1 && evs[0].data.widget === "", evs);

// el widget más cercano gana: nodo interno (sin id iw) colgado del botón
var child = document.getElementById("inner-node");
child.parentElement = btn;
__fireDoc("click", __mkEv({target: child, clientX: 0, clientY: 0}));
evs = drain();
check("closest sube hasta el widget contenedor",
      evs.length === 1 && evs[0].data.widget === global.__BTN_ID, evs);

// ── 9. focusin/focusout → widget ───────────────────────────────────────────
__fireDoc("focusin", __mkEv({target: btn}));
evs = drain();
check("focusin lleva widget",
      evs.length === 1 && evs[0].evt === "focusin" &&
      evs[0].data.widget === global.__BTN_ID, evs);
__fireDoc("focusout", __mkEv({target: document.body}));
evs = drain();
check("focusout sobre chrome → widget vacío",
      evs.length === 1 && evs[0].evt === "focusout" && evs[0].data.widget === "", evs);

// ── 10. Deshabilitar y rechazar nombres desconocidos ───────────────────────
window.iskg_bind_window_event("resize", false);
__fireDoc("resize", __mkEv({}));
check("resize deshabilitado deja de emitir", drain().length === 0);
check("nombre desconocido rechazado", window.iskg_bind_window_event("hover", true) === false);

console.log(fails === 0 ? "ALL_OK" : "FAILURES=" + fails);
if (fails) throw new Error(fails + " window-event bridge check(s) failed");
