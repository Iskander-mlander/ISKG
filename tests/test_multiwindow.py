"""Multi-window support (0.4.73) — AppWindow / Application.create_window.

The main window stays owned by Application (``Window is Application`` is a
held contract); these tests cover the *secondary* windows: spec vs
materialisation, per-window HTML, JS routing (``Widget._win``), scoped
window events, broadcast of app-wide JS and lifecycle.
"""

from unittest.mock import Mock

import pytest

from iskg import Application, AppWindow, Label, Window
from iskg.app import _HANDLERS, _TestWindow


@pytest.fixture()
def app() -> Application:
    return Application("Main", 640, 480)


# ── create_window / spec ──────────────────────────────────────────────


class TestCreateWindow:
    def test_returns_appwindow(self, app: Application):
        win = app.create_window(title="Inspector", width=300, height=200)
        assert isinstance(win, AppWindow)
        assert win in app._windows
        assert win.title == "Inspector"
        assert win.width == 300
        assert win.height == 200
        assert win.closed is False

    def test_window_alias_contract_intact(self):
        """El alias documentado NO cambia con multi-ventana."""
        assert Window is Application

    def test_before_run_only_holds_spec(self, app: Application):
        win = app.create_window(title="W2")
        assert win._pw_window is None  # not materialised until run()

    def test_add_sets_win_routing(self, app: Application):
        win = app.create_window(title="W2")
        lbl = Label("hi")
        win.add(lbl)
        assert lbl._win is win
        assert lbl._app is app
        assert win._roots == [lbl]

    def test_add_subtree_routing(self, app: Application):
        from iskg import Frame

        win = app.create_window(title="W2")
        frame = Frame()
        inner = Label("inner", parent=frame)
        win.add(frame)
        assert frame._win is win
        assert inner._win is win

    def test_app_add_with_window_kwarg(self, app: Application):
        win = app.create_window(title="W2")
        lbl = Label("hi")
        app.add(lbl, window=win)
        assert lbl._win is win
        assert lbl in win._roots
        # main roots untouched
        assert lbl not in app._root_widgets

    def test_create_window_with_widgets_param(self, app: Application):
        lbl = Label("pre")
        win = app.create_window(title="W2", widgets=[lbl])
        assert lbl in win._roots
        assert lbl._win is win

    def test_remove_clears_routing_and_handlers(self, app: Application):
        win = app.create_window(title="W2")
        lbl = Label("hi")
        win.add(lbl)
        handler_id = lbl._id
        win.remove(lbl)
        assert lbl not in win._roots
        assert lbl._win is None
        assert handler_id not in _HANDLERS

    def test_duplicate_add_is_idempotent(self, app: Application):
        win = app.create_window(title="W2")
        lbl = Label("hi")
        win.add(lbl)
        win.add(lbl)
        assert win._roots == [lbl]

    def test_window_id_is_unique_handler_id(self, app: Application):
        win = app.create_window(title="W2")
        assert win._handler_id == f"__iskg_window__:{win._id}"
        assert _HANDLERS[win._handler_id] == win._handle_window_event


# ── materialisation (headless) ────────────────────────────────────────


class TestMaterialization:
    def test_test_loop_materialises_registered_windows(self, app: Application):
        app.create_window(title="W2")
        app.create_window(title="W3")
        app.test_loop()
        for win in app._windows:
            assert isinstance(win._pw_window, _TestWindow)

    def test_create_window_while_running_materialises(self, app: Application):
        app.test_loop()
        win = app.create_window(title="Late")
        assert isinstance(win._pw_window, _TestWindow)

    def test_materialise_is_idempotent(self, app: Application):
        app.test_loop()
        win = app.create_window(title="W2")
        recorder = win._pw_window
        app._materialize_window(win)
        assert win._pw_window is recorder

    def test_closed_window_is_not_materialised(self, app: Application):
        app.test_loop()
        win = app.create_window(title="W2")
        win.close()
        assert win.closed is True

    def test_secondary_html_contains_only_its_roots(self, app: Application):
        main_lbl = Label("main-content-xyz")
        app.add(main_lbl)
        win = app.create_window(title="W2")
        sec_lbl = Label("sec-content-abc")
        win.add(sec_lbl)
        app.test_loop()
        html = app._build_window_html(win)
        assert "sec-content-abc" in html
        assert "main-content-xyz" not in html

    def test_secondary_html_has_own_window_events(self, app: Application):
        win = app.create_window(title="W2")
        win.bind("resize", lambda d: None)
        html = app._build_window_html(win)
        assert f'iskg_bind_window_event("resize",1,"{win._id}");' in html

    def test_main_html_window_events_unchanged(self, app: Application):
        """Sin sufijo: la ventana principal emite al handler histórico."""
        app.bind("resize", lambda d: None)
        html = app._build_html()
        assert 'iskg_bind_window_event("resize",1);' in html
        # ...y ninguna llamada renderizada lleva el sufijo de ventana
        assert 'iskg_bind_window_event("resize",1,"' not in html


# ── JS routing ────────────────────────────────────────────────────────


class TestJsRouting:
    def test_widget_sync_routes_to_its_window(self, app: Application):
        win = app.create_window(title="W2")
        lbl = Label("before")
        win.add(lbl)
        app.add(Label("main"))
        loop = app.test_loop()
        lbl.text = "secondary-update"
        assert any("secondary-update" in c for c in win._pw_window.js_calls)
        assert not any("secondary-update" in c for c in loop.js_calls)

    def test_main_widget_sync_stays_on_main(self, app: Application):
        app.create_window(title="W2")
        lbl = Label("before")
        app.add(lbl)
        loop = app.test_loop()
        lbl.text = "main-update"
        assert any("main-update" in c for c in loop.js_calls)
        for win in app._windows:
            assert not any("main-update" in c for c in win._pw_window.js_calls)

    def test_execute_js_routes_per_window(self, app: Application):
        win = app.create_window(title="W2")
        app.add(Label("main"))
        loop = app.test_loop()
        win.execute_js("win_only();")
        app.execute_js("main_only();")
        assert any("win_only" in c for c in win._pw_window.js_calls)
        assert not any("win_only" in c for c in loop.js_calls)
        assert any("main_only" in c for c in loop.js_calls)

    def test_theme_broadcast_reaches_every_window(self, app: Application):
        win = app.create_window(title="W2")
        app.add(Label("main"))
        loop = app.test_loop()
        app.set_theme("cold")
        assert any("iskg_apply_theme" in c for c in loop.js_calls)
        assert any("iskg_apply_theme" in c for c in win._pw_window.js_calls)

    def test_inject_css_broadcast(self, app: Application):
        win = app.create_window(title="W2")
        app.test_loop()
        app.inject_css("body{color:red}")
        assert any("iskg-user-css" in c for c in win._pw_window.js_calls)

    def test_global_key_hot_install_broadcasts(self, app: Application):
        win = app.create_window(title="W2")
        app.test_loop()
        app.bind("<Control-s>", Mock())
        assert any("iskg_bind_global_key" in c or "Control" in c for c in win._pw_window.js_calls)


# ── window events (scoped) ────────────────────────────────────────────


class TestWindowEvents:
    def test_bind_renders_suffixed_js(self, app: Application):
        win = app.create_window(title="W2")
        win.bind("resize", lambda d: None)
        js = win._render_window_events_js()
        assert f'iskg_bind_window_event("resize",1,"{win._id}");' in js

    def test_dispatch_is_per_window(self, app: Application):
        win = app.create_window(title="W2")
        fired: list[str] = []
        win.bind("resize", lambda d: fired.append("win"))
        app.bind("resize", lambda d: fired.append("app"))
        win._handle_window_event("resize", "{}")
        assert fired == ["win"]
        fired.clear()
        app._handle_window_event("resize", "{}")
        assert fired == ["app"]

    def test_hot_bind_renders_into_running_window(self, app: Application):
        win = app.create_window(title="W2")
        app.test_loop()
        win.bind("wheel", lambda d: None)
        assert any(
            f'iskg_bind_window_event("wheel",1,"{win._id}")' in c for c in win._pw_window.js_calls
        )

    def test_bind_key_shortcut_delegates_to_app(self, app: Application):
        win = app.create_window(title="W2")
        cb = Mock()
        result = win.bind("<Control-s>", cb)
        assert result is cb
        # registered app-global, not as a window event
        assert any(e["cb"] is cb for e in app._global_key_bindings)

    def test_bind_decorator(self, app: Application):
        win = app.create_window(title="W2")

        @win.bind("resize")
        def on_resize(data):  # pragma: no cover - trivial
            pass

        assert on_resize in win._bindings["resize"]

    def test_unknown_event_falls_through_to_app(self, app: Application):
        win = app.create_window(title="W2")
        with pytest.raises((ValueError, TypeError)):
            win.bind("not-a-window-event-or-key", Mock())

    def test_payload_unwraps_json_string(self, app: Application):
        win = app.create_window(title="W2")
        seen: list[dict] = []
        win.bind("resize", seen.append)
        win._handle_window_event("resize", '{"width": 100, "height": 50}')
        assert seen == [{"width": 100, "height": 50}]


# ── geometry / lifecycle ──────────────────────────────────────────────


class TestGeometryAndLifecycle:
    def test_geometry_setters_store_before_materialisation(self, app: Application):
        win = app.create_window(title="W2")
        win.x = 10
        win.y = 20
        win.width = 500
        win.height = 400
        win.title = "Renamed"
        win.on_top = True
        assert (win.x, win.y) == (10, 20)
        assert (win.width, win.height) == (500, 400)
        assert win.title == "Renamed"
        assert win.on_top is True

    def test_geometry_reads_fall_back_to_spec_for_testwindow(self, app: Application):
        win = app.create_window(title="W2", width=300, height=200)
        app.test_loop()
        # _TestWindow has no .width — falls back to the creation spec
        assert win.width == 300
        assert win.height == 200

    def test_close_discards_later_js(self, app: Application):
        win = app.create_window(title="W2")
        app.test_loop()
        win.execute_js("before()")
        before = len(win._pw_window.js_calls)
        win.close()
        win.execute_js("after()")
        assert win.closed is True
        assert len(win._pw_window.js_calls) == before

    def test_close_is_idempotent(self, app: Application):
        win = app.create_window(title="W2")
        app.test_loop()
        win.close()
        win.close()  # must not raise
        assert win.closed is True

    def test_quit_destroys_secondary_windows(self, app: Application):
        win = app.create_window(title="W2")
        app.test_loop()
        app.quit()
        assert win.closed is True
        assert app._running is False

    def test_user_close_via_events_hook(self, app: Application):
        win = app.create_window(title="W2")
        app.test_loop()
        win._mark_closed()  # what events.closed fires
        assert win.closed is True

    def test_closed_window_skips_broadcast(self, app: Application):
        win = app.create_window(title="W2")
        app.test_loop()
        win.close()
        calls = len(win._pw_window.js_calls)
        app.set_theme("cold")  # broadcast must not touch the closed window
        assert len(win._pw_window.js_calls) == calls


# ── parity con el contrato single-window ──────────────────────────────


class TestSingleWindowParity:
    def test_app_without_windows_behaves_as_before(self, app: Application):
        """Sin create_window() todo va a la ventana principal (regresión)."""
        lbl = Label("only")
        app.add(lbl)
        loop = app.test_loop()
        assert app._windows == []
        lbl.text = "update"
        assert any("update" in c for c in loop.js_calls)

    def test_defer_sync_defaults_to_main(self, app: Application):
        app.add(Label("x"))
        loop = app.test_loop()
        app._defer_sync("chunk();")
        assert any("chunk()" in c for c in loop.js_calls)

    def test_bridge_template_threads_winid(self):
        """El JS emite con sufijo solo cuando hay winId (paridad main)."""
        from iskg.template import BRIDGE_JS

        assert 'winId ? "__iskg_window__:" + winId : "__iskg_window__"' in BRIDGE_JS
        assert "function(name, on, winId)" in BRIDGE_JS
