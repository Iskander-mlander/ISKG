// ── minimal DOM stub ─────────────────────────────────────────────
var listeners = Object.create(null);
var elements = Object.create(null);

// Attribute-selector helpers for closest()/querySelectorAll(). Accepts only
// "[attr]" and '[attr="value"]'; anything else (class or compound selectors)
// returns null/[] so existing scenarios keep their old behaviour.
function parseAttrSel(sel) {
  if (typeof sel !== "string") return null;
  var m = /^\s*\[\s*([A-Za-z_:][-A-Za-z0-9_:.]*)\s*(?:=\s*"([^"]*)"|=\s*'([^']*)')?\s*\]\s*$/.exec(sel);
  if (!m) return null;
  var val = m[2] !== undefined ? m[2] : (m[3] !== undefined ? m[3] : undefined);
  return [m[1], val];
}
function attrMatches(el, m) {
  if (!el || !el.getAttribute) return false;
  var v = el.getAttribute(m[0]);
  if (v === null) return false;
  return m[1] === undefined || v === m[1];
}
// The stub has no real hierarchy, so descendants are approximated by the flat
// element registry (fine for these tests: ids are unique).
function queryAllAttr(root, sel) {
  var m = parseAttrSel(sel);
  if (!m) return [];
  var out = [];
  if (root && attrMatches(root, m)) out.push(root);
  for (var id in elements) {
    if (elements[id] !== root && attrMatches(elements[id], m)) out.push(elements[id]);
  }
  return out;
}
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
    querySelector: function(){ return null; },
    // Attribute selectors only ([attr] and [attr="value"]); class selectors
    // keep returning [] like before. _parent is set by scenarios to model
    // the real tree (elements here are created flat).
    querySelectorAll: function(sel){ return queryAllAttr(this, sel, true); },
    matches: function(){ return false; },
    closest: function(sel){
      var m = parseAttrSel(sel);
      if (!m) return null;
      var el = this;
      while (el) {
        if (el.getAttribute && el.getAttribute(m[0]) !== null &&
            (m[1] === undefined || el.getAttribute(m[0]) === m[1])) return el;
        el = el._parent || null;
      }
      return null;
    },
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
  querySelectorAll: function(sel){ return queryAllAttr(null, sel); },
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
// rAF runs the callback synchronously so scenarios can observe coalesced
// emissions (mousemove) without a real frame loop; nothing in the runtime
// re-queues rAF from inside its own callback.
global.requestAnimationFrame = function(cb){ if (typeof cb === "function") cb(0); return 0; };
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
