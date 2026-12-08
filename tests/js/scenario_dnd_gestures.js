// DnD y gestos táctiles — ISKG 0.4.57. Ejecuta el JS emitido por una app
// real bajo el DOM mínimo y comprueba:
//   1. iskg_register_dnd registra source/target en window._iskg_dnd;
//   2. iskg_register_gesture registra swipe/pinch/longpress y emite
//      eventos al bridge al simular touch;
//   3. Un drop sobre un target emite "drop" al bridge con source/target.
// Imprime líneas PASS/FAIL; el runner de Python exige "ALL_OK".
var fails = 0;
function check(name, cond, extra) {
  if (cond) { console.log("PASS " + name); }
  else { fails++; console.log("FAIL " + name + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
function drain() {
  var out = [];
  for (var i = 0; i < global.BridgeEvents.length; i++) {
    out.push(global.BridgeEvents[i]);
  }
  global.BridgeEvents.length = 0;
  return out;
}

// ── helpers para simular eventos touch ───────────────────────────
function touchEv(type, touches, changedTouches) {
  var e = { type: type, target: null, preventDefault: function(){}, stopPropagation: function(){} };
  if (touches)  e.touches  = touches;
  if (changedTouches) e.changedTouches = changedTouches;
  return e;
}
function mkTouch(x, y) { return { clientX: x, clientY: y, identifier: 0 }; }

// ── 1. Los helpers existen ───────────────────────────────────────
check("iskg_register_dnd existe", typeof window.iskg_register_dnd === "function");
check("iskg_unregister_dnd existe", typeof window.iskg_unregister_dnd === "function");
check("iskg_register_gesture existe", typeof window.iskg_register_gesture === "function");

// ── 2. Registrar DnD source + target ─────────────────────────────
var SRC = global.__SRC_ID;
var TGT = global.__TGT_ID;

window.iskg_register_dnd(SRC, "source");
window.iskg_register_dnd(TGT, "target");

check("source registrada", window._iskg_dnd.sources[SRC] === true);
check("target registrada", window._iskg_dnd.targets[TGT] === true);

// ── 3. Simular swipe (touchstart con 1 dedo, touchend desplazado) ──
var SW = document.getElementById(global.__SWIPE_ID);
SW.tagName = "DIV";
window.iskg_register_gesture(global.__SWIPE_ID, { swipe: true });

var start = { clientX: 100, clientY: 100, identifier: 0 };
var end   = { clientX: 250, clientY: 105, identifier: 0 };

var ev = touchEv("touchstart", [start]);
ev.target = SW;
var fns = SW._l["touchstart"];
if (fns) fns.forEach(function(fn){ fn(ev); });

var ev2 = touchEv("touchend", null, [end]);
ev2.target = SW;
var fns2 = SW._l["touchend"];
if (fns2) fns2.forEach(function(fn){ fn(ev2); });

var evs = drain();
check("swipe emite evento al bridge", evs.length === 1 && evs[0].id === global.__SWIPE_ID && evs[0].evt === "swipe", evs);
if (evs[0] && evs[0].evt === "swipe") {
  var d = typeof evs[0].data === "string" ? JSON.parse(evs[0].data) : evs[0].data;
  check("swipe direction=right", d.direction === "right", d);
  check("swipe distance>0", d.distance > 0, d);
}

// ── 4. Pinch (dos dedos) ─────────────────────────────────────────
var PI = document.getElementById(global.__PINCH_ID);
PI.tagName = "DIV";
window.iskg_register_gesture(global.__PINCH_ID, { pinch: true });

var ev3 = touchEv("touchstart", [mkTouch(100,100), mkTouch(100,200)]);
ev3.target = PI;
var fns3 = PI._l["touchstart"];
if (fns3) fns3.forEach(function(fn){ fn(ev3); });

var ev4 = touchEv("touchmove", [mkTouch(150,100), mkTouch(150,200)]);
ev4.target = PI;
var fns4 = PI._l["touchmove"];
if (fns4) fns4.forEach(function(fn){ fn(ev4); });

evs = drain();
check("pinch emite evento al bridge", evs.length === 1 && evs[0].id === global.__PINCH_ID && evs[0].evt === "pinch", evs);

// ── 5. Longpress listener registrado ─────────────────────────────
var LP = document.getElementById(global.__LONGPRESS_ID);
LP.tagName = "DIV";
window.iskg_register_gesture(global.__LONGPRESS_ID, { longpress: 50 });
check("longpress tiene listener touchstart", Array.isArray(LP._l["touchstart"]) && LP._l["touchstart"].length > 0);

// ── 6. Drop sobre target ─────────────────────────────────────────
// Configurar el target con la clase (como haría _render_dnd_js)
var tgtEl = document.getElementById(TGT);
tgtEl.tagName = "DIV";
tgtEl.classList.add("iskg-drop-target");
// El stub closest no soporta selectores de clase: sobreescribir para que
// devuelva el target (que sí tiene la clase drop-target).
tgtEl.closest = function(){ return tgtEl; };

// Simular que el usuario arrastró el source y soltó sobre el target
window._iskg_drag_widget = SRC;
var dropEv = {
  type: "drop",
  target: tgtEl,
  clientX: 30, clientY: 40,
  preventDefault: function(){},
  stopPropagation: function(){},
  dataTransfer: { getData: function(){ return SRC; } },
};
var fnsDrop = (listeners["drop"] || []).slice();
check("drop handler registrado", fnsDrop.length > 0, fnsDrop.length);

// Sobreescribir iskg_bridge_event para capturar directamente (el del BRIDGE_JS
// usa pywebview que puede fallar en Node).
var captured = null;
var origBridge = window.iskg_bridge_event;
window.iskg_bridge_event = function(id, evt, data) {
    captured = { id: id, evt: evt, data: data };
    if (origBridge) origBridge(id, evt, data);
};
fnsDrop.forEach(function(fn){ fn(dropEv); });

fnsDrop.forEach(function(fn){ fn(dropEv); });

check("drop emite evento al bridge", captured !== null && captured.id === TGT && captured.evt === "drop", captured);
if (captured && captured.evt === "drop") {
  var dd = typeof captured.data === "string" ? JSON.parse(captured.data) : captured.data;
  check("drop source es el widget arrastrado", dd.source === SRC, dd);
  check("drop target es el target", dd.target === TGT, dd);
  check("drop lleva coordenadas", typeof dd.x === "number" && typeof dd.y === "number", dd);
}
captured = null;

// ── 7. Desregistrar ──────────────────────────────────────────────
window.iskg_unregister_dnd(SRC, "source");
window.iskg_unregister_dnd(TGT, "target");
check("source desregistrada", window._iskg_dnd.sources[SRC] !== true);
check("target desregistrada", window._iskg_dnd.targets[TGT] !== true);

window.iskg_unregister_gesture(global.__SWIPE_ID);
check("swipe listeners eliminados", SW._l["touchstart"] === undefined || SW._l["touchstart"].length === 0);

console.log(fails === 0 ? "ALL_OK" : "FAILURES=" + fails);
if (fails) throw new Error(fails + " dnd/gesture check(s) failed");
