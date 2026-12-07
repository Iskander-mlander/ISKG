// ── minimal DOM stub ─────────────────────────────────────────────
var listeners = Object.create(null);
var elements = Object.create(null);
function makeStyle() {
  var store = Object.create(null);
  return {
    setProperty: function (k, v) { store[k] = String(v); },
    getPropertyValue: function (k) { return k in store ? store[k] : ""; },
    removeProperty: function (k) { delete store[k]; },
    _store: store,
  };
}
function makeEl(id, tagName) {
  var el = {
    id: id || "", tagName: tagName || "DIV", type: "text",
    style: makeStyle(), children: [], _attrs: {}, _l: Object.create(null),
    isContentEditable: false,
    classList: (function(){ var s = new Set(); return {
      add: function(c){ s.add(c); }, remove: function(c){ s.delete(c); },
      toggle: function(c, f){ if (f === undefined) { s.has(c) ? s.delete(c) : s.add(c); } else { f ? s.add(c) : s.delete(c); } },
      contains: function(c){ return s.has(c); } }; })(),
    addEventListener: function(t, fn){ (this._l[t] = this._l[t] || []).push(fn); },
    removeEventListener: function(t, fn){ if (this._l[t]) this._l[t] = this._l[t].filter(function(f){ return f !== fn; }); },
    setAttribute: function(k, v){ this._attrs[k] = String(v); },
    getAttribute: function(k){ return k in this._attrs ? this._attrs[k] : null; },
    removeAttribute: function(k){ delete this._attrs[k]; },
    focus: function(){}, blur: function(){},
    click: function(){ if (this.onclick) this.onclick(); this._clicked = (this._clicked || 0) + 1; },
    appendChild: function(c){ this.children.push(c); return c; },
    removeChild: function(){}, remove: function(){},
    querySelector: function(){ return null; }, querySelectorAll: function(){ return []; },
    matches: function(){ return false; }, closest: function(){ return null; },
    getBoundingClientRect: function(){ return {left:0, top:0, width:10, height:10}; },
    clientWidth: 800, clientHeight: 600, scrollHeight: 600, scrollTop: 0,
    insertBefore: function(c){ return c; }
  };
  if (id) elements[id] = el;
  return el;
}
global.window = global;
global.document = {
  readyState: "complete",
  documentElement: makeEl("", "HTML"),
  body: makeEl("", "BODY"),
  addEventListener: function(t, fn){ (listeners[t] = listeners[t] || []).push(fn); },
  removeEventListener: function(t, fn){ if (listeners[t]) listeners[t] = listeners[t].filter(function(f){ return f !== fn; }); },
  getElementById: function(id){ return elements[id] || null; },
  querySelector: function(){ return null; },
  querySelectorAll: function(){ return []; },
  createElement: function(tag){ return makeEl("", String(tag).toUpperCase()); }
};
global.getComputedStyle = function(){ return { getPropertyValue: function(){ return ""; } }; };
global.matchMedia = function(){ return { matches: false, addListener: function(){}, addEventListener: function(){} }; };
global.navigator = { userAgent: "stub" };
global.location = { href: "about:blank" };
global.BridgeEvents = [];
global.iskg_bridge_event = function(id, evt, data){ global.BridgeEvents.push({id: id, evt: evt, data: data}); };
global.__fireDoc = function(type, ev){
  ev.type = type;
  (listeners[type] || []).slice().forEach(function(fn){ fn(ev); });
  return ev;
};
global.__fireEl = function(id, type, ev){
  var el = elements[id];
  if (!el) throw new Error("no element " + id);
  ev.type = type; ev.target = ev.target || el;
  (el._l[type] || []).slice().forEach(function(fn){ fn(ev); });
  return ev;
};
global.__mkEv = function(props){
  var e = { key: "", code: "", ctrlKey: false, altKey: false, shiftKey: false,
            defaultPrevented: false, __iskg_consumed: false };
  for (var k in props) e[k] = props[k];
  e.preventDefault = function(){ this.defaultPrevented = true; };
  e.stopPropagation = function(){};
  return e;
};

// ── extras tolerados ────────────────────────────────────────────
global.addEventListener = function(t, fn){ (listeners[t] = listeners[t] || []).push(fn); };
global.removeEventListener = function(t, fn){ if (listeners[t]) listeners[t] = listeners[t].filter(function(f){ return f !== fn; }); };
global.requestAnimationFrame = function(){ return 0; };
global.cancelAnimationFrame = function(){};
global.localStorage = { getItem: function(){ return null; }, setItem: function(){}, removeItem: function(){} };
global.CSS = { supports: function(){ return false; } };
global.ResizeObserver = function(){ this.observe = function(){}; this.disconnect = function(){}; };
global.IntersectionObserver = function(){ this.observe = function(){}; this.disconnect = function(){}; };
global.CustomEvent = function(type, opts){ this.type = type; this.detail = opts && opts.detail; };
// Auto-create missing elements so widget init scripts never crash on the
// stub; scenarios set tagName/type as needed before firing events.
var _origGet = global.document.getElementById;
global.document.getElementById = function(id){
  var el = _origGet(id);
  if (!el) el = makeEl(id, "DIV");
  return el;
};

// pywebview bridge stub: BRIDGE_JS posts {funcName, params, id} as JSON to
// window.webkit.messageHandlers.jsBridge. Record on_event messages so the
// scenario can assert what actually reached Python.
global.BridgeEvents = [];
global.webkit = {
  messageHandlers: {
    jsBridge: {
      postMessage: function (raw) {
        var msg;
        try { msg = JSON.parse(raw); } catch (e) { return; }
        if (msg.funcName !== "on_event") return;
        var data = msg.params[2];
        if (typeof data === "string" && (data.charAt(0) === "{" || data.charAt(0) === "[")) {
          try { data = JSON.parse(data); } catch (e) {}
        }
        global.BridgeEvents.push({ id: msg.params[0], evt: msg.params[1], data: data });
      },
    },
  },
};

// pywebview's JS object: only the return-value registry matters here. The
// bridge must register a callback there for every message it posts, or
// Python raises JavascriptException per event.
global.pywebview = { _returnValuesCallbacks: {} };
