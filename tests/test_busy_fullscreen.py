"""``app.set_busy()`` / ``app.fullscreen`` — limitación conocida #4 (0.4.74).

Busy es estado app-wide (broadcast a todas las ventanas + estado inicial
al materializar); fullscreen es la property de la ventana principal
(spec antes de ``run()``, toggle en vivo después).
"""

import pytest

from iskg import Application, Label
from iskg.template import BRIDGE_JS


@pytest.fixture()
def app() -> Application:
    return Application("Main")


# ── set_busy ──────────────────────────────────────────────────────────


class TestSetBusy:
    def test_default_not_busy(self, app: Application):
        assert app.busy is False

    def test_set_busy_broadcasts_js(self, app: Application):
        app.add(Label("x"))
        loop = app.test_loop()
        result = app.set_busy(True)
        assert result is app  # chainable
        assert app.busy is True
        assert any("iskg_set_busy(true)" in c for c in loop.js_calls)

    def test_set_busy_false_broadcasts(self, app: Application):
        app.add(Label("x"))
        loop = app.test_loop()
        app.set_busy(True)
        app.set_busy(False)
        assert app.busy is False
        assert any("iskg_set_busy(false)" in c for c in loop.js_calls)

    def test_idempotent_skips_duplicate_js(self, app: Application):
        app.add(Label("x"))
        loop = app.test_loop()
        app.set_busy(True)
        before = len(loop.js_calls)
        app.set_busy(True)  # unchanged → no broadcast
        assert len(loop.js_calls) == before

    def test_broadcast_reaches_secondary_windows(self, app: Application):
        win = app.create_window(title="W2")
        app.test_loop()
        app.set_busy(True)
        assert any("iskg_set_busy(true)" in c for c in win._pw_window.js_calls)

    def test_pre_run_busy_appears_in_main_html(self, app: Application):
        app.set_busy(True)  # before run: no window yet, no error
        app.add(Label("x"))
        loop = app.test_loop()
        assert app.busy is True
        assert "iskg_set_busy(true)" in loop.html

    def test_window_materialising_while_busy_starts_busy(self, app: Application):
        app.test_loop()
        app.set_busy(True)
        win = app.create_window(title="W2")
        assert "iskg_set_busy(true)" in app._build_window_html(win)

    def test_not_busy_by_default_in_html(self, app: Application):
        app.add(Label("x"))
        loop = app.test_loop()
        assert "iskg_set_busy(true)" not in loop.html

    def test_leaving_busy_before_run_never_emits(self, app: Application):
        app.set_busy(True)
        app.set_busy(False)
        app.add(Label("x"))
        loop = app.test_loop()
        assert "iskg_set_busy(true)" not in loop.html

    def test_bridge_js_defines_set_busy(self):
        assert "window.iskg_set_busy = function" in BRIDGE_JS
        assert "iskg-busy" in BRIDGE_JS
        # cursor de espera + bloqueo de puntero
        assert "cursor:wait" in BRIDGE_JS
        assert "pointer-events:none" in BRIDGE_JS

    def test_chained_fluency(self, app: Application):
        app.test_loop()
        assert app.set_busy(True).set_busy(False).busy is False


# ── fullscreen ────────────────────────────────────────────────────────


class TestFullscreen:
    def test_default_false(self, app: Application):
        assert app.fullscreen is False

    def test_constructor_param(self):
        assert Application("t", fullscreen=True).fullscreen is True

    def test_setter_before_run_only_stores(self, app: Application):
        app.fullscreen = True
        assert app.fullscreen is True
        assert app._window is None  # nothing to toggle yet

    def test_setter_toggles_when_running(self, app: Application):
        app.test_loop()
        app.fullscreen = True
        assert app.fullscreen is True
        assert app._window.fullscreen_toggles == 1

    def test_same_value_is_noop(self, app: Application):
        app.test_loop()
        app.fullscreen = False  # already False
        assert app._window.fullscreen_toggles == 0

    def test_toggle_back_to_false(self, app: Application):
        app.test_loop()
        app.fullscreen = True
        app.fullscreen = False
        assert app.fullscreen is False
        assert app._window.fullscreen_toggles == 2

    def test_spec_reaches_materialisation(self, app: Application):
        """run() pasa fullscreen a webview.create_window cuando está activo."""
        # _render_page no lo toca; el estado vive en el spec y run() lo
        # vuelca en window_kwargs — aquí solo verificamos que el getter
        # sobrevive a la creación de la ventana.
        app.fullscreen = True
        app.test_loop()
        assert app.fullscreen is True

    def test_accepts_truthy_values(self, app: Application):
        app.fullscreen = 1  # type: ignore[assignment]
        assert app.fullscreen is True
