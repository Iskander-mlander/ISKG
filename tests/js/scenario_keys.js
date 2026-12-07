// Behavioural checks for the ISKG keyboard bridge, run against the real
// emitted page JS under a stub DOM. Prints PASS/FAIL lines.
var fails = 0;
function check(name, cond, extra) {
  if (cond) { console.log("PASS " + name); }
  else { fails++; console.log("FAIL " + name + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
function drain() { var r = global.BridgeEvents.slice(); global.BridgeEvents.length = 0; return r; }
function fire(target, type, props) {
  var e = __mkEv(props || {});
  e.type = type;
  e.target = target;
  (target._l[type] || []).slice().forEach(function (fn) { fn(e); });
  (listeners[type] || []).slice().forEach(function (fn) { fn(e); });
  return e;
}
function evts(list, id, evt) {
  return list.filter(function (x) { return x.id === id && x.evt === evt; });
}

// ids are injected by the runner (they differ per test session)
var entry = document.getElementById(global.__ENTRY_ID);  // <KeyPress-Return>
entry.tagName = "INPUT"; entry.type = "text";
var btn = document.getElementById(window.iskg_default_button);
btn.tagName = "BUTTON";
var plain = document.getElementById("plain_entry");      // no key binding
plain.tagName = "INPUT"; plain.type = "text";
var ta = document.getElementById("text_area");           // <textarea>
ta.tagName = "TEXTAREA";
check("default button id injected by the runner", btn.id === global.__BTN_ID,
      {btn: btn.id, want: global.__BTN_ID});

// ── 1. runtime API present ────────────────────────────────────────
check("runtime: iskg_bind_global_key is a function", typeof window.iskg_bind_global_key === "function");
check("runtime: iskg_key_matches is a function", typeof window.iskg_key_matches === "function");
check("runtime: iskg_bind_key is a function", typeof window.iskg_bind_key === "function");

// ── 2. tkinter keysym aliases ─────────────────────────────────────
check("alias Return->Enter", window.iskg_key_matches({key:"Enter", code:"Enter"}, "Return") === true);
check("alias Enter matches Enter", window.iskg_key_matches({key:"Enter", code:"Enter"}, "Enter") === true);
check("alias Esc->Escape", window.iskg_key_matches({key:"Escape", code:"Escape"}, "Esc") === true);
check("alias space->' '", window.iskg_key_matches({key:" ", code:"Space"}, "space") === true);
check("alias Prior->PageUp", window.iskg_key_matches({key:"PageUp", code:"PageUp"}, "Prior") === true);
check("alias Next->PageDown", window.iskg_key_matches({key:"PageDown", code:"PageDown"}, "Next") === true);
check("alias KP_Enter->Enter", window.iskg_key_matches({key:"Enter", code:"NumpadEnter"}, "KP_Enter") === true);
check("alias Del->Delete", window.iskg_key_matches({key:"Delete", code:"Delete"}, "Del") === true);
check("plain key still matches", window.iskg_key_matches({key:"s", code:"KeyS"}, "s") === true);
check("wrong key does not match", window.iskg_key_matches({key:"q", code:"KeyQ"}, "s") === false);
check("no filter matches everything", window.iskg_key_matches({key:"q", code:"KeyQ"}, null) === true);

// ── 3. widget key binding: <KeyPress-Return> fires on DOM "Enter" ──
drain();
var e1 = fire(entry, "keydown", {key:"Enter", code:"Enter"});
var got = drain();
check("widget <KeyPress-Return> fires on keydown Enter", evts(got, global.__ENTRY_ID, "keypress").length === 1, got);
check("plain Enter is not preventDefaulted", e1.defaultPrevented === false);

// ── 4. multi-slot bindings + slot-specific unbind ─────────────────
window.iskg_bind_key(global.__ENTRY_ID, "keypress", "b", null);
drain();
fire(entry, "keydown", {key:"b", code:"KeyB"});
check("second key on same widget fires", evts(drain(), global.__ENTRY_ID, "keypress").length === 1);
window.iskg_unbind_key(global.__ENTRY_ID, "keypress", "b", null);
drain();
fire(entry, "keydown", {key:"b", code:"KeyB"});
check("unbind removes only that slot", evts(drain(), global.__ENTRY_ID, "keypress").length === 0);
drain();
fire(entry, "keydown", {key:"Enter", code:"Enter"});
check("other slot survives unbind", evts(drain(), global.__ENTRY_ID, "keypress").length === 1);

// re-binding the same key replaces the listener (no double dispatch)
window.iskg_bind_key(global.__ENTRY_ID, "keypress", "b", null);
window.iskg_bind_key(global.__ENTRY_ID, "keypress", "b", null);
drain();
fire(entry, "keydown", {key:"b", code:"KeyB"});
check("re-bind does not double dispatch", evts(drain(), global.__ENTRY_ID, "keypress").length === 1);
window.iskg_unbind_key(global.__ENTRY_ID, "keypress", "b", null);

// ── 4b. unbinding a generic <Key> must keep the concrete keys ─────
window.iskg_bind_key(global.__ENTRY_ID, "keypress", null, null);
window.iskg_bind_key(global.__ENTRY_ID, "keypress", "k", null);
drain();
fire(entry, "keydown", {key:"k", code:"KeyK"});
check("<Key> and <KeyPress-k> both fire", evts(drain(), global.__ENTRY_ID, "keypress").length === 2);
window.iskg_unbind_key(global.__ENTRY_ID, "keypress", null, null);
drain();
fire(entry, "keydown", {key:"k", code:"KeyK"});
check("unbinding <Key> keeps <KeyPress-k>", evts(drain(), global.__ENTRY_ID, "keypress").length === 1);
window.iskg_unbind_key(global.__ENTRY_ID, "keypress", "k", null);
drain();
fire(entry, "keydown", {key:"k", code:"KeyK"});
check("unbinding <KeyPress-k> leaves nothing", evts(drain(), global.__ENTRY_ID, "keypress").length === 0);

// ── 5. global shortcuts ───────────────────────────────────────────
drain();
var e2 = fire(document.body, "keydown", {key:"s", code:"KeyS", ctrlKey:true});
got = drain();
check("<Control-s> global shortcut fires", evts(got, "__iskg_global__", "key").length === 1, got);
check("shortcut with modifiers is preventDefaulted", e2.defaultPrevented === true);

// pywebview answers every bridge message through
// _returnValuesCallbacks[funcName][id]; the callback must already exist.
var cbs = (window.pywebview._returnValuesCallbacks["on_event"] || {});
check("bridge registers a pywebview return callback", Object.keys(cbs).length >= 1, Object.keys(cbs));
var someId = Object.keys(cbs)[0];
cbs[someId]({value: "null"});
check("return callback cleans itself up", !(someId in (window.pywebview._returnValuesCallbacks["on_event"] || {})));

drain();
fire(document.body, "keyup", {key:"x", code:"KeyX"});
got = drain();
check("<KeyRelease-x> global fires on keyup", evts(got, "__iskg_global__", "global").length === 1, got);

drain();
fire(document.body, "keydown", {key:"q", code:"KeyQ"});
got = drain();
check("unmodified key does not trigger <Control-s>", got.length === 0, got);

// plain (unmodified) shortcut must NOT swallow normal typing
drain();
var e3 = fire(document.body, "keydown", {key:"s", code:"KeyS"});
check("plain key is not preventDefaulted", e3.defaultPrevented === false);
check("plain <Control-s> does not fire without ctrl", drain().length === 0);

// re-binding the same global shortcut replaces it
window.iskg_bind_global_key(null, "keypress", "s", {ctrl:true});
drain();
fire(document.body, "keydown", {key:"s", code:"KeyS", ctrlKey:true});
check("re-bound global shortcut fires once", evts(drain(), "__iskg_global__", "key").length === 1);

// ── 5b. generic <Key> watcher (no key filter) ─────────────────────
var savedKeys = window._iskg_global_keys.slice();
window._iskg_global_keys.length = 0;
window.iskg_bind_global_key(null, "keypress", null, null);
drain();
fire(document.body, "keydown", {key:"q", code:"KeyQ"});
check("generic global watcher fires for any key", evts(drain(), "__iskg_global__", "key").length === 1);
window._iskg_global_keys.length = 0;
for (var si = 0; si < savedKeys.length; si++) window._iskg_global_keys.push(savedKeys[si]);

// ── 6. default button (Enter) ─────────────────────────────────────
drain();
btn._clicked = 0;
fire(plain, "keydown", {key:"Enter", code:"Enter"});
check("Enter in a plain Entry activates the default button", btn._clicked === 1, btn._clicked);

drain();
btn._clicked = 0;
fire(ta, "keydown", {key:"Enter", code:"Enter"});
check("Enter in a textarea does NOT activate it", btn._clicked === 0, btn._clicked);

drain();
btn._clicked = 0;
fire(entry, "keydown", {key:"Enter", code:"Enter"});
got = drain();
check("explicit <KeyPress-Return> wins over the default button", btn._clicked === 0 && evts(got, global.__ENTRY_ID, "keypress").length === 1,
      {clicked: btn._clicked, got: got});

// ── 7. Tab traversal ──────────────────────────────────────────────
drain();
var e4 = fire(entry, "keydown", {key:"Tab", code:"Tab"});
got = drain();
check("Tab is claimed for focus traversal", e4.defaultPrevented === true && evts(got, "__iskg_focus__", "tabnext").length === 1, got);

drain();
var e5 = fire(ta, "keydown", {key:"Tab", code:"Tab"});
got = drain();
check("Tab keeps its default inside a textarea", e5.defaultPrevented === false && got.length === 0, got);

// ── 8. cleanup removes every global listener ──────────────────────
window.iskg_cleanup_global();
drain();
fire(document.body, "keydown", {key:"s", code:"KeyS", ctrlKey:true});
fire(document.body, "keyup", {key:"x", code:"KeyX"});
fire(entry, "keydown", {key:"Tab", code:"Tab"});
check("cleanup detaches global shortcuts and Tab traversal", drain().length === 0, drain());
check("cleanup resets the shortcut table", window._iskg_global_keys.length === 0);

console.log(fails === 0 ? "ALL_OK" : "FAILURES=" + fails);
if (fails) throw new Error(fails + " keyboard bridge check(s) failed");
