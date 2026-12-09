"""Tests for iskg.base — Widget base class and layout engines."""

import warnings
from unittest.mock import Mock, patch

import pytest

from iskg import Application, Button, Slider
from iskg.base import _KNOWN_BRIDGE_EVENTS, Widget, _new_id, _validate_css_value

# ── Helper: concrete widget for testing ─────────────────────────────


class _ConcreteWidget(Widget):
    """Minimal concrete Widget subclass for testing (no extra rendering)."""


class _WidgetWithRender(_ConcreteWidget):
    def _render(self) -> str:
        style = self._render_style()
        if self._layout_mode in ("grid", "pack"):
            return f'<div id="{self._id}" style="{style}"></div>'
        return f'<span id="{self._id}" style="{style}">text</span>'


class _WidgetWithUpdateJs(_ConcreteWidget):
    def _render_update_js(self) -> str:
        return "custom_update_js();"


# ── _new_id / _validate_css_value ───────────────────────────────────


def test_new_id_increments():
    ids = {_new_id() for _ in range(5)}
    assert len(ids) == 5
    assert all(i.startswith("iw") for i in ids)


def test_validate_css_value_px_key_string_no_digits():
    with pytest.warns(UserWarning, match="Numeric CSS key"):
        _validate_css_value("padding", "px")  # no digits → warns


def test_validate_css_value_px_key_none():
    _validate_css_value("padding", None)  # no warn


def test_validate_css_value_px_key_number():
    _validate_css_value("padding", 10)  # no warn


def test_validate_css_value_non_px_key():
    _validate_css_value("bg", "red")  # no warn


# ── Widget.__init__ ──────────────────────────────────────────────────


class TestWidgetInit:
    def test_creates_id(self):
        w = _ConcreteWidget()
        assert w._id.startswith("iw")

    def test_default_attributes(self):
        w = _ConcreteWidget()
        assert w._parent is None
        assert w._children == []
        assert w._config_dict == {}
        assert w._layout_mode is None
        assert w._layout_info == {}
        assert w._destroyed is False

    def test_parent_adds_child(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget(parent=parent)
        assert child._parent is parent
        assert child in parent._children

    def test_config_state(self):
        w = _ConcreteWidget(state="disabled")
        assert w._config_dict["state"] == "disabled"
        assert w._config_dict["disabled"] is True

    def test_config_font_string(self):
        w = _ConcreteWidget(font="16px Arial")
        assert w._config_dict["font"] == "16px Arial"

    def test_config_font_tuple(self):
        w = _ConcreteWidget(font=("Helvetica", 14, "bold"))
        assert w._config_dict.get("font-family") == "Helvetica"
        assert w._config_dict.get("font-size") == 14
        assert w._config_dict.get("font-weight") == "bold"

    def test_config_textvariable(self):
        mock_var = Mock()
        mock_var._widgets = []
        w = _ConcreteWidget(textvariable=mock_var)
        assert w._textvariable is mock_var
        assert w in mock_var._widgets

    def test_config_textvariable_none(self):
        w = _ConcreteWidget(textvariable=None)
        assert w._textvariable is None

    def test_config_variable(self):
        mock_var = Mock()
        mock_var._widgets = []
        w = _ConcreteWidget(variable=mock_var)
        assert w._variable is mock_var
        assert w in mock_var._widgets

    def test_config_tooltip(self):
        w = _ConcreteWidget(tooltip="Help text")
        assert w._config_dict["tooltip"] == "Help text"

    def test_config_generic(self):
        w = _ConcreteWidget(padding=10, bg="red")
        assert w._config_dict["padding"] == 10

    def test_type_validation_raises_on_init(self):
        with pytest.raises(TypeError):
            _ConcreteWidget(visible="yes")

    def test_type_validation_passes_valid(self):
        _ConcreteWidget(visible=True, text="hi", width=100)

    def test_type_validation_accepts_none(self):
        _ConcreteWidget(visible=None, text=None, width=None)

    def test_type_validation_unknown_key_skipped(self):
        _ConcreteWidget(some_unknown_key="any value")

    def test_underscore_to_hyphen(self):
        w = _ConcreteWidget(font_size=18)
        assert w._config_dict.get("font-size") == 18


# ── Properties: app, parent, widget_id ──────────────────────────────


class TestWidgetProperties:
    def test_widget_id(self):
        w = _ConcreteWidget()
        assert w.widget_id == w._id

    def test_parent_property(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget(parent=parent)
        assert child.parent is parent

    def test_parent_none(self):
        w = _ConcreteWidget()
        assert w.parent is None

    def test_app_none(self):
        w = _ConcreteWidget()
        assert w.app is None

    def test_app_from_parent(self):
        parent = _ConcreteWidget()
        parent._app = "app_instance"
        child = _ConcreteWidget(parent=parent)
        assert child.app == "app_instance"

    def test_app_direct(self):
        w = _ConcreteWidget()
        w._app = "app_instance"
        assert w.app == "app_instance"

    def test_app_setter(self):
        """iskg-fix.md #8: setter público — reemplaza al hack ``widget._app = app``."""
        w = _ConcreteWidget()
        app = object()
        w.app = app
        assert w.app is app
        assert w._app is app

    def test_app_setter_resolves_for_descendants(self):
        """Los hijos resuelven la app por la cadena de padres."""
        parent = _ConcreteWidget()
        child = _ConcreteWidget(parent=parent)
        app = object()
        parent.app = app
        assert child.app is app

    def test_app_setter_detach(self):
        w = _ConcreteWidget()
        w.app = object()
        w.app = None
        assert w.app is None

    def test_app_kwarg_in_init(self):
        """iskg-fix.md #8: ``super().__init__(app=...)`` sin fugas al config."""
        app = object()
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            w = _ConcreteWidget(app=app)
        assert w.app is app
        assert "app" not in w._config_dict

    def test_app_via_config(self):
        # Mock(_running=False): config() al final llama _sync(), que lee
        # _running de la app.
        w = _ConcreteWidget()
        app = Mock(_running=False)
        w.config(app=app)
        assert w.app is app
        assert "app" not in w._config_dict


# ── add / remove children ────────────────────────────────────────────


class TestAddRemove:
    def test_add_sets_parent(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget()
        parent.add(child)
        assert child._parent is parent
        assert child in parent._children

    def test_add_idempotent(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget()
        parent.add(child)
        parent.add(child)  # second add — no-op
        assert len(parent._children) == 1

    def test_add_returns_the_child(self):
        """iskg-fix.md #10: ``Widget.add`` devuelve el hijo, como ``Box.add``."""
        parent = _ConcreteWidget()
        child = _ConcreteWidget()
        assert parent.add(child) is child

    def test_add_returns_the_child_when_already_present(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget()
        parent.add(child)
        assert parent.add(child) is child  # no-op, pero el contrato se mantiene

    def test_add_chains(self):
        """Encadenamiento: ``parent.add(a).add(b)`` añade b dentro de a."""
        parent = _ConcreteWidget()
        a = _ConcreteWidget()
        b = _ConcreteWidget()
        parent.add(a).add(b)
        assert a in parent._children
        assert b in a._children

    def test_add_with_app_registers_handler(self):
        parent = _ConcreteWidget()
        parent._app = Mock()
        parent._app._running = True
        child = _ConcreteWidget()
        with patch("iskg.app._HANDLERS", {}):
            parent.add(child)
            assert child._app is parent._app

    def test_remove_removes_parent(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget()
        parent.add(child)
        parent.remove(child)
        assert child._parent is None
        assert child not in parent._children

    def test_remove_not_present(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget()
        parent.remove(child)  # should not raise


# ── pack ─────────────────────────────────────────────────────────────


class TestPack:
    def test_pack_defaults(self):
        w = _ConcreteWidget()
        w.pack()
        assert w._layout_mode == "pack"
        assert w._layout_info["side"] == "top"
        assert w._layout_info["fill"] == "none"
        assert w._layout_info["expand"] is False

    def test_pack_custom(self):
        w = _ConcreteWidget()
        w.pack(side="left", fill="x", expand=True, padx=5, pady=10, anchor="center")
        assert w._layout_info["side"] == "left"
        assert w._layout_info["fill"] == "x"
        assert w._layout_info["expand"] is True
        assert w._layout_info["padx"] == 5
        assert w._layout_info["pady"] == 10

    def test_pack_reparents(self):
        parent1 = _ConcreteWidget()
        parent2 = _ConcreteWidget()
        child = _ConcreteWidget(parent=parent1)
        child.pack(in_=parent2)
        assert child._parent is parent2
        assert child not in parent1._children

    def test_pack_warns_layout_mismatch(self):
        w = _ConcreteWidget()
        w.grid()  # first layout
        with pytest.warns(UserWarning, match="pack.*grid"):
            w.pack()

    def test_pack_removes_hidden(self):
        w = _ConcreteWidget()
        w._config_dict["hidden"] = True
        w.pack()
        assert "hidden" not in w._config_dict

    def test_pack_returns_self(self):
        w = _ConcreteWidget()
        assert w.pack() is w


# ── grid ─────────────────────────────────────────────────────────────


class TestGrid:
    def test_grid_defaults(self):
        w = _ConcreteWidget()
        w.grid()
        assert w._layout_mode == "grid"
        assert w._layout_info["row"] == 0
        assert w._layout_info["column"] == 0
        assert w._layout_info["sticky"] == ""

    def test_grid_custom(self):
        w = _ConcreteWidget()
        w.grid(row=2, column=3, rowspan=2, columnspan=3, sticky="nsew", padx=4, pady=5)
        assert w._layout_info["row"] == 2
        assert w._layout_info["column"] == 3
        assert w._layout_info["rowspan"] == 2
        assert w._layout_info["columnspan"] == 3
        assert w._layout_info["sticky"] == "nsew"

    def test_grid_warns_mismatch(self):
        w = _ConcreteWidget()
        w.pack()
        with pytest.warns(UserWarning, match="grid.*pack"):
            w.grid()

    def test_grid_removes_hidden_and_saved(self):
        w = _ConcreteWidget()
        w._config_dict["hidden"] = True
        w._config_dict["_grid_saved"] = {"row": 0}
        w.grid()
        assert "hidden" not in w._config_dict
        assert "_grid_saved" not in w._config_dict

    def test_grid_returns_self(self):
        w = _ConcreteWidget()
        assert w.grid() is w


# ── place ────────────────────────────────────────────────────────────


class TestPlace:
    def test_place_defaults(self):
        w = _ConcreteWidget()
        w.place()
        assert w._layout_mode == "place"
        assert w._layout_info["x"] == 0
        assert w._layout_info["y"] == 0

    def test_place_custom(self):
        w = _ConcreteWidget()
        w.place(x=10, y=20, width=100, height=50, anchor="center")
        assert w._layout_info["x"] == 10
        assert w._layout_info["y"] == 20
        assert w._layout_info["width"] == 100
        assert w._layout_info["height"] == 50

    def test_place_warns_mismatch(self):
        w = _ConcreteWidget()
        w.grid()
        with pytest.warns(UserWarning, match="place.*grid"):
            w.place()

    def test_place_returns_self(self):
        w = _ConcreteWidget()
        assert w.place() is w


# ── grid_remove / grid_forget ────────────────────────────────────────


class TestGridRemoveForget:
    def test_grid_remove(self):
        w = _ConcreteWidget()
        w.grid(row=1)
        w.grid_remove()
        assert w._config_dict["hidden"] is True
        assert w._config_dict["_grid_saved"]["row"] == 1

    def test_grid_forget(self):
        w = _ConcreteWidget()
        w.grid(row=1)
        w.grid_forget()
        assert w._config_dict["hidden"] is True
        assert "_grid_saved" not in w._config_dict


# ── config ───────────────────────────────────────────────────────────


class TestConfig:
    def test_config_state(self):
        w = _ConcreteWidget()
        w.config(state="disabled")
        assert w._config_dict["state"] == "disabled"

    def test_config_visible_true(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        with patch("iskg.app._HANDLERS", {}):
            w.config(visible=True)

    def test_config_visible_false(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        with patch("iskg.app._HANDLERS", {}):
            w.config(visible=False)

    def test_config_font(self):
        w = _ConcreteWidget()
        w.config(font="14px sans-serif")
        assert w._config_dict["font"] == "14px sans-serif"

    def test_config_textvariable(self):
        mock_var = Mock()
        mock_var._widgets = []
        w = _ConcreteWidget()
        w.config(textvariable=mock_var)
        assert w._textvariable is mock_var
        assert w in mock_var._widgets

    def test_config_variable(self):
        mock_var = Mock()
        mock_var._widgets = []
        w = _ConcreteWidget()
        w.config(variable=mock_var)
        assert w._variable is mock_var
        assert w in mock_var._widgets

    def test_config_tooltip(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w.config(tooltip="hover me")
        assert w._config_dict["tooltip"] == "hover me"

    def test_config_unknown_key_warns(self):
        w = _ConcreteWidget()
        with pytest.warns(UserWarning, match="Unknown config key"):
            w.config(bogus_key=42)

    def test_config_known_key_validates(self):
        w = _ConcreteWidget()
        w.config(padding="10")  # px key, string with digit — OK
        assert w._config_dict["padding"] == "10"

    def test_config_returns_self(self):
        w = _ConcreteWidget()
        assert w.config(fg="red") is w

    def test_config_custom_prop(self):
        w = _ConcreteWidget()
        w.config(**{"--my-var": "blue"})
        assert w._config_dict["--my-var"] == "blue"
        # custom props should not warn

    def test_config_type_validation_raises(self):
        w = _ConcreteWidget()
        with pytest.raises(TypeError):
            w.config(text=42)

    def test_config_type_validation_skips_none(self):
        w = _ConcreteWidget()
        w.config(width=None)  # should not raise


# ── cget / _get_cfg ──────────────────────────────────────────────────


def test_cget():
    w = _ConcreteWidget(fg="red")
    assert w.cget("fg") == "red"


def test_cget_missing():
    w = _ConcreteWidget()
    assert w.cget("nonexistent") is None


def test_get_cfg_hyphen():
    w = _ConcreteWidget(font_size=16)
    assert w._get_cfg("font-size") == 16


def test_get_cfg_underscore_fallback():
    w = _ConcreteWidget(**{"font-size": 16})
    assert w._get_cfg("font-size") == 16


def test_get_cfg_default():
    w = _ConcreteWidget()
    assert w._get_cfg("missing", "default") == "default"


# ── _eval_js ─────────────────────────────────────────────────────────


class TestEvalJs:
    def test_eval_js_not_running(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = False
        w._eval_js("some_js()")  # should not call app._eval_js
        w._app._eval_js.assert_not_called()

    def test_eval_js_running(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w._eval_js("some_js()")
        # win=None → routed to the main window (multi-window, 0.4.73)
        w._app._eval_js.assert_called_once_with("some_js()", win=None)

    def test_eval_js_no_app(self):
        w = _ConcreteWidget()
        w._eval_js("some_js()")  # should not raise


# ── execute_js (atajo público) ───────────────────────────────────────


class TestExecuteJs:
    def test_delegates_to_app(self):
        w = _ConcreteWidget()
        w._app = Mock()
        result = w.execute_js("some_js()")
        w._app.execute_js.assert_called_once_with("some_js()")
        assert result is w  # encadenable, como Application.execute_js

    def test_no_app_is_noop(self):
        w = _ConcreteWidget()
        assert w.execute_js("some_js()") is w  # should not raise

    def test_not_running_is_noop(self):
        # App real sin ventana (run()/test_loop() no se ha llamado): el
        # guard lo hace Application._eval_js, aquí solo importa que no
        # revienta y que devuelve el widget.
        app = Application()
        w = Button("b")
        app.add(w)
        assert w.execute_js("some_js()") is w

    def test_reaches_the_window_in_a_live_app(self):
        app = Application()
        w = Button("b")
        app.add(w)
        loop = app.test_loop()
        try:
            w.execute_js("window.__x=1;")
            assert "window.__x=1;" in loop.js_calls
        finally:
            loop.stop()


# ── _invoke_command (aridad del command) ───────────────────────────


class TestInvokeCommand:
    """iskg-fix.md #9: ``command`` acepta callbacks de 0 o 1 argumentos."""

    def test_zero_arg_callback_is_called_without_args(self):
        calls = []
        w = _ConcreteWidget()
        w._invoke_command(lambda: calls.append("0"), {"x": 1})
        assert calls == ["0"]

    def test_one_arg_callback_receives_the_payload(self):
        calls = []
        w = _ConcreteWidget()
        w._invoke_command(lambda ev: calls.append(ev), {"x": 1})
        assert calls == [{"x": 1}]

    def test_varargs_callback_receives_the_payload(self):
        calls = []
        w = _ConcreteWidget()
        w._invoke_command(lambda *a: calls.append(a), {"x": 1})
        assert calls == [({"x": 1},)]

    def test_optional_arg_callback_receives_the_payload(self):
        calls = []
        w = _ConcreteWidget()
        w._invoke_command(lambda ev=None: calls.append(ev), {"x": 1})
        assert calls == [{"x": 1}]

    def test_named_function_without_params(self):
        calls = []

        def save():
            calls.append("saved")

        w = _ConcreteWidget()
        w._invoke_command(save, None)
        assert calls == ["saved"]


# ── _set_font / _set_state ──────────────────────────────────────────


class TestSetFontState:
    def test_set_font_string(self):
        w = _ConcreteWidget()
        w._set_font("16px serif")
        assert w._config_dict["font"] == "16px serif"

    def test_set_font_list_full(self):
        w = _ConcreteWidget()
        w._set_font(["Arial", 12, "bold"])
        assert w._config_dict["font-family"] == "Arial"
        assert w._config_dict["font-size"] == 12
        assert w._config_dict["font-weight"] == "bold"

    def test_set_font_list_partial(self):
        w = _ConcreteWidget()
        w._set_font(["Courier"])
        assert w._config_dict["font-family"] == "Courier"
        assert "font-size" not in w._config_dict
        assert "font-weight" not in w._config_dict

    def test_set_font_tuple(self):
        w = _ConcreteWidget()
        w._set_font(("Monospace", 14))
        assert w._config_dict["font-family"] == "Monospace"
        assert w._config_dict["font-size"] == 14

    def test_set_state_normal(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w._set_state("normal")
        assert w._config_dict["disabled"] is False

    def test_set_state_disabled(self):
        w = _ConcreteWidget()
        w._set_state("disabled")
        assert w._config_dict["disabled"] is True

    def test_set_state_readonly(self):
        w = _ConcreteWidget()
        w._set_state("readonly")
        assert w._config_dict["disabled"] is False


# ── state / visible / width / height / cursor ──────────────────────


class TestStateProperties:
    def test_state_getter(self):
        w = _ConcreteWidget(state="disabled")
        assert w.state == "disabled"

    def test_state_getter_default(self):
        w = _ConcreteWidget()
        assert w.state == "normal"

    def test_state_setter(self):
        w = _ConcreteWidget()
        w.state = "readonly"
        assert w._config_dict["state"] == "readonly"

    def test_visible_getter_true(self):
        w = _ConcreteWidget()
        assert w.visible is True

    def test_visible_getter_false(self):
        w = _ConcreteWidget(hidden=True)
        assert w.visible is False

    def test_visible_setter_true(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w.visible = True
        assert w._config_dict["hidden"] is False

    def test_visible_setter_false(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w.visible = False
        assert w._config_dict["hidden"] is True

    def test_width_getter(self):
        w = _ConcreteWidget(width=200)
        assert w.width == 200

    def test_width_getter_none(self):
        w = _ConcreteWidget()
        assert w.width is None

    def test_width_setter(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w.width = 300
        assert w._config_dict["width"] == 300

    def test_width_setter_none(self):
        w = _ConcreteWidget(width=200)
        w._app = Mock()
        w._app._running = True
        w.width = None
        assert "width" not in w._config_dict

    def test_height_getter(self):
        w = _ConcreteWidget(height=100)
        assert w.height == 100

    def test_height_setter(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w.height = 150
        assert w._config_dict["height"] == 150

    def test_height_setter_none(self):
        w = _ConcreteWidget(height=100)
        w._app = Mock()
        w._app._running = True
        w.height = None
        assert "height" not in w._config_dict

    def test_cursor_getter(self):
        w = _ConcreteWidget(cursor="pointer")
        assert w.cursor == "pointer"

    def test_cursor_getter_default(self):
        w = _ConcreteWidget()
        assert w.cursor == "default"

    def test_cursor_setter(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w.cursor = "grab"
        assert w._config_dict["cursor"] == "grab"


# ── focus / takefocus / focus_next / focus_prev ─────────────────────


class TestFocus:
    def test_focus(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w.focus()

    def test_focus_set(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w.focus_set()

    def test_takefocus_getter(self):
        w = _ConcreteWidget()
        assert w.takefocus is False  # default for Widget

    def test_takefocus_setter(self):
        w = _ConcreteWidget()
        w.takefocus = True
        assert w._config_dict["takefocus"] is True

    def test_default_takefocus(self):
        w = _ConcreteWidget()
        assert w._default_takefocus() is False

    def test_tabindex_attr_true(self):
        assert Widget._tabindex_attr(True) == ' tabindex="0"'

    def test_tabindex_attr_false(self):
        assert Widget._tabindex_attr(False) == ""

    def test_collect_focusable(self):
        parent = _ConcreteWidget()
        parent.takefocus = True
        child = _ConcreteWidget(parent=parent)
        child.takefocus = True
        result = parent._collect_focusable()
        assert parent in result
        assert child in result

    def test_collect_focusable_skips_destroyed(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget(parent=parent)
        child._destroyed = True
        result = parent._collect_focusable()
        assert child not in result

    def test_focus_next(self):
        p = _ConcreteWidget()
        p.takefocus = True
        c1 = _ConcreteWidget(parent=p)
        c1.takefocus = True
        c2 = _ConcreteWidget(parent=p)
        c2.takefocus = True
        c1.focus_next()

    def test_focus_next_empty_chain(self):
        w = _ConcreteWidget()
        w.focus_next()  # should not raise

    def test_focus_next_value_error(self):
        w = _ConcreteWidget()
        w.takefocus = False
        c = _ConcreteWidget(parent=w)
        c.takefocus = True
        w.focus_next()  # self not in chain → picks chain[0]

    def test_focus_prev(self):
        p = _ConcreteWidget()
        p.takefocus = True
        c1 = _ConcreteWidget(parent=p)
        c1.takefocus = True
        c1.focus_prev()

    def test_focus_prev_empty_chain(self):
        w = _ConcreteWidget()
        w.focus_prev()  # should not raise

    def test_focus_prev_value_error(self):
        w = _ConcreteWidget()
        w.takefocus = False
        c = _ConcreteWidget(parent=w)
        c.takefocus = True
        w.focus_prev()  # self not in chain → picks chain[-1]

    def test_collect_focusable_into_destroyed(self):
        w = _ConcreteWidget()
        w._destroyed = True
        result = []
        w._collect_focusable_into(result)
        assert result == []

    # ── limitación #2: key bindings en widgets no focoseables ────────

    def test_key_binding_makes_widget_focusable(self):
        """Sin foco el listener de keydown nunca dispara: el binding fuerza
        takefocus (ACTUAL.md, limitación conocida #2)."""
        w = _ConcreteWidget()  # default takefocus=False
        assert w.takefocus is False
        w.bind("<KeyPress-l>", Mock())
        assert w.takefocus is True

    def test_key_binding_overrides_explicit_takefocus_false(self):
        """Los keys mandan: un takefocus=False explícito dejaría el
        binding mudo, así que se ignora mientras haya key bindings."""
        w = _ConcreteWidget()
        w.takefocus = False
        w.bind("<KeyPress-a>", Mock())
        assert w.takefocus is True

    def test_takefocus_config_kept_without_key_bindings(self):
        w = _ConcreteWidget()
        w.takefocus = True
        assert w.takefocus is True
        w2 = _ConcreteWidget()
        assert w2.takefocus is False  # default del widget base

    def test_render_includes_tabindex_with_key_binding(self):
        w = _ConcreteWidget()
        assert 'tabindex="0"' not in w._render_attrs()
        w.bind("<KeyPress-l>", Mock())
        assert 'tabindex="0"' in w._render_attrs()

    def test_collect_focusable_includes_key_bound_widget(self):
        """El Tab-order de la app debe alcanzar el widget con keys."""
        parent = _ConcreteWidget()
        child = _ConcreteWidget(parent=parent)
        child.bind("<KeyPress-l>", Mock())
        assert child in parent._collect_focusable()

    def test_bridge_js_adds_tabindex_on_late_binding(self):
        """iskg_bind_key hace Tab-reachable al elemento si el binding llega
        después del render (el HTML inicial ya lleva tabindex por
        takefocus)."""
        from iskg.template import BRIDGE_JS

        assert "el.tabIndex < 0" in BRIDGE_JS
        assert "setAttribute('tabindex'" in BRIDGE_JS


# ── hide / show / update ────────────────────────────────────────────


class TestHideShow:
    def test_hide(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w.hide()
        assert w.visible is False

    def test_show(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w.show()
        assert w.visible is True

    def test_update(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w.update()  # should not raise


# ── after / after_cancel ────────────────────────────────────────────


class TestAfter:
    def test_after_creates_timer(self):
        w = _ConcreteWidget()
        timer = w.after(100, lambda: None)
        assert timer.running is True
        assert timer._id.startswith("wt")

    def test_after_cancel_by_obj(self):
        w = _ConcreteWidget()
        timer = w.after(10000, lambda: None)  # long enough
        timer.cancel()
        assert timer.running is False

    def test_after_cancel_by_id(self):
        w = _ConcreteWidget()
        timer = w.after(10000, lambda: None)
        w.after_cancel(timer._id)
        assert timer.running is False

    def test_after_cancel_unknown_id(self):
        w = _ConcreteWidget()
        w.after_cancel("nonexistent")  # should not raise

    def test_after_zero_ms(self):
        w = _ConcreteWidget()
        called = []
        t = w.after(0, lambda: called.append(1))
        assert t.running is True
        t.cancel()

    def test_after_negative_ms(self):
        w = _ConcreteWidget()
        t = w.after(-100, lambda: None)  # Timer accepts negative→fires immediately
        assert t.running is True
        t.cancel()

    def test_after_cancel_by_object(self):
        w = _ConcreteWidget()
        t = w.after(5000, lambda: None)
        t.cancel()
        assert t.running is False

    def test_timer_id_public_property(self):
        """iskg-fix.md #13: ``timer.id`` público, sin tocar ``._id``."""
        w = _ConcreteWidget()
        t = w.after(100000, lambda: None)
        assert t.id == t._id
        w.after_cancel(t.id)
        assert t.running is False

    def test_after_cancel_by_handle_when_attached(self):
        """iskg-fix.md #13: el timer delegado vive en ``app._timers``.

        Antes ``widget.after_cancel(...)`` solo buscaba en los timers
        propios del widget y, con app montada, era un **no-op silencioso**.
        """
        app = Application()
        w = Button("b")
        app.add(w)
        t = w.after(100000, lambda: None)
        w.after_cancel(t)
        assert t.running is False
        assert t._id not in app._timers

    def test_after_cancel_by_id_when_attached(self):
        app = Application()
        w = Button("b")
        app.add(w)
        t = w.after(100000, lambda: None)
        w.after_cancel(t.id)
        assert t.running is False
        assert t._id not in app._timers

    def test_after_returns_the_same_handle_type_everywhere(self):
        """iskg-fix.md #13: unificación — ``Widget.after`` y
        ``Application.after`` devuelven el mismo ``Widget._Timer``."""
        app = Application()
        w = Button("b")
        app.add(w)
        attached = w.after(100000, lambda: None)
        standalone = _ConcreteWidget().after(100000, lambda: None)
        from_app = app.after(100000, lambda: None)
        try:
            assert isinstance(attached, Widget._Timer)
            assert isinstance(standalone, Widget._Timer)
            assert isinstance(from_app, Widget._Timer)
        finally:
            attached.cancel()
            standalone.cancel()
            from_app.cancel()


# ── _parse_key_event ────────────────────────────────────────────────


class TestParseKeyEvent:
    def test_parse_keypress_a(self):
        result = Widget._parse_key_event("<KeyPress-a>")
        assert result["event_type"] == "keypress"
        assert result["key"] == "a"

    def test_parse_keyrelease_return(self):
        result = Widget._parse_key_event("<KeyRelease-Return>")
        assert result["event_type"] == "keyrelease"
        assert result["key"] == "Return"

    def test_parse_control_c(self):
        result = Widget._parse_key_event("<Control-c>")
        assert result["ctrl"] is True
        assert result["key"] == "c"

    def test_parse_alt_shift_x(self):
        result = Widget._parse_key_event("<Alt-Shift-x>")
        assert result["alt"] is True
        assert result["shift"] is True
        assert result["key"] == "x"

    def test_parse_plain_key(self):
        result = Widget._parse_key_event("<Key>")
        assert result["event_type"] == "keypress"
        assert result["key"] is None

    def test_parse_non_event_returns_none(self):
        assert Widget._parse_key_event("click") is None

    def test_parse_virtual_event_returns_none(self):
        assert Widget._parse_key_event("<<Custom>>") is None


# ── bind / unbind / key bindings ────────────────────────────────────


class TestBindUnbind:
    def test_bind_simple_event(self):
        w = _ConcreteWidget()
        cb = Mock()
        w.bind("click", cb)
        assert w._bindings.get("click") is cb

    def test_bind_key_event(self):
        w = _ConcreteWidget()
        cb = Mock()
        w.bind("<KeyPress-a>", cb)
        assert len(w._key_bindings) == 1
        assert w._key_bindings[0]["key"] == "a"

    def test_install_key_binding_with_running_app(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        parsed = {"event_type": "keypress", "key": "x", "ctrl": True, "alt": False, "shift": False}
        with patch("iskg.app._HANDLERS", {}):
            w._install_key_binding(parsed, Mock())

    def test_render_key_binding_js_with_mods(self):
        parsed = {"ctrl": True, "alt": True, "shift": True, "key": "c", "event_type": "keypress"}
        w = _ConcreteWidget()
        js = w._render_key_binding_js(parsed)
        assert "ctrl" in js
        assert "alt" in js
        assert "shift" in js
        assert "c" in js

    def test_unbind_simple_event(self):
        w = _ConcreteWidget()
        w.bind("click", Mock())
        w.unbind("click")
        assert "click" not in w._bindings

    def test_unbind_key_event(self):
        w = _ConcreteWidget()
        w.bind("<Control-c>", Mock())
        w.unbind("<Control-c>")
        assert len(w._key_bindings) == 0

    def test_unbind_key_event_with_running_app(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        with patch("iskg.app._HANDLERS", {}):
            w.bind("<KeyPress-a>", Mock())
            w.unbind("<KeyPress-a>")

    def test_unbind_nonexistent(self):
        w = _ConcreteWidget()
        w.unbind("click")  # should not raise

    def test_render_key_bindings_js(self):
        w = _ConcreteWidget()
        w.bind("<KeyPress-a>", Mock())
        js = w._render_key_bindings_js()
        assert "iskg_bind_key" in js


# ── bind() con eventos que nadie emite (limitación conocida #1) ──────


class TestBindUnknownEvent:
    def test_mouseover_warns(self):
        """El caso del docstring: mouseover no lo emite ningún widget."""
        w = _ConcreteWidget()
        with pytest.warns(UserWarning, match="mouseover.*never fire"):
            w.bind("mouseover", Mock())

    def test_typo_warns_with_suggestion(self):
        w = _ConcreteWidget()
        with pytest.warns(UserWarning, match="did you mean 'click'"):
            w.bind("clik", Mock())

    def test_warning_but_callback_still_registers(self):
        """El warning no cambia el comportamiento: el callback queda."""
        w = _ConcreteWidget()
        cb = Mock()
        with pytest.warns(UserWarning):
            w.bind("mouseover", cb)
        assert w._bindings["mouseover"] is cb

    def test_known_event_does_not_warn(self):
        w = _ConcreteWidget()
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            w.bind("click", Mock())

    @pytest.mark.parametrize(
        "event",
        [
            "<KeyPress-a>",  # key events: rama aparte de _parse_key_event
            "<<Custom>>",  # virtual: se emite desde JS del usuario
            "swipe",  # gestos: los instala el propio bind()
            "breakpoint",
            "drop",
            "contextmenu",
            "change",
            "select",
        ],
    )
    def test_supported_forms_do_not_warn(self, event: str):
        w = _ConcreteWidget()
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            w.bind(event, Mock())

    def test_known_bridge_events_match_js_emissions(self):
        """El catálogo refleja los eventos que los widgets realmente emiten.

        Parte A: todo nombre emitido literalmente desde ``iskg/widgets/``
        debe estar en ``_KNOWN_BRIDGE_EVENTS`` (un widget nuevo que emita
        un evento nuevo sin registrarlo haría fallar aquí). Parte B: ningún
        nombre huérfano en el catálogo. Los sites dinámicos (wrapper de
        keys, ``action`` de MdiSubWindow/Calendar) quedan cubiertos por
        sus literales en el código; los eventos globales que solo llegan a
        Application (``js-error``, ``tabnext``…) están excluidos a propósito.
        """
        import re
        from pathlib import Path

        root = Path(__file__).resolve().parent.parent / "iskg"
        # Acepta comillas simples/dobles y escapes (f\'click\').
        direct = re.compile(r"iskg_bridge_event\(\s*[^,]+,\s*\\?['\"]([A-Za-z_]+)\\?['\"]")
        catalog = set(_KNOWN_BRIDGE_EVENTS)

        # A: emisiones literales desde los módulos de widgets.
        emitted: set[str] = set()
        for p in (root / "widgets").glob("*.py"):
            emitted.update(direct.findall(p.read_text(encoding="utf-8")))
        missing = emitted - catalog
        assert not missing, (
            "eventos emitidos por widgets sin registrar en "
            f"_KNOWN_BRIDGE_EVENTS: {sorted(missing)}"
        )

        # B: todo nombre del catálogo aparece como literal en el código
        # (si no, es un huérfano de una emisión borrada).
        src = "".join(
            p.read_text(encoding="utf-8")
            for pattern in ("*.py", "*.js")
            for p in root.rglob(pattern)
        )
        literals = set(re.findall(r"['\"]([A-Za-z_]+)['\"]", src))
        orphans = catalog - literals
        assert not orphans, (
            f"_KNOWN_BRIDGE_EVENTS tiene nombres que ya no emite nadie: {sorted(orphans)}"
        )


# ── event_generate / _handle_bridge_event ────────────────────────────


class TestEventGenerate:
    def test_event_generate_bubbles(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget(parent=parent)
        parent._bindings["custom"] = Mock(return_value=None)
        assert child.event_generate("custom") is False
        parent._bindings["custom"].assert_called_once()

    def test_event_generate_break_stops(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget(parent=parent)
        parent._bindings["custom"] = Mock(return_value="break")
        assert child.event_generate("custom") is True

    def test_handle_bridge_change_sets_textvariable(self):
        w = _ConcreteWidget()
        mock_var = Mock()
        mock_var._widgets = [w]
        w._textvariable = mock_var
        w._handle_bridge_event("change", "new value")
        mock_var.set.assert_called_once_with("new value", _from_widget=w)

    def test_handle_bridge_change_sets_variable(self):
        w = _ConcreteWidget()
        mock_var = Mock()
        mock_var._widgets = [w]
        w._variable = mock_var
        w._handle_bridge_event("change", 42)
        mock_var.set.assert_called_once_with(42, _from_widget=w)

    def test_handle_bridge_event_callback_break(self):
        w = _ConcreteWidget()
        w._bindings["click"] = Mock(return_value="break")
        cmd = Mock()
        w._config_dict["command"] = cmd
        result = w._handle_bridge_event("click", None)
        assert result == "break"
        cmd.assert_not_called()

    def test_handle_bridge_event_command_on_click(self):
        w = _ConcreteWidget()
        cmd = Mock()
        w._config_dict["command"] = cmd
        w._handle_bridge_event("click", None)
        cmd.assert_called_once()

    def test_command_no_arg_called_without_payload(self):
        w = _ConcreteWidget()
        captured: list[bool] = []

        def no_arg() -> None:
            captured.append(True)

        w._config_dict["command"] = no_arg
        w._handle_bridge_event("change", "some-data")
        assert captured == [True]

    def test_command_one_arg_receives_payload(self):
        w = _ConcreteWidget()
        received: list = []
        w._config_dict["command"] = lambda data: received.append(data)
        w._handle_bridge_event("change", 3)
        assert received == [3]

    def test_command_varargs_receives_payload(self):
        w = _ConcreteWidget()
        received: list = []
        w._config_dict["command"] = lambda *args: received.append(args)
        w._handle_bridge_event("change", "x")
        assert received == [("x",)]

    def test_command_on_drop_without_binding(self):
        w = _ConcreteWidget()
        received: list = []
        w._config_dict["command"] = lambda files: received.append(files)
        w._handle_bridge_event("drop", "a.txt,b.txt")
        assert received == ["a.txt,b.txt"]

    def test_command_not_called_on_drop_with_dnd_binding(self):
        w = _ConcreteWidget()
        w._bindings["<<Drop>>"] = Mock(return_value=None)
        cmd = Mock()
        w._config_dict["command"] = cmd
        w._handle_bridge_event("drop", "a.txt")
        cmd.assert_not_called()


class TestUnknownConfigKey:
    def test_typo_key_warns_with_suggestion(self):
        with pytest.warns(UserWarning, match="did you mean 'text'?"):
            Button(parent=None, textt="x")

    def test_another_typo_warns(self):
        with pytest.warns(UserWarning, match="did you mean 'width'?"):
            Button(parent=None, widht=10)

    def test_valid_key_no_warning(self):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            Button(parent=None, text="x", bg="#fff", width=100)

    def test_intentional_underscore_key_no_warning(self):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            Slider(parent=None, from_=0, to=100)

    def test_custom_css_var_no_warning(self):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            Button(parent=None, **{"--my-var": "1"})


# ── destroy ──────────────────────────────────────────────────────────


class TestDestroy:
    def test_destroy_sets_flag(self):
        w = _ConcreteWidget()
        w.destroy()
        assert w._destroyed is True

    def test_destroy_removes_from_parent(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget(parent=parent)
        child.destroy()
        assert child not in parent._children

    def test_destroy_calls_app_widget_destroyed(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w.destroy()
        w._app._widget_destroyed.assert_called_once_with(w._id)

    def test_destroy_destroys_children(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget(parent=parent)
        parent.destroy()
        assert child._destroyed is True


# ── _render / _render_style / _render_style_css ─────────────────────


class TestRenderStyle:
    def test_render_hidden(self):
        w = _ConcreteWidget(hidden=True)
        style = w._render_style()
        assert "display:none" in style

    def test_render_pack_left_no_expand(self):
        w = _WidgetWithRender()
        w.pack(side="left")
        html = w._render()
        assert "flex-shrink:0" in html

    def test_render_pack_left_expand(self):
        w = _ConcreteWidget()
        w.pack(side="left", expand=True)
        style = w._render_style()
        assert "flex:1" in style

    def test_render_pack_fill_y(self):
        w = _ConcreteWidget()
        w.pack(side="left", fill="y")
        style = w._render_style()
        assert "align-self:stretch" in style

    def test_render_pack_fill_x_expand(self):
        w = _ConcreteWidget()
        w.pack(side="left", fill="x", expand=True)
        style = w._render_style()
        assert "align-self:stretch" not in style  # fill x on side left
        # fill x with expand on side=left should add width:100%
        assert "width:100%" in style

    def test_render_pack_right_no_expand(self):
        w = _ConcreteWidget()
        w.pack(side="right")
        style = w._render_style()
        assert "margin-left:auto" in style

    def test_render_pack_top_expand(self):
        w = _ConcreteWidget()
        w.pack(side="top", expand=True)
        style = w._render_style()
        assert "flex:1" in style

    def test_render_pack_fill_x_top(self):
        w = _ConcreteWidget()
        w.pack(side="top", fill="x")
        style = w._render_style()
        assert "align-self:stretch" in style

    def test_render_pack_fill_y_top_no_expand(self):
        w = _ConcreteWidget()
        w.pack(side="top", fill="y")
        style = w._render_style()
        assert "height:100%" in style

    def test_render_pack_right_bottom(self):
        w = _ConcreteWidget()
        w.pack(side="bottom")
        style = w._render_style()
        assert "margin-top:auto" in style

    def test_render_pack_padx(self):
        w = _ConcreteWidget()
        w.pack(padx=10)
        style = w._render_style()
        assert "margin-left:10px" in style
        assert "margin-right:10px" in style

    def test_render_pack_pady(self):
        w = _ConcreteWidget()
        w.pack(pady=15)
        style = w._render_style()
        assert "margin-top:15px" in style

    def test_render_grid_basic(self):
        w = _ConcreteWidget()
        w.grid(row=0, column=1, rowspan=2, columnspan=3)
        style = w._render_style()
        assert "grid-row:1/span 2" in style
        assert "grid-column:2/span 3" in style

    def test_render_grid_padx(self):
        w = _ConcreteWidget()
        w.grid(padx=8)
        style = w._render_style()
        assert "margin-left:8px" in style

    def test_render_grid_pady(self):
        w = _ConcreteWidget()
        w.grid(pady=12)
        style = w._render_style()
        assert "margin-top:12px" in style

    def test_render_pack_padx_tuple(self):
        w = _ConcreteWidget()
        w.pack(padx=(8, 4))
        style = w._render_style()
        assert "margin-left:8px" in style
        assert "margin-right:4px" in style

    def test_render_pack_pady_tuple_asymmetric(self):
        w = _ConcreteWidget()
        w.pack(pady=(0, 6))
        style = w._render_style()
        assert "margin-top:0px" in style
        assert "margin-bottom:6px" in style

    def test_render_grid_padx_pady_tuple(self):
        w = _ConcreteWidget()
        w.grid(padx=(3, 9), pady=(1, 2))
        style = w._render_style()
        assert "margin-left:3px;margin-right:9px;" in style
        assert "margin-top:1px;margin-bottom:2px;" in style

    def test_render_pack_int_padding_still_symmetric(self):
        w = _ConcreteWidget()
        w.pack(padx=10, pady=5)
        style = w._render_style()
        assert "margin-left:10px;margin-right:10px;" in style
        assert "margin-top:5px;margin-bottom:5px;" in style

    def test_render_pad_zero_emits_nothing(self):
        w = _ConcreteWidget()
        w.pack(padx=0, pady=0)
        assert "margin-" not in w._render_style()

    def test_render_pad_zero_tuple_emits_nothing(self):
        w = _ConcreteWidget()
        w.pack(padx=(), pady=(0, 0))
        assert "margin-" not in w._render_style()

    def test_render_pad_list_accepted(self):
        w = _ConcreteWidget()
        w.grid(pady=[4, 8])
        style = w._render_style()
        assert "margin-top:4px;margin-bottom:8px;" in style

    def test_layout_info_keeps_raw_tuple(self):
        w = _ConcreteWidget()
        w.pack(padx=(8, 4))
        assert w._layout_info["padx"] == (8, 4)

    def test_pad_pair_normalises(self):
        from iskg.base import _pad_pair

        assert _pad_pair(7) == (7, 7)
        assert _pad_pair((1, 2)) == (1, 2)
        assert _pad_pair((3,)) == (3, 3)
        assert _pad_pair([1, 2]) == (1, 2)
        assert _pad_pair(0) == (0, 0)
        assert _pad_pair(None) == (0, 0)
        assert _pad_pair(()) == (0, 0)
        assert _pad_pair("n/a") == (0, 0)

    def test_render_grid_sticky_we(self):
        w = _ConcreteWidget()
        w.grid(sticky="we")
        style = w._render_style()
        assert "justify-self:stretch" in style

    def test_render_grid_sticky_w(self):
        w = _ConcreteWidget()
        w.grid(sticky="w")
        style = w._render_style()
        assert "justify-self:start" in style

    def test_render_grid_sticky_e(self):
        w = _ConcreteWidget()
        w.grid(sticky="e")
        style = w._render_style()
        assert "justify-self:end" in style

    def test_render_grid_sticky_c(self):
        w = _ConcreteWidget()
        w.grid(sticky="c")
        style = w._render_style()
        assert "justify-self:center" in style

    def test_render_grid_sticky_ns(self):
        w = _ConcreteWidget()
        w.grid(sticky="ns")
        style = w._render_style()
        assert "align-self:stretch" in style

    def test_render_grid_sticky_n(self):
        w = _ConcreteWidget()
        w.grid(sticky="n")
        style = w._render_style()
        assert "align-self:start" in style

    def test_render_grid_sticky_s(self):
        w = _ConcreteWidget()
        w.grid(sticky="s")
        style = w._render_style()
        assert "align-self:end" in style

    def test_render_grid_sticky_nsew(self):
        w = _ConcreteWidget()
        w.grid(sticky="nsew")
        style = w._render_style()
        assert "justify-self:stretch" in style
        assert "align-self:stretch" in style

    def test_render_grid_sticky_ns_c(self):
        w = _ConcreteWidget()
        w.grid(sticky="nsc")
        style = w._render_style()
        assert "align-self:stretch" in style
        assert "justify-self:center" in style

    def test_render_place(self):
        w = _ConcreteWidget()
        w.place(x=5, y=10, width=200, height=100)
        style = w._render_style()
        assert "position:absolute" in style
        assert "left:5px" in style
        assert "top:10px" in style
        assert "width:200px" in style
        assert "height:100px" in style

    def test_render_place_no_size(self):
        w = _ConcreteWidget()
        w.place(x=5, y=10)
        style = w._render_style()
        assert "position:absolute" in style
        assert "width:" not in style
        assert "height:" not in style

    def test_render_style_css(self):
        w = _ConcreteWidget(fg="red", padding=10)
        css = w._render_style_css()
        assert "color:red" in css
        assert "padding:10px" in css

    def test_render_style_css_custom_prop(self):
        w = _ConcreteWidget(**{"--my-prop": "20px"})
        css = w._render_style_css()
        assert "--my-prop:20px" in css

    def test_render_no_layout(self):
        w = _WidgetWithRender()
        html = w._render()
        assert "span" in html
        assert "text" in html

    def test_render_base_no_layout(self):
        w = _ConcreteWidget()
        assert w._render() == ""

    def test_render_grid_layout(self):
        w = _WidgetWithRender()
        w.grid()
        html = w._render()
        assert "div" in html
        assert "grid-row" in html


# ── _render_children / _render_children_js / _collect_widgets ─────


class TestRenderChildren:
    def test_render_children_empty(self):
        w = _ConcreteWidget()
        assert w._render_children() == ""

    def test_render_children_skips_destroyed(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget(parent=parent)
        child._destroyed = True
        result = parent._render_children()
        assert result == ""

    def test_render_children_with_widgets(self):
        parent = _WidgetWithRender()
        child = _WidgetWithRender(parent=parent)
        child.grid()
        result = parent._render_children()
        assert child._id in result

    def test_render_children_js_empty(self):
        w = _ConcreteWidget()
        assert w._render_children_js() == ""

    def test_render_children_js_skips_destroyed(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget(parent=parent)
        child._destroyed = True
        js = parent._render_children_js()
        assert js == ""

    def test_render_children_js_with_bindings(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget(parent=parent)
        child.bind("<KeyPress-a>", Mock())
        js = parent._render_children_js()
        assert "iskg_bind_key" in js

    def test_collect_widgets(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget(parent=parent)
        result = parent._collect_widgets()
        assert (0, parent) in result
        assert (1, child) in result

    def test_collect_widgets_skips_destroyed(self):
        parent = _ConcreteWidget()
        child = _ConcreteWidget(parent=parent)
        child._destroyed = True
        result = parent._collect_widgets()
        assert child not in [w for _, w in result]


# ── _sync / render update ───────────────────────────────────────────


class TestSync:
    def test_sync_no_app(self):
        w = _ConcreteWidget()
        w._sync()  # should not raise

    def test_sync_not_running(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = False
        w._sync()

    def test_sync_destroyed(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w.destroy()
        w._sync()

    def test_sync_calls_defer_with_style(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w._config_dict["fg"] = "red"
        # The style cache is primed via Application.add(); if the test
        # sets the style after constructing the widget, the first sync
        # emits the JS for the actual change.
        w._sync()
        w._app._defer_sync.assert_called_once()

    def test_sync_calls_defer_with_update_js(self):
        w = _WidgetWithUpdateJs()
        w._app = Mock()
        w._app._running = True
        w._sync()
        w._app._defer_sync.assert_called_once()

    def test_sync_calls_defer_with_attr_js(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w._config_dict["disabled"] = True
        w._sync()
        w._app._defer_sync.assert_called_once()

    def test_sync_skips_duplicate_js(self):
        w = _ConcreteWidget()
        w._app = Mock()
        w._app._running = True
        w._config_dict["fg"] = "red"
        w._sync()
        first_call = w._app._defer_sync.call_count
        w._sync()  # same JS → skipped
        assert w._app._defer_sync.call_count == first_call

    def test_render_update_js_default(self):
        w = _ConcreteWidget()
        assert w._render_update_js() == ""

    def test_render_attr_update_js_disabled(self):
        w = _ConcreteWidget()
        w._config_dict["disabled"] = True
        js = w._render_attr_update_js()
        assert "iskg_set_enabled" in js
        assert "false" in js

    def test_render_attr_update_js_enabled(self):
        w = _ConcreteWidget()
        w._config_dict["disabled"] = False
        js = w._render_attr_update_js()
        assert "iskg_set_enabled" in js
        assert "true" in js

    def test_render_attr_update_js_none(self):
        w = _ConcreteWidget()
        assert w._render_attr_update_js() == ""

    def test_render_attrs_disabled(self):
        w = _ConcreteWidget()
        w._config_dict["disabled"] = True
        attrs = w._render_attrs()
        assert " disabled" in attrs

    def test_render_style_update_js_with_css(self):
        w = _ConcreteWidget(fg="red")
        js = w._render_style_update_js()
        assert "iskg_set_style" in js

    def test_render_style_update_js_empty(self):
        w = _ConcreteWidget()
        assert w._render_style_update_js() == ""

    def test_render_style_update_js_caches(self):
        w = _ConcreteWidget(fg="red")
        first = w._render_style_update_js()
        assert first != ""
        second = w._render_style_update_js()  # same CSS → cached
        assert second == ""

    def test_render_style_update_js_after_change(self):
        w = _ConcreteWidget(fg="red")
        w._render_style_update_js()
        w._config_dict["fg"] = "blue"
        third = w._render_style_update_js()
        assert "blue" in third


# ── _css_value ───────────────────────────────────────────────────────


class TestCssValue:
    def test_int_px(self):
        assert Widget._css_value(10, True) == "10px"

    def test_float_px(self):
        assert Widget._css_value(1.5, True) == "1.5px"

    def test_str_px_with_digit(self):
        assert Widget._css_value("10px", True) == "10px"

    def test_str_multi_px(self):
        result = Widget._css_value("5 10", True)
        assert "5px" in result
        assert "10px" in result

    def test_str_non_px(self):
        assert Widget._css_value("red", False) == "red"

    def test_int_non_px(self):
        assert Widget._css_value(0, False) == "0"


# ── _var_updated ─────────────────────────────────────────────────────


def test_var_updated_noop():
    w = _ConcreteWidget()
    w._var_updated(None)  # no-op, should not raise
