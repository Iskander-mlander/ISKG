from __future__ import annotations

from typing import Any

from ..base import Widget, _pad_pair
from ..metrics import FRAME_BORDER, FRAME_HEADER_HEIGHT, FRAME_PADDING, NOTEBOOK_TABBAR_HEIGHT


def _grid_template(
    weights: dict[int, tuple[float, int]],
    count: int,
    default_unit: str = "1fr",
    auto_unit: str = "auto",
) -> str:
    if not weights:
        return f"repeat({count},{default_unit})"
    parts: list[str] = []
    for i in range(count):
        entry = weights.get(i)
        if entry is not None:
            w, ms = entry
            if ms:
                parts.append(f"minmax({ms}px,{w}fr)" if w > 0 else f"minmax({ms}px,auto)")
            else:
                parts.append(f"{w}fr" if w > 0 else auto_unit)
        else:
            parts.append(auto_unit)
    return " ".join(parts)


class Frame(Widget):
    """A rectangular container widget for grouping children.

    All containers derived from ``Frame`` — :class:`Box`, :class:`HBox`,
    :class:`VBox` — render as ``<div class="iskg-frame">``: Python class
    names never show up in the DOM, so CSS must target ``.iskg-frame`` (plus
    ``.iskg-frame-flat`` when ``flat=True``), never ``HBox``.

    Config options (via kwargs or .config()):

    - ``text`` (str): Header text shown above children.
    - ``container`` (bool): If True the outer div becomes
      ``display:flex;flex-direction:column`` so the inner wrapper can fill it
      via ``flex:1``. Default ``True``.
    - ``direction`` (str): ``"auto"`` (detect from children's ``side``),
      ``"row"``, or ``"column"``. Default ``"auto"``.
    - ``gap`` (int): Gap between children in pixels. Default ``3``.
    - ``skip_hidden`` (bool): If True, hidden children are omitted from the
      HTML. If False, they are rendered with ``display:none``. Default
      ``True``.
    - ``height_mode`` (str): ``"flex"`` (wrapper uses ``flex:1``, needs
      ``container=True``), ``"percent"`` (wrapper uses ``height:100%``), or
      ``"auto"``. Default ``"flex"``.
    - ``flat`` (bool): render the container *without* the theme chrome (no
      border, background, shadow or the animated top line). Default ``True``
      for :class:`Box`, :class:`HBox` and :class:`VBox` — layout containers
      are not decorative panels — and ``False`` for ``Frame`` /
      :class:`ScrolledFrame`; pass ``flat=False`` to get the decorated look
      back. The default 6 px padding is layout, not decoration: pass
      ``padding=0`` to remove it too.
    """

    _FIRST_POSITIONAL_AS_TEXT = True

    _CLASS_TOGGLE_KEYS = {"flat": "iskg-frame-flat"}

    def __init__(
        self,
        *args: Any,
        parent: Widget | None = None,
        text: str = "",
        flex: bool = True,
        flat: bool = False,
        **kwargs: Any,
    ) -> None:
        args, kwargs = self._swap_first_positional_str(args, kwargs)
        if args:
            parent = args[0]
        if "text" in kwargs and text == "":
            text = kwargs.pop("text")
        if "flat" in kwargs:
            flat = bool(kwargs.pop("flat"))
        super().__init__(parent, **kwargs)
        self._config_dict["text"] = text
        self._config_dict["flex"] = flex
        self._config_dict["flat"] = flat
        self._pack_layout = None
        self._grid_layout = None
        self._grid_column_weights: dict[int, tuple[float, int]] = {}
        self._grid_row_weights: dict[int, tuple[float, int]] = {}

    @property
    def flat(self) -> bool:
        """Whether the container renders without the theme chrome.

        Toggleable at runtime::

            panel = Frame(text="Tools")
            panel.flat = True   # same as panel.config(flat=True)
        """
        return bool(self._config_dict.get("flat", False))

    @flat.setter
    def flat(self, value: bool) -> None:
        self._set_class_toggle("flat", bool(value))

    @property
    def text(self) -> str:
        return self._config_dict.get("text", "")

    @text.setter
    def text(self, value: str) -> None:
        self._config_dict["text"] = str(value)
        self._sync()

    def grid_columnconfigure(self, column: int, weight: float = 0, minsize: int = 0) -> None:
        if weight == 0 and minsize == 0:
            self._grid_column_weights.pop(column, None)
        else:
            self._grid_column_weights[column] = (weight, minsize)
        self._sync()

    def grid_rowconfigure(self, row: int, weight: float = 0, minsize: int = 0) -> None:
        if weight == 0 and minsize == 0:
            self._grid_row_weights.pop(row, None)
        else:
            self._grid_row_weights[row] = (weight, minsize)
        self._sync()

    def pack_propagate(self, flag: bool) -> None:
        self._config_dict["propagate"] = flag
        self._sync()

    def _max_grid_span(self, attr: str) -> int:
        m = 0
        for child in self._children:
            if child._destroyed:
                continue
            if child._layout_mode == "grid":
                start = child._layout_info.get(attr, 0)
                span = child._layout_info.get(f"{attr}span", 1)
                m = max(m, start + span)
        return m

    def _detect_layout(self) -> str:
        if any(c._layout_mode == "grid" for c in self._children if not c._destroyed):
            return "grid"
        return "pack"

    def _pack_direction(self) -> str:
        direction = self._get_cfg("direction", "auto")
        if direction == "row":
            return "row"
        if direction == "column":
            return "column"
        for child in self._children:
            if child._destroyed:
                continue
            side = child._layout_info.get("side", "top") if child._layout_mode == "pack" else "top"
            if side in ("left", "right"):
                return "row"
        return "column"

    def _wrapper_height_style(self) -> str:
        mode = self._get_cfg("height-mode", "flex")
        if mode == "percent":
            return "height:100%;"
        if mode == "flex":
            return "flex:1;"
        return ""

    def _own_min_size(self) -> tuple[int, int]:
        # Frame chrome: CSS padding/border (+ header si tiene título). Se suma
        # a los hijos (_content_min_size). Fase 4 residual: si hay estilo
        # activo con --s-frame-padding, lo usa para el padding.
        from ._controls import _active_style_overrides

        pad = FRAME_PADDING
        ov = _active_style_overrides(self)
        if ov is not None and ov.get("frame_pad") is not None:
            pad = int(round(ov["frame_pad"]))
        chrome = 2 * (pad + FRAME_BORDER)
        h = chrome + (FRAME_HEADER_HEIGHT if self._config_dict.get("text") else 0)
        return (chrome, h)

    def _content_min_size(self) -> tuple[int, int]:
        """Children minimum plus this frame's chrome (padding/border/header)."""
        if self._get_cfg("fit", True) is False:
            return (0, 0)
        if self._config_dict.get("hidden"):
            return (0, 0)
        kw, kh = self._children_min_size()
        ow, oh = self._own_min_size()
        w = max(
            self._cfg_px(self._config_dict.get("width")),
            self._cfg_px(self._config_dict.get("min_width")),
            kw + ow,
        )
        h = max(
            self._cfg_px(self._config_dict.get("height")),
            self._cfg_px(self._config_dict.get("min_height")),
            kh + oh,
        )
        return (w, h)

    def _children_min_size(self) -> tuple[int, int]:
        """Combine children minimums according to the rendered layout."""
        kids = [c for c in self._children if not c._destroyed and not c._config_dict.get("hidden")]
        if not kids:
            return (0, 0)
        gap = self._cfg_px(self._get_cfg("gap", 3))
        has_place = any(c._layout_mode == "place" for c in kids)
        has_grid = any(c._layout_mode == "grid" for c in kids)
        if has_place:
            w = h = 0
            for child in kids:
                cw, ch = child._content_min_size()
                if child._layout_mode == "place":
                    li = child._layout_info
                    x = self._cfg_px(li.get("x"))
                    y = self._cfg_px(li.get("y"))
                    cw = max(cw, self._cfg_px(li.get("width")))
                    ch = max(ch, self._cfg_px(li.get("height")))
                    w = max(w, x + cw)
                    h = max(h, y + ch)
                else:
                    w = max(w, cw)
                    h = max(h, ch)
            return (w, h)
        if has_grid:
            ncols = max(1, self._max_grid_span("column"))
            nrows = max(1, self._max_grid_span("row"))
            col_min = [0] * ncols
            row_min = [0] * nrows
            for child in kids:
                cw, ch = child._content_min_size()
                li = child._layout_info if child._layout_mode == "grid" else {}
                cs = max(1, li.get("columnspan", 1))
                rs = max(1, li.get("rowspan", 1))
                c0 = li.get("column", 0)
                r0 = li.get("row", 0)
                part_w = max(0, (cw - gap * (cs - 1)) // cs)
                part_h = max(0, (ch - gap * (rs - 1)) // rs)
                for i in range(cs):
                    if c0 + i < ncols:
                        col_min[c0 + i] = max(col_min[c0 + i], part_w)
                for j in range(rs):
                    if r0 + j < nrows:
                        row_min[r0 + j] = max(row_min[r0 + j], part_h)
            return (
                sum(col_min) + gap * (ncols - 1),
                sum(row_min) + gap * (nrows - 1),
            )
        # pack: one flex wrapper with a single direction (see _pack_direction)
        horizontal = self._pack_direction() == "row"
        main = 0
        cross = 0
        for child in kids:
            cw, ch = child._content_min_size()
            li = child._layout_info if child._layout_mode == "pack" else {}
            cw += sum(_pad_pair(li.get("padx")))
            ch += sum(_pad_pair(li.get("pady")))
            if horizontal:
                main += cw
                cross = max(cross, ch)
            else:
                main += ch
                cross = max(cross, cw)
        if horizontal:
            return (main + gap * (len(kids) - 1), cross)
        return (cross, main + gap * (len(kids) - 1))

    def _render(self) -> str:
        text = self._config_dict.get("text", "")
        style = self._render_style()
        propagate = self._get_cfg("propagate", True)
        if isinstance(propagate, str):
            style += f"overflow:{propagate};"
        elif not propagate:
            style += "overflow:hidden;"
        else:
            style += "overflow:auto;"

        header = ""
        if text:
            header = f'<div class="iskg-frame-header"><span class="hdr-dot"></span> {text}</div>'

        has_grid = any(c._layout_mode == "grid" for c in self._children if not c._destroyed)
        has_place = any(c._layout_mode == "place" for c in self._children if not c._destroyed)

        children_html = ""
        skip_hidden = self._get_cfg("skip-hidden", True)
        for child in self._children:
            if child._destroyed:
                continue
            if skip_hidden and child._config_dict.get("hidden"):
                continue
            children_html += child._render()

        if not children_html:
            children_html = ""
        elif has_grid:
            ncols = max(1, self._max_grid_span("column"))
            nrows = max(1, self._max_grid_span("row"))
            cols = _grid_template(self._grid_column_weights, ncols, "1fr", "auto")
            rows = _grid_template(self._grid_row_weights, nrows, "auto", "auto")
            gap = self._get_cfg("gap", 3)
            children_html = f'<div class="iskg-grid" style="display:grid;gap:{gap}px;grid-template-columns:{cols};grid-template-rows:{rows};min-height:0;min-width:0;flex:1;">{children_html}</div>'
        elif has_place:
            children_html = f'<div style="position:relative;flex:1;min-height:0;min-width:0;">{children_html}</div>'
        else:
            gap = self._get_cfg("gap", 3)
            hstyle = self._wrapper_height_style()
            children_html = f'<div style="display:flex;flex-direction:{self._pack_direction()};gap:{gap}px;min-height:0;min-width:0;{hstyle}">{children_html}</div>'

        container = self._get_cfg("container", True)
        if container:
            h_mode = self._get_cfg("height-mode", "flex")
            h_fill = "flex:1;" if h_mode == "flex" and self._config_dict.get("flex", True) else ""
            if self._get_cfg("fit", True) is False:
                style += f"display:flex;flex-direction:column;min-height:0;{h_fill}"
            else:
                mw, mh = self._content_min_size()
                style += f"display:flex;flex-direction:column;min-width:{mw}px;min-height:{mh}px;{h_fill}"

        # `_render_style()` antepone `display:none` cuando el frame está
        # oculto, pero el `display:flex` del contenedor se añade *después* y
        # gana por ser la última declaración: un Frame `hidden=True` salía
        # **visible** en el HTML inicial y el DOM no concordaba con el estado
        # de Python (solo lo arreglaba un `iskg_set_visible` posterior).
        if self._config_dict.get("hidden"):
            style += "display:none;"

        cls = "iskg-frame"
        if self.flat:
            cls += " iskg-frame-flat"
        # State/ARIA/tabindex attributes: containers must be able to render
        # as disabled (aria-disabled drives the dimmed + inert styling) and
        # were the only widgets not emitting them at all.
        attrs = self._render_attrs()
        attrs = f" {attrs}" if attrs else ""
        return f'''<div id="{self._id}" class="{cls}" style="{style}"{attrs}>
{header}{children_html}</div>'''


class ScrolledFrame(Frame):
    """A frame with scrollbars when content overflows.

    Args:
        parent: parent widget.
        width: viewport width in pixels (auto if omitted).
        height: viewport height in pixels (auto if omitted).
        scroll: ``"vertical"`` (default), ``"horizontal"``, or ``"both"``.
        autoscroll: if True, auto-scrolls to bottom on content change
                    (useful for log viewers).
        scrollbar_overflow: custom overflow CSS override (e.g. ``"overflow-y:auto;scrollbar-gutter:stable;"``).
    """

    def __init__(
        self,
        parent: Widget | None = None,
        width: int | None = None,
        height: int | None = None,
        scroll: str = "vertical",
        autoscroll: bool = False,
        scrollbar_overflow: str | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["_scroll"] = scroll
        self._config_dict["_autoscroll"] = autoscroll
        self._config_dict["_scrollbar_overflow"] = scrollbar_overflow
        if width is not None:
            self._config_dict["width"] = width
        if height is not None:
            self._config_dict["height"] = height

    def _overflow_css(self) -> str:
        custom = self._config_dict.get("_scrollbar_overflow")
        if custom:
            return custom
        s = self._config_dict.get("_scroll", "vertical")
        m: dict[str, str] = {
            "vertical": "overflow-y:auto;overflow-x:hidden;",
            "horizontal": "overflow-x:auto;overflow-y:hidden;",
            "both": "overflow:auto;",
        }
        return m.get(s, "overflow-y:auto;overflow-x:hidden;")

    def _content_min_size(self) -> tuple[int, int]:
        """Scrollable viewport: content never propagates its size (it scrolls
        by design). Only an explicitly configured viewport width/height
        counts as minimum."""
        return (
            self._cfg_px(self._config_dict.get("width")),
            self._cfg_px(self._config_dict.get("height")),
        )

    def _render(self) -> str:
        style = self._render_style() + self._overflow_css()
        text = self._config_dict.get("text", "")
        header = ""
        if text:
            header = f'<div class="iskg-frame-header"><span class="hdr-dot"></span> {text}</div>'
        children_html = "".join(
            child._render() for child in self._children if not child._destroyed
        )
        attrs = self._render_attrs()
        attrs = f" {attrs}" if attrs else ""
        return f'<div id="{self._id}" class="iskg-scrollframe" style="{style}"{attrs}>{header}{children_html}</div>'

    def _render_js(self) -> str:
        if self._config_dict.get("_autoscroll"):
            return f'var el=document.getElementById("{self._id}");if(el){{new ResizeObserver(function(){{el.scrollTop=el.scrollHeight;}}).observe(el);}}'
        return super()._render_js()


class PanedWindow(Widget):
    """A container with resizable panes separated by draggable dividers.

    Supports any number of child panes. Each pane gets equal space initially;
    drag the sashes to resize adjacent panes.

    Args:
        parent: parent widget.
        orient: ``"horizontal"`` (left/right panes) or ``"vertical"`` (top/bottom).
        sash_pos: initial divider position as fraction (0.0–1.0, default 0.5).
            Only used when there are exactly 2 panes.
        minsize: minimum pane size in pixels (default 30).
        sash_width: sash thickness in pixels (default 5).
    """

    def __init__(
        self,
        parent: Widget | None = None,
        orient: str = "horizontal",
        sash_pos: float = 0.5,
        minsize: int = 30,
        sash_width: int = 5,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["_orient"] = orient
        self._config_dict["_sash_pos"] = sash_pos
        self._config_dict["_minsize"] = minsize
        self._config_dict["_sash_width"] = sash_width

    @property
    def sash_pos(self) -> float:
        return self._config_dict.get("_sash_pos", 0.5)

    @sash_pos.setter
    def sash_pos(self, pos: float) -> None:
        self._config_dict["_sash_pos"] = max(0.0, min(1.0, float(pos)))
        self._sync()

    def _children_min_size(self) -> tuple[int, int]:
        minsize = self._cfg_px(self._config_dict.get("_minsize", 30))
        sash_width = self._cfg_px(self._config_dict.get("_sash_width", 5))
        panes = [
            c for c in self._children if not c._destroyed and not c._config_dict.get("hidden")
        ]
        if not panes:
            return (0, 0)
        horizontal = self._config_dict.get("_orient", "horizontal") == "horizontal"
        main = 0
        cross = 0
        for pane in panes:
            pw, ph = pane._content_min_size()
            if horizontal:
                main += max(minsize, pw)
                cross = max(cross, ph)
            else:
                main += max(minsize, ph)
                cross = max(cross, pw)
        main += sash_width * (len(panes) - 1)
        return (main, cross) if horizontal else (cross, main)

    def _render(self) -> str:
        orient = self._config_dict.get("_orient", "horizontal")
        minsize = self._config_dict.get("_minsize", 30)
        sash_width = self._config_dict.get("_sash_width", 5)
        style = self._render_style()
        attrs = self._render_attrs()
        attrs = f" {attrs}" if attrs else ""
        if self._get_cfg("fit", True) is False:
            style += "min-height:0;min-width:0;"
        else:
            pmw, pmh = self._content_min_size()
            style += f"min-width:{pmw}px;min-height:{pmh}px;"

        if orient == "horizontal":
            flex_dir = "flex-direction:row;"
            sash_cursor = "cursor:col-resize;"
            size_prop = "width"
            sash_style = f"width:{sash_width}px;"
        else:
            flex_dir = "flex-direction:column;"
            sash_cursor = "cursor:row-resize;"
            size_prop = "height"
            sash_style = f"height:{sash_width}px;"

        panes: list[Widget] = []
        for child in self._children:
            if not child._destroyed and not child._config_dict.get("hidden"):
                panes.append(child)

        n = len(panes)
        if n == 0:
            return f'<div id="{self._id}" class="iskg-panedwindow" style="{style}{flex_dir}display:flex;flex:1;"{attrs}></div>'

        sash_pos = self._config_dict.get("_sash_pos", 0.5)
        children_html = ""
        for idx, pane in enumerate(panes):
            if n == 2 and sash_pos is not None:
                if idx == 0:
                    flex_val = max(0.05, min(0.95, float(sash_pos)))
                else:
                    flex_val = max(0.05, 1.0 - min(0.95, float(sash_pos)))
            else:
                flex_val = 1
            pcmw, pcmh = pane._content_min_size()
            pane_min = max(int(minsize), pcmw if orient == "horizontal" else pcmh)
            children_html += f'<div style="display:flex;flex-direction:column;flex:{flex_val};min-{size_prop}:{pane_min}px;">{pane._render()}</div>'
            if idx < n - 1:
                children_html += f'<div id="{self._id}-sash-{idx}" class="iskg-sash" style="{sash_cursor}{sash_style}background:var(--border);flex-shrink:0;"></div>'

        return f'<div id="{self._id}" class="iskg-panedwindow" style="{style}{flex_dir}display:flex;flex:1;"{attrs}>{children_html}</div>'

    def _render_js(self) -> str:
        orient = self._config_dict.get("_orient", "horizontal")
        pw_id = self._id
        panes: list[Widget] = []
        for child in self._children:
            if not child._destroyed and not child._config_dict.get("hidden"):
                panes.append(child)
        n = len(panes)
        if n < 2:
            return ""
        is_h = "true" if orient == "horizontal" else "false"
        js = f"(function(){{var pw=document.getElementById('{pw_id}');if(!pw)return;var isHoriz={is_h};"
        for i in range(n - 1):
            left_idx = i * 2
            right_idx = (i + 1) * 2
            js += f"""
(function(){{
var sash=document.getElementById('{pw_id}-sash-{i}');
if(!sash)return;
var down=false;
sash.onmousedown=function(e){{down=true;e.preventDefault();document.body.style.userSelect='none';}};
var sashMove = function(e){{
if(!down)return;
var rect=pw.getBoundingClientRect();
var p=isHoriz?(e.clientX-rect.left)/rect.width:(e.clientY-rect.top)/rect.height;
p=Math.max(0.05,Math.min(0.95,p));
var c=pw.children;
if(c.length>{right_idx}){{
c[{left_idx}].style.flex=p;
c[{right_idx}].style.flex=1-p;
}}
}};
var sashEnd = function(){{down=false;document.body.style.userSelect='';}};
document.addEventListener('mousemove', sashMove);
document.addEventListener('mouseup', sashEnd);
// Register cleanup
iskg_register_cleanup('{pw_id}', function(){{
    document.removeEventListener('mousemove', sashMove);
    document.removeEventListener('mouseup', sashEnd);
}});
}})();"""
        js += "})();"
        return js

    def destroy(self) -> None:
        """Destroy the PanedWindow and clean up JS global event listeners."""
        if self._app and self._app._running:
            self._eval_js(f'iskg_cleanup("{self._id}");')
        super().destroy()


class Notebook(Widget):
    """A tabbed container widget."""

    _ARIA_ROLE = "tablist"

    def __init__(
        self,
        parent: Widget | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._tabs: list[dict] = []

    def add_tab(self, title: str, widget: Widget) -> Widget:
        self._tabs.append({"title": title, "widget": widget})
        self.add(widget)
        return widget

    def remove_tab(self, idx: int) -> bool:
        """Remove a tab by index. Returns True if removed."""
        if 0 <= idx < len(self._tabs):
            tab = self._tabs.pop(idx)
            self._children = [c for c in self._children if c is not tab["widget"]]
            self._config_dict["active"] = max(0, min(idx - 1, len(self._tabs) - 1))
            self._sync()
            return True
        return False

    def set_active(self, idx: int) -> bool:
        """Set the active tab by index. Returns True if changed."""
        if 0 <= idx < len(self._tabs) and self._config_dict.get("active") != idx:
            self._config_dict["active"] = idx
            self._sync()
            return True
        return False

    @property
    def current_tab(self) -> int:
        return self._config_dict.get("active", 0)

    @current_tab.setter
    def current_tab(self, idx: int) -> None:
        self.set_active(idx)

    @property
    def tab_count(self) -> int:
        return len(self._tabs)

    def _children_min_size(self) -> tuple[int, int]:
        # Only the active page is visible; the notebook must fit the widest
        # page plus the tab bar strip.
        w = h = 0
        for tab in self._tabs:
            page = tab["widget"]
            if page._destroyed or page._config_dict.get("hidden"):
                continue
            pw, ph = page._content_min_size()
            w = max(w, pw)
            h = max(h, ph)
        return (w, h + NOTEBOOK_TABBAR_HEIGHT)

    def _render(self) -> str:
        style = self._render_style()
        if self._get_cfg("fit", True) is False:
            style += "min-height:0;min-width:0;"
        else:
            nmw, nmh = self._content_min_size()
            style += f"min-width:{nmw}px;min-height:{nmh}px;"
        attrs = self._render_attrs()
        active = self._config_dict.get("active", 0)
        tabs_html = ""
        pages_html = ""
        for i, tab in enumerate(self._tabs):
            tab_active = " active" if i == active else ""
            tabs_html += f'<div class="iskg-tab{tab_active}" data-idx="{i}">{tab["title"]}</div>'
            page_style = (
                "display:block;overflow:auto;" if i == active else "display:none;overflow:auto;"
            )
            pages_html += f'<div class="iskg-tabpage" id="{self._id}-page-{i}" style="{page_style}">{tab["widget"]._render()}</div>'
        return f'''<div id="{self._id}" class="iskg-notebook" style="{style}" {attrs}>
  <div class="iskg-tabbar">{tabs_html}</div>
  {pages_html}
</div>'''

    def _render_js(self) -> str:
        return f'''var tb=document.getElementById("{self._id}");
if(tb){{
  var tabs=tb.querySelectorAll(".iskg-tab");
  for(var i=0;i<tabs.length;i++){{(function(idx){{
    tabs[idx].onclick=function(){{
      tb.querySelectorAll(".iskg-tab").forEach(function(t){{t.classList.remove("active");}});
      this.classList.add("active");
      tb.querySelectorAll(".iskg-tabpage").forEach(function(p){{p.style.display="none";}});
      var pg=document.getElementById("{self._id}-page-"+idx);
      if(pg)pg.style.display="block";
      iskg_bridge_event("{self._id}","change",idx.toString());
    }};
  }})(i);}}
}};'''


class Separator(Widget):
    """A horizontal or vertical visual separator line."""

    _ARIA_ROLE = "separator"

    def __init__(
        self,
        parent: Widget | None = None,
        orient: str = "horizontal",
        **kwargs: Any,
    ) -> None:
        kwargs.setdefault("width" if orient == "horizontal" else "height", "95%")
        super().__init__(parent, **kwargs)
        self._config_dict["orient"] = orient

    def _render(self) -> str:
        orient = self._config_dict.get("orient", "horizontal")
        cls = "iskg-vsep" if orient == "vertical" else "iskg-hsep"
        style = self._render_style()
        attrs = self._render_attrs()
        attrs = f" {attrs}" if attrs else ""
        return f'<hr class="{cls}" id="{self._id}" style="{style}"{attrs}/>'


class Spacer(Widget):
    """An invisible spacer widget for layout."""

    def __init__(
        self,
        parent: Widget | None = None,
        width: int = 0,
        height: int = 0,
        expand: bool = False,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["width"] = width
        self._config_dict["height"] = height
        self._config_dict["expand"] = expand

    def _render(self) -> str:
        style = self._render_style()
        w = self._config_dict.get("width", 0)
        h = self._config_dict.get("height", 0)
        exp = self._config_dict.get("expand", False)
        from ..base import _css_size

        w_s = (f"width:{_css_size(w)};" if _css_size(w) else "") if w else ""
        h_s = (f"height:{_css_size(h)};" if _css_size(h) else "") if h else ""
        e_s = "flex:1;min-height:0;min-width:0;" if exp else ""
        attrs = self._render_attrs()
        attrs = f" {attrs}" if attrs else ""
        return f'<div id="{self._id}" class="iskg-spacer" style="{style}{w_s}{h_s}{e_s}"{attrs}></div>'


class ScrollBar(Widget):
    """A scrollbar widget for scrolling content.

    Config options (via kwargs or .config()):
        orient (str): ``"vertical"`` or ``"horizontal"``.
        value (float): Scroll position as percentage (0-100).
        thumb_size (int): Thumb size in pixels. Default 20.
        step (int): Scroll step in percentage points. Default 5.
    """

    _ARIA_ROLE = "scrollbar"

    def __init__(
        self,
        parent: Widget | None = None,
        orient: str = "vertical",
        value: float = 0,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["orient"] = orient
        self._config_dict["value"] = value

    def _render(self) -> str:
        orient = self._config_dict.get("orient", "vertical")
        val = self._config_dict.get("value", 0)
        style = self._render_style()
        attrs = self._render_attrs()
        thumb_size = self._get_cfg("thumb-size", 20)
        if orient == "vertical":
            height = self._config_dict.get("height", 100)
            cls = "iskg-scrollbar iskg-scrollbar-vert"
            return f'''<div id="{self._id}" class="{cls}" style="{style}height:{height}px;" {attrs}>
  <div class="iskg-scrollbar-thumb" style="top:{val}%;height:{thumb_size}px;"></div>
</div>'''
        else:
            width = self._config_dict.get("width", 100)
            cls = "iskg-scrollbar iskg-scrollbar-horiz"
            return f'''<div id="{self._id}" class="{cls}" style="{style}width:{width}px;" {attrs}>
  <div class="iskg-scrollbar-thumb" style="left:{val}%;width:{thumb_size}px;"></div>
</div>'''

    def _render_js(self) -> str:
        orient = self._config_dict.get("orient", "vertical")
        is_vert = orient == "vertical"
        pos_prop = "top" if is_vert else "left"
        size_prop = "height" if is_vert else "width"
        thumb_size = self._get_cfg("thumb-size", 20)
        step = self._get_cfg("step", 5)
        return f'''var el=document.getElementById("{self._id}");
var thumb=el.querySelector(".iskg-scrollbar-thumb");
el.onwheel=function(e){{
  e.preventDefault();
  var v=parseFloat(thumb.style.{pos_prop})||0;
  var step={step};
  v+=(e.deltaY>0?step:-step);
  var maxV=100-({thumb_size}/el.{size_prop}*100);
  v=Math.max(0,Math.min(maxV,v));
  thumb.style.{pos_prop}=v+"%";
  iskg_bridge_event("{self._id}","change",v.toString());
}};'''

    def _render_update_js(self) -> str:
        orient = self._config_dict.get("orient", "vertical")
        val = self._config_dict.get("value", 0)
        pos_prop = "top" if orient == "vertical" else "left"
        return f'''var el=document.getElementById("{self._id}");
if(el)el.querySelector(".iskg-scrollbar-thumb").style.{pos_prop}="{val}%";'''
