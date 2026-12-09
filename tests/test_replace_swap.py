"""Regresión para iskg-fix.md, defecto #14 — replace_child() y swap().

``remove()`` + ``add()`` no bastaba para sustituir o intercambiar hijos:
el hijo nuevo quedaba al final de la lista y perdía el layout (celda de
grid, side de pack). ``replace_child()`` ocupa el hueco conservando el
layout; ``swap()`` intercambia posición **y** layout.

    python -m pytest tests/test_replace_swap.py -v
"""

from __future__ import annotations

import pytest

from iskg import Application, Button, Frame, Label
from tests.conftest import DomWindow


def _tree() -> tuple[Application, Frame]:
    app = Application("replace-swap")
    frame = Frame()
    app.add(frame)
    return app, frame


def _live(app: Application, mounted: set[str]) -> DomWindow:
    """Attach a window that answers DOM queries for *mounted* ids."""
    window = DomWindow(mounted)
    app._window = window
    return window


# ── replace_child ───────────────────────────────────────────────────


class TestReplaceChild:
    def test_replace_keeps_the_slot(self):
        f = Frame()
        a = Label("a", parent=f)
        b = Label("b", parent=f)
        c = Label("c", parent=f)
        x = Label("x")

        out = f.replace_child(b, x)

        assert out is x  # mismo contrato de retorno que add()
        assert f._children == [a, x, c]
        assert x._parent is f
        assert b._parent is None

    def test_replace_transfers_grid_layout(self):
        f = Frame()
        old = Label("old", parent=f)
        old.grid(row=2, column=3, sticky="n")
        new = Label("new")

        f.replace_child(old, new)

        assert new._layout_mode == "grid"
        assert new._layout_info["row"] == 2
        assert new._layout_info["column"] == 3
        assert new._layout_info["sticky"] == "n"

    def test_replace_transfers_pack_layout(self):
        f = Frame()
        old = Label("old", parent=f)
        old.pack(side="left", fill="x", padx=7)
        new = Label("new")

        f.replace_child(old, new)

        assert new._layout_mode == "pack"
        assert new._layout_info["side"] == "left"
        assert new._layout_info["fill"] == "x"
        assert new._layout_info["padx"] == 7

    def test_replace_copies_layout_info_not_alias(self):
        f = Frame()
        old = Label("old", parent=f)
        old.grid(row=1, column=1)
        new = Label("new")
        f.replace_child(old, new)

        new.grid(row=9, column=9)  # re-layout del nuevo no toca al viejo
        assert old._layout_info["row"] == 1

    def test_replace_unknown_child_raises(self):
        f = Frame()
        with pytest.raises(ValueError, match="not a child"):
            f.replace_child(Label("stranger"), Label("new"))

    def test_replace_with_existing_child_raises(self):
        f = Frame()
        Label("a", parent=f)
        b = Label("b", parent=f)
        with pytest.raises(ValueError, match="already a child"):
            f.replace_child(f._children[0], b)

    def test_replace_same_widget_is_noop(self):
        f = Frame()
        a = Label("a", parent=f)
        assert f.replace_child(a, a) is a
        assert f._children == [a]

    def test_replace_detaches_new_from_its_old_parent(self):
        other = Frame()
        a = Label("a", parent=other)
        f = Frame()
        old = Label("old", parent=f)

        f.replace_child(old, a)

        assert a not in other._children
        assert a._parent is f
        assert f._children == [a]

    def test_replace_remounts_the_dom(self):
        app, frame = _tree()
        loop = app.test_loop()
        try:
            window = _live(app, {frame._id})
            old = Label("old", parent=frame)
            new = Label("new")
            window.js_calls.clear()

            frame.replace_child(old, new)

            js = "".join(window.js_calls)
            assert f'iskg_replace_widget("{frame._id}"' in js
            assert f'id=\\"{new._id}\\"' in js
            assert f'id=\\"{old._id}\\"' not in js
        finally:
            loop.stop()

    def test_replace_rebinds_handlers(self):
        app, frame = _tree()
        loop = app.test_loop()
        try:
            window = _live(app, {frame._id})
            old = Label("old", parent=frame)
            btn = Button("B", command=lambda: None)
            window.js_calls.clear()

            frame.replace_child(old, btn)

            js = "".join(window.js_calls)
            assert f'iskg_bridge_event("{btn._id}","click","")' in js
        finally:
            loop.stop()


# ── swap ────────────────────────────────────────────────────────────


class TestSwap:
    def test_swap_exchanges_positions(self):
        f = Frame()
        a = Label("a", parent=f)
        b = Label("b", parent=f)
        c = Label("c", parent=f)

        f.swap(a, c)

        assert f._children == [c, b, a]

    def test_swap_exchanges_grid_layout(self):
        f = Frame()
        a = Label("a", parent=f)
        a.grid(row=0, column=0)
        b = Label("b", parent=f)
        b.grid(row=1, column=1)

        f.swap(a, b)

        assert (a._layout_info["row"], a._layout_info["column"]) == (1, 1)
        assert (b._layout_info["row"], b._layout_info["column"]) == (0, 0)

    def test_swap_exchanges_pack_sides(self):
        f = Frame()
        a = Label("a", parent=f)
        a.pack(side="left")
        b = Label("b", parent=f)
        b.pack(side="top")

        f.swap(a, b)

        assert a._layout_info["side"] == "top"
        assert b._layout_info["side"] == "left"

    def test_swap_layout_none_children_only_reorders(self):
        f = Frame()
        a = Label("a", parent=f)
        b = Label("b", parent=f)
        assert a._layout_mode is None and b._layout_mode is None

        f.swap(a, b)

        assert f._children == [b, a]
        assert a._layout_mode is None

    def test_swap_same_widget_is_noop(self):
        f = Frame()
        a = Label("a", parent=f)
        f.swap(a, a)
        assert f._children == [a]

    @pytest.mark.parametrize("which", ["first", "second"])
    def test_swap_unknown_raises(self, which: str):
        f = Frame()
        a = Label("a", parent=f)
        stranger = Label("stranger")
        args = (stranger, a) if which == "first" else (a, stranger)
        with pytest.raises(ValueError, match="not a child"):
            f.swap(*args)

    def test_swap_remounts_the_dom_in_new_order(self):
        app, frame = _tree()
        loop = app.test_loop()
        try:
            window = _live(app, {frame._id})
            a = Label("a", parent=frame)
            b = Label("b", parent=frame)
            window.js_calls.clear()

            frame.swap(a, b)

            js = "".join(window.js_calls)
            assert f'iskg_replace_widget("{frame._id}"' in js
            # El payload JSON del re-render lleva a en la posición de b.
            assert js.index(b._id) < js.index(a._id)
        finally:
            loop.stop()
