"""Máquina de estados (disabled/readonly) y contenedores planos.

Cubre las tres limitaciones que motivaron el bloque 0.4.53:

1. ``disabled`` y ``readonly`` eran flags que se pisaban entre sí (y el DOM
   se quedaba con ``readonly=""`` porque ``setAttribute(x, "")`` no borra);
2. los widgets emitían un **segundo** atributo ``class="..."`` (HTML se queda
   con el primero), así que ``iskg-readonly``/``iskg-invalid`` nunca llegaban
   al DOM;
3. no existía un contenedor sin el chrome del tema: todo se renderizaba como
   ``<div class="iskg-frame">`` con borde, fondo y sombra.

    python -m pytest tests/test_states.py -v
"""

from __future__ import annotations

import re

import pytest

from iskg import Application, Box, Button, Entry, Frame, HBox, Label, VBox
from iskg.base import Widget


def _tag(html: str, widget_id: str) -> str:
    """Return the opening tag of the element with ``widget_id``."""
    m = re.search(rf'<[a-z]+ id="{re.escape(widget_id)}"[^>]*>', html, re.S)
    assert m, f"element {widget_id} not found in page"
    return m.group(0)


def _class_attrs(tag: str) -> list[str]:
    """Values of every real ``class="..."`` attribute (not ``data-iskg-class``)."""
    return re.findall(r'(?<![\w-])class="([^"]*)"', tag)


# ── 1. Flags independientes ─────────────────────────────────────────────────


class TestStateFlagsAreIndependent:
    """``enabled`` y ``readonly`` son dos flags, no un enum único."""

    def test_readonly_survives_disabling(self) -> None:
        w = Widget()
        w.readonly = True
        w.enabled = False
        assert w.readonly is True, "deshabilitar borró el flag readonly"
        assert w.enabled is False
        assert w.state == "disabled"

    def test_readonly_flag_survives_re_enabling(self) -> None:
        w = Widget()
        w.readonly = True
        w.enabled = False
        w.enabled = True
        assert w.readonly is True, "re-habilitar borró el flag readonly"
        assert w.state == "readonly"

    def test_enabling_does_not_clear_readonly(self) -> None:
        w = Widget()
        w.readonly = True
        w.enabled = True
        assert w.readonly is True
        assert w.state == "readonly"

    def test_disabling_does_not_clear_readonly(self) -> None:
        w = Widget()
        w.readonly = True
        w.enabled = False
        assert w.readonly is True

    @pytest.mark.parametrize("value", [True, False])
    def test_config_disabled_updates_state(self, value: bool) -> None:
        w = Widget()
        w.config(disabled=value)
        assert w.enabled is (not value)
        assert w.state == ("disabled" if value else "normal")

    @pytest.mark.parametrize("value", [True, False])
    def test_config_readonly_updates_state(self, value: bool) -> None:
        w = Widget()
        w.config(readonly=value)
        assert w.readonly is value
        assert w.state == ("readonly" if value else "normal")

    @pytest.mark.parametrize("value", [True, False])
    def test_constructor_disabled_kwarg(self, value: bool) -> None:
        w = Widget(disabled=value)
        assert w.enabled is (not value)
        assert w.state == ("disabled" if value else "normal")

    @pytest.mark.parametrize("value", [True, False])
    def test_constructor_readonly_kwarg(self, value: bool) -> None:
        w = Widget(readonly=value)
        assert w.readonly is value
        assert w.state == ("readonly" if value else "normal")

    @pytest.mark.parametrize("state", ["normal", "disabled", "readonly"])
    def test_constructor_state_kwarg_sets_both_views(self, state: str) -> None:
        w = Widget(state=state)
        assert w.state == state
        assert w._config_dict["state"] == state
        assert w.enabled is (state != "disabled")
        assert w.readonly is (state == "readonly")

    def test_state_getter_disabled_wins(self) -> None:
        """Ambos flags a la vez: ``disabled`` tiene prioridad en ``state``."""
        w = Widget()
        w._config_dict["disabled"] = True
        w._config_dict["readonly"] = True
        assert w.state == "disabled"

    def test_unknown_state_warns_and_keeps_current(self) -> None:
        w = Widget()
        w.enabled = False
        with pytest.warns(UserWarning, match="Unknown state"):
            w.state = "bogus"  # type: ignore[assignment]
        assert w.state == "disabled"

    def test_state_setter_normal_clears_both(self) -> None:
        w = Widget(disabled=True, readonly=True)
        w.state = "normal"
        assert w.state == "normal"
        assert w.enabled is True
        assert w.readonly is False

    def test_set_flag_rejects_unknown_flag(self) -> None:
        w = Widget()
        with pytest.raises(ValueError, match="unknown state flag"):
            w._set_flag("nope", True)


# ── 2. El DOM recibe los atributos correctos ────────────────────────────────


class TestStateDomSync:
    def test_readonly_widget_emits_single_class_attribute(self) -> None:
        """HTML se queda con el *primer* ``class``: no puede haber dos."""
        entry = Entry(parent=None, text="", readonly=True)
        app = Application("t")
        app.add(entry)
        loop = app.test_loop()
        tag = _tag(loop.html, entry._id)
        assert len(_class_attrs(tag)) == 1, tag
        assert 'aria-readonly="true"' in tag
        assert 'data-iskg-class="iskg-readonly"' in tag
        loop.stop()

    def test_invalid_widget_keeps_its_class_and_gets_the_state_class(self) -> None:
        entry = Entry(parent=None, text="")
        entry._config_dict["validation_state"] = "invalid"
        app = Application("t")
        app.add(entry)
        loop = app.test_loop()
        tag = _tag(loop.html, entry._id)
        assert len(_class_attrs(tag)) == 1, tag
        assert "iskg-invalid" in tag
        assert 'aria-invalid="true"' in tag
        loop.stop()

    def test_disabled_widget_emits_aria_disabled(self) -> None:
        entry = Entry(parent=None, text="", disabled=True)
        app = Application("t")
        app.add(entry)
        loop = app.test_loop()
        tag = _tag(loop.html, entry._id)
        assert 'aria-disabled="true"' in tag
        assert " disabled" in tag
        loop.stop()

    def test_disabled_container_emits_aria_disabled(self) -> None:
        """Antes Frame no emitía _render_attrs(): un contenedor deshabilitado
        era invisible para el CSS y para el árbol inerte."""
        panel = Frame(parent=None, disabled=True)
        app = Application("t")
        app.add(panel)
        loop = app.test_loop()
        tag = _tag(loop.html, panel._id)
        assert 'aria-disabled="true"' in tag
        loop.stop()

    def test_disabled_label_emits_aria_disabled(self) -> None:
        label = Label(parent=None, text="hi", disabled=True)
        app = Application("t")
        app.add(label)
        loop = app.test_loop()
        tag = _tag(loop.html, label._id)
        assert 'aria-disabled="true"' in tag
        loop.stop()

    def test_clearing_readonly_emits_remove_helper_not_empty_setattr(self) -> None:
        """``iskg_set_attr(id,"readonly","")`` *crea* el atributo: el input
        seguía bloqueado en el navegador aunque Python dijera ``normal``."""
        entry = Entry(parent=None, text="", readonly=True)
        app = Application("t")
        app.add(entry)
        loop = app.test_loop()
        loop.js_calls.clear()

        entry.readonly = False
        js = "".join(loop.js_calls)
        assert 'iskg_set_readonly("' in js and "false" in js
        # El helper viejo creaba el atributo en vez de borrarlo.
        assert 'iskg_set_attr("' not in js or ',"readonly",""' not in js
        loop.stop()

    def test_state_js_helpers_are_emitted(self) -> None:
        entry = Entry(parent=None, text="")
        app = Application("t")
        app.add(entry)
        loop = app.test_loop()
        loop.js_calls.clear()

        entry.state = "disabled"
        assert any('iskg_set_state("' in c and '"disabled"' in c for c in loop.js_calls)

        loop.js_calls.clear()
        entry.enabled = True
        assert any('iskg_set_enabled("' in c and "true" in c for c in loop.js_calls)
        loop.stop()

    def test_sync_emits_state_update_js(self) -> None:
        entry = Entry(parent=None, text="")
        app = Application("t")
        app.add(entry)
        loop = app.test_loop()
        # Sin flags no hay nada que sincronizar (el helper devuelve "").
        assert entry._render_attr_update_js() == ""

        entry.readonly = True
        js = entry._render_attr_update_js()
        assert 'iskg_set_readonly("' in js
        assert "iskg_set_enabled" not in js, "emite un flag que nunca se configuró"

        entry.enabled = False
        js = entry._render_attr_update_js()
        assert 'iskg_set_enabled("' in js and "false" in js
        assert 'iskg_set_readonly("' in js, "deshabilitar borró el flag readonly"
        assert entry.state == "disabled"
        loop.stop()


# ── 3. Eventos: el árbol inerte no responde ─────────────────────────────────


class TestInertTree:
    def test_is_inert_walks_up_the_parents(self) -> None:
        panel = Frame(parent=None)
        child = Button(parent=None, text="go")
        panel.add(child)
        assert child._is_inert() is False

        panel.enabled = False
        assert panel._is_inert() is True
        assert child._is_inert() is True, "el hijo de un contenedor inerte debe ser inerte"

        panel.enabled = True
        assert child._is_inert() is False

    def test_events_from_a_disabled_widget_do_not_reach_the_callback(self) -> None:
        app = Application("t")
        btn = Button(parent=None, text="go", command=lambda: None)
        app.add(btn)
        loop = app.test_loop()
        got: list[str] = []
        btn.bind("click", lambda d: got.append("click"))

        loop.fire(btn._id, "click", {})
        assert got == ["click"]

        btn.enabled = False
        loop.fire(btn._id, "click", {})
        assert got == ["click"], "un widget deshabilitado siguió emitiendo"

        btn.enabled = True
        loop.fire(btn._id, "click", {})
        assert got == ["click", "click"]
        loop.stop()

    def test_events_from_a_child_of_a_disabled_container_do_not_fire(self) -> None:
        app = Application("t")
        panel = Frame(parent=None)
        btn = Button(parent=None, text="go", command=lambda: None)
        panel.add(btn)
        app.add(panel)
        loop = app.test_loop()
        got: list[str] = []
        btn.bind("click", lambda d: got.append("click"))

        loop.fire(btn._id, "click", {})
        assert got == ["click"]

        panel.enabled = False
        loop.fire(btn._id, "click", {})
        assert got == ["click"], "el hijo siguió emitiendo dentro del contenedor deshabilitado"
        loop.stop()


# ── 4. Contenedor plano (flat=True) ─────────────────────────────────────────


class TestFlatContainers:
    def test_frame_defaults_to_the_chrome_class(self) -> None:
        f = Frame(parent=None)
        assert f.flat is False
        assert 'class="iskg-frame"' in f._render()

    @pytest.mark.parametrize("cls_factory", [Frame, HBox, VBox])
    def test_flat_renders_without_chrome(self, cls_factory: type[Frame]) -> None:
        f = cls_factory(parent=None, flat=True)
        assert f.flat is True
        html = f._render()
        assert 'class="iskg-frame iskg-frame-flat"' in html

    @pytest.mark.parametrize("cls_factory", [Box, HBox, VBox])
    def test_layout_containers_default_to_flat(self, cls_factory: type[Frame]) -> None:
        """iskg-fix.md #6: los contenedores de layout no llevan chrome.

        Un ``Frame`` decorativo sigue siendo decorativo; las cajas de layout
        (``Box``/``HBox``/``VBox``) arrancan planas y se puede volver al
        chrome con ``flat=False``.
        """
        b = cls_factory(parent=None)
        assert b.flat is True
        assert 'class="iskg-frame iskg-frame-flat"' in b._render()

    @pytest.mark.parametrize("cls_factory", [Box, HBox, VBox])
    def test_layout_containers_can_restore_the_chrome(self, cls_factory: type[Frame]) -> None:
        b = cls_factory(parent=None, flat=False)
        assert b.flat is False
        assert 'class="iskg-frame"' in b._render()

    def test_flat_is_a_layout_container_not_a_tk_frame(self) -> None:
        """Box/HBox/VBox heredan de Frame: ``flat`` les llega sin tocarlos."""
        box = HBox(parent=None, flat=True)
        assert isinstance(box, Frame)
        assert box.flat is True

    def test_runtime_toggle_emits_class_helper(self) -> None:
        f = Frame(parent=None)
        app = Application("t")
        app.add(f)
        loop = app.test_loop()
        loop.js_calls.clear()

        f.flat = True
        assert any('iskg_add_class("' in c and "iskg-frame-flat" in c for c in loop.js_calls)
        assert f.flat is True

        loop.js_calls.clear()
        f.config(flat=False)
        assert any('iskg_remove_class("' in c and "iskg-frame-flat" in c for c in loop.js_calls)
        assert f.flat is False
        loop.stop()

    def test_flat_constructor_and_config_agree(self) -> None:
        f = Frame(parent=None, flat=True)
        assert f.flat is True
        f.config(flat=False)
        assert f.flat is False
        f.config(flat=True)
        assert f.flat is True
