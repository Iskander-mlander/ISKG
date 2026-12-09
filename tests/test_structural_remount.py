"""Regresión para iskg-fix.md, defecto #4.

``add()``/``remove()``/``pack()``/``grid()``/``place()`` solo tocaban el árbol
de Python: el DOM seguía mostrando los hijos viejos (o ninguno). Ahora
re-renderizan el subárbol del contenedor con ``iskg_replace_widget``.

El re-render se omite cuando no hay ventana (la construcción de widgets no
paga por los renders que ``build_html()`` hará después) y cuando el cambio no
altera el HTML (``pack()`` repetido con los mismos argumentos).
"""

from __future__ import annotations

from iskg import Application, Button, Frame, Label
from tests.conftest import DomWindow


def _tree() -> tuple[Application, Frame]:
    app = Application("structural")
    frame = Frame()
    app.add(frame)
    return app, frame


def _live(app: Application, mounted: set[str]) -> DomWindow:
    """Attach a window that answers DOM queries for *mounted* ids."""
    window = DomWindow(mounted)
    app._window = window
    return window


class TestAddRemove:
    def test_add_renders_new_child_in_parent(self):
        app, frame = _tree()
        loop = app.test_loop()
        try:
            window = _live(app, {frame._id})

            child = Label("nuevo", parent=frame)

            js = "".join(window.js_calls)
            assert f'iskg_replace_widget("{frame._id}"' in js
            # El payload va serializado con JSON: las comillas del atributo
            # id aparecen escapadas.
            assert f'id=\\"{child._id}\\"' in js
        finally:
            loop.stop()

    def test_add_rebinds_the_new_child_handlers(self):
        app, frame = _tree()
        loop = app.test_loop()
        try:
            window = _live(app, {frame._id})

            button = Button("B", parent=frame, command=lambda: None)

            js = "".join(window.js_calls)
            assert f'iskg_bridge_event("{button._id}","click","")' in js
        finally:
            loop.stop()

    def test_remove_drops_child_from_parent_html(self):
        app, frame = _tree()
        loop = app.test_loop()
        try:
            window = _live(app, {frame._id})
            child = Label("x", parent=frame)
            child.pack()
            window.js_calls.clear()

            frame.remove(child)

            js = "".join(window.js_calls)
            assert f'iskg_replace_widget("{frame._id}"' in js
            assert f'id=\\"{child._id}\\"' not in js
            assert child._parent is None
        finally:
            loop.stop()

    def test_removed_child_can_be_added_back(self):
        app, frame = _tree()
        loop = app.test_loop()
        try:
            window = _live(app, {frame._id})
            child = Label("x", parent=frame)
            child.pack()
            frame.remove(child)
            window.js_calls.clear()

            frame.add(child)

            js = "".join(window.js_calls)
            assert f'iskg_replace_widget("{frame._id}"' in js
            assert f'id=\\"{child._id}\\"' in js
        finally:
            loop.stop()

    def test_destroy_does_not_re_render_the_parent(self):
        """``destroy()`` ya borra su elemento vía ``iskg_cleanup``."""
        app, frame = _tree()
        loop = app.test_loop()
        try:
            window = _live(app, {frame._id})
            child = Label("x", parent=frame)
            child.pack()
            window.js_calls.clear()

            child.destroy()

            js = "".join(window.js_calls)
            assert "iskg_replace_widget" not in js
            assert f'iskg_cleanup("{child._id}")' in js
            assert child not in frame._children
        finally:
            loop.stop()

    def test_add_to_hidden_parent_defers_until_show(self):
        """Añadir a un contenedor omitido no debe romper ni aparecer a medias.

        El ancestro montado se re-renderiza, pero la subárbol sigue oculta;
        al hacer ``show()`` el montaje (#3) ya incluye el hijo nuevo.
        """
        app = Application("structural")
        root = Frame()
        hidden = Frame(parent=root, hidden=True)  # skip_hidden lo omite
        app.add(root)
        loop = app.test_loop()
        try:
            window = _live(app, {root._id})

            child = Label("y", parent=hidden)

            js = "".join(window.js_calls)
            assert f'iskg_replace_widget("{root._id}"' in js
            assert f'id=\\"{child._id}\\"' not in js

            window.js_calls.clear()
            hidden.show()

            js = "".join(window.js_calls)
            assert f'iskg_replace_widget("{root._id}"' in js
            assert f'id=\\"{child._id}\\"' in js
        finally:
            loop.stop()


class TestRelayout:
    def test_pack_re_renders_parent_with_layout_styles(self):
        app, frame = _tree()
        loop = app.test_loop()
        try:
            window = _live(app, {frame._id})
            child = Label("x", parent=frame)
            window.js_calls.clear()

            child.pack(side="left")

            js = "".join(window.js_calls)
            assert f'iskg_replace_widget("{frame._id}"' in js
            assert "flex-shrink:0" in js
        finally:
            loop.stop()

    def test_repeated_pack_with_same_args_does_not_re_render(self):
        app, frame = _tree()
        loop = app.test_loop()
        try:
            window = _live(app, {frame._id})
            child = Label("x", parent=frame)
            child.pack(side="left")
            window.js_calls.clear()

            child.pack(side="left")

            assert "iskg_replace_widget" not in "".join(window.js_calls)
        finally:
            loop.stop()

    def test_place_re_renders_parent(self):
        app, frame = _tree()
        loop = app.test_loop()
        try:
            window = _live(app, {frame._id})
            child = Label("x", parent=frame)
            window.js_calls.clear()

            child.place(x=10, y=20, width=50, height=30)

            js = "".join(window.js_calls)
            assert f'iskg_replace_widget("{frame._id}"' in js
            assert "position:absolute" in js
        finally:
            loop.stop()

    def test_grid_re_renders_parent(self):
        app, frame = _tree()
        loop = app.test_loop()
        try:
            window = _live(app, {frame._id})
            child = Label("x", parent=frame)
            window.js_calls.clear()

            child.grid(row=1, column=2, sticky="nsew")

            js = "".join(window.js_calls)
            assert f'iskg_replace_widget("{frame._id}"' in js
            assert "grid-column" in js
        finally:
            loop.stop()


class TestNoWindow:
    def test_construction_emits_no_re_render(self):
        """Sin ventana no hay nada que actualizar: ``build_html`` lo hará."""
        app, frame = _tree()
        child = Label("x", parent=frame)
        child.pack()

        assert app._window is None
        loop = app.test_loop()
        try:
            assert "iskg_replace_widget" not in "".join(loop.js_calls)
            assert f'id="{child._id}"' in loop.html
        finally:
            loop.stop()

    def test_layout_change_without_window_is_recorded_for_initial_html(self):
        app, frame = _tree()
        child = Label("x", parent=frame)
        child.pack(side="left")

        assert app._window is None
        assert "flex-shrink:0" in app._build_html()
