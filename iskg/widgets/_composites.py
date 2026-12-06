"""Composite container widgets: Card, Accordion, Breadcrumb, Pagination.

These are higher-level containers built on top of the base ``Widget`` and
the layout primitives in ``_containers.py``. They are self-contained,
theme-aware, and emit bridge events for user interaction.
"""

from __future__ import annotations

import html
import json
from typing import Any

from ..base import Widget
from ..metrics import (
    ACCORDION_HEADER_HEIGHT,
    BREADCRUMB_HEIGHT,
    CARD_BORDER,
    CARD_HEADER_HEIGHT,
    CARD_PADDING,
    CARD_RADIUS,
    PAGINATION_BTN_SIZE,
    PAGINATION_HEIGHT,
    estimate_text_width,
)


class Card(Widget):
    """A bordered container with an optional header and elevated shadow.

    Config options: ``text`` (header title), ``variant`` (``"default"``,
    ``"success"``, ``"warn"``, ``"error"``, ``"info"``), ``elevated`` (bool:
    drop shadow), ``padding`` (int), ``border`` (bool). ``header`` is an
    alias of ``text``.

    Children are added with :meth:`Widget.add` and rendered inside the card
    body.
    """

    def __init__(
        self,
        parent: Widget | None = None,
        text: str = "",
        variant: str = "default",
        elevated: bool = False,
        padding: int = CARD_PADDING,
        border: bool = True,
        header: str | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        # ``header`` es el alias histórico del título: la docstring de la
        # clase lo llama "header", pero la propiedad se llama ``text``.
        # Solo se usa si no se pasó ``text`` (la forma canónica gana).
        if header is not None and not text:
            text = header
        self._config_dict["text"] = text
        if variant not in ("default", "success", "warn", "error", "info"):
            variant = "default"
        self._config_dict["variant"] = variant
        self._config_dict["elevated"] = bool(elevated)
        self._config_dict["padding"] = int(padding)
        self._config_dict["border"] = bool(border)
        self._pack_layout = None
        self._grid_layout = None
        self._grid_column_weights: dict[int, tuple[float, int]] = {}
        self._grid_row_weights: dict[int, tuple[float, int]] = {}

    @property
    def text(self) -> str:
        return self._config_dict.get("text", "")

    @text.setter
    def text(self, value: str) -> None:
        self._config_dict["text"] = str(value)
        self._sync()

    @property
    def variant(self) -> str:
        return self._config_dict.get("variant", "default")

    @variant.setter
    def variant(self, v: str) -> None:
        if v not in ("default", "success", "warn", "error", "info"):
            v = "default"
        self._config_dict["variant"] = v
        self._sync()

    @property
    def elevated(self) -> bool:
        return self._config_dict.get("elevated", False)

    @elevated.setter
    def elevated(self, v: bool) -> None:
        self._config_dict["elevated"] = bool(v)
        self._sync()

    @property
    def padding(self) -> int:
        return self._config_dict.get("padding", CARD_PADDING)

    @padding.setter
    def padding(self, v: int) -> None:
        self._config_dict["padding"] = int(v)
        self._sync()

    @property
    def border(self) -> bool:
        return self._config_dict.get("border", True)

    @border.setter
    def border(self, v: bool) -> None:
        self._config_dict["border"] = bool(v)
        self._sync()

    def _own_min_size(self) -> tuple[int, int]:
        chrome = 2 * (self.padding + CARD_BORDER)
        h = chrome + (CARD_HEADER_HEIGHT if self._config_dict.get("text") else 0)
        return (chrome, h)

    def _content_min_size(self) -> tuple[int, int]:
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
        kids = [c for c in self._children if not c._destroyed and not c._config_dict.get("hidden")]
        if not kids:
            return (0, 0)
        w = 0
        h = 0
        gap = 0
        for child in kids:
            cw, ch = child._content_min_size()
            w = max(w, cw)
            h += ch + gap
        return (w, max(0, h - gap))

    def _render(self) -> str:
        text = self._config_dict.get("text", "")
        variant = self._config_dict.get("variant", "default")
        elevated = self._config_dict.get("elevated", False)
        padding = self._config_dict.get("padding", CARD_PADDING)
        show_border = self._config_dict.get("border", True)
        style = self._render_style()
        if not show_border:
            style += "border:none;"
        style += f"border-radius:{CARD_RADIUS}px;padding:{padding}px;"
        if elevated:
            style += "box-shadow:0 2px 8px rgba(0,0,0,0.15);"
        cls = "iskg-card"
        if variant != "default":
            cls += f" {variant}"
        attrs = self._render_attrs()
        header = ""
        if text:
            header = (
                f'<div class="iskg-card-header">{text}</div><div class="iskg-card-divider"></div>'
            )
        children_html = ""
        for child in self._children:
            if not child._destroyed and not child._config_dict.get("hidden"):
                children_html += child._render()
        return (
            f'<div id="{self._id}" class="{cls}" style="{style}" {attrs}>'
            f"{header}"
            f'<div class="iskg-card-body">{children_html}</div>'
            f"</div>"
        )


class Accordion(Widget):
    """A collapsible panel stack with one active section at a time.

    Config options: ``multiple`` (bool: allow more than one panel open at
    once), ``animation`` (bool: CSS slide toggle).

    Panels are added with :meth:`add_panel(title, widget)` and removed with
    :meth:`remove_panel(idx)`. The active panel index is :attr:`active_panel`.
    """

    _ARIA_ROLE = "tablist"

    def __init__(
        self,
        parent: Widget | None = None,
        multiple: bool = False,
        animation: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._panels: list[dict] = []
        self._config_dict["multiple"] = bool(multiple)
        self._config_dict["animation"] = bool(animation)
        self._config_dict["active_panel"] = -1

    def add_panel(self, title: str, widget: Widget) -> Widget:
        """Append a panel and return its widget."""
        self._panels.append({"title": title, "widget": widget})
        self.add(widget)
        if self._config_dict["active_panel"] == -1:
            self._config_dict["active_panel"] = len(self._panels) - 1
        self._sync()
        return widget

    def remove_panel(self, idx: int) -> bool:
        """Remove a panel by index. Returns True if removed."""
        if not 0 <= idx < len(self._panels):
            return False
        panel = self._panels.pop(idx)
        self._children = [c for c in self._children if c is not panel["widget"]]
        active = self._config_dict.get("active_panel", -1)
        if active == idx:
            active = max(0, min(idx - 1, len(self._panels) - 1)) if self._panels else -1
        elif active > idx:
            active -= 1
        self._config_dict["active_panel"] = active
        self._sync()
        return True

    def set_active(self, idx: int) -> bool:
        """Set the active panel by index. Returns True if changed."""
        if not 0 <= idx < len(self._panels):
            return False
        if self._config_dict["multiple"]:
            actives = self._config_dict.get("active_panels", [])
            if idx in actives:
                return False
            actives.append(idx)
            self._config_dict["active_panels"] = actives
        else:
            current = self._config_dict.get("active_panel", -1)
            if current == idx:
                return False
            self._config_dict["active_panel"] = idx
        self._sync()
        return True

    @property
    def active_panel(self) -> int:
        if self._config_dict.get("multiple", False):
            actives = self._config_dict.get("active_panels", [])
            return actives[-1] if actives else -1
        return self._config_dict.get("active_panel", -1)

    @active_panel.setter
    def active_panel(self, idx: int) -> None:
        self.set_active(idx)

    @property
    def panel_count(self) -> int:
        return len(self._panels)

    @property
    def multiple(self) -> bool:
        return self._config_dict.get("multiple", False)

    @multiple.setter
    def multiple(self, v: bool) -> None:
        self._config_dict["multiple"] = bool(v)

    def _content_min_size(self) -> tuple[int, int]:
        w = 0
        h = 0
        active = self._config_dict.get("active_panel", -1)
        actives = set(self._config_dict.get("active_panels", []))
        multiple = self._config_dict.get("multiple", False)
        for i, panel in enumerate(self._panels):
            page = panel["widget"]
            if page._destroyed or page._config_dict.get("hidden"):
                continue
            is_active = (i in actives) if multiple else (i == active)
            if not is_active:
                continue
            pw, ph = page._content_min_size()
            w = max(w, pw)
            h += ph + ACCORDION_HEADER_HEIGHT
        return (w, h)

    def _render(self) -> str:
        style = self._render_style()
        attrs = self._render_attrs()
        active = self._config_dict.get("active_panel", -1)
        actives = set(self._config_dict.get("active_panels", []))
        multiple = self._config_dict.get("multiple", False)
        panels_html = ""
        for i, panel in enumerate(self._panels):
            is_active = (i in actives) if multiple else (i == active)
            title = panel["title"]
            cls = "iskg-accordion-panel"
            body_style = "display:block;" if is_active else "display:none;"
            arrow = "▾" if is_active else "▸"
            panels_html += (
                f'<div class="{cls}">'
                f'<div class="iskg-accordion-header{" active" if is_active else ""}" '
                f'data-idx="{i}">{arrow} <span>{title}</span></div>'
                f'<div class="iskg-accordion-body" style="{body_style}">'
                f"{panel['widget']._render()}</div>"
                f"</div>"
            )
        return (
            f'<div id="{self._id}" class="iskg-accordion" style="{style}" {attrs}>'
            f"{panels_html}"
            f"</div>"
        )

    def _render_js(self) -> str:
        wid = self._id
        return (
            "(function(){"
            f"var acc=document.getElementById({json.dumps(wid)});"
            "if(!acc)return;"
            "acc.querySelectorAll('.iskg-accordion-header').forEach(function(h){"
            "  h.onclick=function(){"
            "    var idx=parseInt(this.dataset.idx,10);"
            "    var panel=this.parentElement;"
            "    var body=panel.querySelector('.iskg-accordion-body');"
            "    var active=body.style.display==='block';"
            "    acc.querySelectorAll('.iskg-accordion-body').forEach(function(b){b.style.display='none';});"
            "    acc.querySelectorAll('.iskg-accordion-header').forEach(function(h){h.classList.remove('active');});"
            "    if(!active){body.style.display='block';this.classList.add('active');}"
            f"    iskg_bridge_event({json.dumps(wid)},'change',idx);"
            "  };"
            "});"
            "})();"
        )


class Breadcrumb(Widget):
    """A breadcrumb navigation trail.

    Config options: ``separator`` (str, default ``"›"``), ``clickable``
    (bool: crumbs emit ``navigate`` events), ``items`` (list of labels or
    ``(label, path)`` pairs).

    Crumbs are added with :meth:`add_crumb(label, path)` or, in bulk, with
    the ``items`` constructor argument: a list of labels (``"Home"``) or of
    ``(label, path)`` pairs. The last crumb is rendered as the current
    location (not clickable by default).

    Emits a ``navigate`` bridge event with the path of the crumb clicked.
    """

    _ARIA_ROLE = "navigation"

    def __init__(
        self,
        parent: Widget | None = None,
        separator: str = "›",
        clickable: bool = True,
        items: list[Any] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._crumbs: list[dict] = []
        self._config_dict["separator"] = separator
        self._config_dict["clickable"] = bool(clickable)
        if items:
            for crumb in items:
                if isinstance(crumb, str):
                    self._crumbs.append({"label": crumb, "path": ""})
                else:
                    seq = list(crumb)
                    label = str(seq[0]) if seq else ""
                    path = str(seq[1]) if len(seq) > 1 and seq[1] is not None else ""
                    self._crumbs.append({"label": label, "path": path})

    def add_crumb(self, label: str, path: str = "") -> None:
        """Append a crumb. ``path`` is emitted on ``navigate`` events."""
        self._crumbs.append({"label": label, "path": path})
        self._sync()

    def clear(self) -> None:
        self._crumbs = []
        self._sync()

    @property
    def crumbs(self) -> list[dict]:
        return list(self._crumbs)

    @property
    def separator(self) -> str:
        return self._config_dict.get("separator", "›")

    @separator.setter
    def separator(self, v: str) -> None:
        self._config_dict["separator"] = str(v)
        self._sync()

    @property
    def clickable(self) -> bool:
        return self._config_dict.get("clickable", True)

    @clickable.setter
    def clickable(self, v: bool) -> None:
        self._config_dict["clickable"] = bool(v)
        self._sync()

    def _content_min_size(self) -> tuple[int, int]:
        sep = self._config_dict.get("separator", "›")
        w = 0
        for i, crumb in enumerate(self._crumbs):
            w += estimate_text_width(crumb["label"], pad_x=8)
            if i < len(self._crumbs) - 1:
                w += estimate_text_width(sep, pad_x=4)
        return (w, BREADCRUMB_HEIGHT)

    def _render(self) -> str:
        sep = self._config_dict.get("separator", "›")
        clickable = self._config_dict.get("clickable", True)
        style = self._render_style()
        attrs = self._render_attrs()
        wid = self._id
        items_html = ""
        for i, crumb in enumerate(self._crumbs):
            label = crumb["label"]
            path = crumb["path"]
            is_last = i == len(self._crumbs) - 1
            if clickable and path and not is_last:
                # Los atributos van entre comillas dobles: el payload de la
                # llamada JS (json.dumps genera ") debe escaparse como
                # &quot;, o el atributo se corta a la primera comilla y el
                # onclick resultante es JS inválido (el clic no hace nada).
                # Lo mismo vale para data-path.
                onclick = html.escape(
                    "event.preventDefault();"
                    f"iskg_bridge_event({json.dumps(wid)},'navigate',{json.dumps(path)});",
                    quote=True,
                )
                item_html = (
                    f'<a class="iskg-breadcrumb-item" href="#" '
                    f'data-path="{html.escape(path, quote=True)}" '
                    f'onclick="{onclick}">'
                    f"{html.escape(label)}</a>"
                )
            else:
                item_html = f'<span class="iskg-breadcrumb-item current">{label}</span>'
            if i < len(self._crumbs) - 1:
                item_html += f'<span class="iskg-breadcrumb-sep">{sep}</span>'
            items_html += item_html
        return (
            f'<nav id="{wid}" class="iskg-breadcrumb" style="{style}" {attrs}>{items_html}</nav>'
        )


class Pagination(Widget):
    """Pagination controls: previous, next, page numbers, and first/last.

    Config options: ``total_pages`` (int), ``current_page`` (int, 1-based),
    ``show_edges`` (bool: show first/last buttons), ``max_visible`` (int:
    max page buttons shown around current). ``total`` and ``page`` are
    aliases of ``total_pages`` and ``current_page``.

    Emits a ``pagechange`` bridge event with the new 1-based page number.
    """

    _ARIA_ROLE = "navigation"

    def __init__(
        self,
        parent: Widget | None = None,
        total_pages: int | None = None,
        current_page: int | None = None,
        show_edges: bool = True,
        max_visible: int = 5,
        total: int | None = None,
        page: int | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        # ``total``/``page``: alias históricos de ``total_pages``/
        # ``current_page`` (los demos antiguos usaban esos nombres). Solo se
        # aplican si no llegó la forma canónica.
        if total_pages is None:
            total_pages = 1 if total is None else total
        if current_page is None:
            current_page = 1 if page is None else page
        self._config_dict["total_pages"] = max(1, int(total_pages))
        cur = max(1, min(max(1, int(total_pages)), int(current_page)))
        self._config_dict["current_page"] = cur
        self._config_dict["show_edges"] = bool(show_edges)
        self._config_dict["max_visible"] = max(1, int(max_visible))

    @property
    def total_pages(self) -> int:
        return self._config_dict.get("total_pages", 1)

    @total_pages.setter
    def total_pages(self, v: int) -> None:
        v = max(1, int(v))
        self._config_dict["total_pages"] = v
        cur = self._config_dict.get("current_page", 1)
        if cur > v:
            self._config_dict["current_page"] = v
        self._sync()

    @property
    def current_page(self) -> int:
        return self._config_dict.get("current_page", 1)

    @current_page.setter
    def current_page(self, v: int) -> None:
        v = max(1, min(self._config_dict.get("total_pages", 1), int(v)))
        self._config_dict["current_page"] = v
        self._sync()

    @property
    def show_edges(self) -> bool:
        return self._config_dict.get("show_edges", True)

    @show_edges.setter
    def show_edges(self, v: bool) -> None:
        self._config_dict["show_edges"] = bool(v)
        self._sync()

    @property
    def max_visible(self) -> int:
        return self._config_dict.get("max_visible", 5)

    @max_visible.setter
    def max_visible(self, v: int) -> None:
        self._config_dict["max_visible"] = max(1, int(v))
        self._sync()

    def set_page(self, page: int) -> bool:
        """Set the current page. Returns True if changed."""
        total = self._config_dict.get("total_pages", 1)
        page = int(page)
        if page < 1 or page > total:
            return False
        if page == self._config_dict.get("current_page", 1):
            return False
        self._config_dict["current_page"] = page
        self._sync()
        return True

    def next_page(self) -> bool:
        return self.set_page(self._config_dict.get("current_page", 1) + 1)

    def prev_page(self) -> bool:
        return self.set_page(self._config_dict.get("current_page", 1) - 1)

    def _content_min_size(self) -> tuple[int, int]:
        btn_w = PAGINATION_BTN_SIZE + 8
        total = self._config_dict.get("total_pages", 1)
        n_buttons = 2
        if self._config_dict.get("show_edges"):
            n_buttons += 2
        n_buttons += min(self._config_dict.get("max_visible", 5), total)
        return (n_buttons * btn_w + 16, PAGINATION_HEIGHT)

    def _visible_pages(self) -> list[int]:
        total = self._config_dict.get("total_pages", 1)
        cur = self._config_dict.get("current_page", 1)
        max_vis = self._config_dict.get("max_visible", 5)
        if total <= max_vis:
            return list(range(1, total + 1))
        pages: set[int] = {cur}
        half = max_vis // 2
        lo = max(2, cur - half)
        hi = min(total - 1, cur + half)
        while len(pages) < max_vis - 2 and (lo > 2 or hi < total - 1):
            if lo > 2:
                lo -= 1
                pages.add(lo)
            if len(pages) < max_vis - 2 and hi < total - 1:
                hi += 1
                pages.add(hi)
        return sorted(p for p in pages if 1 < p < total)

    def _render(self) -> str:
        total = self._config_dict.get("total_pages", 1)
        cur = self._config_dict.get("current_page", 1)
        show_edges = self._config_dict.get("show_edges", True)
        style = self._render_style()
        attrs = self._render_attrs()
        wid = self._id
        cls = "iskg-pagination"
        disabled_prev = cur <= 1
        disabled_next = cur >= total

        def btn(label: str, page: int, disabled: bool, active: bool = False) -> str:
            d = " disabled" if disabled else ""
            a = " active" if active else ""
            onclick = html.escape(
                "event.preventDefault();"
                f"iskg_bridge_event({json.dumps(wid)},'pagechange',{page});",
                quote=True,
            )
            return (
                f'<button class="iskg-pagination-btn{a}{d}" data-page="{page}" '
                f'onclick="{onclick}">'
                f"{label}</button>"
            )

        parts = []
        if show_edges and total > 1:
            parts.append(btn("«", 1, disabled_prev or cur == 1))
        parts.append(btn("‹", cur - 1 if cur > 1 else 1, disabled_prev))
        for p in self._visible_pages():
            parts.append(btn(str(p), p, False, active=p == cur))
        parts.append(btn("›", cur + 1 if cur < total else total, disabled_next))
        if show_edges and total > 1:
            parts.append(btn("»", total, disabled_next or cur == total))
        inner = "".join(parts)
        return f'<div id="{wid}" class="{cls}" style="{style}" {attrs}>{inner}</div>'
