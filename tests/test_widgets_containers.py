from iskg import (
    Box,
    Frame,
    Label,
    Modal,
    Notebook,
    PanedWindow,
    ScrollBar,
    ScrolledFrame,
    Separator,
    Spacer,
)


class TestFrame:
    def test_create(self):
        f = Frame(text="Group")
        assert f._config_dict.get("text") == "Group"

    def test_render_with_text(self):
        f = Frame(text="Controls")
        html = f._render()
        assert "iskg-frame" in html
        assert "Controls" in html

    def test_add_child(self):
        f = Frame()
        lbl = Label(parent=f, text="inside")
        assert lbl in f._children

    def test_container_disabled(self):
        f = Frame(container=False)
        Label(f, text="a").pack()
        html = f._render()
        assert "display:flex" not in html.split("iskg-frame")[1].split(">")[0]

    def test_direction_explicit(self):
        f = Frame(direction="row")
        Label(f, text="a").pack(side="left")
        Label(f, text="b").pack(side="left")
        html = f._render()
        assert "flex-direction:row" in html

    def test_direction_auto(self):
        f = Frame(direction="auto")
        Label(f, text="a").pack(side="left")
        html = f._render()
        assert "flex-direction:row" in html

    def test_gap_custom(self):
        f = Frame(gap=12)
        Label(f, text="a").pack()
        html = f._render()
        assert "gap:12px" in html

    def test_skip_hidden_true_default(self):
        f = Frame()
        Label(f, text="v").pack()
        l2 = Label(f, text="h").pack()
        l2.config(hidden=True)
        html = f._render()
        assert "display:none" not in html

    def test_skip_hidden_false(self):
        f = Frame(skip_hidden=False)
        Label(f, text="v").pack()
        l2 = Label(f, text="h").pack()
        l2.config(hidden=True)
        html = f._render()
        assert "display:none" in html

    def test_hidden_frame_wins_over_container_display(self):
        """Un Frame oculto sale oculto en el HTML inicial.

        `_render_style()` antepone `display:none`, pero `Frame._render()`
        añade después el `display:flex` del contenedor: como era la última
        declaración, ganaba y el frame salía **visible** (el DOM no
        concordaba con `hidden` hasta que un `iskg_set_visible` posterior lo
        corregía). Hay que comprobarlo suelto y dentro de un padre.
        """

        def last_display(html: str, widget_id: str) -> str:
            style = html.split(f'id="{widget_id}"', 1)[1].split('style="', 1)[1]
            style = style.split('"', 1)[0]
            decls = [d.strip() for d in style.split(";") if d.strip().startswith("display")]
            return decls[-1] if decls else ""

        solo = Frame(hidden=True)
        Label(parent=solo, text="a").pack()
        assert last_display(solo._render(), solo._id) == "display:none"

        padre = Frame(skip_hidden=False)
        hijo = Frame(parent=padre, hidden=True)
        Label(parent=hijo, text="b").pack()
        assert last_display(padre._render(), hijo._id) == "display:none"

    def test_height_mode_percent(self):
        f = Frame(height_mode="percent")
        Label(f, text="a").pack()
        html = f._render()
        assert "height:100%" in html

    def test_height_mode_flex(self):
        f = Frame(height_mode="flex")
        Label(f, text="a").pack()
        html = f._render()
        assert "flex:1" in html

    def test_propagate_string(self):
        f = Frame(propagate="auto")
        Label(f, text="a").pack()
        html = f._render()
        assert "overflow:auto" in html

    def test_place_children_relative_wrapper(self):
        f = Frame()
        Label(f, text="pos").place(x=10, y=20, width=100, height=50)
        html = f._render()
        assert "position:relative" in html
        assert "left:10px" in html and "top:20px" in html


class TestNotebook:
    def test_create(self):
        nb = Notebook()
        assert len(nb._tabs) == 0

    def test_add_tab(self):
        nb = Notebook()
        from iskg import Label

        l1 = Label(text="Content 1")
        nb.add_tab("Tab 1", l1)
        assert len(nb._tabs) == 1
        assert nb._tabs[0]["title"] == "Tab 1"

    def test_render_html(self):
        nb = Notebook()
        from iskg import Label

        nb.add_tab("A", Label(text="page1"))
        html = nb._render()
        assert "iskg-notebook" in html
        assert "iskg-tabbar" in html


class TestSeparator:
    def test_create_horizontal(self):
        s = Separator(orient="horizontal")
        html = s._render()
        assert "iskg-hsep" in html

    def test_create_vertical(self):
        s = Separator(orient="vertical")
        html = s._render()
        assert "iskg-vsep" in html


class TestSpacer:
    def test_create(self):
        sp = Spacer(width=10, height=20)
        html = sp._render()
        assert "iskg-spacer" in html

    def test_expand(self):
        sp = Spacer(expand=True)
        html = sp._render()
        assert "flex:1" in html


class TestScrollBar:
    def test_create_vertical(self):
        sb = ScrollBar(orient="vertical", value=30, height=100)
        html = sb._render()
        assert "iskg-scrollbar-vert" in html

    def test_create_horizontal(self):
        sb = ScrollBar(orient="horizontal", value=50, width=100)
        html = sb._render()
        assert "iskg-scrollbar-horiz" in html


class TestIntegration:
    def test_scrolledframe_panedwindow_grid_mixed(self):
        from iskg import Frame, Label, PanedWindow, ScrolledFrame

        root = Frame()
        sf = ScrolledFrame(root, width=400, height=300)
        pw = PanedWindow(sf, orient="horizontal")
        left = Frame(pw)
        right = Frame(pw)
        l1 = Label(left, text="left-top")
        l1.grid(row=0, column=0)
        l2 = Label(left, text="left-bottom")
        l2.grid(row=1, column=0)
        Label(right, text="right-pane").pack()

        html = root._render()
        assert "iskg-scrollframe" in html
        assert "iskg-panedwindow" in html
        assert "iskg-grid" in html
        assert "display:grid" in html
        assert "left-top" in html
        assert "left-bottom" in html
        assert "right-pane" in html
        assert "iskg-sash" in html


# ── ScrolledFrame ─────────────────────────────────────────────────────


class TestScrolledFrame:
    def test_create(self):
        sf = ScrolledFrame()
        assert sf is not None
        assert hasattr(sf, "_id")
        assert "iskg-scrollframe" in sf._render()

    def test_render_js_empty_by_default(self):
        sf = ScrolledFrame()
        assert sf._render_js() == ""

    def test_render_js_autoscroll(self):
        sf = ScrolledFrame(autoscroll=True)
        js = sf._render_js()
        assert "ResizeObserver" in js

    def test_with_child(self):
        sf = ScrolledFrame()
        child = Label(text="scrollable content")
        sf.add(child)
        html = sf._render()
        assert "scrollable content" in html

    def test_render_style_includes_overflow(self):
        sf = ScrolledFrame()
        html = sf._render()
        assert "overflow" in html or "scroll" in html


# ── PanedWindow ───────────────────────────────────────────────────────


class TestPanedWindow:
    def test_create(self):
        pw = PanedWindow()
        assert pw is not None
        assert pw._config_dict.get("_orient") == "horizontal"

    def test_create_horizontal(self):
        pw = PanedWindow(orient="horizontal")
        assert pw._config_dict.get("_orient") == "horizontal"

    def test_create_vertical(self):
        pw = PanedWindow(orient="vertical")
        assert pw._config_dict.get("_orient") == "vertical"

    def test_add_pane(self):
        pw = PanedWindow()
        f = Frame()
        pw.add(f)
        assert f in pw._children

    def test_sash_pos(self):
        pw = PanedWindow()
        pw.sash_pos = 0.75
        assert pw.sash_pos == 0.75

    def test_sash_pos_clamped(self):
        pw = PanedWindow()
        pw.sash_pos = 1.5
        assert pw.sash_pos == 1.0

    def test_render_html(self):
        pw = PanedWindow()
        left = Label(text="left pane")
        right = Label(text="right pane")
        pw.add(left)
        pw.add(right)
        html = pw._render()
        assert "iskg-panedwindow" in html
        assert "iskg-sash" in html
        assert "left pane" in html
        assert "right pane" in html

    def test_render_js(self):
        pw = PanedWindow()
        pw.add(Frame())
        pw.add(Frame())
        js = pw._render_js()
        assert len(js) > 0

    def test_render_js_single_pane_empty(self):
        pw = PanedWindow()
        pw.add(Frame())
        js = pw._render_js()
        assert js == ""

    def test_render_html_no_panes(self):
        pw = PanedWindow()
        html = pw._render()
        assert 'class="iskg-panedwindow"' in html


class TestAddReturnsChild:
    """iskg-fix.md #10: todos los ``add()`` de contenedores devuelven el hijo."""

    def test_frame_returns_child(self):
        f = Frame()
        lbl = Label(text="x")
        assert f.add(lbl) is lbl

    def test_box_returns_child(self):
        b = Box()
        lbl = Label(text="x")
        assert b.add(lbl) is lbl

    def test_modal_returns_child(self):
        m = Modal(title="t")
        lbl = Label(text="x")
        assert m.add(lbl) is lbl
