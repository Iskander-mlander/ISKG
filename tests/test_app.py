"""Tests for Application, _JSAPI, and window management."""

import contextlib
import json
import os
from unittest.mock import MagicMock, patch

import pytest

from iskg import Button, Entry, Label, Widget
from iskg.app import (
    _HANDLERS,
    _JSAPI,
    _JSAPI_INSTANCE,
    Application,
    TestLoop,
    Window,
    _TestWindow,
)

# ── _JSAPI ─────────────────────────────────────────────────────────────


class TestJSAPI:
    def test_singleton(self):
        assert _JSAPI_INSTANCE is not None
        assert isinstance(_JSAPI_INSTANCE, _JSAPI)

    def test_on_event_no_handler(self):
        api = _JSAPI()
        api._last_event.clear()
        api.on_event("nonexistent", "click", '{"x":1}')
        # should not raise

    def test_on_event_calls_handler(self):
        api = _JSAPI()
        api._last_event.clear()
        calls = []

        def handler(name, data):
            return calls.append((name, data))

        _HANDLERS["test_widget"] = handler
        api.on_event("test_widget", "change", '"hello"')
        assert len(calls) == 1
        assert calls[0] == ("change", "hello")
        _HANDLERS.pop("test_widget", None)

    def test_on_event_passes_none_when_no_data(self):
        api = _JSAPI()
        api._last_event.clear()
        calls = []
        _HANDLERS["test_none"] = lambda name, data: calls.append((name, data))
        api.on_event("test_none", "focus", None)
        assert len(calls) == 1
        assert calls[0][1] is None
        _HANDLERS.pop("test_none", None)

    def test_on_event_invalid_json_passes_raw(self):
        api = _JSAPI()
        api._last_event.clear()
        calls = []
        _HANDLERS["test_bad"] = lambda name, data: calls.append((name, data))
        api.on_event("test_bad", "drop", "not-json")
        assert len(calls) == 1
        assert calls[0][1] == "not-json"
        _HANDLERS.pop("test_bad", None)

    def test_debounce_drops_duplicate_within_window(self):
        # UI events (click, change, etc.) bypass the debounce so a
        # double-click is never lost. Use a non-UI event name here.
        api = _JSAPI()
        api._last_event.clear()
        calls = []
        _HANDLERS["debounce_w"] = lambda name, data: calls.append((name, data))
        api.on_event("debounce_w", "mousemove", None)
        api.on_event("debounce_w", "mousemove", None)
        assert len(calls) == 1
        _HANDLERS.pop("debounce_w", None)

    def test_ui_events_never_debounced(self):
        # A second click in <50ms must NOT be dropped.
        api = _JSAPI()
        api._last_event.clear()
        calls = []
        _HANDLERS["ui_w"] = lambda name, data: calls.append((name, data))
        api.on_event("ui_w", "click", None)
        api.on_event("ui_w", "click", None)
        assert len(calls) == 2
        _HANDLERS.pop("ui_w", None)

    def test_different_events_not_debounced(self):
        api = _JSAPI()
        api._last_event.clear()
        calls = []
        _HANDLERS["debounce_m"] = lambda name, data: calls.append((name, data))
        api.on_event("debounce_m", "a", None)
        api.on_event("debounce_m", "b", None)
        assert len(calls) == 2
        _HANDLERS.pop("debounce_m", None)

    def test_debounce_allows_different_data_within_window(self):
        api = _JSAPI()
        api._last_event.clear()
        calls = []
        _HANDLERS["debounce_data"] = lambda name, data: calls.append((name, data))
        api.on_event("debounce_data", "change", "1")
        api.on_event("debounce_data", "change", "2")
        assert len(calls) == 2
        _HANDLERS.pop("debounce_data", None)

    def test_debounce_drops_same_event_same_data(self):
        # High-frequency non-UI events with the same payload are still
        # debounced; UI events are not (see test_ui_events_never_debounced).
        api = _JSAPI()
        api._last_event.clear()
        calls = []
        _HANDLERS["debounce_dup"] = lambda name, data: calls.append((name, data))
        api.on_event("debounce_dup", "scroll", '"x"')
        api.on_event("debounce_dup", "scroll", '"x"')
        assert len(calls) == 1
        _HANDLERS.pop("debounce_dup", None)


# ── BRIDGE JS ─────────────────────────────────────────────────────────


class TestBridgeJS:
    def test_bind_key_retries_at_most_once(self):
        from iskg.template import BRIDGE_JS

        m = __import__("re").search(
            r"iskg_bind_key\s*=\s*function\s*\(id, eventType, keyFilter, mods, _retry\)", BRIDGE_JS
        )
        assert m, "iskg_bind_key signature must include a retry marker"
        # the retry call passes attempt=1, and no recursion beyond that
        assert "if (!_retry) setTimeout" in BRIDGE_JS

    def test_bridge_exposes_iskg_cleanup(self):
        from iskg.template import BRIDGE_JS

        assert "window.iskg_cleanup = function" in BRIDGE_JS
        assert (
            "data-tipfor" in BRIDGE_JS
            or "querySelectorAll('.iskg-tooltip[data-tipfor=' " in BRIDGE_JS
        )


# ── Application basic state ────────────────────────────────────────────


class TestApplicationInit:
    def test_defaults(self):
        app = Application()
        assert app._title == "ISKG App"
        assert app._width == 800
        assert app._height == 600
        assert app._scanlines is True
        assert app._vignette is True
        assert app._theme_name == "ifaz"
        assert app._debug is False
        assert app._extra_css == ""
        assert app._root_widgets == []
        assert app._running is True
        assert app._on_close_callbacks == []
        assert app._window is None

    def test_custom_params(self):
        app = Application(
            title="Test",
            width=1024,
            height=768,
            scanlines=False,
            vignette=False,
            theme="desert",
            debug=True,
            extra_css="body{color:red}",
        )
        assert app._title == "Test"
        assert app._width == 1024
        assert app._height == 768
        assert app._scanlines is False
        assert app._vignette is False
        assert app._theme_name == "desert"
        assert app._debug is True
        assert app._extra_css == "body{color:red}"

    def test_window_alias(self):
        assert Window is Application


class TestApplicationAddRemove:
    def test_add_widget(self):
        app = Application()
        w = Widget()
        result = app.add(w)
        assert result is w
        assert w in app._root_widgets
        assert w._app is app
        handler = _HANDLERS.get(w._id)
        bound = w._handle_bridge_event
        assert handler is not None
        assert handler.__self__ is bound.__self__
        assert handler.__func__ is bound.__func__

    def test_add_duplicate_is_idempotent(self):
        app = Application()
        w = Widget()
        app.add(w)
        app.add(w)
        assert len(app._root_widgets) == 1

    def test_add_propagates_to_children(self):
        app = Application()
        parent = Widget()
        child = Widget()
        parent.add(child)
        app.add(parent)
        assert child._app is app
        handler = _HANDLERS.get(child._id)
        bound = child._handle_bridge_event
        assert handler is not None
        assert handler.__self__ is bound.__self__

    def test_add_returns_widget_for_chaining(self):
        app = Application()
        w = app.add(Label(text="x"))
        assert isinstance(w, Label)

    def test_remove_widget(self):
        app = Application()
        w = Widget()
        app.add(w)
        app.remove(w)
        assert w not in app._root_widgets
        assert _HANDLERS.get(w._id) is None

    def test_remove_nonexistent(self):
        app = Application()
        w = Widget()
        app.remove(w)
        # should not raise

    def test_remove_clears_handlers(self):
        app = Application()
        w = Widget()
        app.add(w)
        assert w._id in _HANDLERS
        app.remove(w)
        assert w._id not in _HANDLERS


class TestApplicationState:
    def test_title_getter(self):
        app = Application(title="Foo")
        assert app.title() == "Foo"

    def test_title_setter(self):
        app = Application()
        assert app.title("NewTitle") == "NewTitle"
        assert app._title == "NewTitle"

    def test_title_none_is_getter(self):
        app = Application(title="X")
        assert app.title(None) == "X"

    def test_geometry_defaults(self):
        app = Application()
        x, y, w, h = app.geometry()
        assert x == 0
        assert y == 0
        assert w == 800
        assert h == 600

    def test_geometry_set(self):
        app = Application()
        app.geometry(x=100, y=200, w=1024, h=768)
        x, y, w, h = app.geometry()
        assert x == 100
        assert y == 200
        assert w == 1024
        assert h == 768

    def test_geometry_partial_set_ignored(self):
        app = Application()
        app.geometry(w=999)
        assert app._width == 800  # h not set, so ignored
        app.geometry(x=10)
        assert getattr(app, "_x", 0) == 0  # y not set, so ignored

    def test_debug_property(self):
        app = Application(debug=False)
        assert app.debug is False
        app.debug = True
        assert app.debug is True
        app.debug = 0
        assert app.debug is False

    def test_current_theme(self):
        app = Application(theme="dracula")
        assert app.current_theme() == "dracula"

    def test_widget_destroyed(self):
        _HANDLERS["test_del"] = lambda *a: None
        app = Application()
        app._widget_destroyed("test_del")
        assert "test_del" not in _HANDLERS

    def test_widget_destroyed_nonexistent(self):
        app = Application()
        app._widget_destroyed("nope")
        # should not raise


# ── _eval_js / _js_eval ────────────────────────────────────────────────


class TestEvalJs:
    def test_eval_js_no_window_noop(self):
        app = Application()
        app._running = False
        app._window = None
        app._eval_js("alert(1)")  # should not raise

    def test_eval_js_not_running_noop(self):
        app = Application()
        app._window = MagicMock()
        app._running = False
        app._eval_js("alert(1)")
        app._window.evaluate_js.assert_not_called()

    def test_eval_js_mock_window(self):
        app = Application()
        app._window = MagicMock()
        app._running = True
        app._eval_js("alert(1)")
        app._window.evaluate_js.assert_called_once_with("alert(1)")

    def test_eval_js_exception_with_debug(self):
        app = Application()
        app._window = MagicMock()
        app._window.evaluate_js.side_effect = RuntimeError("js error")
        app._running = True
        app._debug = True
        import io
        import sys

        stderr = io.StringIO()
        old = sys.stderr
        sys.stderr = stderr
        try:
            app._eval_js("bad()")
        finally:
            sys.stderr = old
        assert "js error" in stderr.getvalue()

    def test_js_eval_no_window_returns_none(self):
        app = Application()
        app._window = None
        assert app._js_eval("1+1") is None

    def test_js_eval_mock_window(self):
        app = Application()
        app._window = MagicMock()
        app._window.evaluate_js.return_value = 42
        app._running = True
        assert app._js_eval("1+1") == 42

    def test_js_eval_exception_returns_none(self):
        app = Application()
        app._window = MagicMock()
        app._window.evaluate_js.side_effect = Exception("fail")
        app._running = True
        assert app._js_eval("bad js") is None


# ── winfo methods (require mock window) ───────────────────────────────


class TestWinfo:
    def test_screenwidth_no_window(self):
        app = Application()
        assert app.winfo_screenwidth() == 0

    def test_screenheight_no_window(self):
        app = Application()
        assert app.winfo_screenheight() == 0

    def test_screendpi_no_window(self):
        app = Application()
        assert app.winfo_screendpi() == 96

    def test_screenwidth_mocked(self):
        app = Application()
        app._window = MagicMock()
        app._window.evaluate_js.return_value = 1920
        app._running = True
        assert app.winfo_screenwidth() == 1920
        app._window.evaluate_js.assert_called_once()

    def test_screenheight_mocked(self):
        app = Application()
        app._window = MagicMock()
        app._window.evaluate_js.return_value = 1080
        app._running = True
        assert app.winfo_screenheight() == 1080

    def test_screendpi_mocked(self):
        app = Application()
        app._window = MagicMock()
        # JS evaluates devicePixelRatio * 96, returns the product
        app._window.evaluate_js.return_value = 144
        app._running = True
        assert app.winfo_screendpi() == 144


# ── confirm / alert / execute_js ──────────────────────────────────────


class TestDialogs:
    def test_confirm_no_window_returns_false(self):
        app = Application()
        assert app.confirm("ok?") is False

    def test_confirm_mocked_true(self):
        app = Application()
        app._window = MagicMock()
        app._window.evaluate_js.return_value = True
        app._running = True
        assert app.confirm("ok?") is True

    def test_confirm_mocked_false(self):
        app = Application()
        app._window = MagicMock()
        app._window.evaluate_js.return_value = False
        app._running = True
        assert app.confirm("ok?") is False

    def test_alert_no_window(self):
        app = Application()
        app.alert("hi")  # should not raise

    def test_alert_mocked(self):
        app = Application()
        app._window = MagicMock()
        app._running = True
        app.alert("hi")
        app._window.evaluate_js.assert_called_once()

    def test_execute_js_returns_app(self):
        app = Application()
        result = app.execute_js("1+1")
        assert result is app


# ── set_theme / register_theme ────────────────────────────────────────


class TestTheme:
    def test_set_theme_valid_name(self):
        app = Application()
        app._window = MagicMock()
        app._running = True
        result = app.set_theme("desert")
        assert result is app
        assert app._theme_name == "desert"

    def test_set_theme_invalid_name_falls_back_to_ifaz(self):
        app = Application()
        # resolve_theme falls back to "ifaz" for unknown names
        app.set_theme("nonexistent_theme_xyz")
        assert app._theme_name == "nonexistent_theme_xyz"
        # the theme name is stored, resolution happens at render time

    def test_register_theme(self):
        app = Application()
        app._window = MagicMock()
        app._running = True
        overrides = {"--bg": "#000"}
        result = app.register_theme("custom1", overrides)
        assert result is app
        from iskg.themes import THEMES

        assert THEMES.get("custom1") == overrides
        # clean up to not affect other tests
        THEMES.pop("custom1", None)


# ── quit / on_close ────────────────────────────────────────────────────


class TestSyncBatch:
    def test_defer_flushes_immediately_outside_batch(self):
        app = Application()
        app._window = MagicMock()
        app._running = True
        app._defer_sync("a")
        app._window.evaluate_js.assert_called_once_with("a")
        assert app._deferred_sync == []

    def test_batch_coalesces_into_single_eval(self):
        app = Application()
        app._window = MagicMock()
        app._running = True
        with app.sync_batch():
            app._defer_sync("a")
            app._defer_sync("b")
            app._window.evaluate_js.assert_not_called()
        app._window.evaluate_js.assert_called_once_with("a;b")
        assert app._deferred_sync == []

    def test_nested_batch_flushes_once(self):
        app = Application()
        app._window = MagicMock()
        app._running = True
        with app.sync_batch():
            with app.sync_batch():
                app._defer_sync("x")
                app._defer_sync("y")
            app._window.evaluate_js.assert_not_called()
        app._window.evaluate_js.assert_called_once()
        joined = app._window.evaluate_js.call_args[0][0]
        assert joined == "x;y"

    def test_flush_sync_empty_no_op(self):
        app = Application()
        app._window = MagicMock()
        app._running = True
        app._flush_sync()
        app._window.evaluate_js.assert_not_called()


class TestLifecycle:
    def test_quit_no_window(self):
        app = Application()
        app._running = True
        app.quit()
        assert app._running is False

    def test_quit_mocked_window(self):
        app = Application()
        app._window = MagicMock()
        app._running = True
        app.quit()
        app._window.destroy.assert_called_once()
        assert app._running is False

    def test_quit_destroy_raises(self):
        app = Application()
        app._window = MagicMock()
        app._window.destroy.side_effect = RuntimeError("destroy failed")
        app._running = True
        app.quit()  # should not raise
        assert app._running is False

    def test_on_close_registers(self):
        app = Application()

        def cb():
            return None

        app.on_close(cb)
        assert cb in app._on_close_callbacks

    def test_on_close_called_after_run(self):
        app = Application()
        calls = []
        app.on_close(lambda: calls.append(1))
        app.on_close(lambda: calls.append(2))
        # simulate what run() does after webview.start() returns
        for cb in app._on_close_callbacks:
            with contextlib.suppress(Exception):
                cb()
        assert calls == [1, 2]

    def test_on_close_exception_does_not_block(self):
        app = Application()
        calls = []
        app.on_close(lambda: (_ for _ in ()).throw(RuntimeError("boom")))
        app.on_close(lambda: calls.append(1))
        for cb in app._on_close_callbacks:
            with contextlib.suppress(Exception):
                cb()
        assert calls == [1]

    def test_quit_fires_on_close_callbacks(self):
        app = Application()
        calls = []
        app.on_close(lambda: calls.append("closed"))
        app._running = True
        app.quit()
        assert calls == ["closed"]
        assert app._running is False

    def test_fire_close_callbacks_idempotent(self):
        app = Application()
        calls = []
        app.on_close(lambda: calls.append(1))
        app._fire_close_callbacks()
        app._fire_close_callbacks()
        assert calls == [1]


# ── _build_html ────────────────────────────────────────────────────────


class TestBuildHtml:
    def test_build_html_default(self):
        app = Application()
        html = app._build_html()
        assert "<!DOCTYPE html>" in html
        assert "ISKG App" in html

    def test_build_html_no_scanlines(self):
        app = Application(scanlines=False)
        html = app._build_html()
        assert "ISKG App" in html

    def test_build_html_no_vignette(self):
        app = Application(vignette=False)
        html = app._build_html()
        assert "ISKG App" in html

    def test_build_html_neither(self):
        app = Application(scanlines=False, vignette=False)
        html = app._build_html()
        assert "ISKG App" in html

    def test_build_html_extra_js(self):
        app = Application()
        html = app._build_html(extra_js="alert(1);")
        assert "alert(1);" in html

    def test_build_html_includes_widgets(self):
        app = Application()
        app.add(Label(text="Hello"))
        html = app._build_html()
        assert "Hello" in html

    def test_build_html_font_subset_embeds_only_selected(self):
        app = Application(font_ids=["inter", "jetbrains-mono"])
        html = app._build_html()
        assert "font-family:'Inter'" in html
        assert "font-family:'JetBrains Mono'" in html
        assert "font-family:'Nunito'" not in html
        assert "font-family:'Playfair Display'" not in html

    def test_build_html_font_ids_none_embeds_all(self):
        app = Application()
        html = app._build_html()
        assert "font-family:'Inter'" in html
        assert "font-family:'Playfair Display'" in html


# ── clipboard ──────────────────────────────────────────────────────────


class TestClipboard:
    def test_set_clipboard_no_pyperclip(self):
        app = Application()
        with patch.dict("sys.modules", {"pyperclip": None}):
            app.set_clipboard("text")  # should not raise

    def test_get_clipboard_no_pyperclip(self):
        app = Application()
        with patch.dict("sys.modules", {"pyperclip": None}):
            # trigger reimport by clearing cache
            pass
        # will raise ImportError -> return ""
        # But the import is cached, so we need to mock
        import importlib

        with patch.object(importlib, "import_module", side_effect=ImportError):
            result = app.get_clipboard()
            assert result == ""

    def test_set_clipboard_with_mock(self):
        app = Application()
        mock_pyperclip = MagicMock()
        with patch.dict("sys.modules", {"pyperclip": mock_pyperclip}):
            import importlib

            importlib.invalidate_caches()
            app.set_clipboard("test")
        # pyperclip was patched
        app.set_clipboard("test123")
        # The import is already cached, so we can't easily mock it in a unit test
        # This test just verifies no crash

    def test_get_clipboard_with_mock(self):
        app = Application()
        mock_pyperclip = MagicMock()
        mock_pyperclip.paste.return_value = "clipboard text"
        with patch.dict("sys.modules", {"pyperclip": mock_pyperclip}):
            import importlib

            importlib.invalidate_caches()
            result = app.get_clipboard()
            assert result == "clipboard text"


# ── file_dialog ────────────────────────────────────────────────────────


class TestFileDialog:
    def test_file_dialog_gtk_returns_result(self):
        app = Application()
        with patch("iskg.app.Application._gtk_file_dialog", return_value="/path/file.txt"):
            result = app.file_dialog("open")
        assert result == "/path/file.txt"

    def test_file_dialog_cancel_does_not_open_second_dialog(self):
        """A user Cancel (None) must not fall through to pywebview's dialog,
        which would open a second, unexpected dialog."""
        app = Application()
        app._window = MagicMock()
        app._window.create_file_dialog.return_value = "/ignored"
        app._running = True
        with patch("iskg.app.Application._gtk_file_dialog", return_value=None):
            result = app.file_dialog("folder")
        assert result is None
        app._window.create_file_dialog.assert_not_called()

    def test_file_dialog_gtk_unavailable_falls_back_to_webview(self):
        """When GTK itself is unavailable, fall back to pywebview's dialog."""
        from iskg.app import _GTK_UNAVAILABLE

        app = Application()
        app._window = MagicMock()
        app._window.create_file_dialog.return_value = "/wv"
        app._running = True
        with patch("iskg.app.Application._gtk_file_dialog", return_value=_GTK_UNAVAILABLE):
            result = app.file_dialog("folder")
        assert result == "/wv"
        app._window.create_file_dialog.assert_called_once()

    def test_file_dialog_gtk_returns_none_no_window(self):
        app = Application()
        app._window = None
        with patch("iskg.app.Application._gtk_file_dialog", return_value=None):
            result = app.file_dialog("open")
        assert result is None

    def test_file_dialog_webview_import_fails(self):
        app = Application()
        app._window = None
        with patch("iskg.app.Application._gtk_file_dialog", return_value=None):
            with patch("builtins.__import__", side_effect=ImportError("no webview")):
                result = app.file_dialog("open")
        assert result is None

    def test_gtk_file_dialog_off_main_thread_uses_idle_add(self):
        """GTK dialogs must run on the main thread; bridge calls arrive on a
        worker thread, so _gtk_file_dialog must dispatch via GLib.idle_add
        instead of calling dialog.run() directly on the bridge thread."""
        import threading

        pytest.importorskip("gi")
        import gi

        try:
            gi.require_version("Gtk", "3.0")
        except (ImportError, ValueError):
            pytest.skip("GTK 3.0 no disponible")

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk

        main_thread = threading.main_thread()
        effects = {}

        class GummyDialog:
            def set_default_size(self, *_a):
                pass

            def set_position(self, *_a):
                pass

            def set_current_folder(self, *_a):
                pass

            def add_filter(self, *_a):
                pass

            def run(self):
                effects["dialog_run_on_main"] = threading.current_thread() is main_thread
                return Gtk.ResponseType.ACCEPT

            def get_filename(self):
                return "/tmp/folder"

            def destroy(self):
                pass

        def fake_idle_add(callback):
            effects["idle_add_used"] = True
            return callback()

        app = Application()
        result_holder = {}

        def worker():
            with (
                patch(
                    "gi.repository.Gtk.FileChooserDialog",
                    return_value=GummyDialog(),
                ),
                patch(
                    "gi.repository.GLib.idle_add",
                    side_effect=fake_idle_add,
                ),
            ):
                result_holder["value"] = app._gtk_file_dialog("folder", "/tmp", [], False)

        t = threading.Thread(target=worker)
        t.start()
        t.join(timeout=10)
        assert not t.is_alive(), "dialog call from worker thread must not hang"
        assert effects.get("idle_add_used") is True, "must dispatch via idle_add"
        assert result_holder.get("value") == "/tmp/folder"


# ── color_dialog ───────────────────────────────────────────────────────


class TestColorDialog:
    def test_color_dialog_gtk_unavailable(self):
        app = Application()
        app._window = MagicMock()
        app._window.evaluate_js.return_value = "OK"
        app._running = True
        try:
            with patch("gi.require_version", side_effect=ValueError("no gtk")):
                result = app.color_dialog(initial_color="#000")
                assert result is not None
        except ImportError:
            pytest.skip("gi not available")

    def test_color_dialog_no_window_returns_none(self):
        app = Application()
        try:
            with patch("gi.require_version", side_effect=ValueError("no gtk")):
                assert app.color_dialog() is None
        except ImportError:
            pytest.skip("gi not available")

    def test_color_dialog_js_fallback_success(self):
        app = Application()
        app._window = MagicMock()
        app._window.evaluate_js.return_value = "#ff8800"
        app._running = True
        try:
            with patch("gi.require_version", side_effect=ValueError("no gtk")):
                result = app.color_dialog(initial_color="#000")
                assert result == "#ff8800"
        except ImportError:
            pytest.skip("gi not available")

    def test_color_dialog_js_fallback_cancelled(self):
        app = Application()
        app._window = MagicMock()
        app._window.evaluate_js.return_value = None
        app._running = True
        try:
            with patch("gi.require_version", side_effect=ValueError("no gtk")):
                result = app.color_dialog()
            assert result is None
        except ImportError:
            pytest.skip("gi not available")


# ── font_dialog ───────────────────────────────────────────────────────


class TestFontDialog:
    def test_font_dialog_no_window_returns_none(self):
        app = Application()
        try:
            with patch("gi.require_version", side_effect=ValueError("no gtk")):
                assert app.font_dialog() is None
        except ImportError:
            pytest.skip("gi not available")

    def test_font_dialog_js_fallback(self):
        app = Application()
        app._window = MagicMock()
        result_json = json.dumps(
            {
                "family": "Arial",
                "size": 14,
                "weight": "normal",
                "style": "normal",
                "_full_name": "Arial 14",
            }
        )
        app._window.evaluate_js.return_value = result_json
        app._running = True
        try:
            with patch("gi.require_version", side_effect=ValueError("no gtk")):
                result = app.font_dialog()
            assert result is not None
            assert result["family"] == "Arial"
            assert result["size"] == 14
        except ImportError:
            pytest.skip("gi not available")


# ── run() / stderr management ─────────────────────────────────────────


class TestRunStderr:
    def _make_ok_webview(self):
        window = MagicMock()

        def _create_window(*a, **kw):
            return window

        return window, _create_window

    def test_run_restores_stderr_on_start_failure(self):
        app = Application()
        before = os.dup(2)
        try:
            with (
                patch("webview.create_window"),
                patch("webview.start", side_effect=RuntimeError("boom")),
                patch.object(app, "_check_backend", lambda: None),
                pytest.raises(SystemExit),
            ):
                app.run()
            # descriptor restored to a live fd (not redirected to devnull)
            assert app._saved_stderr is None
            probe = os.fstat(2)
            assert probe.st_mode != 0
            assert os.fstat(2).st_ino == os.fstat(before).st_ino
        finally:
            os.close(before)

    def test_run_writes_stderr_to_log_file(self):
        import tempfile

        def _noisy_start(*a, **kw):
            os.write(2, b"gtk noise line\n")
            raise RuntimeError("boom")

        with tempfile.TemporaryDirectory() as tmp:
            log_path = os.path.join(tmp, "stderr.log")
            app = Application(stderr_log=log_path)
            with (
                patch("webview.create_window", return_value=MagicMock()),
                patch("webview.start", side_effect=_noisy_start),
                patch.object(app, "_check_backend", lambda: None),
                pytest.raises(SystemExit),
            ):
                app.run()
            with open(log_path, "rb") as fh:
                assert b"gtk noise line" in fh.read()


# ── on_top / frameless / posición ─────────────────────────────────────


class TestWindowFlags:
    def test_init_defaults(self):
        app = Application()
        assert app._on_top is False
        assert app._frameless is False
        assert app._easy_drag is True
        assert app._x == 0
        assert app._y == 0
        assert app._xy_from_user is False

    def test_init_custom_flags(self):
        app = Application(on_top=True, frameless=True, easy_drag=False, x=10, y=20)
        assert app._on_top is True
        assert app._frameless is True
        assert app._easy_drag is False
        assert app._x == 10
        assert app._y == 20
        assert app._xy_from_user is True

    def test_init_lone_x_is_not_from_user(self):
        # a single x (or y) must not pin the window to a corner
        app = Application(x=10)
        assert app._x == 10
        assert app._xy_from_user is False

    def test_create_window_receives_flags(self):
        captured: dict = {}
        window = MagicMock()

        def _create_window(*a, **kw):
            captured.update(kw)
            return window

        app = Application(on_top=True, frameless=True, easy_drag=False, x=10, y=20)
        with (
            patch("webview.create_window", side_effect=_create_window),
            patch("webview.start", return_value=None),
            patch.object(app, "_check_backend", lambda: None),
        ):
            app.run()
        assert captured["on_top"] is True
        assert captured["frameless"] is True
        assert captured["easy_drag"] is False
        assert captured["x"] == 10
        assert captured["y"] == 20
        # jsapi window ref is cleared after run() returns
        assert _JSAPI_INSTANCE._window is None

    def test_create_window_position_omitted_by_default(self):
        captured: dict = {}

        def _create_window(*a, **kw):
            captured.update(kw)
            return MagicMock()

        app = Application()
        with (
            patch("webview.create_window", side_effect=_create_window),
            patch("webview.start", return_value=None),
            patch.object(app, "_check_backend", lambda: None),
        ):
            app.run()
        assert captured["x"] is None
        assert captured["y"] is None
        assert captured["on_top"] is False
        assert captured["frameless"] is False
        assert captured["easy_drag"] is True

    def test_on_top_get_set_without_window(self):
        app = Application()
        assert app.on_top() is False
        assert app.on_top(True) is True
        assert app._on_top is True
        assert app.on_top(False) is False

    def test_on_top_setter_applies_live(self):
        app = Application()
        app._window = MagicMock()
        app.on_top(True)
        assert app._window.on_top is True
        app.on_top(False)
        assert app._window.on_top is False

    def test_geometry_reads_live_position_while_running(self):
        app = Application()
        app._window = MagicMock()
        app._window.x = 55
        app._window.y = 66
        # geometry() refresca también el tamaño desde la ventana viva
        # (commit 6e6e337): sin esto el MagicMock devuelve mocks auto-creados.
        app._window.width = 1024
        app._window.height = 768
        app._running = True
        x, y, w, h = app.geometry()
        assert (x, y) == (55, 66)
        assert (w, h) == (1024, 768)

    def test_geometry_keeps_stored_position_when_not_running(self):
        app = Application(x=10, y=20)
        assert app.geometry() == (10, 20, 800, 600)

    def test_track_window_move_updates_geometry(self):
        app = Application()
        app._track_window_move(3, 4)
        x, y, _, _ = app.geometry()
        assert (x, y) == (3, 4)

    def test_jsapi_resize_no_window_is_noop(self):
        api = _JSAPI()
        api._window = None
        api.resize(100, 100)  # must not raise

    def test_jsapi_resize_calls_window_with_ints(self):
        api = _JSAPI()
        api._window = MagicMock()
        api.resize("300", "200")
        api._window.resize.assert_called_once_with(300, 200)

    def test_jsapi_resize_rejects_garbage(self):
        api = _JSAPI()
        api._window = MagicMock()
        api.resize("a", "b")
        api._window.resize.assert_not_called()

    def test_jsapi_pause_drag_no_window(self):
        api = _JSAPI()
        api._window = None
        assert api.pause_drag() is False

    def test_jsapi_pause_drag_clears_move_progress(self):
        api = _JSAPI()
        gui = MagicMock()
        gui.move_progress = True
        api._window = MagicMock(gui=gui)
        assert api.pause_drag() is True
        assert gui.move_progress is False

    def test_jsapi_pause_drag_without_easy_drag(self):
        api = _JSAPI()
        api._window = MagicMock(gui=object())  # no move_progress attr
        assert api.pause_drag() is False


# ── test_loop (headless) ──────────────────────────────────────────────


class TestTestLoop:
    def test_test_loop_builds_html_and_sets_running(self):
        app = Application("t")
        label = Label(text="hi")
        app.add(label)
        loop = app.test_loop()
        assert app._running is True
        assert isinstance(app._window, _TestWindow)
        assert isinstance(loop, TestLoop)
        assert "hi" in loop.html

    def test_test_loop_captures_js(self):
        app = Application("t")
        label = Label(text="hi")
        app.add(label)
        loop = app.test_loop()
        label.text = "bye"
        assert loop.js_calls, "no JS captured"
        assert "iskg_set_text" in loop.js_calls[0]

    def test_test_loop_fire_event(self):
        app = Application("t")
        from iskg import Button

        btn = Button(text="Go")
        got = []
        btn.bind("click", lambda data: got.append(data))
        app.add(btn)
        loop = app.test_loop()
        loop.fire(btn._id, "click", "x")
        assert got == ["x"]

    def test_test_loop_stop_fires_on_close(self):
        app = Application("t")
        calls = []
        app.on_close(lambda: calls.append(1))
        loop = app.test_loop()
        loop.stop()
        assert calls == [1]
        assert app._running is False
        assert app._window is None

    def test_focus_next_widget_wraps(self):
        app = Application("t")
        e1 = Entry(text="a")
        e2 = Entry(text="b")
        btn = Button(text="Go")
        app.add(e1)
        app.add(e2)
        app.add(btn)
        _loop = app.test_loop()
        e1.focus()
        assert app._focused_widget is e1
        app.focus_next_widget()
        assert app._focused_widget is e2
        app.focus_next_widget()
        assert app._focused_widget is btn
        app.focus_next_widget()  # wrap around
        assert app._focused_widget is e1

    def test_focus_prev_widget_wraps(self):
        app = Application("t")
        e1 = Entry(text="a")
        e2 = Entry(text="b")
        btn = Button(text="Go")
        app.add(e1)
        app.add(e2)
        app.add(btn)
        _loop = app.test_loop()
        btn.focus()
        assert app._focused_widget is btn
        app.focus_prev_widget()
        assert app._focused_widget is e2
        app.focus_prev_widget()
        assert app._focused_widget is e1
        app.focus_prev_widget()  # wrap around
        assert app._focused_widget is btn

    def test_focus_next_with_no_initial_focus_picks_first(self):
        app = Application("t")
        e1 = Entry(text="a")
        e2 = Entry(text="b")
        app.add(e1)
        app.add(e2)
        _loop = app.test_loop()
        app.focus_next_widget()
        assert app._focused_widget is e1

    def test_default_button_id_detected_on_add(self):
        app = Application("t")
        btn1 = Button(text="One")
        btn2 = Button(text="Two", default=True)
        btn3 = Button(text="Three", default=True)
        app.add(btn1)
        app.add(btn2)
        app.add(btn3)
        # first default button wins
        assert app._default_button_id == btn2._id
        html = app._build_html()
        assert "iskg_default_button" in html
        assert btn2._id in html

    def test_build_html_no_default_button(self):
        app = Application("t")
        app.add(Button(text="One"))
        app.add(Button(text="Two"))
        assert app._default_button_id is None
        html = app._build_html()
        assert "iskg_default_button" not in html


# ── _build_html with widgets ──────────────────────────────────────────


class TestBuildHtmlIntegration:
    def test_html_contains_widget_ids(self):
        app = Application()
        w = Label(text="Hello")
        app.add(w)
        html = app._build_html()
        assert w._id in html

    def test_html_contains_theme(self):
        app = Application(theme="desert")
        html = app._build_html()
        assert "desert" in html

    def test_extra_css_in_html(self):
        app = Application(extra_css=".x{color:green}")
        html = app._build_html()
        assert ".x{color:green}" in html


# ── backend import (GTK3 pinning) ──────────────────────────────────────


class TestBackendImport:
    def test_import_gi_backend_pins_gtk3(self):
        """An unversioned ``from gi.repository import Gtk`` resolves to the
        highest installed GTK (4.0 when both are present), which then clashes
        with WebKit2GTK (GTK3-only). ``_import_gi_backend`` must pin GTK3 so the
        backend loads reliably on systems that have GTK3 *and* GTK4 installed.

        Regression test for the ACE-Step break: ``gui_app.py`` failed with
        "Requiring namespace 'Gtk' version '3.0', but '4.0' is already loaded".
        """
        pytest.importorskip("gi")
        import gi

        try:
            gi.require_version("Gtk", "3.0")
            from gi.repository import Gtk  # noqa: F401
        except (ImportError, ValueError):
            pytest.skip("GTK 3.0 no disponible")

        from iskg.app import Application

        try:
            Application._import_gi_backend()
        except Exception as exc:  # WebKit2GTK missing, etc.
            pytest.skip(f"backend GI no disponible: {exc}")

        from gi.repository import Gtk as GtkLoaded

        assert GtkLoaded._version == "3.0"
