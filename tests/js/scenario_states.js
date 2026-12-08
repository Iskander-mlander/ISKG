// Comportamiento real de los helpers de estado del puente, ejecutado contra
// el JS que emite una aplicación real (BRIDGE_JS) bajo un DOM de mentira.
// Imprime líneas PASS/FAIL; el runner de Python exige "ALL_OK".
//
// Cubre las tres trampas del bloque 0.4.53:
//   1. setAttribute(attr, "") NO borra el atributo (el bug de readonly);
//   2. data-iskg-class hay que fusionarlo en classList (HTML se queda con el
//      primer atributo class de la etiqueta);
//   3. un árbol con aria-disabled no debe emitir eventos al bridge.
var fails = 0;
function check(name, cond, extra) {
  if (cond) { console.log("PASS " + name); }
  else { fails++; console.log("FAIL " + name + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
function drain() { var r = global.BridgeEvents.slice(); global.BridgeEvents.length = 0; return r; }

var ro = document.getElementById(global.__RO_ID);   // Entry(readonly=True)
ro.tagName = "INPUT"; ro.type = "text";
var nm = document.getElementById(global.__NM_ID);   // Entry() normal
nm.tagName = "INPUT"; nm.type = "text";
var panel = document.getElementById(global.__PANEL_ID);  // Frame(disabled=True)
var inner = document.getElementById(global.__INNER_ID);  // Button dentro
inner.tagName = "BUTTON";
var flat = document.getElementById(global.__FLAT_ID);    // Frame(flat=True)
// El stub no construye jerarquía: enlazamos el hijo a su contenedor para que
// closest() pueda subir por el árbol, como en un DOM real.
inner._parent = panel;

// ── 1. iskg_set_state / iskg_set_readonly borran de verdad ─────────────────
ro.setAttribute("readonly", "");
ro.setAttribute("aria-readonly", "true");
ro.classList.add("iskg-readonly");

window.iskg_set_state(ro.id, "normal");
check("state normal borra readonly del DOM", !("readonly" in ro._attrs), ro._attrs);
check("state normal borra aria-readonly", !("aria-readonly" in ro._attrs));
check("state normal borra la clase iskg-readonly", !ro.classList.contains("iskg-readonly"));
check("state normal no toca aria-disabled", !("aria-disabled" in ro._attrs));

window.iskg_set_state(ro.id, "readonly");
check("state readonly escribe readonly", "readonly" in ro._attrs);
check("state readonly escribe aria-readonly", ro.getAttribute("aria-readonly") === "true");
check("state readonly añade la clase", ro.classList.contains("iskg-readonly"));
check("state readonly habilita el widget", !("disabled" in ro._attrs));

window.iskg_set_state(ro.id, "disabled");
check("state disabled añade disabled", "disabled" in ro._attrs);
check("state disabled añade aria-disabled", ro.getAttribute("aria-disabled") === "true");
check("state disabled conserva readonly (flags independientes)", "readonly" in ro._attrs);

window.iskg_set_enabled(ro.id, true);
check("re-habilitar borra disabled", !("disabled" in ro._attrs), ro._attrs);
check("re-habilitar borra aria-disabled", !("aria-disabled" in ro._attrs));
check("re-habilitar conserva el readonly", "readonly" in ro._attrs);
check("re-habilitar conserva aria-readonly", ro.getAttribute("aria-readonly") === "true");

window.iskg_set_readonly(ro.id, false);
check("iskg_set_readonly(false) borra readonly", !("readonly" in ro._attrs), ro._attrs);
check("iskg_set_readonly(false) borra aria-readonly", !("aria-readonly" in ro._attrs));

// El helper viejo, con cadena vacía, dejaba el atributo presente: por eso un
// Entry re-habilitado seguía bloqueando el teclado.
window.iskg_set_attr(nm.id, "readonly", "");
check("referencia: setAttribute(..., '') deja el atributo", "readonly" in nm._attrs);
window.iskg_set_readonly(nm.id, false);
check("iskg_set_readonly lo borra (regresión del bug)", !("readonly" in nm._attrs));

// ── 2. Fusión de data-iskg-class ───────────────────────────────────────────
flat.setAttribute("data-iskg-class", "iskg-readonly iskg-invalid");
window.iskg_merge_data_classes(flat);
check("merge añade las clases al elemento", flat.classList.contains("iskg-readonly") && flat.classList.contains("iskg-invalid"));
check("merge borra data-iskg-class", flat.getAttribute("data-iskg-class") === null);

var other = document.getElementById("js-states-merge");
other.setAttribute("data-iskg-class", "iskg-readonly");
window.iskg_merge_data_classes(null);
check("merge global recorre el documento", !("data-iskg-class" in other._attrs) && other.classList.contains("iskg-readonly"));

// ── 3. Clases de contenedor plano ──────────────────────────────────────────
window.iskg_add_class(flat.id, "iskg-frame-flat");
check("iskg_add_class añade iskg-frame-flat", flat.classList.contains("iskg-frame-flat"));
window.iskg_remove_class(flat.id, "iskg-frame-flat");
check("iskg_remove_class la quita", !flat.classList.contains("iskg-frame-flat"));

// ── 4. Un árbol inerte no emite eventos ────────────────────────────────────
panel.setAttribute("aria-disabled", "true");
drain();
window.iskg_bridge_event(inner.id, "click", "");
check("hijo de contenedor deshabilitado no emite", drain().length === 0);

drain();
window.iskg_bridge_event(panel.id, "click", "");
check("el contenedor deshabilitado no emite", drain().length === 0);

drain();
window.iskg_bridge_event(nm.id, "change", "hola");
check("un widget habilitado sigue emitiendo", drain().length === 1);

panel.removeAttribute("aria-disabled");
drain();
window.iskg_bridge_event(inner.id, "click", "");
check("al re-habilitar el contenedor el hijo vuelve a emitir", drain().length === 1);

console.log(fails === 0 ? "ALL_OK" : "FAILURES=" + fails);
if (fails) throw new Error(fails + " state bridge check(s) failed");
