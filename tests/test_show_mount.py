"""Regresión para iskg-fix.md, defectos #3 y #7.

``Frame(skip_hidden=True)`` (el default) omite los hijos ocultos del HTML, así
que ``show()`` no tenía nada que alternar: ``iskg_set_visible`` operaba sobre
un elemento inexistente y el panel quedaba vacío.

Ahora ``visible = True`` comprueba si el elemento está en el DOM y, si no lo
está, vuelve a renderizar el ancestro montado más profundo (insertando la
subárbol completo y re-vinculando sus handlers).
"""

from __future__ import annotations

import json
import re

from iskg import Application, Button, Frame, Label


class _DomWindow:
    """Ventana falsa que responde las consultas de DOM como un navegador.

    A diferencia de ``_TestWindow`` (que devuelve ``None`` a todo), devuelve
    ``True``/``False`` para ``!!document.getElementById(...)`` y el id montado
    para la sonda de ancestros, de modo que se ejercite la ruta de montaje.
    """

    def __init__(self, mounted: set[str]) -> None:
        self.mounted = mounted
        self.js_calls: list[str] = []

    def evaluate_js(self, js: str) -> bool | str | None:
        self.js_calls.append(js)
        if js.startswith("!!document.getElementById("):
            return js.split('"')[1] in self.mounted
        if js.startswith("(function(ids)"):
            # La sonda termina en el array JSON de ids: (fn)(["iw1","iw2"])
            match = re.search(r"(\[[^\]]*\])\)$", js)
            if match is None:
                return None
            for widget_id in json.loads(match.group(1)):
                if widget_id in self.mounted:
                    return widget_id
            return ""
        return None

    def destroy(self) -> None:
        pass


def _tree():
    """root Frame con un hijo oculto (omitido del HTML) y un botón visible."""
    app = Application("show-mount")
    root = Frame()
    hidden = Label("hidden", parent=root, hidden=True)
    button = Button("B", parent=root, command=lambda: None)
    app.add(root)
    return app, root, hidden, button


class TestMountOnShow:
    def test_hidden_child_is_omitted_from_html(self):
        app, _, hidden, button = _tree()
        loop = app.test_loop()
        try:
            # El id aparece en el JS de init aunque el widget no se renderice,
            # así que la comprobación es sobre el atributo id del HTML.
            assert f'id="{hidden._id}"' not in loop.html
            assert f'id="{button._id}"' in loop.html
        finally:
            loop.stop()

    def test_show_mounts_omitted_child(self):
        app, root, hidden, button = _tree()
        loop = app.test_loop()
        try:
            window = _DomWindow({root._id, button._id})
            app._window = window

            hidden.show()

            joined = "".join(window.js_calls)
            # Se re-renderiza el ancestro montado más profundo...
            assert f'iskg_replace_widget("{root._id}"' in joined
            # ...y su HTML nuevo ya contiene al hijo que faltaba (el payload
            # va serializado con JSON, por eso las comillas escapadas).
            assert f'id=\\"{hidden._id}\\"' in joined
            assert hidden.visible is True
        finally:
            loop.stop()

    def test_show_rebinds_sibling_handlers(self):
        """El reemplazo de HTML debe re-vincular también a los descendientes.

        ``rerender()``/``_build_rerender_js`` solo re-ejecuta el init JS del
        widget reemplazado; si el montaje hiciera lo mismo, los hermanos
        (p. ej. el botón) perderían su ``onclick`` en silencio.
        """
        app, root, hidden, button = _tree()
        loop = app.test_loop()
        try:
            window = _DomWindow({root._id, button._id})
            app._window = window

            hidden.show()

            joined = "".join(window.js_calls)
            assert "onclick=function" in joined
            assert f'iskg_bridge_event("{button._id}","click","")' in joined
        finally:
            loop.stop()

    def test_config_visible_true_also_mounts(self):
        app, root, hidden, button = _tree()
        loop = app.test_loop()
        try:
            window = _DomWindow({root._id, button._id})
            app._window = window

            hidden.config(visible=True)

            assert hidden.visible is True, "config(visible=...) debe sincronizar hidden"
            assert f'iskg_replace_widget("{root._id}"' in "".join(window.js_calls)
        finally:
            loop.stop()

    def test_show_without_running_app_updates_next_render(self):
        app, _, hidden, _ = _tree()
        assert app._window is None  # sin ventana: nada que sondear ni montar

        hidden.show()

        loop = app.test_loop()
        try:
            assert f'id="{hidden._id}"' in loop.html
        finally:
            loop.stop()


class TestNoSpuriousRerender:
    def test_show_display_none_widget_only_toggles(self):
        """Con ``skip_hidden=False`` el elemento existe: nada que montar."""
        app = Application("show-display-none")
        root = Frame(skip_hidden=False)
        child = Label("h", parent=root, hidden=True)
        app.add(root)
        loop = app.test_loop()
        try:
            window = _DomWindow({root._id, child._id})
            app._window = window

            child.show()

            joined = "".join(window.js_calls)
            assert "iskg_replace_widget" not in joined
            assert f'iskg_set_visible("{child._id}",true)' in joined
        finally:
            loop.stop()

    def test_show_already_visible_widget_does_not_probe(self):
        app, root, hidden, button = _tree()
        loop = app.test_loop()
        try:
            window = _DomWindow({root._id, hidden._id, button._id})
            app._window = window

            button.show()  # ya visible: sin transición, sin sonda de DOM

            joined = "".join(window.js_calls)
            assert "iskg_replace_widget" not in joined
            assert "!!document.getElementById" not in joined
            assert f'iskg_set_visible("{button._id}",true)' in joined
        finally:
            loop.stop()

    def test_unanswered_probe_keeps_old_behaviour(self):
        """Si la sonda de DOM no responde, ``show()`` no debe re-renderizar."""
        app, _, hidden, _ = _tree()
        loop = app.test_loop()  # _TestWindow devuelve None a todo
        try:
            hidden.show()

            joined = "".join(loop.js_calls)
            assert "iskg_replace_widget" not in joined
            assert f'iskg_set_visible("{hidden._id}",true)' in joined
        finally:
            loop.stop()

    def test_hide_then_show_on_mounted_widget_does_not_rerender(self):
        app, root, hidden, button = _tree()
        loop = app.test_loop()
        try:
            window = _DomWindow({root._id, hidden._id, button._id})
            app._window = window

            hidden.show()  # ya montado (sonda → True)
            window.js_calls.clear()
            hidden.hide()
            hidden.show()

            joined = "".join(window.js_calls)
            assert "iskg_replace_widget" not in joined
            assert f'iskg_set_visible("{hidden._id}",false)' in joined
            assert f'iskg_set_visible("{hidden._id}",true)' in joined
        finally:
            loop.stop()


class TestFindMountedAncestor:
    def test_returns_deepest_mounted_ancestor(self):
        app = Application("ancestor")
        root = Frame()
        mid = Frame(parent=root)
        child = Label("h", parent=mid, hidden=True)
        app.add(root)
        loop = app.test_loop()
        try:
            window = _DomWindow({root._id, mid._id})
            app._window = window

            assert child._find_mounted_ancestor() is mid
        finally:
            loop.stop()

    def test_walks_past_unmounted_ancestors(self):
        app = Application("ancestor")
        root = Frame()
        mid = Frame(parent=root)
        child = Label("h", parent=mid, hidden=True)
        app.add(root)
        loop = app.test_loop()
        try:
            window = _DomWindow({root._id})
            app._window = window

            assert child._find_mounted_ancestor() is root
        finally:
            loop.stop()

    def test_returns_none_when_nothing_is_mounted(self):
        app = Application("ancestor")
        root = Frame()
        child = Label("h", parent=root, hidden=True)
        app.add(root)
        loop = app.test_loop()
        try:
            app._window = _DomWindow(set())

            assert child._find_mounted_ancestor() is None
            # Sin ancestro montado no hay nada que re-renderizar: show() no
            # debe lanzar ni emitir JS basura.
            child.show()
        finally:
            loop.stop()
