from iskg import (
    Button,
    CheckBox,
    ComboBox,
    Entry,
    Label,
    RadioButton,
    Scale,
    Slider,
    SpinBox,
    ToggleSwitch,
    Widget,
)


class TestButton:
    def test_create(self):
        b = Button(text="Click")
        assert b.text == "Click"

    def test_text_setter(self):
        b = Button(text="A")
        b.text = "B"
        assert b.text == "B"

    def test_render_html(self):
        b = Button(text="Test")
        html = b._render()
        assert 'id="' in html
        assert "iskg-btn" in html
        assert "Test" in html

    def test_command(self):
        calls = []
        b = Button(text="X", command=lambda: calls.append(1))
        b._handle_bridge_event("click", None)
        assert calls == [1]

    def test_command_receives_event_data(self):
        """iskg-fix.md #9: un callback de 1 arg recibe el payload del evento."""
        calls = []
        b = Button(text="X", command=lambda ev: calls.append(ev))
        b._handle_bridge_event("click", {"k": "v"})
        assert calls == [{"k": "v"}]

    def test_variant_css_class(self):
        b = Button(text="Danger", variant="danger")
        html = b._render()
        assert "danger" in html

    def test_size_css_class(self):
        b = Button(text="Small", size="sm")
        html = b._render()
        assert "sm" in html

    def test_width_in_style(self):
        b = Button(text="Wide", width=200)
        html = b._render()
        assert "width:200px" in html

    def test_image_emoji_render(self):
        b = Button(text="Save", image="💾")
        html = b._render()
        assert "iskg-btn-icon" in html
        assert "💾" in html

    def test_image_file_render(self, tmp_path):
        svg = tmp_path / "icon.svg"
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg"></svg>')
        b = Button(text="Open", image=str(svg))
        html = b._render()
        assert "data:image/svg+xml;base64," in html
        assert "iskg-btn-icon" in html

    def test_image_resolve_file(self, tmp_path):
        svg = tmp_path / "icon.svg"
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg"></svg>')
        assert Button._resolve_image(str(svg)).startswith("data:image/svg+xml;base64,")
        assert Button._resolve_image("🚀") == "🚀"
        assert Button._resolve_image("") == ""

    def test_default_true(self):
        b = Button(text="OK", default=True)
        assert b.default is True
        assert b._is_default_button is True

    def test_default_false_by_default(self):
        b = Button(text="Cancel")
        assert b.default is False
        assert not hasattr(b, "_is_default_button")

    def test_default_setter(self):
        b = Button(text="X")
        b.default = True
        assert b.default is True
        assert b._is_default_button is True
        b.default = False
        assert b.default is False


class TestEntry:
    def test_create(self):
        e = Entry(text="hello")
        assert e.text == "hello"

    def test_text_setter(self):
        e = Entry(text="a")
        e.text = "b"
        assert e.text == "b"

    def test_render_html(self):
        e = Entry(text="val")
        html = e._render()
        assert "iskg-entry" in html
        assert 'value="val"' in html

    def test_password(self):
        e = Entry(text="secret", password=True)
        html = e._render()
        assert 'type="password"' in html

    def test_justify_init(self):
        e = Entry(text="a", justify="center")
        assert e.justify == "center"

    def test_justify_setter(self):
        e = Entry(text="a")
        e.justify = "right"
        assert e.justify == "right"

    def test_maxlength_init(self):
        e = Entry(text="a", maxlength=10)
        assert e.maxlength == 10

    def test_maxlength_setter(self):
        e = Entry(text="a")
        e.maxlength = 5
        assert e.maxlength == 5
        e.maxlength = None
        assert e.maxlength is None

    def test_justify_center_render(self):
        e = Entry(text="a", justify="center")
        html = e._render()
        assert "text-align:center" in html

    def test_justify_right_render(self):
        e = Entry(text="a", justify="right")
        html = e._render()
        assert "text-align:right" in html

    def test_show_clear_default_false(self):
        e = Entry(text="a")
        assert e.show_clear is False

    def test_show_clear_render_with_text(self):
        e = Entry(text="val", show_clear=True)
        html = e._render()
        assert "iskg-entry-wrap" in html
        assert "iskg-entry-clear" in html
        assert f'id="{e._id}-clear"' in html
        assert (
            f'id="{e._id}-clear" class="iskg-entry-clear" style="display:' in html
        )  # clear visible when text present

    def test_show_clear_render_empty(self):
        e = Entry(text="", show_clear=True)
        html = e._render()
        assert "iskg-entry-clear" in html
        assert f'id="{e._id}-clear"' in html
        assert (
            f'id="{e._id}-clear" class="iskg-entry-clear" style="display:none;' in html
        )  # clear hidden when empty

    def test_show_clear_setter(self):
        e = Entry(text="a")
        e.show_clear = True
        assert e.show_clear is True
        e.show_clear = False
        assert e.show_clear is False


class TestCheckBox:
    def test_create_checked(self):
        cb = CheckBox(text="Enable", checked=True)
        assert cb.checked is True
        assert cb.text == "Enable"

    def test_toggle(self):
        cb = CheckBox(text="X")
        cb.checked = True
        assert cb.checked is True
        cb.checked = False
        assert cb.checked is False

    def test_render_html(self):
        cb = CheckBox(text="Opt", checked=True)
        html = cb._render()
        assert "iskg-check-wrap" in html
        assert "checked" in html

    def test_disabled_class(self):
        cb = CheckBox(text="X", disabled=True)
        html = cb._render()
        assert "disabled" in html


class TestRadioButton:
    def test_create(self):
        rb = RadioButton(text="A", value="a")
        assert rb.text == "A"
        assert rb.value == "a"
        assert rb.selected is False

    def test_select(self):
        rb = RadioButton(text="A", value="a")
        rb.selected = True
        assert rb.selected is True

    def test_render_html(self):
        rb = RadioButton(text="Opt", value="x")
        html = rb._render()
        assert "iskg-radio-wrap" in html


class TestComboBox:
    def test_create(self):
        cb = ComboBox(values=["A", "B", "C"], current=1)
        assert cb.value == "B"
        assert cb.current == 1

    def test_change_current(self):
        cb = ComboBox(values=["A", "B"], current=0)
        cb.current = 1
        assert cb.value == "B"

    def test_render_html(self):
        cb = ComboBox(values=["X", "Y"])
        html = cb._render()
        assert "iskg-cb-wrap" in html


class TestSlider:
    def test_create(self):
        s = Slider(from_=0, to=100, value=50)
        assert s.value == 50

    def test_value_setter(self):
        s = Slider(from_=0, to=100)
        s.value = 75
        assert s.value == 75

    def test_render_horizontal(self):
        s = Slider(value=50, width=200)
        html = s._render()
        assert 'type="range"' in html
        assert "iskg-slider-wrap" in html

    def test_render_vertical(self):
        s = Slider(value=50, orient="vertical")
        html = s._render()
        assert "iskg-slider-vert" in html

    def test_step_horizontal(self):
        s = Slider(from_=0, to=100, value=50, step=5)
        html = s._render()
        assert ' step="5"' in html

    def test_step_vertical(self):
        s = Slider(from_=0, to=100, value=50, orient="vertical", step=10)
        html = s._render()
        assert ' step="10"' in html

    def test_step_omitted_when_not_set(self):
        s = Slider(from_=0, to=100, value=50)
        html = s._render()
        assert "step=" not in html


class TestSpinBox:
    def test_create(self):
        sp = SpinBox(from_=0, to=10, value=5)
        assert sp.value == 5

    def test_value_setter(self):
        sp = SpinBox(from_=0, to=10)
        sp.value = 7
        assert sp.value == 7

    def test_render_html(self):
        sp = SpinBox(value=3)
        html = sp._render()
        assert "iskg-spinbox-wrap" in html


class TestScale:
    def test_create(self):
        sc = Scale(from_=0, to=100, value=50)
        assert sc.value == 50

    def test_render_html(self):
        sc = Scale(value=50)
        html = sc._render()
        assert "iskg-scale-wrap" in html


class TestToggleSwitch:
    def test_create(self):
        ts = ToggleSwitch(text="Arm", checked=True)
        assert ts.checked is True

    def test_toggle(self):
        ts = ToggleSwitch(text="X")
        ts.checked = True
        assert ts.checked is True

    def test_render_html(self):
        ts = ToggleSwitch(text="Mode", checked=True)
        html = ts._render()
        assert "iskg-toggle-wrap" in html

    def test_disabled_class(self):
        ts = ToggleSwitch(text="X", disabled=True)
        html = ts._render()
        assert "disabled" in html


class TestRadioButtonExtended:
    def test_command_init(self):
        rb = RadioButton(text="X", command=lambda: None)
        assert rb._config_dict.get("command") is not None

    def test_disabled_class(self):
        rb = RadioButton(text="X", disabled=True)
        html = rb._render()
        assert "disabled" in html


class TestComboBoxExtended:
    def test_editable(self):
        cb = ComboBox(values=["A", "B"], current=0, editable=True)
        html = cb._render()
        assert "<input" in html

    def test_non_editable(self):
        cb = ComboBox(values=["A", "B"], current=0)
        html = cb._render()
        assert "<input" not in html


class TestSliderExtended:
    def test_init_with_min_max(self):
        s = Slider(from_=0, to=100, value=50, min_value=10, max_value=90)
        assert s._config_dict.get("from") == 10
        assert s._config_dict.get("to") == 90


class TestSpinBoxExtended:
    def test_init_with_min_max(self):
        sp = SpinBox(from_=0, to=100, value=50, min_value=10, max_value=90)
        assert sp._config_dict.get("from") == 10
        assert sp._config_dict.get("to") == 90


class TestScaleExtended:
    def test_vertical_render(self):
        sc = Scale(value=50, orient="vertical")
        html = sc._render()
        assert "iskg-slider-vert" in html


class TestComboBoxC5:
    def test_placeholder_when_no_selection(self):
        cb = ComboBox(values=["A", "B"], current=-1, placeholder="Choose…")
        html = cb._render()
        assert "iskg-cb-placeholder" in html
        assert "Choose…" in html

    def test_placeholder_not_shown_when_selected(self):
        cb = ComboBox(values=["A", "B"], current=0, placeholder="Choose…")
        html = cb._render()
        assert "iskg-cb-placeholder" not in html
        assert "A" in html

    def test_placeholder_property_setter(self):
        cb = ComboBox(values=["A", "B"])
        cb.placeholder = "Pick one"
        assert cb.placeholder == "Pick one"

    def test_item_with_icon_render(self):
        cb = ComboBox(values=[{"text": "Save", "icon": "💾"}, "Open"])
        html = cb._render()
        assert "iskg-cb-icon" in html
        assert "💾" in html
        assert "Open" in html

    def test_item_icon_normalized(self):
        vals = ComboBox._normalize_values(["x", {"text": "y", "icon": "z"}])
        assert vals == [{"text": "x", "icon": ""}, {"text": "y", "icon": "z"}]

    def test_insert_policy_and_duplicates_policy(self):
        cb = ComboBox(
            values=["A"], insert_policy="insert_alphabetically", duplicates_policy="allow"
        )
        assert cb.insert_policy == "insert_alphabetically"
        assert cb.duplicates_policy == "allow"


class TestWidgetStateConsistency:
    def test_label_inherits_enabled_readonly_from_base(self):
        w = Label(text="hi")
        assert w.enabled is True
        assert w.readonly is False
        w.enabled = False
        assert w.enabled is False
        assert w._config_dict["disabled"] is True
        w.enabled = True
        assert w.enabled is True
        assert w._config_dict["disabled"] is False
        w.readonly = True
        assert w.readonly is True
        assert w.state == "readonly"
        w.readonly = False
        assert w.readonly is False

    def test_button_enabled_readonly(self):
        b = Button(text="OK")
        assert b.enabled is True
        b.enabled = False
        assert b.enabled is False
        assert b.state == "disabled"
        b.enabled = True
        assert b.enabled is True
        assert b.state == "normal"
        b.readonly = True
        assert b.readonly is True
        assert b.state == "readonly"
        b.readonly = False
        assert b.readonly is False

    def test_entry_enabled_readonly(self):
        e = Entry(text="a")
        assert e.enabled is True
        e.readonly = True
        assert e.readonly is True
        assert e.state == "readonly"
        e.readonly = False
        assert e.readonly is False

    def test_widget_base_abstract_no_enabled_attr_error(self):
        # Widget base exposes enabled/readonly without raising.
        w = Widget()
        assert hasattr(w, "enabled")
        assert hasattr(w, "readonly")
        w.enabled = False
        assert w.enabled is False
        w.readonly = True
        assert w.readonly is True
