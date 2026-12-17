"""Application and window management, JS bridge, and file dialogs."""

from __future__ import annotations

import contextlib
import json
import os
import queue
import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Any

# webkit2gtk may render the window entirely white (uncomposited content)
# when its accelerated compositing path misbehaves on some drivers. Force
# the software/compositing-disabled path so the UI is always visible.
# setdefault() keeps an explicit user override working.
#
# WEBKIT_DISABLE_DMABUF_RENDERER: WebKitGTK >= 2.54 (2026-10) allocates its
# textures through GBM/dmabuf. On drivers that cannot create those buffers
# (notably NVIDIA proprietary) every allocation fails with
# "Failed to create GBM buffer ... Invalid argument" and the window stays
# blank. Falling back to the legacy renderer keeps the UI visible; the
# software path is plenty fast for an HTML widget toolkit.
if os.name == "posix":
    os.environ.setdefault("WEBKIT_DISABLE_COMPOSITING_MODE", "1")
    os.environ.setdefault("WEBKIT_DISABLE_DMABUF_RENDERER", "1")

from .base import Widget, _call_callback_safely, _new_id
from .template import build_html
from .theme import IFAZ_CSS

_HANDLERS: dict[str, Callable] = {}
_LOCK = threading.Lock()

# ── Bridge trace (debug) ─────────────────────────────────────────────
# Bounded ring buffer of every Python→JS eval and every JS→Python bridge
# event (including debounced drops and unhandled events — the two classic
# "why doesn't the UI react" mysteries). Always recording: the buffer is
# fixed-size and payloads are truncated, so cost is negligible. Read it
# with `Application.trace()`; `Application(debug=True)` additionally
# echoes each entry to stderr as it happens.
_TRACE_MAX = 500
_trace: deque[dict[str, Any]] = deque(maxlen=_TRACE_MAX)
_trace_lock = threading.Lock()
_trace_stderr: bool = False


def _trace_snippet(text: Any, limit: int = 400) -> str | None:
    """Truncate a payload for the trace buffer (keeps full byte count).

    Accepts any JSON scalar: pywebview delivers the already-parsed
    ``params`` array, so a payload sent from JS as a number arrives as an
    ``int`` and ``len()`` used to raise ``TypeError``.
    """
    if text is None:
        return None
    if not isinstance(text, str):
        text = str(text)
    if len(text) <= limit:
        return text
    return f"{text[:limit]}…({len(text)} bytes)"


def _decode_event_data(payload: Any) -> Any:
    """Decode a JS event payload handed over by pywebview.

    The usual case is a JSON *string* (``'{"x":1}'``) that must be parsed,
    but JS may also send a raw scalar (``5``, ``true``) which arrives already
    parsed as ``int``/``bool``. Calling ``json.loads`` on those raised
    ``TypeError`` and the widget handler never ran.
    """
    if payload is None or payload == "":
        return None
    if not isinstance(payload, str):
        return payload
    try:
        return json.loads(payload)
    except json.JSONDecodeError:
        return payload


def _trace_record(kind: str, **fields: Any) -> None:
    """Append one entry to the bridge trace ring buffer."""
    entry: dict[str, Any] = {"t": time.time(), "kind": kind}
    entry.update(fields)
    with _trace_lock:
        _trace.append(entry)
    if _trace_stderr:
        import sys

        print(f"[ISKG:trace] {kind} {fields!r}", file=sys.stderr)


_GTK_UNAVAILABLE = object()


class _JSAPI:
    _DEBOUNCE_MS = 50
    _last_event: dict[tuple[str, str], tuple[float, str | None]] = {}

    # Event names that represent a deliberate user action and must NEVER
    # be debounced: deduping them silently drops the second click of a
    # double-click, the second keypress of a held key, etc. Anything not
    # in this set is high-frequency (mouse-move, scroll, resize) and is
    # debounced per (widget_id, event_name, payload) so legitimate distinct
    # events with the same key still pass.
    _NON_DEBOUNCED = frozenset(
        {
            "click",
            "doubleclick",
            "dblclick",
            "change",
            "submit",
            "select",
            "focus",
            "blur",
            "focusin",
            "focusout",
            "keypress",
            "keyrelease",
            "key",
            "global",
            "contextmenu",
            "contextcmd",
            "mousedown",
            "mouseup",
            "drop",
            "swipe",
            "pinch",
            "longpress",
        }
    )

    def on_event(
        self,
        widget_id: str,
        event_name: str,
        event_data_json: Any,
    ) -> None:
        _trace_record(
            "event-in",
            widget=widget_id,
            event=event_name,
            data=_trace_snippet(event_data_json),
        )
        if event_name in self._NON_DEBOUNCED:
            handler = _HANDLERS.get(widget_id)
            if handler is None:
                _trace_record("event-unhandled", widget=widget_id, event=event_name)
                return
            decoded = _decode_event_data(event_data_json)
            handler(event_name, decoded)
            if self._app is not None:
                self._app._dispatch_all_bindings(widget_id, event_name, decoded)
            return
        key = (widget_id, event_name)
        now = time.time()
        with _LOCK:
            last = self._last_event.get(key)
            if (
                last is not None
                and (now - last[0]) * 1000 < self._DEBOUNCE_MS
                and last[1] == event_data_json
            ):
                _trace_record(
                    "event-dropped",
                    widget=widget_id,
                    event=event_name,
                    data=_trace_snippet(event_data_json),
                )
                return
            self._last_event[key] = (now, event_data_json)
        handler = _HANDLERS.get(widget_id)
        if handler:
            decoded = _decode_event_data(event_data_json)
            handler(event_name, decoded)
            if self._app is not None:
                self._app._dispatch_all_bindings(widget_id, event_name, decoded)
        else:
            _trace_record("event-unhandled", widget=widget_id, event=event_name)

    # Host window set by Application.run(); lets JS resize a frameless
    # window (resize grip) since undecorated GTK windows have no handles.
    _window: Any = None
    # Application whose bind_all() observers should receive widget events.
    # Set by Application.__init__ (one window per process; tests create
    # apps sequentially, so the newest one owns the dispatch).
    _app: Any = None

    def resize(self, width: int, height: int) -> None:
        """Resize the host window from JS: ``pywebview.api.resize(w, h)``."""
        win = self._window
        if win is None:
            return
        try:
            w = max(1, int(width))
            h = max(1, int(height))
        except (TypeError, ValueError):
            return
        win.resize(w, h)

    def pause_drag(self) -> bool:
        """Disable easy_drag window movement from JS.

        ``pywebview.api.pause_drag()`` - a frameless resize grip calls this
        on mousedown so the native easy_drag handler does not move the
        window while the grip is dragged. The next button press re-arms
        dragging, so one call per grip press is enough.
        """
        win = self._window
        if win is None:
            return False
        gui = getattr(win, "gui", None)
        if gui is None or not hasattr(gui, "move_progress"):
            return False
        gui.move_progress = False
        return True


_JSAPI_INSTANCE = _JSAPI()


class SyncBatch:
    """Context manager returned by :meth:`Application.sync_batch`.

    Accumulates ``_sync`` JS emitted inside the ``with`` block and flushes it
    as a single ``evaluate_js`` call when the block exits.
    """

    def __init__(self, app: Application) -> None:
        self._app = app
        self._flushed = False

    def __enter__(self) -> SyncBatch:
        self._app._begin_sync_batch()
        return self

    def __exit__(self, *exc: Any) -> None:
        self._app._end_sync_batch()


# ── Multi-window support (0.4.73) ─────────────────────────────────────


def _eval_js_on(pw_window: Any, js: str, *, debug: bool) -> None:
    """Run ``js`` on a pywebview window, tracing success and failure."""
    _trace_record("js-out", bytes=len(js), js=_trace_snippet(js))
    try:
        pw_window.evaluate_js(js)
    except Exception as exc:
        _trace_record("js-error", error=f"{type(exc).__name__}: {exc}")
        # Always surface the failure so a silent UI freeze is at least
        # diagnosable. Debug mode adds a full traceback.
        import sys

        print(
            f"[ISKG:js] evaluate_js failed: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        if debug:
            import traceback

            traceback.print_exc(file=sys.stderr)


def _dispatch_window_event(
    bindings: dict[str, list[Callable]], event_name: str, event_data: Any
) -> None:
    """Decode a bridge window-event payload and fire the bound callbacks.

    Shared by :meth:`Application._handle_window_event` (main window) and
    :meth:`AppWindow._handle_window_event` (secondary windows) so both
    dispatch exactly the same way.
    """
    data: Any = event_data
    if isinstance(data, str):
        # JS JSON.stringify's the payload; unwrap leniently like
        # _handle_global_event in case the bridge hands it over encoded.
        try:
            data = json.loads(data)
        except ValueError:
            data = None
    if data is None:
        data = {}
    if not isinstance(data, dict):
        data = {"data": data}
    for cb in list(bindings.get(event_name, ())):
        cb(dict(data))


class AppWindow:
    """A secondary native window (multi-window support, 0.4.73).

    Created via :meth:`Application.create_window`. The main window stays
    owned by the :class:`Application` itself (``Window is Application`` is
    unchanged); an ``AppWindow`` is an *additional* OS window with its own
    widget subtree, its own window-event bindings and its own geometry::

        inspector = app.create_window(title="Inspector", widgets=[tree])
        inspector.bind("resize", lambda d: print(d["width"]))

    Lifecycle: before :meth:`Application.run` the window only holds its
    creation spec — ``run()`` materialises every registered window together
    with the main one (pywebview shows all windows created before
    ``start()``). Windows created while the app is running materialise
    immediately; pywebview creates those on the fly only from a non-main
    thread, which is where ISKG callbacks run (``command``, ``bind``,
    ``after``).

    Widgets added here route their JS to this window only (``Widget._win``);
    bridge events come back through the shared ``js_api`` and are dispatched
    globally by widget id, so ``bind()`` and ``_handle_bridge_event`` behave
    identically in every window.
    """

    def __init__(
        self,
        app: Application,
        *,
        title: str = "ISKG",
        width: int = 800,
        height: int = 600,
        x: int | None = None,
        y: int | None = None,
        on_top: bool = False,
        fullscreen: bool = False,
        min_size: tuple[int, int] | None = None,
        resizable: bool = True,
        frameless: bool = False,
        hidden: bool = False,
        confirm_close: bool = False,
    ) -> None:
        self._app = app
        self._id = _new_id()
        self._title = title
        self._width = width
        self._height = height
        self._x = x
        self._y = y
        self._on_top = on_top
        self._fullscreen = fullscreen
        self._min_size = min_size
        self._resizable = resizable
        self._frameless = frameless
        self._hidden = hidden
        self._confirm_close = confirm_close
        self._roots: list[Widget] = []
        # Window-event bindings (resize/move/focus/...) scoped to THIS
        # window — unlike Application._window_bindings (main window only).
        self._bindings: dict[str, list[Callable]] = {}
        # pywebview Window once materialised (a _TestWindow when headless).
        self._pw_window: Any = None
        self._closed = False
        # Window events from this window's document emit under this id so
        # Python can tell which native window they came from.
        self._handler_id = f"__iskg_window__:{self._id}"
        _HANDLERS[self._handler_id] = self._handle_window_event

    # ── widget tree ──────────────────────────────────────────────────

    def add(self, widget: Widget) -> Widget:
        """Add a root widget (and its subtree) to this window.

        Same contract as :meth:`Application.add`: add before the window is
        materialised (before ``run()``, or pass ``widgets=`` to
        :meth:`Application.create_window` for windows opened while running).
        """
        if widget not in self._roots:
            self._roots.append(widget)
            widget._app = self._app
            widget._win = self
            for _, w in widget._collect_widgets():
                if isinstance(w, Widget):
                    w._app = self._app
                    w._win = self
            self._app._register_root(widget)
        return widget

    def remove(self, widget: Widget) -> None:
        """Unregister a root widget (and its children) from this window."""
        if widget in self._roots:
            self._roots.remove(widget)
            for _, w in widget._collect_widgets():
                if isinstance(w, Widget):
                    _HANDLERS.pop(w._id, None)
                    w._win = None

    # ── window events (scoped to this window) ────────────────────────

    def bind(self, event: str, callback: Callable | None = None) -> Callable:
        """Bind a window event for THIS window (resize/move/focus/...).

        Accepts the same window-event names and aliases as
        :meth:`Application.bind` (``resize``, ``<Configure>``, ``mousemove``,
        ``wheel``/``<MouseWheel>``, ``focusin``...), but the callback only
        fires for activity in this window. Key shortcuts are
        application-global and are delegated to
        :meth:`Application.bind`.

        May be used as a decorator.
        """
        if callback is None:

            def deco(fn: Callable) -> Callable:
                self.bind(event, fn)
                return fn

            return deco
        name = Application._normalize_window_event(event)
        if name is None:
            # Not a window event: key shortcuts are app-global (they fire
            # regardless of which native window has focus).
            return self._app.bind(event, callback)
        self._bindings.setdefault(name, []).append(callback)
        if self._app._window is not None and not self._closed:
            self._eval_js(f'iskg_bind_window_event("{name}",1,"{self._id}");')
        return callback

    def _render_window_events_js(self) -> str:
        """JS enabling the window events bound before materialisation."""
        return "".join(
            f'iskg_bind_window_event("{name}",1,"{self._id}");\n' for name in self._bindings
        )

    def _handle_window_event(self, event_name: str, event_data: Any) -> str | None:
        """Dispatch a window event to the callbacks bound on this window."""
        _dispatch_window_event(self._bindings, event_name, event_data)
        return None

    # ── geometry / state (live once materialised) ────────────────────

    @property
    def title(self) -> str:
        pw = self._pw_window
        if pw is not None and not self._closed:
            with contextlib.suppress(Exception):
                return str(pw.title)
        return self._title

    @title.setter
    def title(self, value: str) -> None:
        self._title = value
        pw = self._pw_window
        if pw is not None and not self._closed:
            with contextlib.suppress(Exception):
                pw.title = value

    @property
    def x(self) -> int | None:
        pw = self._pw_window
        if pw is not None and not self._closed:
            with contextlib.suppress(Exception):
                return int(pw.x)
        return self._x

    @x.setter
    def x(self, value: int | None) -> None:
        self._x = value
        if value is not None and self._y is not None:
            self._move(value, self._y)

    @property
    def y(self) -> int | None:
        pw = self._pw_window
        if pw is not None and not self._closed:
            with contextlib.suppress(Exception):
                return int(pw.y)
        return self._y

    @y.setter
    def y(self, value: int | None) -> None:
        self._y = value
        if value is not None and self._x is not None:
            self._move(self._x, value)

    @property
    def width(self) -> int:
        pw = self._pw_window
        if pw is not None and not self._closed:
            with contextlib.suppress(Exception):
                return int(pw.width)
        return self._width

    @width.setter
    def width(self, value: int) -> None:
        self._width = value
        self._resize(value, self._height)

    @property
    def height(self) -> int:
        pw = self._pw_window
        if pw is not None and not self._closed:
            with contextlib.suppress(Exception):
                return int(pw.height)
        return self._height

    @height.setter
    def height(self, value: int) -> None:
        self._height = value
        self._resize(self._width, value)

    @property
    def on_top(self) -> bool:
        pw = self._pw_window
        if pw is not None and not self._closed:
            with contextlib.suppress(Exception):
                return bool(pw.on_top)
        return self._on_top

    @on_top.setter
    def on_top(self, value: bool) -> None:
        self._on_top = value
        pw = self._pw_window
        if pw is not None and not self._closed:
            with contextlib.suppress(Exception):
                pw.on_top = value

    @property
    def fullscreen(self) -> bool:
        pw = self._pw_window
        if pw is not None and not self._closed:
            with contextlib.suppress(Exception):
                return bool(pw.fullscreen)
        return self._fullscreen

    @fullscreen.setter
    def fullscreen(self, value: bool) -> None:
        self._fullscreen = value
        pw = self._pw_window
        if pw is not None and not self._closed:
            with contextlib.suppress(Exception):
                pw.fullscreen = value

    @property
    def closed(self) -> bool:
        """True once the native window has been closed (by the user or
        :meth:`close`)."""
        return self._closed

    def _move(self, x: int, y: int) -> None:
        pw = self._pw_window
        if pw is not None and not self._closed:
            with contextlib.suppress(Exception):
                pw.move(x, y)

    def _resize(self, width: int, height: int) -> None:
        pw = self._pw_window
        if pw is not None and not self._closed:
            with contextlib.suppress(Exception):
                pw.resize(width, height)

    # ── lifecycle ────────────────────────────────────────────────────

    def close(self) -> None:
        """Close this window. The application keeps running while any
        other window (including the main one) is still open."""
        if self._closed:
            return
        self._closed = True
        pw = self._pw_window
        if pw is not None:
            with contextlib.suppress(Exception):
                pw.destroy()

    def _mark_closed(self, *_args: Any) -> None:
        """``events.closed`` hook — the user closed the native window."""
        self._closed = True

    def _track_move(self, *_args: Any) -> None:
        pw = self._pw_window
        if pw is not None:
            with contextlib.suppress(Exception):
                self._x = int(pw.x)
                self._y = int(pw.y)

    def _track_resize(self, *_args: Any) -> None:
        pw = self._pw_window
        if pw is not None:
            with contextlib.suppress(Exception):
                self._width = int(pw.width)
                self._height = int(pw.height)

    # ── JS ───────────────────────────────────────────────────────────

    def _eval_js(self, js: str) -> None:
        if self._closed or self._pw_window is None or not self._app._running:
            return
        _eval_js_on(self._pw_window, js, debug=getattr(self._app, "_debug", False))

    def execute_js(self, js: str) -> None:
        """Execute arbitrary JavaScript in this window."""
        self._eval_js(js)


class Application:
    """Main application entry point.

    Creates a native window via pywebview, renders all widgets as HTML/CSS/JS,
    and manages the JS bridge for event handling.

    Usage::

        app = Application("My App", 800, 600)
        label = Label(text="Hello")
        app.add(label)
        app.run()

    Pass ``debug=True`` to log JavaScript errors — and every bridge
    traffic line (Python→JS evals and JS→Python events) — to stderr,
    mirrored in :meth:`trace`::

        app = Application(debug=True)
    """

    # Window-level events accepted by ``bind()`` (plus the tkinter aliases
    # in ``_WINDOW_EVENT_ALIASES``). JS attaches one lazy listener per
    # bound name (see ``iskg_bind_window_event``); "mousemove" is coalesced
    # to one event per animation frame on the JS side.
    _WINDOW_EVENTS = frozenset(
        {
            "resize",
            "focus",
            "blur",
            "mousemove",
            "mousedown",
            "mouseup",
            "click",
            "dblclick",
            "wheel",
            "focusin",
            "focusout",
        }
    )
    _WINDOW_EVENT_ALIASES = {"<Configure>": "resize", "<MouseWheel>": "wheel"}

    def __init__(
        self,
        title: str = "ISKG App",
        width: int = 800,
        height: int = 600,
        scanlines: bool = True,
        vignette: bool = True,
        theme: str = "ifaz",
        debug: bool = False,
        extra_css: str = "",
        stderr_log: str | None = None,
        font_ids: list[str] | None = None,
        icon: str | None = None,
        on_top: bool = False,
        frameless: bool = False,
        easy_drag: bool = True,
        x: int | None = None,
        y: int | None = None,
        min_size: bool = True,
        fullscreen: bool = False,
    ) -> None:
        self._title = title
        self._width = width
        self._height = height
        self._scanlines = scanlines
        self._vignette = vignette
        self._theme_name = theme
        self._style_name = "ifaz"
        self._style_vars: dict[str, str] | None = None
        self._debug = debug
        if debug:
            global _trace_stderr
            _trace_stderr = True
        self._extra_css = extra_css
        self._stderr_log = stderr_log
        self._font_ids = font_ids
        self._icon = icon
        self._on_top = on_top
        # Main-window fullscreen state (app.fullscreen, 0.4.74): creation
        # spec until run(), then the last state requested from Python.
        self._fullscreen = fullscreen
        # Global busy state (app.set_busy, 0.4.74).
        self._busy = False
        self._frameless = frameless
        self._easy_drag = easy_drag
        self._x = 0 if x is None else x
        self._y = 0 if y is None else y
        # Only pass x/y to pywebview when both were given; a lone 0 would
        # pin the window to the screen corner instead of WM auto-placement.
        self._xy_from_user = x is not None and y is not None
        # Window-level minimum so shrinking the OS window never covers the
        # content (frames propagate their content minimum, see
        # Widget._content_min_size). Pass min_size=False to opt out.
        self._min_size_enabled = bool(min_size)
        self._window_min: tuple[int, int] | None = None

        self._root_widgets: list[Widget] = []
        self._running = True
        self._headless = False
        self._close_fired = False
        self._on_close_callbacks: list[Callable] = []
        self._event_handlers: dict[str, list[Callable]] = {}
        self._window: Any = None
        # Secondary native windows created via create_window() (multi-window,
        # 0.4.73). The main window stays self._window; this list only holds
        # the AppWindow handles.
        self._windows: list[AppWindow] = []
        self._deferred_sync: list[tuple[str, AppWindow | None]] = []
        self._pending_js: list[str] = []
        self._sync_lock = threading.Lock()
        self._sync_batch_depth = 0
        self._global_key_bindings: list[dict[str, Any]] = []
        # Window-level event bindings (resize/mousemove/wheel/...): event
        # name -> callbacks. Unlike key shortcuts these ACCUMULATE, since
        # several independent observers of "resize" is the common case.
        self._window_bindings: dict[str, list[Callable]] = {}
        # app.bind_all(): event name -> callbacks fired when ANY widget
        # emits that event (observer semantics: runs after the widget's own
        # handler, payload carries the emitting widget's id).
        self._all_bindings: dict[str, list[Callable]] = {}
        self._timers: dict[str, Any] = {}
        # Single daemon worker that fires after-callbacks. Sharing one
        # thread (instead of one threading.Timer per callback) serialises
        # the callback execution so two timers firing at the same
        # millisecond can never race on _deferred_sync or widget state.
        self._after_queue: queue.PriorityQueue = queue.PriorityQueue()
        # Sentinel object to signal the worker thread to shut down.
        self._after_shutdown_sentinel = object()
        self._after_thread = threading.Thread(
            target=self._after_worker, daemon=True, name="iskg-after"
        )
        self._after_thread.start()
        _HANDLERS["__iskg_global__"] = self._handle_global_event
        _HANDLERS["__iskg_focus__"] = self._handle_focus_event
        _HANDLERS["__iskg_window__"] = self._handle_window_event
        # bind_all() observers live on the app, but on_event() runs on the
        # _JSAPI singleton: point it at this (the newest) application.
        _JSAPI_INSTANCE._app = self
        # Last widget that received keyboard focus (used for Tab traversal).
        self._focused_widget: Widget | None = None
        # Id of the default button activated by ``Enter`` (first wins).
        self._default_button_id: str | None = None
        # Global undo/redo stack shared by widgets that bind to it.
        self._undo_stack: Any = None

    def add(self, widget: Widget, window: AppWindow | None = None) -> Widget:
        """Register a root-level widget with the application.

        Widgets must be added to the app before ``run()`` is called.

        Args:
            widget: root widget to register.
            window: optional :class:`AppWindow` that owns the widget — the
                subtree renders in that native window instead of the main
                one (equivalent to ``window.add(widget)``).
        """
        if window is not None:
            return window.add(widget)
        if widget not in self._root_widgets:
            self._root_widgets.append(widget)
            self._register_root(widget)
        return widget

    def _register_root(self, widget: Widget) -> None:
        """Shared bookkeeping for a newly added root subtree (main or
        secondary window): app pointer, bridge handlers, style cache and
        default-button discovery."""
        widget._app = self
        for _, w in widget._collect_widgets():
            w._app = self
            if isinstance(w, Widget):
                _HANDLERS[w._id] = w._handle_bridge_event
                # Prime the per-widget style cache from the initial
                # HTML so the first _sync() after mount does not
                # re-emit bytes that are already in the DOM.
                w._prime_style_cache()
                if self._default_button_id is None and getattr(w, "_is_default_button", False):
                    self._default_button_id = w._id
        self.emit("widget-created", widget._id)

    def remove(self, widget: Widget) -> None:
        """Unregister a root-level widget and all its children."""
        if widget in self._root_widgets:
            self._root_widgets.remove(widget)
            # Remove handler for this widget and all descendants
            for _, w in widget._collect_widgets():
                if isinstance(w, Widget):
                    _HANDLERS.pop(w._id, None)

    def create_window(
        self,
        *,
        title: str = "ISKG",
        widgets: list[Widget] | None = None,
        **kwargs: Any,
    ) -> AppWindow:
        """Create an additional native window (multi-window, 0.4.73).

        The main window remains the :class:`Application` itself; this opens
        a *secondary* OS window with its own widget subtree, window events
        and geometry::

            inspector = app.create_window(title="Inspector", widgets=[tree])
            inspector.bind("resize", lambda d: print(d["width"]))

        Windows created before :meth:`run` are materialised together with
        the main one (pywebview shows every window created before
        ``start()``). Windows created while running materialise
        immediately — pywebview creates those on the fly only from a
        non-main thread, which is where ISKG callbacks run (``command``,
        ``bind``, ``after``).

        Args:
            title: native window title.
            widgets: root widgets for the window. Pass them here (or add
                them before ``run()``) — adding *after* the window is open
                registers the tree but does not mount it, same as
                :meth:`add`.
            **kwargs: forwarded to :class:`AppWindow` — ``width``,
                ``height``, ``x``, ``y``, ``on_top``, ``fullscreen``,
                ``min_size``, ``resizable``, ``frameless``, ``hidden``,
                ``confirm_close``.

        Returns:
            The new :class:`AppWindow` handle.
        """
        win = AppWindow(self, title=title, **kwargs)
        self._windows.append(win)
        for w in widgets or ():
            win.add(w)
        # _window is None until run()/test_loop() opens the first window;
        # then creation happens immediately (or at run() for early specs).
        if self._window is not None:
            self._materialize_window(win)
        return win

    def _materialize_window(self, win: AppWindow) -> None:
        """Create the pywebview window for *win* (idempotent)."""
        if win._closed or win._pw_window is not None:
            return
        if self._headless:
            win._pw_window = _TestWindow()
            return
        import webview

        kwargs: dict[str, Any] = dict(
            title=win._title,
            html=self._build_window_html(win),
            js_api=_JSAPI_INSTANCE,
            width=win._width,
            height=win._height,
            on_top=win._on_top,
            fullscreen=win._fullscreen,
            resizable=win._resizable,
            frameless=win._frameless,
            hidden=win._hidden,
            confirm_close=win._confirm_close,
        )
        if win._x is not None:
            kwargs["x"] = win._x
        if win._y is not None:
            kwargs["y"] = win._y
        if win._min_size is not None:
            kwargs["min_size"] = win._min_size
        pw = webview.create_window(**kwargs)
        win._pw_window = pw
        # create_window() returns a Window in practice, but its annotation
        # is Window | None — mirror the guards every other _pw_window
        # consumer uses and skip the wiring (pyright, CI).
        if pw is None:
            return
        # Track native state so geometry/title stay accurate after the
        # user moves/resizes/closes the window by hand.
        with contextlib.suppress(Exception):
            pw.events.closed += win._mark_closed
        with contextlib.suppress(Exception):
            pw.events.moved += win._track_move
        with contextlib.suppress(Exception):
            pw.events.resized += win._track_resize

    def on_close(self, callback: Callable) -> None:
        """Register a callback to call when the window is closed."""
        self._on_close_callbacks.append(callback)

    def on(self, event: str, callback: Callable | None = None) -> Callable:
        """Subscribe to a global application event.

        Built-in events:

        * ``"theme-changed"`` — fired with the new theme name after
          :meth:`set_theme`.
        * ``"closing"`` — fired with ``None`` when the window is about to
          close (in addition to :meth:`on_close`).
        * ``"widget-created"`` — fired with the widget id when a widget is
          added to the tree (root widgets registered via :meth:`add`).

        Arbitrary user events are also supported.

        Args:
            event: event name.
            callback: callable invoked as ``callback(*args)`` where args are
                whatever was passed to :meth:`emit`. May be omitted to use
                as a decorator::

                    @app.on("my-event")
                    def handler(value):
                        ...

        Returns:
            The registered callback (handy as a decorator).
        """
        if callback is None:

            def deco(fn: Callable) -> Callable:
                self._event_handlers.setdefault(event, []).append(fn)
                return fn

            return deco
        self._event_handlers.setdefault(event, []).append(callback)
        return callback

    def off(self, event: str, callback: Callable | None = None) -> Application:
        """Unsubscribe one (or all) handler(s) from an event.

        Args:
            event: event name.
            callback: handler to remove; when ``None`` all handlers for the
                event are removed.
        """
        if callback is None:
            self._event_handlers.pop(event, None)
        else:
            handlers = self._event_handlers.get(event, [])
            self._event_handlers[event] = [h for h in handlers if h is not callback]
        return self

    def emit(self, event: str, *args: Any) -> Application:
        """Fire a global application event synchronously.

        Args:
            event: event name.
            *args: payload forwarded to every subscribed handler.
        """
        for handler in list(self._event_handlers.get(event, [])):
            _call_callback_safely(handler, *args)
        return self

    def bind(self, event: str, callback: Callable | None = None) -> Callable:
        """Bind a window-wide (global) keyboard shortcut or window event.

        Two families are accepted:

        * **Key events** (tkinter syntax): ``"<Control-s>"``, ``"<Alt-F4>"``,
          ``"<KeyRelease-a>"``... They fire regardless of which widget has
          focus. ``<KeyPress-*>`` bindings fire on ``keydown``,
          ``<KeyRelease-*>`` ones on ``keyup``; key names are matched with
          the tkinter → DOM alias table (``Return``/``Esc``/``space``/
          ``Prior``...). Shortcuts that use Ctrl/Alt also call
          ``preventDefault()`` so the host webview does not run its own
          action for the same combination. Binding the same shortcut twice
          replaces the previous callback. The callback receives a dict with
          ``key``, ``code``, ``ctrl``, ``alt``, ``shift``.

        * **Window events** (0.4.54): ``resize`` (alias ``<Configure>``),
          ``focus``/``blur`` (the native window gains/loses focus),
          ``mousemove``, ``mousedown``, ``mouseup``, ``click``,
          ``dblclick``, ``wheel`` (alias ``<MouseWheel>``), ``focusin``/
          ``focusout`` (which widget got/lost DOM focus). They fire for
          activity anywhere in the window, even over page chrome.
          Payloads: ``resize`` → ``width``/``height``; mouse events →
          ``x``/``y``/``button`` plus ``widget`` (nearest widget id, ``""``
          over chrome); ``wheel`` adds ``deltaX``/``deltaY``; ``focusin``/
          ``focusout`` carry only ``widget``; ``focus``/``blur`` are empty.
          Unlike key shortcuts these callbacks **accumulate**: every
          callback bound to the same event fires. ``mousemove`` is
          coalesced on the JS side to one event per animation frame, and
          events nobody bound never reach the bridge (listeners attach
          lazily on first enable).

        May be used as a decorator::

            @app.bind("<Control-s>")
            def on_save(data):
                ...

            @app.bind("<Configure>")
            def on_resize(data):
                print(data["width"], data["height"])
        """
        if callback is None:

            def deco(fn: Callable) -> Callable:
                self.bind(event, fn)
                return fn

            return deco
        name = self._normalize_window_event(event)
        if name is not None:
            self._register_window_event(name, callback)
            return callback
        self._register_global_key(event, callback)
        return callback

    @classmethod
    def _normalize_window_event(cls, event: str) -> str | None:
        """Map an event spec to a canonical window event name, or ``None``."""
        name = cls._WINDOW_EVENT_ALIASES.get(event, event)
        return name if name in cls._WINDOW_EVENTS else None

    def _register_window_event(self, name: str, callback: Callable) -> None:
        self._window_bindings.setdefault(name, []).append(callback)
        if self._running and self._window:
            self._eval_js(f'iskg_bind_window_event("{name}",1);')

    def _render_window_events_js(self) -> str:
        """JS enabling the window events bound before ``run()``."""
        return "".join(f'iskg_bind_window_event("{name}",1);\n' for name in self._window_bindings)

    def _handle_window_event(self, event_name: str, event_data: Any) -> str | None:
        """Dispatch a window-level event to every callback bound to it."""
        _dispatch_window_event(self._window_bindings, event_name, event_data)
        return None

    def bind_all(self, event: str, callback: Callable | None = None) -> Callable:
        """Fire ``callback`` when ANY widget emits ``event`` (Tk parity).

        Unlike :meth:`iskg.base.Widget.bind` — which attaches to a single
        widget and replaces the previous callback — this is an
        application-level *observer*: every widget event of that name passes
        through here, including events you never bound individually.
        Callbacks accumulate (several observers can watch the same event)
        and run AFTER the widget's own handler, so widget state is already
        updated when they see it.

        The payload is the widget's event data as a dict with the emitting
        widget's id added under ``"widget"`` (``{"widget": "iw3", ...}``);
        empty payloads become ``{"widget": "iw3"}`` and non-dict payloads
        become ``{"widget": "iw3", "data": ...}``.

        Only events the widgets actually emit reach the callback (same rule
        as ``Widget.bind``): ``"click"``, ``"change"``, ``"input"``,
        ``"keypress"``... Bridge-debounced events (identical payload within
        50 ms) are not delivered twice. Pseudo sources (global shortcuts,
        window events) are excluded — use ``app.bind`` for those.

        May be used as a decorator::

            @app.bind_all("click")
            def log_click(data):
                print(data["widget"], "clicked at", data.get("x"), data.get("y"))
        """
        if callback is None:

            def deco(fn: Callable) -> Callable:
                self.bind_all(event, fn)
                return fn

            return deco
        if Widget._parse_key_event(event) is not None:
            raise ValueError(
                f"{event!r} is a key event; global key shortcuts belong to "
                f"app.bind(). bind_all() taps the events widgets emit."
            )
        if not isinstance(event, str) or not event.strip():
            raise ValueError("bind_all() needs a non-empty event name")
        self._all_bindings.setdefault(event, []).append(callback)
        return callback

    def _dispatch_all_bindings(self, widget_id: str, event_name: str, data: Any) -> None:
        """Run the app-level observers registered via :meth:`bind_all`."""
        cbs = self._all_bindings.get(event_name)
        if not cbs or widget_id.startswith("__iskg_"):
            return
        if isinstance(data, dict):
            payload: dict[str, Any] = dict(data)
            payload["widget"] = widget_id
        elif data is None or data == "":
            payload = {"widget": widget_id}
        else:
            payload = {"widget": widget_id, "data": data}
        for cb in list(cbs):
            cb(payload)

    def _register_global_key(self, event: str, callback: Callable) -> None:
        parsed = Widget._parse_key_event(event)
        if parsed is None:
            raise ValueError(
                f"{event!r} is not a supported event; app.bind accepts key "
                f"events (<Control-s>, <KeyPress-a>, ...) and window events "
                f"({', '.join(sorted(self._WINDOW_EVENTS))}; aliases "
                f"<Configure>/<MouseWheel>). To observe the events widgets "
                f"emit, use app.bind_all()."
            )
        entry = dict(parsed)
        entry["cb"] = callback
        # Same shortcut bound twice replaces the previous callback (the JS
        # side keeps one listener per shortcut, so stacking would fire both).
        self._global_key_bindings[:] = [
            e
            for e in self._global_key_bindings
            if not (
                e["event_type"] == parsed["event_type"]
                and e["key"] == parsed["key"]
                and e["ctrl"] == parsed["ctrl"]
                and e["alt"] == parsed["alt"]
                and e["shift"] == parsed["shift"]
            )
        ]
        self._global_key_bindings.append(entry)
        if self._running and self._window:
            # Shortcuts are app-wide: every open window must listen.
            self._broadcast_js(self._render_one_global_key_js(parsed))

    def _global_key_js(self, parsed: dict[str, Any]) -> str:
        mods = {}
        if parsed["ctrl"]:
            mods["ctrl"] = True
        if parsed["alt"]:
            mods["alt"] = True
        if parsed["shift"]:
            mods["shift"] = True
        mods_json = json.dumps(mods) if mods else "null"
        key_json = json.dumps(parsed["key"]) if parsed["key"] else "null"
        evt = json.dumps(parsed["event_type"])
        # ``null`` id: window-level shortcuts belong to the application, not
        # to a widget, so iskg_cleanup must never drop them.
        return f"iskg_bind_global_key(null,{evt},{key_json},{mods_json});"

    def _render_one_global_key_js(self, parsed: dict[str, Any]) -> str:
        return self._global_key_js(parsed)

    def _render_global_keys_js(self) -> str:
        return "".join(self._global_key_js(e) for e in self._global_key_bindings)

    def _handle_global_event(self, event_name: str, event_data: Any) -> str | None:
        data: Any = event_data or {}
        if isinstance(data, str):
            # the bridge JSON.stringify's the payload and the JS key
            # listeners stringify too, so unwrap the extra layer
            try:
                data = json.loads(data)
            except ValueError:
                return None
            if not isinstance(data, dict):
                return None
        for entry in list(self._global_key_bindings):
            if entry["event_type"] not in ("keypress" if event_name == "key" else "keyrelease",):
                continue
            if entry.get("ctrl") and not data.get("ctrl"):
                continue
            if entry.get("alt") and not data.get("alt"):
                continue
            if entry.get("shift") and not data.get("shift"):
                continue
            if entry.get("key") and entry["key"] not in (
                data.get("key"),
                data.get("code"),
            ):
                continue
            entry["cb"](data)
            return "break"
        return None

    def _collect_all_focusable(self) -> list[Widget]:
        """All focusable widgets across every root, in tree order."""
        result: list[Widget] = []
        for root in self._root_widgets:
            for _, w in root._collect_widgets():
                if isinstance(w, Widget) and w.takefocus and not w._destroyed:
                    result.append(w)
        return result

    def _handle_focus_event(self, event_name: str, event_data: Any) -> str | None:
        """Handle Tab / Shift+Tab focus traversal from the JS bridge."""
        if event_name == "tabnext":
            self.focus_next_widget()
        elif event_name == "tabprev":
            self.focus_prev_widget()
        return None

    def focus_next_widget(self) -> None:
        """Move keyboard focus to the next focusable widget (Tab)."""
        chain = self._collect_all_focusable()
        if not chain:
            return
        cur = self._focused_widget
        if cur is None or cur not in chain:
            nxt = chain[0]
        else:
            idx = chain.index(cur)
            nxt = chain[(idx + 1) % len(chain)]
        nxt.focus()

    def focus_prev_widget(self) -> None:
        """Move keyboard focus to the previous focusable widget (Shift+Tab)."""
        chain = self._collect_all_focusable()
        if not chain:
            return
        cur = self._focused_widget
        if cur is None or cur not in chain:
            nxt = chain[-1]
        else:
            idx = chain.index(cur)
            nxt = chain[(idx - 1) % len(chain)]
        nxt.focus()

    def title(self, text: str | None = None) -> str:
        """Get or set the window title."""
        if text is not None:
            self._title = text
        return self._title

    def on_top(self, value: bool | None = None) -> bool:
        """Get or set the always-on-top flag.

        When the window is running, the setter applies it live (the
        window manager keeps the window above others immediately).
        """
        if value is not None:
            self._on_top = bool(value)
            if self._window is not None:
                self._window.on_top = self._on_top
        return self._on_top

    def geometry(
        self,
        x: int | None = None,
        y: int | None = None,
        w: int | None = None,
        h: int | None = None,
    ) -> tuple[int, int, int, int]:
        """Get or set the window position and size.

        While the window is running, the getter reports the live
        position reported by the window manager.
        """
        if w is not None and h is not None:
            self._width = w
            self._height = h
        if x is not None and y is not None:
            self._x = x
            self._y = y
        if self._window is not None and self._running:
            try:
                self._x = self._window.x
                self._y = self._window.y
                self._width = self._window.width
                self._height = self._window.height
            except AttributeError:
                # Window may not have x/y attributes on some backends
                pass
        return (
            self._x,
            self._y,
            self._width,
            self._height,
        )

    def _track_window_move(self, x: int, y: int) -> None:
        """pywebview ``moved`` event: remember the last window position."""
        self._x = int(x)
        self._y = int(y)

    def _track_window_resize(self, width: int, height: int) -> None:
        """pywebview ``resized`` event: remember the last window size."""
        self._width = int(width)
        self._height = int(height)

    _saved_stderr: int | None = None

    def _check_backend(self) -> None:
        """Ensure the native webview backend is available before opening a window.

        On Linux, pywebview needs GTK3 + WebKit2GTK. If they are missing the
        later ``webview.start()`` fails with a cryptic traceback; this surfaces
        a clear, distro-specific install hint instead.
        """
        import sys

        if sys.platform != "linux":
            return
        try:
            self._import_gi_backend()
        except Exception as exc:  # gi missing or typelib not installed
            raise RuntimeError(self._backend_install_hint()) from exc

    @staticmethod
    def _import_gi_backend() -> None:
        import gi  # type: ignore[import-not-found]

        # Pin GTK3 explicitly. An unversioned ``from gi.repository import Gtk``
        # resolves to the highest installed GTK (4.0 when both are present),
        # which then conflicts with WebKit2GTK (GTK3-only) and raises
        # "Requiring namespace 'Gtk' version '3.0', but '4.0' is already loaded".
        gi.require_version("Gtk", "3.0")
        try:
            gi.require_version("WebKit2", "4.1")
        except ValueError:
            gi.require_version("WebKit2", "4.0")
        from gi.repository import Gtk, WebKit2  # type: ignore[import-not-found]  # noqa: F401

    @staticmethod
    def _backend_install_hint() -> str:
        return (
            "ISKG no pudo cargar el backend de escritorio (GTK3 + WebKit2GTK).\n"
            "Instálalo según tu distribución y vuelve a ejecutar la app:\n"
            "  Arch Linux   : sudo pacman -S gtk3 webkit2gtk-4.1 python-gobject\n"
            "  Debian/Ubuntu: sudo apt install python3-gi gir1.2-webkit2-4.1\n"
            "  Fedora       : sudo dnf install python3-gobject gtk3 webkit2gtk3\n"
        )

    def _resolve_icon(self) -> str | None:
        """Return the window icon path, or ``None`` when it is unusable.

        pywebview's GTK backend calls ``Gtk.Window.set_icon_from_file()``
        while creating the window. A missing/unreadable file raises a
        ``GLib.GError`` inside the GTK ``activate`` callback, the window is
        never created and ``run()`` blocks forever. Validate the path up
        front so a bad icon degrades to "no icon" instead of a hung app.

        If no icon is set by the user, fall back to the ISKG default icon.
        """
        icon = self._icon
        if not icon:
            # Default ISKG icon
            default_icon = os.path.join(os.path.dirname(__file__), "examples", "icon.png")
            if os.path.isfile(default_icon):
                return default_icon
            return None
        if os.path.isfile(icon):
            return icon
        import sys

        print(
            f"ISKG: icon file not found ({icon!r}) — starting without a window icon.",
            file=sys.stderr,
        )
        return None

    def _refresh_window_min(self) -> None:
        """Recompute the OS-window minimum from the root widget tree.

        Root widgets stack vertically inside ``#iskg-root`` (flex column):
        the window width must fit the widest root, the height their sum.
        """
        if not self._min_size_enabled:
            self._window_min = None
            return
        w = 0
        h = 0
        for root in self._root_widgets:
            if root._config_dict.get("hidden"):
                continue
            mw, mh = root._content_min_size()
            w = max(w, mw)
            h += mh
        self._window_min = (w, h) if (w > 0 and h > 0) else None

    @property
    def window_min_size(self) -> tuple[int, int] | None:
        """Last computed OS-window minimum ``(width, height)``, or ``None``
        when disabled (``min_size=False``) or the tree imposes no minimum.
        """
        return self._window_min

    def run(self, extra_js: str = "", *, headless: bool = False) -> TestLoop | None:
        """Open the window and start the application main loop.

        Blocks until the window is closed. Redirects GTK stderr warnings
        to ``stderr_log`` (or ``/dev/null`` when no log path is given) during
        execution. The original descriptor is always restored via ``finally``,
        so application prints and tracebacks are never silently swallowed.

        Args:
            extra_js: additional JavaScript to execute on startup (e.g. tooltip init code).
            headless: if True, run in headless mode without a native window
                     (returns a :class:`TestLoop` for inspection). Default False.
        """
        if headless:
            self._headless = True
            return self.test_loop()

        from ._vendor import try_import

        try_import("webview", "pywebview>=5.0")

        # Re-assert before the GTK/WebKit loop starts; the GTK window is opaque,
        # so if the web-layer composition fails the user would see white. Forcing
        # the disabled paths here guards against late/lazy imports.
        if os.name == "posix":
            os.environ.setdefault("WEBKIT_DISABLE_COMPOSITING_MODE", "1")
            os.environ.setdefault("WEBKIT_DISABLE_DMABUF_RENDERER", "1")

        import webview

        self._check_backend()
        icon = self._resolve_icon()

        self._running = True
        html = self._build_html(extra_js)
        self._refresh_window_min()
        # Only pass min_size when the tree imposes one: the pywebview stub
        # types it as a plain tuple, and None is the "no minimum" default.
        window_kwargs: dict[str, Any] = {}
        if self._window_min is not None:
            window_kwargs["min_size"] = self._window_min
        if self._fullscreen:
            window_kwargs["fullscreen"] = True

        self._window = webview.create_window(
            self._title,
            html=html,
            width=self._width,
            height=self._height,
            js_api=_JSAPI_INSTANCE,
            frameless=self._frameless,
            easy_drag=self._easy_drag,
            on_top=self._on_top,
            x=self._x if self._xy_from_user else None,
            y=self._y if self._xy_from_user else None,
            **window_kwargs,
        )
        _JSAPI_INSTANCE._window = self._window
        with contextlib.suppress(Exception):
            # Keep _x/_y fresh so geometry() reports the real position
            # even after the native window object is gone.
            self._window.events.moved += self._track_window_move
        with contextlib.suppress(Exception):
            self._window.events.resized += self._track_window_resize
        with contextlib.suppress(Exception):
            # JS queued by inject_js() before run() (inspector, tray,
            # toasts) executes once the DOM is ready.
            self._window.events.loaded += self._flush_pending_js

        # Secondary windows registered via create_window() before run():
        # pywebview shows every window created before start() together with
        # the main one.
        for win in self._windows:
            self._materialize_window(win)

        saved = os.dup(2)
        self._saved_stderr = saved
        if self._stderr_log or not self._debug:
            log_path = self._stderr_log or os.devnull
            log_fd = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
            try:
                os.dup2(log_fd, 2)
            finally:
                os.close(log_fd)
        else:
            # debug mode without explicit log: keep stderr visible
            self._saved_stderr = None
            os.close(saved)

        try:
            webview.start(private_mode=False, debug=False, icon=icon)
        except Exception as exc:
            os.dup2(saved, 2)
            self._saved_stderr = None
            os.close(saved)
            print(f"ISKG: webview.start() failed: {exc}", file=__import__("sys").stderr)
            __import__("sys").exit(1)
        finally:
            if self._saved_stderr is not None:
                os.dup2(self._saved_stderr, 2)
                os.close(self._saved_stderr)
                self._saved_stderr = None

        self._running = False
        _JSAPI_INSTANCE._window = None
        self._fire_close_callbacks()
        if self._saved_stderr is not None:
            os.dup2(self._saved_stderr, 2)
            os.close(self._saved_stderr)
            self._saved_stderr = None

    # ── Timers & async ──────────────────────────────────────────────

    def after(self, ms: int, callback: Callable) -> Widget._Timer:
        """Schedule ``callback`` to run after ``ms`` milliseconds.

        All timer callbacks share a single daemon worker thread fed by a
        priority queue, so callbacks from different timers are serialized
        and never run concurrently. This avoids races when two timers
        both call ``_sync()`` and both append to ``_deferred_sync`` at
        the same instant.

        Args:
            ms: delay in milliseconds.
            callback: zero-argument callable.

        Returns:
            A :class:`Widget._Timer` handle — the same type
            :meth:`Widget.after` returns — with ``.cancel()``,
            ``.running`` and ``.id``.
        """
        timer_id = f"t{id(callback)}_{id(self)}_{ms}_{len(self._timers)}"
        handle = Widget._Timer(timer_id, None)
        fire_at = time.monotonic() + ms / 1000
        # (fire_at, counter, callback) — counter breaks ties so equal
        # fire_at values don't compare callbacks against each other.
        counter = self._after_counter = getattr(self, "_after_counter", 0) + 1
        self._after_queue.put((fire_at, counter, timer_id, callback))
        self._timers[timer_id] = handle
        return handle

    def _after_worker(self) -> None:
        """Drain the after-queue: pop the next callback whose delay has
        elapsed, sleep until then, then run it. Serialises every timer
        callback on this single thread."""
        while self._running:
            try:
                item = self._after_queue.get(timeout=0.1)
            except (queue.Empty, OSError):
                continue
            # Check for shutdown sentinel
            if item is self._after_shutdown_sentinel:
                break
            fire_at, _counter, timer_id, callback = item
            now = time.monotonic()
            delay = fire_at - now
            if delay > 0:
                time.sleep(delay)
            handle = self._timers.pop(timer_id, None)
            if handle is None or getattr(handle, "cancelled", False):
                continue
            try:
                callback()
            except Exception as exc:
                if self._debug:
                    import traceback

                    traceback.print_exc()
                else:
                    import sys

                    print(
                        f"[ISKG:after] callback raised: {type(exc).__name__}: {exc}",
                        file=sys.stderr,
                    )

    def after_cancel(self, timer: str | Widget._Timer) -> None:
        """Cancel a timer previously created with :meth:`after`.

        Accepts either the :class:`Widget._Timer` handle returned by
        ``after()`` or its id string (``timer.id``).
        """
        timer_id = timer._id if isinstance(timer, Widget._Timer) else timer
        handle = self._timers.pop(timer_id, None)
        if handle is None:
            if isinstance(timer, Widget._Timer):
                # Not in the registry (already fired): flip its state.
                timer.cancel()
            return
        handle.cancel()

    def run_async(self, coro: Any, then: Callable | None = None) -> Any:
        """Run a coroutine in a background thread with its own event loop.

        Useful for long-running tasks (e.g. network/HTTP calls) without
        blocking the UI. When the coroutine finishes, ``then(result)`` is
        scheduled on the app via :meth:`after` (``result`` is the return value,
        or the raised exception if it failed).

        Args:
            coro: a coroutine (e.g. ``some_async_fn()``).
            then: optional callback ``then(result)`` invoked on completion.

        Returns:
            The background :class:`threading.Thread` (daemon).
        """
        import asyncio
        import threading

        def _worker() -> None:
            _then = then
            loop = asyncio.new_event_loop()
            try:
                result = loop.run_until_complete(coro)
            except Exception as exc:  # noqa: BLE001
                result = exc
            if _then is not None:
                self.after(0, lambda r=result, cb=_then: cb(r))

        th = threading.Thread(target=_worker, daemon=True)
        th.start()
        return th

    def _build_html(self, extra_js: str = "") -> str:
        extra_js = self._render_global_keys_js() + self._render_window_events_js() + extra_js
        return self._render_page(self._root_widgets, extra_js)

    def _build_window_html(self, win: AppWindow, extra_js: str = "") -> str:
        """HTML for a secondary window: its own roots and its own window
        events (global key shortcuts are shared app-wide)."""
        extra_js = self._render_global_keys_js() + win._render_window_events_js() + extra_js
        return self._render_page(win._roots, extra_js)

    def _render_page(self, root_widgets: list[Widget], extra_js: str) -> str:
        # A window materialising while the app is busy starts busy too
        # (the live set_busy() broadcast only reaches open windows).
        if self._busy:
            extra_js += "\niskg_set_busy(true);"
        html = build_html(
            root_widgets,
            IFAZ_CSS,
            extra_js=extra_js,
            extra_css=self._extra_css,
            theme_name=self._theme_name,
            font_ids=self._font_ids,
            default_button_id=self._default_button_id,
        )
        if not self._scanlines:
            html = html.replace('<div id="iskg-scanlines"></div>', "")
        if not self._vignette:
            html = html.replace('<div id="iskg-vignette"></div>', "")
        return html

    def _eval_js(self, js: str, win: AppWindow | None = None) -> None:
        """Run ``js`` in the main window, or in *win* when given.

        Widgets pass their owning :class:`AppWindow` (``Widget._win``) so
        multi-window apps route updates to the right native window; with
        ``win=None`` the behaviour is exactly the single-window one.
        """
        if win is not None:
            win._eval_js(js)
            return
        if self._window and self._running:
            # getattr: test stubs (e.g. dialogs) emulate an Application
            # without the private attr — same tolerance the old inline
            # error handler had.
            _eval_js_on(self._window, js, debug=getattr(self, "_debug", False))

    def _broadcast_js(self, js: str) -> None:
        """Run ``js`` in the main window and every open secondary window.

        App-wide state (theme, global key shortcuts, injected CSS) must
        look the same in every window; per-widget updates route
        individually through ``Widget._win`` instead.
        """
        self._eval_js(js)
        for win in self._windows:
            win._eval_js(js)

    # ── Sync batching (opt-in) ────────────────────────────────────────
    # Multiple rapid `_sync()` calls (e.g. a progress pipeline that ticks at
    # high cadence) each produce an evaluate_js round-trip. Callers can wrap a
    # burst with `with app.sync_batch():` to coalesce all pending JS into a
    # single evaluate_js() at the end of the block. Default behaviour (no
    # batch) stays immediate, so existing widget tests remain synchronous.

    def sync_batch(self) -> SyncBatch:
        """Context manager that batches `_sync` JS until the block exits."""
        return SyncBatch(self)

    def _defer_sync(self, js: str, win: AppWindow | None = None) -> None:
        """Queue widget-sync JS for *win* (None = the main window)."""
        with self._sync_lock:
            self._deferred_sync.append((js, win))
            batch = self._sync_batch_depth > 0
        if not batch:
            self._flush_sync()

    def _flush_sync(self) -> None:
        with self._sync_lock:
            if not self._deferred_sync:
                return
            items = self._deferred_sync
            self._deferred_sync = []
        # evaluate_js is per-window: group the queued statements by target
        # window (first-seen order) so each window gets one coalesced run.
        order: list[AppWindow | None] = []
        by_win: dict[Any, list[str]] = {}
        for js, win in items:
            if win not in by_win:
                order.append(win)
                by_win[win] = [js]
            else:
                by_win[win].append(js)
        # Group JS statements into chunks no larger than MAX_CHUNK_BYTES
        # before forwarding to webview: a single evaluate_js() of many MB
        # of concatenated statements can stall the JS thread and trip a
        # console-level warning. Splitting at statement boundaries keeps
        # each round-trip cheap and matches the per-eval cost of a
        # single statement.
        MAX_CHUNK = 64 * 1024
        for win in order:
            current: list[str] = []
            current_size = 0
            for js in by_win[win]:
                piece_size = len(js) + 1  # +1 for the trailing ";"
                if current and current_size + piece_size > MAX_CHUNK:
                    joined = ";".join(current)
                    if joined:
                        self._eval_js(joined, win=win)
                    current = [js]
                    current_size = piece_size
                else:
                    current.append(js)
                    current_size += piece_size
            if current:
                joined = ";".join(current)
                if joined:
                    self._eval_js(joined, win=win)

    def _begin_sync_batch(self) -> None:
        with self._sync_lock:
            self._sync_batch_depth += 1

    def _end_sync_batch(self) -> None:
        with self._sync_lock:
            self._sync_batch_depth = max(0, self._sync_batch_depth - 1)
            flush = self._sync_batch_depth == 0
        if flush:
            self._flush_sync()

    @property
    def debug(self) -> bool:
        return self._debug

    @debug.setter
    def debug(self, value: bool) -> None:
        global _trace_stderr
        self._debug = bool(value)
        _trace_stderr = self._debug

    # ── Debug: bridge trace ──────────────────────────────────────────

    def trace(self, limit: int | None = None) -> list[dict[str, Any]]:
        """Snapshot of the JS bridge traffic, oldest first.

        Every entry is a dict with at least ``t`` (unix time) and one of
        these ``kind`` values:

        * ``"js-out"`` — Python evaluated JS in the webview (``bytes``,
          ``js`` truncated to ~400 chars).
        * ``"event-in"`` — bridge event arrived from JS (``widget``,
          ``event``, ``data``).
        * ``"event-dropped"`` — a debounced duplicate was discarded.
        * ``"event-unhandled"`` — no handler was registered for the
          widget id (classic "my click does nothing" cause).
        * ``"js-error"`` — ``evaluate_js`` raised (``error``).

        Page-level errors (a ``SyntaxError`` in a widget's init script, a
        runtime ``TypeError``…) arrive as ``event-in`` entries whose
        ``event`` is ``"js-error"``; :meth:`page_errors` returns them as a
        list.

        The buffer holds the last 500 entries and is always recording.

        Args:
            limit: if given, return only the last ``limit`` entries.

        Example::

            app = Application(debug=True)   # also echoes to stderr
            ...
            for e in app.trace(limit=20):
                print(e["kind"], e.get("event") or e.get("bytes"))
        """
        with _trace_lock:
            items = list(_trace)
        if limit is not None:
            items = items[-limit:] if limit > 0 else []
        return items

    def trace_clear(self) -> None:
        """Empty the bridge trace ring buffer."""
        with _trace_lock:
            _trace.clear()

    def page_errors(self) -> list[dict[str, Any]]:
        """JavaScript errors raised inside the page.

        ``BRIDGE_JS`` installs a ``window.onerror`` hook that appends every
        page error to ``window.__iskg_page_errors`` and forwards it to the
        bridge as an ``event-in``/``js-error`` trace entry. A single
        ``SyntaxError`` in one widget's init script aborts the whole
        ``<script>`` block — every widget defined after it silently stops
        working — so these errors are the first thing to check when
        "nothing responds".

        Returns the parsed list (empty when the page is clean)::

            app.page_errors()
            [{'msg': "Uncaught SyntaxError: ...", 'line': 203, 'col': 3}]
        """
        raw = self._js_eval("(window.__iskg_page_errors || [])")
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except json.JSONDecodeError:
                return []
        if not isinstance(raw, list):
            return []
        return [e for e in raw if isinstance(e, dict)]

    # ── Debug: widget tree ───────────────────────────────────────────

    def dump_tree(self) -> list[dict[str, Any]]:
        """Snapshot of every root widget and its subtree.

        Returns a list of nested dicts (see :meth:`Widget.dump`), always
        JSON-serialisable::

            app.dump_tree()
            app.dump_tree_text()   # same data, indented plain text
        """
        return [w.dump() for w in self._root_widgets]

    def dump_tree_text(self) -> str:
        """Plain-text rendering of :meth:`dump_tree`, indented per level."""
        lines: list[str] = []

        def walk(node: dict[str, Any], depth: int) -> None:
            pad = "  " * depth
            line = f"{pad}{node['type']}#{node['id']}"
            if node.get("destroyed"):
                line += " [destroyed]"
            cfg = node.get("config") or {}
            bits = [
                f"{k}={cfg[k]!r}"
                for k in ("text", "value", "checked", "visible")
                if k in cfg and cfg[k] not in (None, "")
            ]
            if bits:
                line += " " + " ".join(bits)
            lines.append(line)
            for child in node.get("children", []):
                walk(child, depth + 1)

        for root in self.dump_tree():
            walk(root, 0)
        return "\n".join(lines)

    def get_widget(self, widget_id: str) -> Widget | None:
        """Look up a widget by its id anywhere in the tree (or ``None``)."""
        for root in self._root_widgets:
            for _, w in root._collect_widgets():
                if w._id == widget_id:
                    return w
        return None

    def _widget_destroyed(self, widget_id: str) -> None:
        _HANDLERS.pop(widget_id, None)

    def winfo_screenwidth(self) -> int:
        """Return the screen width in pixels (requires a running window)."""
        val = self._js_eval("window.screen.width;")
        return int(val) if val is not None else 0

    def winfo_screenheight(self) -> int:
        """Return the screen height in pixels (requires a running window)."""
        val = self._js_eval("window.screen.height;")
        return int(val) if val is not None else 0

    def winfo_screendpi(self) -> int:
        """Return the screen DPI (approximate, requires a running window)."""
        val = self._js_eval("window.devicePixelRatio*96;")
        return int(val) if val is not None else 96

    def set_theme(self, name: str) -> Application:
        """Switch the UI theme at runtime.

        Args:
            name: one of ``"ifaz"``, ``"cold"``, ``"warm"``, ``"night"``, or
                  a custom name previously registered via :meth:`register_theme`.
        """
        from .themes import resolve_theme, theme_js

        resolve_theme(name)
        self._theme_name = name
        self._broadcast_js(theme_js(name))
        self.emit("theme-changed", name)
        return self

    def current_theme(self) -> str:
        """Return the name of the currently active theme."""
        return self._theme_name

    # ── Estilos (geometría) ─────────────────────────────────────────────
    # Un estilo aporta vars CSS `--s-*` (tamaños/padding/radios/bordes/sombra/
    # transición/gap); el tema aporta colores. Se combinan en runtime con el
    # mismo mecanismo que los temas (``iskg_apply_theme`` sobre ``:root``).

    def set_style(self, name: str) -> Application:
        """Switch the UI style (geometry) at runtime.

        Args:
            name: one of ``"ifaz"``, ``"compacto"``, ``"amplio"``,
                  ``"redondeado"``, ``"plano"``, ``"compacto+flat"``, or a
                  custom name previously registered via :meth:`register_style`.
        """
        from .styles import STYLES, resolve_style, style_js

        # Normaliza a un nombre real (fallback a "ifaz" si no está registrado).
        resolved = name if name in STYLES else "ifaz"
        self._style_name = resolved
        self._style_vars = dict(resolve_style(resolved))
        self._broadcast_js(style_js(resolved))
        self.emit("style-changed", resolved)
        return self

    def current_style(self) -> str:
        """Return the name of the currently active style."""
        return self._style_name

    def active_style_vars(self) -> dict[str, str] | None:
        """Vars CSS (``--s-*``) del estilo activo, o ``None``.

        Se usa para propagar el tamaño mínimo de contenido (Fase 4) y para
        cualquier cálculo que dependa de la geometría del estilo.
        """
        if self._style_vars is not None:
            return self._style_vars
        try:
            from .styles import resolve_style

            return resolve_style(self._style_name)
        except Exception:  # pragma: no cover
            return None

    def register_style(self, name: str, vars_: dict[str, str]) -> Application:
        """Register a new style for runtime use.

        Args:
            name: unique style name (e.g. ``"mystyle"``).
            vars_: dict of CSS custom properties with the ``--s-`` prefix,
                   e.g. ``{"--s-btn-height": "24px", "--s-radius-button": "0px"}``.
        """
        from .styles import STYLES

        STYLES[name] = dict(vars_)
        self._broadcast_js(f"iskg_apply_theme({json.dumps({name: vars_})});")
        return self

    @property
    def undo_stack(self) -> Any:
        """Global :class:`UndoStack` shared by widgets bound to it.

        Created lazily on first access so applications that never use
        undo/redo pay no cost. In headless mode, uses deferred execution
        so commands can be inspected without side effects.
        """
        if self._undo_stack is None:
            from .widgets._toolbar import UndoStack

            self._undo_stack = UndoStack(deferred=self._headless)
        return self._undo_stack

    @undo_stack.setter
    def undo_stack(self, stack: Any) -> None:
        self._undo_stack = stack

    def register_theme(self, name: str, overrides: dict[str, str]) -> Application:
        """Register a new theme for runtime use.

        Args:
            name: unique theme name (e.g. ``"mytheme"``).
            overrides: dict of CSS custom properties,
                       e.g. ``{"--bg-primary": "#000", "--text": "#fff"}``.
        """
        from .themes import THEMES

        THEMES[name] = dict(overrides)
        import json

        self._broadcast_js(f"iskg_register_themes({json.dumps({name: overrides})});")
        return self

    # ── busy / fullscreen (0.4.74) ─────────────────────────────────────

    def set_busy(self, busy: bool = True) -> Application:
        """Show or hide the global busy state (wait cursor, pointer off).

        While busy, every open window shows the ``wait`` cursor and
        ignores pointer events (clicks, hover, gestures), so no new work
        can be triggered while the app processes. Keyboard shortcuts keep
        working — busy is not a modal loop. The state is app-wide: it is
        broadcast to every open window, and windows created afterwards
        materialise already busy. It persists until ``set_busy(False)``.

        Args:
            busy: ``True`` to enter the busy state, ``False`` to leave it.

        Returns:
            self, for chaining::

                app.set_busy(True)
                ...  # long operation
                app.set_busy(False)
        """
        busy = bool(busy)
        if busy == self._busy:
            return self
        self._busy = busy
        self._broadcast_js(f"iskg_set_busy({'true' if busy else 'false'});")
        return self

    @property
    def busy(self) -> bool:
        """Current global busy state (see :meth:`set_busy`)."""
        return self._busy

    @property
    def fullscreen(self) -> bool:
        """Whether the main window is fullscreen (get/set).

        Assigning applies immediately while the app runs — pywebview only
        exposes a toggle, so the value tracks the last state requested
        from Python (a native toggle performed outside ISKG is not
        reflected). Before :meth:`run` it is only the creation state.
        """
        return self._fullscreen

    @fullscreen.setter
    def fullscreen(self, value: bool) -> None:
        value = bool(value)
        if value == self._fullscreen:
            return
        self._fullscreen = value
        if self._window is not None:
            with contextlib.suppress(Exception):
                self._window.toggle_fullscreen()

    def execute_js(self, js_code: str) -> Application:
        """Execute arbitrary JavaScript in the webview window.

        Every widget exposes the same escape hatch as a shortcut:
        ``widget.execute_js(js_code)``.
        """
        self._eval_js(js_code)
        return self

    def inject_js(self, js_code: str) -> Application:
        """Inject JavaScript at runtime (queue-safe alias of :meth:`execute_js`).

        Symmetric counterpart of :meth:`inject_css`. Called **before**
        :meth:`run` (the natural place for ``WidgetInspector.enable()``,
        ``SystemTray``, toasts…) the code is queued and executed once the
        DOM reports ``loaded`` — previously these call sites raised
        ``AttributeError: 'Application' object has no attribute
        'inject_js'`` the first time they ran, and an equivalent silent
        drop would have swallowed pre-run injections.
        """
        if self._window and self._running:
            return self.execute_js(js_code)
        with self._sync_lock:
            self._pending_js.append(js_code)
        return self

    def _flush_pending_js(self) -> None:
        """Run JS queued by :meth:`inject_js` before the window was ready."""
        with self._sync_lock:
            items = self._pending_js
            self._pending_js = []
        for js in items:
            self.execute_js(js)

    def inject_css(self, css: str) -> Application:
        """Inject a CSS string at runtime (after the app has started).

        The CSS is appended inside a ``<style id="iskg-user-css">`` tag
        so the user can call this multiple times without losing the
        previous injection. Useful for theme overrides and
        app-specific styling.

        Args:
            css: a raw CSS string (e.g. ``"body { background: #000; }"``).
        """
        escaped = css.replace("</style>", "<\\/style>")
        self._broadcast_js(
            "(function(){"
            "var s=document.getElementById('iskg-user-css');"
            "if(!s){s=document.createElement('style');s.id='iskg-user-css';"
            "document.head.appendChild(s);}"
            "s.textContent+=" + json.dumps(escaped) + ";"
            "})();"
        )
        return self

    def _fire_close_callbacks(self) -> None:
        """Run the registered ``on_close`` callbacks exactly once."""
        if self._close_fired:
            return
        self._close_fired = True
        self.emit("closing")
        for cb in self._on_close_callbacks:
            try:
                cb()
            except Exception as exc:
                import sys

                print(
                    f"[ISKG:close] on_close callback raised: {type(exc).__name__}: {exc}",
                    file=sys.stderr,
                )

    def quit(self) -> None:
        """Close the application window, fire ``on_close`` and exit the main loop.

        The ``on_close`` callbacks run exactly once (idempotent with the
        invocation done in :meth:`run` when the loop ends naturally).
        """
        if self._window:
            with contextlib.suppress(Exception):
                self._width = self._window.width
                self._height = self._window.height
                self._x = self._window.x
                self._y = self._window.y
            with contextlib.suppress(Exception):
                self._window.destroy()
            # Clean up all global JS listeners (breakpoints, gestures, DnD, keys, etc.)
            if self._running:
                self._eval_js("iskg_cleanup_global();")
        # Secondary windows die with the app as well (idempotent: user
        # closes are already flagged by their events.closed hook).
        for win in self._windows:
            win.close()
        self._running = False
        # Wake up the after-worker thread so it can exit cleanly.
        self._after_queue.put(self._after_shutdown_sentinel)
        self._fire_close_callbacks()

    def set_clipboard(self, text: str) -> None:
        """Copy text to the system clipboard (requires pyperclip)."""
        try:
            import importlib

            pyperclip = importlib.import_module("pyperclip")
            pyperclip.copy(text)
        except ImportError:
            pass

    def get_clipboard(self) -> str:
        """Read text from the system clipboard (requires pyperclip)."""
        try:
            import importlib

            pyperclip = importlib.import_module("pyperclip")
            return pyperclip.paste()
        except ImportError:
            return ""

    def file_dialog(
        self,
        dialog_type: str = "open",
        directory: str = "",
        file_types: list[str] | None = None,
        allow_multiple: bool = False,
        title: str = "",
    ) -> Any | None:
        """Open a native OS file dialog.

        Uses GTK directly (same toolkit as pywebview underneath) with
        explicit dialog sizing.

        ``_gtk_file_dialog`` returns ``_GTK_UNAVAILABLE`` when GTK is not
        importable, so a user Cancel (``None``) is not mistaken for a missing
        toolkit and does not trigger a second dialog via pywebview.
        """
        gtk_result = self._gtk_file_dialog(
            dialog_type, directory, file_types, allow_multiple, title
        )
        if gtk_result is not _GTK_UNAVAILABLE:
            return gtk_result
        try:
            import webview as _wv
        except ImportError:
            return None
        if not self._window or not self._running:
            return None
        dt = _wv.FileDialog.OPEN
        if dialog_type == "save":
            dt = _wv.FileDialog.SAVE
        elif dialog_type == "folder":
            dt = _wv.FileDialog.FOLDER
        return self._window.create_file_dialog(
            dt,
            directory,
            allow_multiple,
            file_types=file_types or (),
        )

    def _run_gtk_modal(self, fn: Callable[[], None]) -> None:
        """Run a GTK dialog-owning callback on the main thread.

        pywebview dispatches JS bridge calls (which trigger ``file_dialog``,
        ``color_dialog``, etc.) on a worker thread; GTK widgets must be driven
        from the thread running the GLib main loop, otherwise ``dialog.run()``
        deadlocks or crashes WebKit. Runs inline on the main thread and
        otherwise marshals through ``GLib.idle_add`` + a semaphore, mirroring
        pywebview's own ``create_file_dialog`` implementation.

        If GLib is not importable we **raise** instead of silently running
        the callback on the worker thread — that path used to deadlock
        WebKit, and "GTK silently off-main-thread" is a much worse failure
        mode than a clear exception the caller can handle.
        """
        if threading.current_thread() is threading.main_thread():
            fn()
            return
        try:
            from gi.repository import GLib  # type: ignore[import-untyped]
        except (ImportError, ValueError) as exc:
            raise RuntimeError(
                f"Cannot run GTK modal from a worker thread: {exc}. "
                "Ensure gi.repository.GLib is importable, or invoke the "
                "dialog from the main thread (e.g. via app.after(0, ...))."
            ) from exc
        done = threading.Event()

        def _dispatch() -> bool:
            try:
                fn()
            finally:
                done.set()
            return False

        GLib.idle_add(_dispatch)
        done.wait()

    def _gtk_file_dialog(
        self,
        dialog_type: str,
        directory: str,
        file_types: list[str] | None,
        allow_multiple: bool,
        title: str = "",
    ) -> Any | None:
        try:
            import gi  # type: ignore[import-untyped]

            gi.require_version("Gtk", "3.0")
            from gi.repository import Gtk  # type: ignore[import-untyped]
        except (ImportError, ValueError):
            return _GTK_UNAVAILABLE

        result_holder: list[Any] = []

        def _run() -> None:
            action_map = {
                "open": Gtk.FileChooserAction.OPEN,
                "save": Gtk.FileChooserAction.SAVE,
                "folder": Gtk.FileChooserAction.SELECT_FOLDER,
            }
            action = action_map.get(dialog_type, Gtk.FileChooserAction.OPEN)
            accept = {
                "open": "_Open",
                "save": "_Save",
                "folder": "_Select",
            }.get(dialog_type, "_Open")

            dialog = Gtk.FileChooserDialog(
                title=title or "",
                parent=None,
                action=action,
                buttons=(
                    "_Cancel",
                    Gtk.ResponseType.CANCEL,
                    accept,
                    Gtk.ResponseType.ACCEPT,
                ),
            )
            dialog.set_default_size(700, 500)
            dialog.set_position(Gtk.WindowPosition.CENTER_ALWAYS)

            if directory:
                dialog.set_current_folder(directory)
            if file_types:
                for ft in file_types:
                    filt = Gtk.FileFilter()
                    filt.set_name(ft)
                    filt.add_pattern(ft)
                    dialog.add_filter(filt)
            if allow_multiple:
                dialog.set_select_multiple(True)

            response = dialog.run()
            if response == Gtk.ResponseType.ACCEPT:
                if dialog_type == "folder":
                    result_holder.append(dialog.get_filename())
                elif allow_multiple:
                    result_holder.append(list(dialog.get_filenames()))
                else:
                    result_holder.append(dialog.get_filename())

            dialog.destroy()

        self._run_gtk_modal(_run)
        return result_holder[0] if result_holder else None

    def alert(self, message: str) -> None:
        """Show a browser-style alert dialog."""
        self._eval_js(f"alert({json.dumps(message)})")

    def confirm(self, message: str) -> bool:
        """Show a browser-style confirm dialog. Returns True if OK was clicked."""
        return bool(self._js_eval(f"confirm({json.dumps(message)})"))

    def _js_eval(self, js: str) -> Any | None:
        """Evaluate JS and return the result, or None on error."""
        if self._window and self._running:
            try:
                return self._window.evaluate_js(js)
            except Exception:
                pass
        return None

    def color_dialog(
        self,
        title: str = "Choose Color",
        initial_color: str = "#000000",
    ) -> str | None:
        """Open a color picker dialog.

        Uses GTK on Linux, falls back to a browser ``<input type="color">``
        on Windows/macOS.

        Returns a hex string (e.g. ``"#ff8800"``) or ``None``.
        """
        try:
            import gi  # type: ignore[import-untyped]

            gi.require_version("Gtk", "3.0")
            from gi.repository import Gdk, Gtk  # type: ignore[import-untyped]
        except (ImportError, ValueError):
            js = (
                f"(function(){{"
                f"var i=document.createElement('input');i.type='color';"
                f"i.value={json.dumps(initial_color)};"
                f"i.style.position='fixed';i.style.left='-9999px';"
                f"document.body.appendChild(i);"
                f"var p=new Promise(function(r){{"
                f"i.addEventListener('change',function(){{r(i.value);document.body.removeChild(i);}});"
                f"i.addEventListener('blur',function(){{setTimeout(function(){{"
                f"if(document.body.contains(i)){{r(null);document.body.removeChild(i);}}"
                f"}},300);}});"
                f"}});i.click();return p;"
                f"}})()"
            )
            picked = self._js_eval(js)
            return picked if picked else None

        rgba = Gdk.RGBA()
        rgba.parse(initial_color)
        dialog = Gtk.ColorChooserDialog(title=title, parent=None)
        dialog.set_rgba(rgba)
        dialog.set_use_alpha(False)

        result: list[str] = []

        def _run() -> None:
            if dialog.run() == Gtk.ResponseType.OK:
                c = dialog.get_rgba()
                result.append(
                    f"#{int(c.red * 255):02x}{int(c.green * 255):02x}{int(c.blue * 255):02x}"
                )
            dialog.destroy()

        self._run_gtk_modal(_run)
        return result[0] if result else None

    def font_dialog(
        self,
        title: str = "Choose Font",
        initial_font: str = "",
    ) -> dict[str, Any] | None:
        """Open a font picker dialog.

        Uses GTK on Linux, falls back to a browser prompt on Windows/macOS.

        Returns a dict with keys ``family``, ``size``, ``weight``, ``style``,
        or ``None``.
        """
        try:
            import gi  # type: ignore[import-untyped]

            gi.require_version("Gtk", "3.0")
            from gi.repository import Gtk  # type: ignore[import-untyped]
        except (ImportError, ValueError):
            js = (
                f"(function(){{"
                f"var r=prompt({json.dumps(title)},{json.dumps(initial_font)});"
                f"if(!r)return null;"
                f"var parts=r.trim().split(/(\\d+)/);"
                f"var family=parts[0].trim()||'Sans';"
                f"var size=parseInt(parts[1],10)||12;"
                f"return JSON.stringify({{family:family,size:size,weight:'normal',style:'normal',_full_name:r}});"
                f"}})()"
            )
            raw = self._js_eval(js)
            if raw:
                return json.loads(raw)
            return None

        dialog = Gtk.FontChooserDialog(title=title, parent=None)
        if initial_font:
            dialog.set_font_name(initial_font)

        result: list[dict[str, Any]] = []

        def _run() -> None:
            if dialog.run() == Gtk.ResponseType.OK:
                font_name = dialog.get_font_name()
                parts = font_name.split()
                family = parts[0] if parts else "Sans"
                size = 12
                weight = "normal"
                style = "normal"
                if len(parts) > 1:
                    with contextlib.suppress(ValueError):
                        size = int(parts[-1])
                result.append(
                    {
                        "family": family,
                        "size": size,
                        "weight": weight,
                        "style": style,
                        "_full_name": font_name,
                    }
                )
            dialog.destroy()

        self._run_gtk_modal(_run)
        return result[0] if result else None

    def test_loop(self) -> TestLoop:
        """Build the widget tree without a native window (headless).

        Returns a :class:`TestLoop` recorder that captures the JS emitted by
        ``_sync()``/``_eval_js()`` instead of calling pywebview, so widgets can
        be exercised in CI/without a display (no GTK/WebKit involved).

        Example::

            app = Application("t")
            label = Label(text="hi")
            app.add(label)
            loop = app.test_loop()
            assert "hi" in loop.html
            label.text = "bye"
            assert "bye" in "".join(loop.js_calls)
            loop.stop()
        """
        self._running = True
        self._headless = True
        self._window = _TestWindow()
        # Secondary windows get their own recorder so tests can assert on
        # the JS each window received (win._pw_window.js_calls).
        for win in self._windows:
            self._materialize_window(win)
        self._refresh_window_min()
        self._flush_pending_js()
        return TestLoop(self)


class _TestWindow:
    """Minimal pywebview-compatible window that records ``evaluate_js`` calls."""

    def __init__(self) -> None:
        self.js_calls: list[str] = []
        self.fullscreen_toggles: int = 0

    def evaluate_js(self, js: str) -> None:
        self.js_calls.append(js)

    def toggle_fullscreen(self) -> None:
        self.fullscreen_toggles += 1

    def destroy(self) -> None:
        pass


class TestLoop:
    """Headless controller returned by :meth:`Application.test_loop`.

    Exposes the rendered HTML, the JS emitted so far, and helpers to push
    bridge events into the widget tree (same path pywebview would use).
    """

    __test__ = False

    def __init__(self, app: Application) -> None:
        self._app = app
        self._html = app._build_html()

    @property
    def html(self) -> str:
        """The full HTML document built for the current widget tree."""
        return self._html

    @property
    def js_calls(self) -> list[str]:
        """Every ``evaluate_js`` string sent to the (fake) window."""
        window = self._app._window
        return list(window.js_calls) if isinstance(window, _TestWindow) else []

    def fire(self, widget_id: str, event_name: str, data: Any = None) -> None:
        """Deliver a bridge event as if it came from JS."""
        payload = json.dumps(data) if data is not None else None
        _JSAPI_INSTANCE.on_event(widget_id, event_name, payload)

    def refresh(self) -> None:
        """Rebuild the HTML from the current widget tree.

        Useful after adding/removing widgets in headless mode.
        """
        self._html = self._app._build_html()
        # Clear JS calls since we have a fresh build
        if isinstance(self._app._window, _TestWindow):
            self._app._window.js_calls.clear()
        # Re-prime style cache for all widgets so subsequent _sync() calls
        # don't re-emit bytes already in the new DOM
        for root in self._app._root_widgets:
            for _, w in root._collect_widgets():
                if isinstance(w, Widget):
                    w._prime_style_cache()

    def stop(self) -> None:
        """Tear down the loop: stop the app and fire ``on_close`` callbacks."""
        self._app._running = False
        self._app._window = None
        # Wake up the after-worker thread so it can exit cleanly.
        self._app._after_queue.put(self._app._after_shutdown_sentinel)
        self._app._fire_close_callbacks()


Window = Application
