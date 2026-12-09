"""HTML page builder and JS bridge for ISKG widgets."""

from __future__ import annotations

from typing import Any

from .fonts import font_css

BRIDGE_JS = """
(function() {
    window._iskg_pending = [];
    window._iskg_bridge_ready = false;

    function _iskg_send_raw(funcName, params, id) {
        try {
            if (
                window.webkit &&
                window.webkit.messageHandlers &&
                window.webkit.messageHandlers.jsBridge
            ) {
                // pywebview's jsBridge protocol always answers with
                // window.pywebview._returnValuesCallbacks[funcName][id](retval).
                // We are the *caller*, so the callback has to exist before the
                // message goes out, otherwise every bridge event raises a
                // JavascriptException in a Python thread (one traceback per
                // keystroke).
                try {
                    var _pw = window.pywebview;
                    if (_pw && _pw._returnValuesCallbacks) {
                        var _cbs = _pw._returnValuesCallbacks[funcName];
                        if (!_cbs) _cbs = _pw._returnValuesCallbacks[funcName] = {};
                        if (!_cbs[id]) {
                            _cbs[id] = function () { delete _cbs[id]; };
                        }
                    }
                } catch (e) { /* pywebview not injected yet: nothing to answer */ }
                window.webkit.messageHandlers.jsBridge.postMessage(
                    JSON.stringify({ funcName: funcName, params: params, id: id })
                );
                return true;
            }
        } catch (e) {
            console.warn('[ISKG:bridge]', e.message);
        }
        return false;
    }

    function _iskg_flush() {
        var q = window._iskg_pending;
        for (var i = 0; i < q.length; i++) {
            var ev = q[i];
            _iskg_send_raw(ev.funcName, ev.params, ev.id);
        }
        q.length = 0;
    }

    function _iskg_poll_bridge() {
        if (!_iskg_bridge_ready) {
            // El bridge nativo está listo cuando window.webkit.messageHandlers.jsBridge
            // existe. No necesitamos enviar un probe: jsBridge está registrado por
            // pywebview tras crear el WebView, así que su mera presencia basta.
            if (
                window.webkit &&
                window.webkit.messageHandlers &&
                window.webkit.messageHandlers.jsBridge
            ) {
                _iskg_bridge_ready = true;
                _iskg_flush();
            } else {
                setTimeout(_iskg_poll_bridge, 100);
            }
        }
    }
    _iskg_poll_bridge();

    // Capturador de errores de la página. Un SyntaxError en el bloque de
    // inicialización de UN solo widget aborta el bloque entero y deja de
    // funcionar todo lo que venga después, sin que el trace de Python diga
    // nada: aquí se guardan y se reenvían al bridge como evento "js-error".
    // Se instala al principio de BRIDGE_JS (primer bloque de scripts del
    // documento; sin la etiqueta literal para no romper el parseo del HTML)
    // para cubrir también los bloques que se añadan más abajo.
    window.__iskg_page_errors = [];
    var _iskg_prev_onerror = window.onerror;
    window.onerror = function (msg, src, line, col, err) {
        var entry = {
            msg: String(msg),
            src: String(src || ''),
            line: line || 0,
            col: col || 0,
            stack: err && err.stack ? String(err.stack).slice(0, 500) : ''
        };
        try {
            window.__iskg_page_errors.push(entry);
            if (window.iskg_bridge_event) {
                window.iskg_bridge_event(
                    '__iskg_global__',
                    'js-error',
                    JSON.stringify(entry)
                );
            }
        } catch (e) {
            /* el puente aún no existe: queda en __iskg_page_errors */
        }
        if (_iskg_prev_onerror) return _iskg_prev_onerror.apply(this, arguments);
        return false;
    };

    window.iskg_bridge_event = function(widgetId, eventName, eventData) {
        try {
            // Un widget deshabilitado (o cualquiera bajo un contenedor
            // deshabilitado) no emite eventos: el árbol inerte se corta aquí,
            // en el lado DOM. Es la contraparte de Widget._is_inert() en
            // Python, para lo que llegue por rutas que no pasan por el
            // listener de mousedown (dispatch programático, dynamic JS...).
            var src = document.getElementById(widgetId);
            if (src && src.closest && src.closest('[aria-disabled="true"]')) return;
            var id = (Math.random() + '').substring(2);
            var params = [widgetId, eventName, eventData || ''];
            if (_iskg_bridge_ready) {
                _iskg_send_raw('on_event', params, id);
            } else {
                window._iskg_pending.push({ funcName: 'on_event', params: params, id: id });
            }
        } catch (e) {
            console.warn('[ISKG:bridge]', e.message);
        }
    };

    window.iskg_set_text = function(id, text) {
        var el = document.getElementById(id);
        if (el) {
            if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') {
                el.value = text;
            } else {
                el.innerText = text;
            }
        }
    };

    window.iskg_set_html = function(id, html) {
        var el = document.getElementById(id);
        if (el) el.innerHTML = html;
    };

    // Los widgets emiten sus clases de estado (iskg-readonly, iskg-invalid)
    // en data-iskg-class porque HTML conserva el *primer* atributo class de
    // cada etiqueta: un segundo class="..." se descartaba en silencio, así que
    // esos estilos nunca llegaban al DOM. Aquí se fusionan en la lista real.
    window.iskg_merge_data_classes = function(root) {
        var merge = function(el) {
            if (!el || !el.getAttribute) return;
            var extra = el.getAttribute('data-iskg-class');
            if (extra === null) return;
            var parts = extra.split(/\\s+/);
            for (var i = 0; i < parts.length; i++) {
                if (parts[i]) el.classList.add(parts[i]);
            }
            el.removeAttribute('data-iskg-class');
        };
        merge(root);
        if (root && root.querySelectorAll) {
            var list = root.querySelectorAll('[data-iskg-class]');
            for (var i = 0; i < list.length; i++) merge(list[i]);
        } else if (!root && document.querySelectorAll) {
            var all = document.querySelectorAll('[data-iskg-class]');
            for (var j = 0; j < all.length; j++) merge(all[j]);
        }
    };
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function() {
            window.iskg_merge_data_classes(null);
        });
    } else {
        window.iskg_merge_data_classes(null);
    }

    // Replace a widget's outer element (by id) with fresh rendered HTML,
    // preserving the same id so subsequent JS bindings re-attach correctly.
    window.iskg_replace_widget = function(id, html) {
        var el = document.getElementById(id);
        if (!el) return;
        var tmp = document.createElement('div');
        tmp.innerHTML = html;
        var neu = tmp.firstElementChild;
        if (neu) {
            el.replaceWith(neu);
            window.iskg_merge_data_classes(neu);
        }
    };

    window.iskg_set_value = function(id, value) {
        var el = document.getElementById(id);
        if (el) {
            if (el.tagName === 'INPUT' && el.type === 'range') {
                el.value = value;
                var evt = new Event('input', { bubbles: true });
                el.dispatchEvent(evt);
            } else {
                el.value = value;
            }
        }
    };

    window.iskg_set_attr = function(id, attr, value) {
        var el = document.getElementById(id);
        if (el) el.setAttribute(attr, value);
    };

    // Estado de un widget. Cada flag se aplica por separado (disabled y
    // readonly son independientes en Python) y siempre con removeAttribute:
    // setAttribute(attr, "") deja el atributo presente, y un input con
    // readonly="" sigue bloqueando el teclado aunque Python diga "normal".
    window.iskg_set_enabled = function(id, enabled) {
        var el = document.getElementById(id);
        if (!el) return;
        if (enabled) {
            el.removeAttribute('disabled');
            el.removeAttribute('aria-disabled');
            if ('disabled' in el) {
                try { el.disabled = false; } catch (e) {}
            }
        } else {
            el.setAttribute('disabled', '');
            el.setAttribute('aria-disabled', 'true');
            if ('disabled' in el) {
                try { el.disabled = true; } catch (e) {}
            }
        }
        el.classList.toggle('disabled', !enabled);
    };

    window.iskg_set_readonly = function(id, ro) {
        var el = document.getElementById(id);
        if (!el) return;
        if (ro) {
            el.setAttribute('readonly', '');
            el.setAttribute('aria-readonly', 'true');
            el.classList.add('iskg-readonly');
        } else {
            el.removeAttribute('readonly');
            el.removeAttribute('aria-readonly');
            el.classList.remove('iskg-readonly');
        }
    };

    // Compuesto: "normal" | "disabled" | "readonly". Un widget deshabilitado
    // conserva su flag readonly (re-habilitarlo lo restaura), igual que en
    // Widget._set_state().
    window.iskg_set_state = function(id, st) {
        if (st === 'disabled') {
            window.iskg_set_enabled(id, false);
        } else if (st === 'readonly') {
            window.iskg_set_enabled(id, true);
            window.iskg_set_readonly(id, true);
        } else {
            window.iskg_set_enabled(id, true);
            window.iskg_set_readonly(id, false);
        }
    };

    window.iskg_set_visible = function(id, visible) {
        var el = document.getElementById(id);
        if (el) el.style.display = visible ? '' : 'none';
    };

    window.iskg_add_class = function(id, cls) {
        var el = document.getElementById(id);
        if (el) el.classList.add(cls);
    };

    window.iskg_remove_class = function(id, cls) {
        var el = document.getElementById(id);
        if (el) el.classList.remove(cls);
    };

    window.iskg_toggle_class = function(id, cls) {
        var el = document.getElementById(id);
        if (el) el.classList.toggle(cls);
    };

    window.iskg_focus = function(id) {
        var el = document.getElementById(id);
        if (el) el.focus();
    };

    // Global busy state (app.set_busy, 0.4.74): wait cursor everywhere
    // and pointer events disabled until it is turned off. Keyboard
    // shortcuts keep working — busy means "the pointer must not trigger
    // new work", not a modal loop. The style element is created lazily,
    // so a page that never goes busy ships no extra CSS.
    window.iskg_set_busy = function(on) {
        on = !!on;
        var st = document.getElementById('iskg-busy-style');
        if (!st) {
            st = document.createElement('style');
            st.id = 'iskg-busy-style';
            st.textContent =
                'body.iskg-busy,body.iskg-busy *{cursor:wait !important;'
                + 'pointer-events:none !important;}';
            document.head.appendChild(st);
        }
        document.body.classList.toggle('iskg-busy', on);
    };

    // tkinter keysym -> DOM ``KeyboardEvent.key``/``code`` aliases, so
    // bindings written with tkinter names (<KeyPress-Return>, <Esc>,
    // <space>, <Prior>, <KP_Enter>, <Control_L>...) match what the browser
    // actually reports. Keys are compared lower-cased, so only the
    // differences in spelling matter.
    window.iskg_key_aliases = {
        'return': 'enter',
        'kp_enter': 'enter',
        'enter': 'enter',
        'esc': 'escape',
        'escape': 'escape',
        'space': ' ',
        'spacebar': ' ',
        'prior': 'pageup',
        'page_up': 'pageup',
        'next': 'pagedown',
        'page_down': 'pagedown',
        'del': 'delete',
        'back_space': 'backspace',
        'control_l': 'control',
        'control_r': 'control',
        'shift_l': 'shift',
        'shift_r': 'shift',
        'alt_l': 'alt',
        'alt_r': 'alt',
        'meta_l': 'meta',
        'meta_r': 'meta',
        'minus': '-',
        'equal': '=',
        'comma': ',',
        'period': '.',
        'slash': '/',
        'semicolon': ';',
        'quote': "'",
        'bracketleft': '[',
        'bracketright': ']',
        'backslash': '\\\\',
        'grave': '`'
    };

    // Normalise a key name (tkinter keysym or DOM key/code) for comparison.
    window.iskg_norm_key = function(k) {
        if (k === null || k === undefined) return '';
        var s = String(k).toLowerCase();
        var mapped = window.iskg_key_aliases[s];
        return mapped !== undefined ? mapped : s;
    };

    // Does a DOM keyboard event satisfy a tkinter-style key filter?
    window.iskg_key_matches = function(e, keyFilter) {
        if (!keyFilter) return true;
        var f = window.iskg_norm_key(keyFilter);
        return window.iskg_norm_key(e.key) === f || window.iskg_norm_key(e.code) === f;
    };

    // Mark the event as handled by an ISKG key binding (checked by the
    // default-button handler so an explicit widget binding wins).
    window.iskg_key_claim = function(e, keyFilter, mods) {
        // A *specific* key binding consumes the event; a generic "<Key>"
        // watcher does not (it must not swallow the default button).
        if (keyFilter) e.__iskg_consumed = true;
        // Shortcuts with modifiers must not also trigger the host webview's
        // own action for the same combination.
        if (mods && (mods.ctrl || mods.alt) && e.preventDefault) e.preventDefault();
    };

    window.iskg_bind_key = function(id, eventType, keyFilter, mods, _retry) {
        var el = document.getElementById(id);
        if (!el) {
            // Widget may not be mounted yet; retry at most once to avoid an
            // infinite loop if the widget is destroyed before the element is
            // ever created.
            if (!_retry) setTimeout(function(){iskg_bind_key(id,eventType,keyFilter,mods,1);},50);
            return;
        }
        var type = eventType === 'keyrelease' ? 'keyup' : 'keydown';
        // A keydown listener only fires while the element has focus, so a
        // binding installed after the HTML was already rendered must make
        // the element Tab-reachable itself (the initial render gets
        // tabindex from Widget.takefocus). Native controls (input, button)
        // already report tabIndex >= 0 and are left alone.
        if (el.tabIndex < 0) el.setAttribute('tabindex', '0');
        // One listener per (eventType, key, mods) slot: a widget may bind
        // several keys (e.g. <KeyPress-a> and <KeyPress-b>) and each binding
        // must keep its own listener instead of replacing the previous one.
        if (!el._iskg_key_fns) el._iskg_key_fns = {};
        var slot = eventType + '|' + (keyFilter || '') + '|' + JSON.stringify(mods || null);
        if (el._iskg_key_fns[slot]) el.removeEventListener(type, el._iskg_key_fns[slot]);
        var fn = function(e) {
            if (!window.iskg_key_matches(e, keyFilter)) return;
            if (mods) {
                if (mods.ctrl && !e.ctrlKey) return;
                if (mods.alt && !e.altKey) return;
                if (mods.shift && !e.shiftKey) return;
            }
            window.iskg_key_claim(e, keyFilter, mods);
            var data = JSON.stringify({key:e.key,code:e.code,ctrl:e.ctrlKey,alt:e.altKey,shift:e.shiftKey});
            iskg_bridge_event(id, eventType, data);
        };
        el.addEventListener(type, fn);
        el._iskg_key_fns[slot] = fn;
        // Kept for widgets/tests that inspect the raw listener.
        el._iskg_key_fn = fn;
    };

    // Remove key bindings of ``eventType`` from a widget. Passing
    // ``keyFilter``/``mods`` (even when ``keyFilter`` is null, i.e. a
    // ``<Key>`` binding) removes only that slot; omitting them removes
    // every binding of that type (legacy 2-arg behaviour).
    window.iskg_unbind_key = function(id, eventType, keyFilter, mods) {
        var el = document.getElementById(id);
        if (!el || !el._iskg_key_fns) return;
        var type = eventType === 'keyrelease' ? 'keyup' : 'keydown';
        var prefix = eventType + '|';
        var exact = null;
        if (keyFilter !== undefined) {
            exact = eventType + '|' + (keyFilter || '') + '|' + JSON.stringify(mods || null);
        }
        for (var slot in el._iskg_key_fns) {
            if (slot.indexOf(prefix) !== 0) continue;
            if (exact !== null && slot !== exact) continue;
            el.removeEventListener(type, el._iskg_key_fns[slot]);
            delete el._iskg_key_fns[slot];
        }
    };

    window.iskg_unregister_breakpoint_listener = function(id) {
        var idx = window._iskg_bp.listeners.indexOf(id);
        if (idx >= 0) window._iskg_bp.listeners.splice(idx, 1);
    };

    window.iskg_unregister_dnd = function(id, role) {
        if (role === 'source' || role === 'both') delete window._iskg_dnd.sources[id];
        if (role === 'target' || role === 'both') delete window._iskg_dnd.targets[id];
    };

    window.iskg_unbind_contextmenu = function(id) {
        var el = document.getElementById(id);
        if (el && el._iskg_contextmenu_fn) {
            el.removeEventListener('contextmenu', el._iskg_contextmenu_fn);
            delete el._iskg_contextmenu_fn;
        }
    };

    // Widget-specific cleanup registry: widgets can register custom cleanup functions.
    window._iskg_widget_cleanups = {};

    // Register a cleanup function for a widget. Called by iskg_cleanup.
    window.iskg_register_cleanup = function(id, fn) {
        if (!window._iskg_widget_cleanups[id]) {
            window._iskg_widget_cleanups[id] = [];
        }
        window._iskg_widget_cleanups[id].push(fn);
    };

    // Remove a destroyed widget from the DOM and tear down its listeners.
    window.iskg_cleanup = function(id) {
        var el = document.getElementById(id);
        if (el) {
            // Remove keyboard handlers (every slot, both key types)
            if (el._iskg_key_fns) {
                for (var kslot in el._iskg_key_fns) {
                    var ktype = kslot.indexOf('keyrelease|') === 0 ? 'keyup' : 'keydown';
                    el.removeEventListener(ktype, el._iskg_key_fns[kslot]);
                }
                delete el._iskg_key_fns;
            }
            if (el._iskg_key_fn) delete el._iskg_key_fn;
            // Remove gesture listeners (touchstart, touchend, touchmove, touchcancel)
            if (el._iskg_gesture_fns) {
                for (var type in el._iskg_gesture_fns) {
                    var fn = el._iskg_gesture_fns[type];
                    if (fn) el.removeEventListener(type, fn);
                }
                delete el._iskg_gesture_fns;
            }
            // Remove contextmenu listener
            if (el._iskg_contextmenu_fn) {
                el.removeEventListener('contextmenu', el._iskg_contextmenu_fn);
                delete el._iskg_contextmenu_fn;
            }
            // Remove DnD source/target registration
            delete window._iskg_dnd.sources[id];
            delete window._iskg_dnd.targets[id];
            // Remove breakpoint listener
            var idx = window._iskg_bp.listeners.indexOf(id);
            if (idx >= 0) window._iskg_bp.listeners.splice(idx, 1);
            // Remove global key bindings for this widget (keep global ones without id)
            window._iskg_global_keys = window._iskg_global_keys.filter(function(k) { return k.id === undefined || k.id !== id; });
            // Call widget-specific cleanup functions
            if (window._iskg_widget_cleanups[id]) {
                window._iskg_widget_cleanups[id].forEach(function(fn) {
                    try { fn(); } catch (e) { console.error("iskg cleanup error:", e); }
                });
                delete window._iskg_widget_cleanups[id];
            }
            // Remove the element
            el.remove();
        }
        // Tear down tooltips attached to this widget (created via _render_tooltip_js).
        var tips = document.querySelectorAll('.iskg-tooltip[data-tipfor="' + id + '"]');
        for (var i = 0; i < tips.length; i++) { tips[i].remove(); }
    };

    // Touch gesture support (swipe, pinch, long-press)
    window._iskg_gestures = {};
    window.iskg_register_gesture = function(id, gestures) {
        var el = document.getElementById(id);
        if (!el) {
            // Retry with max attempts (10 retries = 500ms total)
            var attempts = gestures._retry_attempts || 0;
            if (attempts < 10) {
                gestures._retry_attempts = attempts + 1;
                setTimeout(function(){ iskg_register_gesture(id, gestures); }, 50);
            }
            return;
        }
        if (!gestures) gestures = {};
        // Clean up existing gesture listeners to avoid duplicates on re-bind
        if (el._iskg_gesture_fns) {
            for (var type in el._iskg_gesture_fns) {
                var fn = el._iskg_gesture_fns[type];
                if (fn) el.removeEventListener(type, fn, {passive: true});
            }
        }
        // Initialize gesture function storage for cleanup
        el._iskg_gesture_fns = {};
        if (gestures.swipe) {
            var startX = 0, startY = 0, startTime = 0;
            var fnTouchStart = function(e) {
                if (e.touches.length !== 1) return;
                var t = e.touches[0];
                startX = t.clientX; startY = t.clientY; startTime = Date.now();
            };
            var fnTouchEnd = function(e) {
                if (e.changedTouches.length !== 1) return;
                var t = e.changedTouches[0];
                var dx = t.clientX - startX;
                var dy = t.clientY - startY;
                var dt = Date.now() - startTime;
                var dist = Math.sqrt(dx*dx + dy*dy);
                if (dist < 30 || dt > 500) return; // not a swipe
                var dir = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 'right' : 'left') : (dy > 0 ? 'down' : 'up');
                iskg_bridge_event(id, 'swipe', JSON.stringify({ direction: dir, distance: Math.round(dist), duration: dt }));
            };
            el.addEventListener('touchstart', fnTouchStart, {passive: true});
            el.addEventListener('touchend', fnTouchEnd, {passive: true});
            el._iskg_gesture_fns.touchstart = fnTouchStart;
            el._iskg_gesture_fns.touchend = fnTouchEnd;
        }
        if (gestures.pinch) {
            var initialDist = 0, initialScale = 1;
            var fnTouchStart = function(e) {
                if (e.touches.length === 2) {
                    var dx = e.touches[0].clientX - e.touches[1].clientX;
                    var dy = e.touches[0].clientY - e.touches[1].clientY;
                    initialDist = Math.sqrt(dx*dx + dy*dy);
                }
            };
            var fnTouchMove = function(e) {
                if (e.touches.length === 2 && initialDist > 0) {
                    var dx = e.touches[0].clientX - e.touches[1].clientX;
                    var dy = e.touches[0].clientY - e.touches[1].clientY;
                    var dist = Math.sqrt(dx*dx + dy*dy);
                    var scale = dist / initialDist;
                    iskg_bridge_event(id, 'pinch', JSON.stringify({ scale: Math.round(scale * 100) / 100 }));
                }
            };
            var fnTouchEnd = function(e) {
                if (e.touches.length < 2) initialDist = 0;
            };
            el.addEventListener('touchstart', fnTouchStart, {passive: true});
            el.addEventListener('touchmove', fnTouchMove, {passive: true});
            el.addEventListener('touchend', fnTouchEnd, {passive: true});
            el._iskg_gesture_fns.touchstart = fnTouchStart;
            el._iskg_gesture_fns.touchmove = fnTouchMove;
            el._iskg_gesture_fns.touchend = fnTouchEnd;
        }
        if (gestures.longpress) {
            var timer = null;
            var fnTouchStart = function(e) {
                timer = setTimeout(function() {
                    var t = e.touches[0];
                    iskg_bridge_event(id, 'longpress', JSON.stringify({ x: t.clientX, y: t.clientY }));
                }, gestures.longpress || 500);
            };
            var cancel = function() { if (timer) { clearTimeout(timer); timer = null; } };
            el.addEventListener('touchstart', fnTouchStart, {passive: true});
            el.addEventListener('touchmove', cancel, {passive: true});
            el.addEventListener('touchend', cancel, {passive: true});
            el.addEventListener('touchcancel', cancel, {passive: true});
            el._iskg_gesture_fns.touchstart = fnTouchStart;
            el._iskg_gesture_fns.touchmove = cancel;
            el._iskg_gesture_fns.touchend = cancel;
            el._iskg_gesture_fns.touchcancel = cancel;
        }
    };

    window.iskg_unregister_gesture = function(id) {
        var el = document.getElementById(id);
        if (el && el._iskg_gesture_fns) {
            for (var type in el._iskg_gesture_fns) {
                var fn = el._iskg_gesture_fns[type];
                if (fn) el.removeEventListener(type, fn, {passive: true});
            }
            delete el._iskg_gesture_fns;
        }
    };

    // Responsive breakpoints: notify Python on breakpoint change
    window._iskg_bp = { current: null, listeners: [] };
    window.iskg_register_breakpoint_listener = function(id) {
        window._iskg_bp.listeners.push(id);
        // Send initial breakpoint
        var bp = getComputedStyle(document.documentElement).getPropertyValue('--bp-active').trim().replace(/['"]/g, '');
        if (bp) iskg_bridge_event(id, 'breakpoint', JSON.stringify({ breakpoint: bp }));
    };
    window._iskg_bp_mql = null;
    function iskg_init_breakpoints() {
        var rootStyle = getComputedStyle(document.documentElement);
        var bp = rootStyle.getPropertyValue('--bp-active').trim().replace(/['"]/g, '');
        window._iskg_bp.current = bp;
        if (window.matchMedia) {
            // Listen for changes on the smallest breakpoint boundary
            var mql = window.matchMedia('(min-width: 480px)');
            mql.addEventListener ? mql.addEventListener('change', iskg_check_breakpoint) : mql.addListener(iskg_check_breakpoint);
            window._iskg_bp_mql = mql;
        }
    }
    // Cleanup global breakpoint listener (call on app destroy)
    window.iskg_cleanup_breakpoints = function() {
        if (window._iskg_bp_mql) {
            if (window._iskg_bp_mql.removeEventListener) {
                window._iskg_bp_mql.removeEventListener('change', iskg_check_breakpoint);
            } else if (window._iskg_bp_mql.removeListener) {
                window._iskg_bp_mql.removeListener(iskg_check_breakpoint);
            }
            window._iskg_bp_mql = null;
        }
        window._iskg_bp.listeners = [];
    };
    // Store global event handlers for cleanup
    window._iskg_global_handlers = {
        mousedown_ctx: null,
        keydown_escape: null,
        keydown_tab: null,
        dragstart: null,
        dragend: null,
        dragover: null,
        drop: null,
        keydown_global_keys: null,
        keyup_global_keys: null,
        keydown_default_btn: null,
    };

    // Comprehensive cleanup for all global event listeners (call on app destroy)
    window.iskg_cleanup_global = function() {
        var h = window._iskg_global_handlers;
        if (h.mousedown_ctx) {
            document.removeEventListener('mousedown', h.mousedown_ctx);
            h.mousedown_ctx = null;
        }
        if (h.keydown_escape) {
            document.removeEventListener('keydown', h.keydown_escape);
            h.keydown_escape = null;
        }
        if (h.keydown_tab) {
            document.removeEventListener('keydown', h.keydown_tab);
            h.keydown_tab = null;
        }
        if (h.dragstart) {
            document.removeEventListener('dragstart', h.dragstart);
            h.dragstart = null;
        }
        if (h.dragend) {
            document.removeEventListener('dragend', h.dragend);
            h.dragend = null;
        }
        if (h.dragover) {
            document.removeEventListener('dragover', h.dragover);
            h.dragover = null;
        }
        if (h.drop) {
            document.removeEventListener('drop', h.drop);
            h.drop = null;
        }
        if (h.drop) {
            document.removeEventListener('drop', h.drop);
            h.drop = null;
        }
        if (h.keydown_global_keys) {
            document.removeEventListener('keydown', h.keydown_global_keys);
            h.keydown_global_keys = null;
        }
        if (h.keyup_global_keys) {
            document.removeEventListener('keyup', h.keyup_global_keys);
            h.keyup_global_keys = null;
        }
        if (h.keydown_default_btn) {
            document.removeEventListener('keydown', h.keydown_default_btn);
            h.keydown_default_btn = null;
        }
        // Clean up global key bindings
        window._iskg_global_keys = [];
        window._iskg_global_keys_bound = false;
        // Clean up DnD registry
        window._iskg_dnd = { sources: {}, targets: {} };
        window._iskg_drag_widget = null;
        // Clean up breakpoints
        window.iskg_cleanup_breakpoints();
    };
    function iskg_check_breakpoint() {
        var rootStyle = getComputedStyle(document.documentElement);
        var bp = rootStyle.getPropertyValue('--bp-active').trim().replace(/['"]/g, '');
        if (bp && bp !== window._iskg_bp.current) {
            window._iskg_bp.current = bp;
            window._iskg_bp.listeners.forEach(function(id) {
                iskg_bridge_event(id, 'breakpoint', JSON.stringify({ breakpoint: bp }));
            });
        }
    }
    // Initialize on load
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', iskg_init_breakpoints);
    } else {
        iskg_init_breakpoints();
    }

    window.iskg_set_style = function(id, cssText) {
        var el = document.getElementById(id);
        if (!el) return;
        var props = cssText.split(';');
        for (var i = 0; i < props.length; i++) {
            var p = props[i].trim();
            if (!p) continue;
            var colon = p.indexOf(':');
            if (colon > 0) {
                var name = p.substring(0, colon).trim();
                var value = p.substring(colon + 1).trim();
                el.style[name] = value;
            }
        }
    };

    // Theme switching at runtime
    window._ISKG_THEMES = {};

    window.iskg_register_themes = function(themes) {
        window._ISKG_THEMES = themes;
    };

    window.iskg_apply_theme = function(vars) {
        var root = document.documentElement;
        for (var key in vars) {
            if (vars.hasOwnProperty(key)) {
                root.style.setProperty(key, vars[key]);
            }
        }
    };

    window.iskg_set_theme = function(name) {
        var theme = window._ISKG_THEMES[name];
        if (theme) {
            iskg_apply_theme(theme);
            return true;
        }
        return false;
    };

    // Right-click / context-menu support.
    window.__iskg_ctx_pos = { x: 0, y: 0 };
    window.iskg_bind_contextmenu = function(id, _retry) {
        var el = document.getElementById(id);
        if (!el) {
            if (!_retry) setTimeout(function(){ iskg_bind_contextmenu(id, 1); }, 60);
            return;
        }
        // Clean up existing contextmenu listener to avoid duplicates on re-bind
        if (el._iskg_contextmenu_fn) {
            el.removeEventListener('contextmenu', el._iskg_contextmenu_fn);
        }
        var fn = function(e) {
            e.preventDefault();
            window.__iskg_ctx_pos = { x: e.clientX, y: e.clientY };
            iskg_bridge_event(id, 'contextmenu', JSON.stringify({ x: e.clientX, y: e.clientY }));
        };
        el.addEventListener('contextmenu', fn);
        el._iskg_contextmenu_fn = fn;
    };

    window.iskg_open_contextmenu = function(ownerId, itemsHtml) {
        iskg_close_contextmenu();
        if (!itemsHtml) return;
        var d = document.createElement('div');
        d.id = 'iskg-ctx-popup';
        d.className = 'iskg-menu-dd';
        d.style.position = 'fixed';
        d.style.display = 'block';
        d.style.zIndex = '2000';
        d.style.left = '0px';
        d.style.top = '0px';
        d.innerHTML = itemsHtml;
        document.body.appendChild(d);
        var pos = window.__iskg_ctx_pos;
        var vw = document.documentElement.clientWidth;
        var vh = document.documentElement.clientHeight;
        var w = d.offsetWidth || 160;
        var h = d.offsetHeight || 40;
        var left = pos.clamped ? pos.x : Math.min(pos.x, Math.max(0, vw - w - 4));
        var top = pos.clamped ? pos.y : Math.min(pos.y, Math.max(0, vh - h - 4));
        d.style.left = left + 'px';
        d.style.top = top + 'px';
        window._iskg_ctx_owner = ownerId;
        d.querySelectorAll('.iskg-menu-sub[data-sub]').forEach(function(sub) {
            var subEl = document.getElementById(sub.getAttribute('data-sub'));
            if (!subEl) return;
            sub.onmouseenter = function() { subEl.style.display = 'block'; };
            sub.onmouseleave = function() { setTimeout(function(){ if (!sub.matches(':hover') && !subEl.matches(':hover')) subEl.style.display = 'none'; }, 200); };
        });
        d.querySelectorAll('.iskg-menu-item[data-cmd]').forEach(function(it) {
            it.onclick = function() {
                var path = it.getAttribute('data-cmd');
                iskg_close_contextmenu();
                iskg_bridge_event(ownerId, 'contextcmd', path);
            };
        });
    };
    window.iskg_close_contextmenu = function() {
        var old = document.getElementById('iskg-ctx-popup');
        if (old) old.remove();
    };
    window._iskg_global_handlers.mousedown_ctx = function(e) {
        var p = document.getElementById('iskg-ctx-popup');
        if (p && !(e.target && p.contains(e.target))) iskg_close_contextmenu();
    };
    document.addEventListener('mousedown', window._iskg_global_handlers.mousedown_ctx);
    window._iskg_global_handlers.keydown_escape = function(e) {
        if (e.key === 'Escape') iskg_close_contextmenu();
    };
    document.addEventListener('keydown', window._iskg_global_handlers.keydown_escape);
    // Sequential focus traversal with Tab / Shift+Tab across ISKG widgets.
    // Prevents the browser's native tabbing so ISKG controls the focus order.
    window._iskg_global_handlers.keydown_tab = function(e) {
        if (e.key !== 'Tab') return;
        // Textareas/content-editable editors keep the browser default (Tab
        // inserts a tab char) instead of stealing focus; everything else is
        // traversed by ISKG.
        if (e.target && (e.target.isContentEditable || e.target.tagName === 'TEXTAREA')) return;
        e.preventDefault();
        iskg_bridge_event('__iskg_focus__', e.shiftKey ? 'tabprev' : 'tabnext', JSON.stringify(''));
    };
    document.addEventListener('keydown', window._iskg_global_handlers.keydown_tab);

    // Drag & drop between widgets (HTML5 DnD).
    window._iskg_dnd = { sources: {}, targets: {} };
    window.iskg_register_dnd = function(id, role) {
        if (role === 'source' || role === 'both') window._iskg_dnd.sources[id] = true;
        if (role === 'target' || role === 'both') window._iskg_dnd.targets[id] = true;
    };
    window._iskg_global_handlers.dragstart = function(e) {
        var el = e.target && e.target.closest ? e.target.closest('[draggable="true"]') : null;
        if (!el || !el.id) return;
        window._iskg_drag_widget = el.id;
        try { e.dataTransfer.setData('text/plain', el.id); } catch(err) {}
        e.dataTransfer.effectAllowed = 'move';
    };
    document.addEventListener('dragstart', window._iskg_global_handlers.dragstart);
    window._iskg_global_handlers.dragend = function() { window._iskg_drag_widget = null; };
    document.addEventListener('dragend', window._iskg_global_handlers.dragend);
    window._iskg_global_handlers.dragover = function(e) {
        var el = e.target && e.target.closest ? e.target.closest('.iskg-drop-target') : null;
        if (!el || !el.id) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';
    };
    document.addEventListener('dragover', window._iskg_global_handlers.dragover);
    window._iskg_global_handlers.drop = function(e) {
        var el = e.target && e.target.closest ? e.target.closest('.iskg-drop-target') : null;
        if (!el || !el.id) return;
        e.preventDefault();
        var src = window._iskg_drag_widget || (e.dataTransfer.getData ? e.dataTransfer.getData('text/plain') : '');
        var r = el.getBoundingClientRect();
        var data = JSON.stringify({
            source: src,
            x: Math.round(e.clientX - r.left),
            y: Math.round(e.clientY - r.top),
            target: el.id,
        });
        iskg_bridge_event(el.id, 'drop', data);
    };
    document.addEventListener('drop', window._iskg_global_handlers.drop);

    // Global (window-wide) key bindings, e.g. <Control-s>. Listens on
    // document so they fire regardless of which widget has focus.
    // Python renders: iskg_bind_global_key(<id|null>, <event_type>, <key>, <mods>)
    window._iskg_global_keys = [];
    window.iskg_bind_global_key = function(id, evt, keyFilter, mods) {
        var entry = { id: id, t: evt, k: keyFilter, m: mods };
        // Re-binding the same shortcut replaces it (one dispatch per
        // shortcut; Python also replaces the Python-side callback).
        var keys = window._iskg_global_keys;
        for (var j = keys.length - 1; j >= 0; j--) {
            var old = keys[j];
            if (old.t === evt && old.k === keyFilter &&
                JSON.stringify(old.m || null) === JSON.stringify(mods || null)) {
                keys.splice(j, 1);
            }
        }
        keys.push(entry);
        if (!window._iskg_global_keys_bound) {
            window._iskg_global_keys_bound = true;
            var handler = function(e) {
                if (!window._iskg_global_keys_bound) return;
                // keydown carries "keypress" entries, keyup "keyrelease" ones.
                var want = e.type === 'keyup' ? 'keyrelease' : 'keypress';
                for (var i = 0; i < window._iskg_global_keys.length; i++) {
                    var ent = window._iskg_global_keys[i];
                    if (ent.t !== want) continue;
                    if (!window.iskg_key_matches(e, ent.k)) continue;
                    if (ent.m) {
                        if (ent.m.ctrl && !e.ctrlKey) continue;
                        if (ent.m.alt && !e.altKey) continue;
                        if (ent.m.shift && !e.shiftKey) continue;
                    }
                    window.iskg_key_claim(e, ent.k, ent.m);
                    var data = JSON.stringify({key:e.key,code:e.code,ctrl:e.ctrlKey,alt:e.altKey,shift:e.shiftKey});
                    // Python dispatches "key" for keypress and "global" for
                    // keyrelease (see Application._handle_global_event).
                    iskg_bridge_event('__iskg_global__', want === 'keyrelease' ? 'global' : 'key', data);
                }
            };
            window._iskg_global_handlers.keydown_global_keys = handler;
            window._iskg_global_handlers.keyup_global_keys = handler;
            document.addEventListener('keydown', handler);
            document.addEventListener('keyup', handler);
        }
        return true;
    };

    // ── Window-level events (0.4.54) ─────────────────────────────────────
    // app.bind("resize"|"mousemove"|"wheel"|...) subscribes at the
    // application level (Tk's root-window bindings). Python renders
    // iskg_bind_window_event(<name>, 1[, winId]) for every binding when the
    // page is built, and again when a binding is added while running. The
    // optional winId makes secondary windows (AppWindow) emit under
    // "__iskg_window__:<winId>" so Python dispatches to the right window.
    // Listeners attach lazily on the first enable, so a page with no window
    // bindings generates no bridge traffic at all.
    window._iskg_window_events = window._iskg_window_events || {};
    window._iskg_window_handlers = window._iskg_window_handlers || {};
    window._iskg_win_evt_defs = {
        resize:    { t: "window", d: "resize" },
        focus:     { t: "window", d: "focus" },
        blur:      { t: "window", d: "blur" },
        mousemove: { t: "document", d: "mousemove", raf: true },
        mousedown: { t: "document", d: "mousedown" },
        mouseup:   { t: "document", d: "mouseup" },
        click:     { t: "document", d: "click" },
        dblclick:  { t: "document", d: "dblclick" },
        wheel:     { t: "document", d: "wheel", passive: true },
        focusin:   { t: "document", d: "focusin" },
        focusout:  { t: "document", d: "focusout" }
    };
    // Nearest widget ancestor of an element (widget ids are "iw<n>",
    // optionally carrying an inner-node suffix like "-cv"). Returns "" when
    // the pointer is over page chrome (title, scrollbar, plain div...).
    window.iskg_owner_widget = function(el) {
        while (el) {
            var m = /^iw\\d+/.exec(el.id || "");
            if (m) return m[0];
            el = el.parentElement || null;
        }
        return "";
    };
    window.iskg_win_evt_payload = function(name, e) {
        e = e || {};
        var w = window.iskg_owner_widget(e.target);
        switch (name) {
            case "resize":
                return { width: window.innerWidth || 0, height: window.innerHeight || 0 };
            case "focus":
            case "blur":
                return {};
            case "mousemove":
                return { x: e.clientX || 0, y: e.clientY || 0 };
            case "wheel":
                return { x: e.clientX || 0, y: e.clientY || 0,
                         deltaX: e.deltaX || 0, deltaY: e.deltaY || 0, widget: w };
            case "focusin":
            case "focusout":
                return { widget: w };
            default:
                // mousedown / mouseup / click / dblclick
                return { x: e.clientX || 0, y: e.clientY || 0,
                         button: e.button || 0, widget: w };
        }
    };
    window.iskg_emit_window_event = function(name, data, winId) {
        if (!window._iskg_window_events[name]) return;
        // Secondary windows (AppWindow) route to their own Python handler
        // through a suffixed id; the main window keeps the plain id so
        // existing single-window behaviour is byte-identical.
        iskg_bridge_event(winId ? "__iskg_window__:" + winId : "__iskg_window__",
                          name, JSON.stringify(data));
    };
    window.iskg_bind_window_event = function(name, on, winId) {
        var def = window._iskg_win_evt_defs[name];
        if (!def) return false;
        if (on) window._iskg_window_events[name] = true;
        else delete window._iskg_window_events[name];
        if (!on || window._iskg_window_handlers[name]) return true;
        var handler;
        if (def.raf) {
            // mousemove fires faster than the bridge should carry: coalesce
            // to at most one event per animation frame (latest position
            // wins). The harness runs rAF synchronously, so tests still see
            // one emission per dispatched event.
            var latest = null, scheduled = false;
            handler = function(e) {
                latest = e;
                if (scheduled) return;
                scheduled = true;
                requestAnimationFrame(function() {
                    scheduled = false;
                    var ev = latest;
                    latest = null;
                    if (ev) window.iskg_emit_window_event(name, window.iskg_win_evt_payload(name, ev), winId);
                });
            };
        } else {
            handler = function(e) {
                window.iskg_emit_window_event(name, window.iskg_win_evt_payload(name, e), winId);
            };
        }
        window._iskg_window_handlers[name] = handler;
        var target = def.t === "window" ? window : document;
        target.addEventListener(def.d, handler, def.passive ? { passive: true } : undefined);
        return true;
    };
})();
"""


def build_html(
    root_widgets: list[Any],
    ifaz_css: str,
    extra_js: str = "",
    extra_css: str = "",
    theme_name: str = "ifaz",
    font_ids: list[str] | None = None,
    default_button_id: str | None = None,
) -> str:
    all_widgets: list[Any] = []
    for w in root_widgets:
        all_widgets.extend(w._collect_widgets())

    rendered_html = "".join(w._render() for w in root_widgets if not w._destroyed)

    all_js_parts: list[str] = []
    for w in root_widgets:
        if not w._destroyed:
            all_js_parts.append(w._render_js())
            all_js_parts.append(w._render_children_js())
    # Include base JS (tooltips, key bindings, context menus) for every widget
    for _, w in all_widgets:
        if not w._destroyed:
            all_js_parts.append(w._render_tooltip_js())
            all_js_parts.append(w._render_key_bindings_js())
            all_js_parts.append(w._render_contextmenu_js())
            all_js_parts.append(w._render_dnd_js())
            all_js_parts.append(w._render_gesture_js())
    all_js = "\n".join(p for p in all_js_parts if p)
    if extra_js:
        all_js += "\n" + extra_js

    # Embed theme data for runtime switching
    import json as _json

    from .themes import THEMES as _THEMES

    theme_data = _json.dumps(_THEMES, indent=2)

    theme_init = f"iskg_register_themes({theme_data});\niskg_set_theme('{theme_name}');\n"

    extra_css_block = f"<style>{extra_css}</style>" if extra_css else ""

    if default_button_id:
        default_button_script = (
            "window.iskg_default_button = " + _json.dumps(default_button_id) + ";\n"
            "window._iskg_global_handlers.keydown_default_btn = function(e) {\n"
            "  if (e.key !== 'Enter') return;\n"
            "  // A widget binding on <KeyPress-Enter>/<KeyPress-Return> claimed\n"
            "  // the event; an explicit binding always wins over the default button.\n"
            "  if (e.__iskg_consumed) return;\n"
            "  var t = e.target && e.target.tagName;\n"
            "  // Editors keep Enter (newline / their own handler).\n"
            "  if (t === 'TEXTAREA') return;\n"
            "  if (e.target && e.target.isContentEditable) return;\n"
            "  // Tk parity: Enter inside a text Entry activates the default button.\n"
            "  var b = document.getElementById(window.iskg_default_button);\n"
            "  if (b) { e.preventDefault(); b.click(); }\n"
            "};\n"
            "document.addEventListener('keydown', window._iskg_global_handlers.keydown_default_btn);\n"
        )
    else:
        default_button_script = ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ISKG App</title>
<style>{font_css(font_ids)}</style>
<style>
body {{ margin:0; padding:0; overflow:auto; width:100vw; height:100vh;
       background:var(--bg-primary, #0c111a); color:var(--text, #c8d6e5); }}
#iskg-root {{ min-height:100vh; display:flex; flex-direction:column;
              background:var(--bg-primary, #0c111a); }}
</style>
<style>{ifaz_css}</style>
{extra_css_block}
</head>
<body>
<div id="iskg-root">{rendered_html}</div>
<script>
// ISKG bridge + theme/widget API. Must run BEFORE theme_init: it defines
// iskg_register_themes/iskg_set_theme and every iskg_* helper the widget
// scripts below call. Readiness of window.webkit.messageHandlers.jsBridge
// is handled inside BRIDGE_JS itself (_iskg_poll_bridge queues outbound
// events until the native handler appears), so this block can run
// synchronously at parse time without losing events.
{BRIDGE_JS}
</script>
<script>
// Theme registration & init
{theme_init}
// Widget initialization
{all_js}
{default_button_script}
</script>
</body>
</html>"""
