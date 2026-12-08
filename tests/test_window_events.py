"""Eventos de ventana (``app.bind``) y observadores globales (``app.bind_all``).

Cubre el bloque 0.4.54:

1. ``app.bind`` acepta eventos de ventana además de teclas (antes lanzaba
   ``ValueError`` con "key events only") con aliases tkinter
   (``<Configure>`` → ``resize``, ``<MouseWheel>`` → ``wheel``);
2. los listeners del lado JS se habilitan solo para lo enlazado
   (``iskg_bind_window_event``), al construir la página y en caliente;
3. ``app.bind_all`` es un observador a nivel de aplicación de los eventos
   que emiten los widgets (paridad con Tk): acumula callbacks, lleva el id
   del widget emisor en el payload y no se dispara para fuentes pseudo
   (``__iskg_global__``, ``__iskg_window__``).

    python -m pytest tests/test_window_events.py -v
"""

from __future__ import annotations

import pytest

from iskg import Application, Button, Entry
from iskg.app import _HANDLERS

# ── 1. Enrutado de app.bind ────────────────────────────────────────────────


class TestWindowEventRouting:
    def test_configure_alias_maps_to_resize(self) -> None:
        app = Application("t")
        cb = lambda d: None  # noqa: E731
        app.bind("<Configure>", cb)
        assert list(app._window_bindings) == ["resize"]
        assert app._window_bindings["resize"] == [cb]

    def test_mousewheel_alias_maps_to_wheel(self) -> None:
        app = Application("t")
        app.bind("<MouseWheel>", lambda d: None)
        assert list(app._window_bindings) == ["wheel"]

    @pytest.mark.parametrize("name", sorted(Application._WINDOW_EVENTS))
    def test_every_window_event_name_is_accepted(self, name: str) -> None:
        app = Application("t")
        app.bind(name, lambda d: None)
        assert name in app._window_bindings

    def test_key_events_still_route_to_global_keys(self) -> None:
        app = Application("t")
        app.bind("<Control-s>", lambda d: None)
        assert app._window_bindings == {}
        assert len(app._global_key_bindings) == 1

    def test_unknown_event_raises_with_bind_all_hint(self) -> None:
        app = Application("t")
        with pytest.raises(ValueError, match="bind_all"):
            app.bind("mouseover", lambda d: None)

    def test_decorator_form_registers_window_event(self) -> None:
        app = Application("t")

        @app.bind("<Configure>")
        def on_resize(data: dict) -> None: ...

        assert on_resize in app._window_bindings["resize"]

    def test_window_callbacks_accumulate(self) -> None:
        """A diferencia de los atajos de tecla (que reemplazan)."""
        app = Application("t")
        first, second = [], []
        app.bind("resize", first.append)
        app.bind("resize", second.append)
        assert len(app._window_bindings["resize"]) == 2

    def test_handler_dispatches_to_every_callback(self) -> None:
        app = Application("t")
        got: list[dict] = []
        app.bind("resize", got.append)
        app.bind("resize", got.append)
        app._handle_window_event("resize", {"width": 640, "height": 480})
        assert got == [{"width": 640, "height": 480}] * 2

    def test_handler_unwraps_json_string_payload(self) -> None:
        """El bridge puede entregar el payload todavía codificado."""
        app = Application("t")
        got: list[dict] = []
        app.bind("wheel", got.append)
        app._handle_window_event("wheel", '{"deltaY": 120}')
        assert got == [{"deltaY": 120}]

    def test_handler_gives_each_callback_its_own_dict(self) -> None:
        app = Application("t")
        seen: list[dict] = []

        def mutate(d: dict) -> None:
            seen.append(d)
            d["x"] = 999

        app.bind("mousemove", mutate)
        app.bind("mousemove", seen.append)
        app._handle_window_event("mousemove", {"x": 1, "y": 2})
        assert seen[0] == {"x": 999, "y": 2}
        assert seen[1] == {"x": 1, "y": 2}, "el primer callback mutó el payload del segundo"

    def test_non_dict_payload_is_wrapped(self) -> None:
        app = Application("t")
        got: list[dict] = []
        app.bind("focus", got.append)
        app._handle_window_event("focus", 42)
        assert got == [{"data": 42}]

    def test_bridge_event_from_js_reaches_callback(self) -> None:
        """El camino completo: JS → on_event → handler de __iskg_window__."""
        app = Application("t")
        app.add(Button(parent=None, text="x"))
        loop = app.test_loop()
        got: list[dict] = []
        app.bind("<Configure>", got.append)

        loop.fire("__iskg_window__", "resize", {"width": 800, "height": 600})
        assert got == [{"width": 800, "height": 600}]
        loop.stop()

    def test_pseudo_window_id_is_registered(self) -> None:
        app = Application("t")
        assert _HANDLERS.get("__iskg_window__") == app._handle_window_event


# ── 2. Habilitación de listeners en el JS de la página ─────────────────────


class TestWindowEventJsEnable:
    def test_page_html_enables_bound_window_events(self) -> None:
        app = Application("t")
        app.bind("<Configure>", lambda d: None)
        app.bind("wheel", lambda d: None)
        loop = app.test_loop()
        assert 'iskg_bind_window_event("resize",1);' in loop.html
        assert 'iskg_bind_window_event("wheel",1);' in loop.html
        # Sin binding no se emite nada para ese nombre.
        assert 'iskg_bind_window_event("click"' not in loop.html
        # El runtime define el helper.
        assert "window.iskg_bind_window_event = function" in loop.html
        loop.stop()

    def test_page_html_without_window_bindings_emits_nothing(self) -> None:
        app = Application("t")
        app.add(Button(parent=None, text="x"))
        loop = app.test_loop()
        assert 'iskg_bind_window_event("' not in loop.html
        loop.stop()

    def test_binding_while_running_emits_enable_js(self) -> None:
        app = Application("t")
        app.add(Button(parent=None, text="x"))
        loop = app.test_loop()
        loop.js_calls.clear()

        app.bind("mousemove", lambda d: None)
        assert any('iskg_bind_window_event("mousemove",1);' in c for c in loop.js_calls)
        loop.stop()


# ── 3. app.bind_all: observador de eventos de widgets ──────────────────────


class TestBindAll:
    def test_observer_receives_widget_event_with_id(self) -> None:
        app = Application("t")
        btn = Button(parent=None, text="go", command=lambda: None)
        app.add(btn)
        loop = app.test_loop()
        got: list[dict] = []
        app.bind_all("click", got.append)

        loop.fire(btn._id, "click", {"x": 10, "y": 20})
        assert got == [{"x": 10, "y": 20, "widget": btn._id}]
        loop.stop()

    def test_runs_after_the_widgets_own_handler(self) -> None:
        """El observador ve el estado ya actualizado por el widget."""
        app = Application("t")
        entry = Entry(parent=None, text="")
        app.add(entry)
        loop = app.test_loop()
        order: list[str] = []
        entry.bind("change", lambda d: order.append("widget"))
        app.bind_all("change", lambda d: order.append(f"all:{entry.text}"))

        loop.fire(entry._id, "change", "hola")
        assert order == ["widget", "all:hola"]
        loop.stop()

    def test_callbacks_accumulate(self) -> None:
        app = Application("t")
        btn = Button(parent=None, text="go", command=lambda: None)
        app.add(btn)
        loop = app.test_loop()
        first: list[dict] = []
        second: list[dict] = []
        app.bind_all("click", first.append)
        app.bind_all("click", second.append)

        loop.fire(btn._id, "click", None)
        assert len(first) == 1 and len(second) == 1
        loop.stop()

    def test_decorator_form(self) -> None:
        app = Application("t")

        @app.bind_all("click")
        def log_click(data: dict) -> None: ...

        assert log_click in app._all_bindings["click"]

    def test_empty_payload_becomes_widget_only(self) -> None:
        app = Application("t")
        btn = Button(parent=None, text="go", command=lambda: None)
        app.add(btn)
        loop = app.test_loop()
        got: list[dict] = []
        app.bind_all("focus", got.append)

        loop.fire(btn._id, "focus", "")
        assert got == [{"widget": btn._id}]
        loop.stop()

    def test_non_dict_payload_is_wrapped(self) -> None:
        app = Application("t")
        btn = Button(parent=None, text="go", command=lambda: None)
        app.add(btn)
        loop = app.test_loop()
        got: list[dict] = []
        app.bind_all("result", got.append)

        loop.fire(btn._id, "result", 7)  # payload no-dict
        assert got == [{"widget": btn._id, "data": 7}]
        loop.stop()

    def test_pseudo_sources_are_excluded(self) -> None:
        """Atajos globales y eventos de ventana no son eventos de widget."""
        app = Application("t")
        app.add(Button(parent=None, text="x"))
        loop = app.test_loop()
        got: list[dict] = []
        app.bind_all("key", got.append)
        app.bind_all("resize", got.append)

        loop.fire("__iskg_global__", "key", {"key": "s"})
        loop.fire("__iskg_window__", "resize", {"width": 1})
        assert got == []
        loop.stop()

    def test_key_spec_is_rejected_with_hint(self) -> None:
        app = Application("t")
        with pytest.raises(ValueError, match="app.bind"):
            app.bind_all("<Control-s>", lambda d: None)

    def test_empty_event_name_is_rejected(self) -> None:
        app = Application("t")
        with pytest.raises(ValueError, match="event name"):
            app.bind_all("", lambda d: None)

    def test_debounced_duplicate_is_not_delivered_twice(self) -> None:
        """Mismo payload en <50 ms: el observer también lo ve una vez."""
        app = Application("t")
        entry = Entry(parent=None, text="")
        app.add(entry)
        loop = app.test_loop()
        got: list[dict] = []
        app.bind_all("input", got.append)

        payload = {"value": 1}
        loop.fire(entry._id, "input", payload)
        loop.fire(entry._id, "input", payload)
        assert len(got) == 1
        loop.stop()

    def test_observers_of_different_events_are_independent(self) -> None:
        app = Application("t")
        btn = Button(parent=None, text="go", command=lambda: None)
        app.add(btn)
        loop = app.test_loop()
        clicks: list[dict] = []
        changes: list[dict] = []
        app.bind_all("click", clicks.append)
        app.bind_all("change", changes.append)

        loop.fire(btn._id, "click", None)
        assert clicks and not changes
        loop.stop()
