"""Regresión para iskg-fix.md, defectos #1 y #2.

``Widget.add()`` solo aceptaba ``child``: ``frame.add(widget, expand=True)``
lanzaba ``TypeError`` y no había forma de pedirle a un ``Frame`` que
distribuyera su espacio extra entre sus hijos (solo ``Box`` lo hacía).

Ahora ``add(expand=True)`` aplica el mismo layout que
``child.pack(expand=True)``, fusionándolo con un layout pack existente en vez
de resetearlo, y dejando intactos los hijos ya posicionados con ``grid()`` /
``place()``.
"""

from __future__ import annotations

import warnings

import pytest

from iskg import Application, Frame, Label
from tests.conftest import DomWindow


def _style_of(html: str, widget_id: str) -> str:
    """Atributo ``style`` de la etiqueta de apertura de *widget_id*."""
    return html.split(f'id="{widget_id}"', 1)[1].split(">", 1)[0]


class TestAddExpandSignature:
    def test_add_accepts_expand(self):
        frame = Frame()
        child = Label("x")

        frame.add(child, expand=True)

        assert child in frame._children
        assert child._parent is frame
        assert child._layout_mode == "pack"
        assert child._layout_info["expand"] is True

    def test_expand_is_keyword_only(self):
        """El segundo parámetro posicional no existe: no debe sorprender."""
        frame = Frame()
        child = Label("x")
        with pytest.raises(TypeError):
            frame.add(child, True)  # type: ignore[misc]

    def test_add_without_expand_leaves_grid_layout_untouched(self):
        frame = Frame()
        child = Label("x", parent=frame)
        child.grid(row=1, column=2, sticky="nsew")

        frame.add(child)  # ya presente: no-op

        assert child._layout_mode == "grid"
        assert child._layout_info["row"] == 1
        assert child._layout_info["sticky"] == "nsew"

    def test_expand_merges_into_existing_pack_layout(self):
        """``pack(expand=True)`` a secas resetearía side/fill/padding."""
        frame = Frame()
        child = Label("x", parent=frame)
        child.pack(side="left", fill="y", padx=7, pady=(1, 2), anchor="w")

        frame.add(child, expand=True)

        li = child._layout_info
        assert li["expand"] is True
        assert li["side"] == "left"
        assert li["fill"] == "y"
        assert li["padx"] == 7
        assert li["pady"] == (1, 2)
        assert li["anchor"] == "w"

    def test_expand_is_idempotent(self):
        frame = Frame()
        child = Label("x", parent=frame)

        frame.add(child, expand=True)
        frame.add(child, expand=True)

        assert frame._children == [child]
        assert child._layout_info["expand"] is True

    def test_expand_ignored_for_grid_child_without_warning(self):
        """Un hijo en grid se estira con ``sticky``; pack lo cazaría."""
        frame = Frame()
        child = Label("x", parent=frame)
        child.grid(row=0, column=0)

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            frame.add(child, expand=True)

        assert not caught
        assert child._layout_mode == "grid"


class TestFrameDistributesSpace:
    """iskg-fix.md #2: un ``Frame`` debe poder estirar a sus hijos."""

    def test_expand_child_gets_flex_in_frame_html(self):
        frame = Frame()
        child = Label("x")

        frame.add(child, expand=True)

        style = _style_of(frame._render(), child._id)
        assert "flex:1" in style

    def test_child_without_expand_stays_natural(self):
        frame = Frame()
        child = Label("x")

        frame.add(child)

        style = _style_of(frame._render(), child._id)
        assert "flex:1" not in style


class TestLiveDom:
    def test_expand_change_re_renders_parent(self):
        app = Application("expand")
        frame = Frame()
        app.add(frame)
        loop = app.test_loop()
        try:
            window = DomWindow({frame._id})
            app._window = window
            child = Label("x", parent=frame)
            child.pack(side="left")
            window.js_calls.clear()

            frame.add(child, expand=True)

            joined = "".join(window.js_calls)
            assert f'iskg_replace_widget("{frame._id}"' in joined
        finally:
            loop.stop()

    def test_repeated_expand_emits_no_dom_js(self):
        """El mismo ``expand=True`` dos veces no debe pagar un render."""
        app = Application("expand")
        frame = Frame()
        app.add(frame)
        loop = app.test_loop()
        try:
            window = DomWindow({frame._id})
            app._window = window
            child = Label("x", parent=frame)
            child.pack(expand=True)
            window.js_calls.clear()

            frame.add(child, expand=True)

            assert "iskg_replace_widget" not in "".join(window.js_calls)
        finally:
            loop.stop()

    def test_fresh_child_with_expand_renders_container_once(self):
        """add() de un hijo nuevo con expand: una sola re-renderización."""
        app = Application("expand")
        frame = Frame()
        app.add(frame)
        loop = app.test_loop()
        try:
            window = DomWindow({frame._id})
            app._window = window

            child = Label("nuevo")
            frame.add(child, expand=True)

            replaces = [c for c in window.js_calls if c.startswith("iskg_replace_widget")]
            assert len(replaces) == 1
            # El payload ya lleva al hijo con su layout expandido (las
            # comillas del atributo id van escapadas por la serialización
            # JSON del payload).
            child_style = replaces[0].split(f'id=\\"{child._id}\\"', 1)[1].split(">", 1)[0]
            assert "flex:1" in child_style
        finally:
            loop.stop()
