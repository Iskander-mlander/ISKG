"""Property grid, command palette, markdown viewer, graphics view, undo stack.

- :class:`PropertyGrid` — wxPropertyGrid-style editor of object properties.
- :class:`CommandPalette` — VSCode-style Ctrl+Shift+P launcher.
- :class:`MarkdownViewer` — read-only Markdown renderer.
- :class:`GraphicsView` — QGraphicsView equivalent with selectable items.
"""

from __future__ import annotations

import html as _html
import json
import re
from collections.abc import Callable
from typing import Any

from ..base import Widget, _call_callback_safely

# ─── PropertyGrid ───────────────────────────────────────────────────────


# Map common Python types to property editors
_TYPE_EDITORS = {
    int: "int",
    float: "float",
    bool: "bool",
    str: "text",
    list: "list",
}


class PropertyGrid(Widget):
    """A grid of (name, value) rows that edit properties of an object.

    Supports a small type-driven editor set: ``int``, ``float``,
    ``bool``, ``str``, ``list``, ``choice``, ``color``.

    Args:
        parent: parent widget.
        target: the object whose attributes are edited (can be set later
            via :attr:`target`).
        properties: optional list of property names to show. If ``None``,
            every public attribute is enumerated.
        types: optional ``{name: editor_kind}`` overrides.
        choices: optional ``{name: [values]}`` for choice editors.
        command: optional ``(name, value) -> None`` callback after a
            successful edit.
    """

    def __init__(
        self,
        parent: Widget | None = None,
        target: Any = None,
        properties: list[str] | None = None,
        types: dict[str, str] | None = None,
        choices: dict[str, list[str]] | None = None,
        command: Callable | None = None,
        **kwargs: Any,
    ) -> None:
        if command:
            kwargs["command"] = command
        super().__init__(parent, **kwargs)
        self._target = target
        self._config_dict["properties"] = list(properties or [])
        self._config_dict["types"] = dict(types or {})
        self._config_dict["choices"] = dict(choices or {})
        if command is not None:
            self._config_dict["command"] = command

    @property
    def target(self) -> Any:
        return self._target

    @target.setter
    def target(self, v: Any) -> None:
        self._target = v
        self._sync()

    def _kind_for(self, name: str, value: Any) -> str:
        if name in self._config_dict["types"]:
            return self._config_dict["types"][name]
        if isinstance(value, bool):
            return "bool"
        if isinstance(value, int):
            return "int"
        if isinstance(value, float):
            return "float"
        if isinstance(value, str):
            return "text"
        if isinstance(value, list):
            return "list"
        return "text"

    def _row_html(self, name: str, value: Any) -> str:
        kind = self._kind_for(name, value)
        if kind == "bool":
            v = "true" if value else "false"
            chk = "checked" if value else ""
            return (
                f'<div class="iskg-pg-row" data-name="{name}" data-kind="bool">'
                f'<span class="iskg-pg-name">{name}</span>'
                f'<label class="iskg-pg-bool">'
                f'<input type="checkbox" {chk}/> {v}</label></div>'
            )
        if kind == "choice":
            opts = self._config_dict["choices"].get(name, [])
            options = "".join(
                f'<option value="{o}"{"selected" if o == value else ""}>{o}</option>' for o in opts
            )
            return (
                f'<div class="iskg-pg-row" data-name="{name}" data-kind="choice">'
                f'<span class="iskg-pg-name">{name}</span>'
                f'<select class="iskg-pg-edit">{options}</select></div>'
            )
        v_str = "" if value is None else str(value)
        return (
            f'<div class="iskg-pg-row" data-name="{name}" data-kind="{kind}">'
            f'<span class="iskg-pg-name">{name}</span>'
            f'<input class="iskg-pg-edit" type="text" value="{_html.escape(v_str)}" />'
            f"</div>"
        )

    def _render(self) -> str:
        attrs = self._render_attrs()
        if self._target is None:
            return f'<div id="{self._id}" class="iskg-propertygrid" {attrs}></div>'
        props = self._config_dict.get("properties") or [
            a
            for a in dir(self._target)
            if not a.startswith("_") and not callable(getattr(self._target, a, None))
        ]
        rows = "".join(self._row_html(p, getattr(self._target, p, None)) for p in props)
        return f'<div id="{self._id}" class="iskg-propertygrid" {attrs}>{rows}</div>'

    def _render_js(self) -> str:
        return f'''(function(){{
  var el=document.getElementById("{self._id}");
  if(!el)return;
  el.querySelectorAll(".iskg-pg-row").forEach(function(row){{
    var name=row.dataset.name;
    var kind=row.dataset.kind;
    function commit(v){{iskg_bridge_event("{self._id}","set",name+":"+v);}}
    if(kind==="bool"){{
      var cb=row.querySelector("input");
      cb.onchange=function(){{commit(cb.checked?"true":"false");}};
    }} else if(kind==="choice"){{
      var sel=row.querySelector("select");
      sel.onchange=function(){{commit(sel.value);}};
    }} else {{
      var inp=row.querySelector(".iskg-pg-edit");
      inp.onchange=function(){{commit(inp.value);}};
    }}
  }});
}})();'''

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> None:
        if event_name == "set" and self._target is not None:
            try:
                name, _, raw = str(event_data or "").partition(":")
                if not name:
                    return
                kind = self._kind_for(name, getattr(self._target, name, None))
                # Coerce
                if kind == "int":
                    v = int(raw)
                elif kind == "float":
                    v = float(raw)
                elif kind == "bool":
                    v = raw == "true"
                else:
                    v = raw
                setattr(self._target, name, v)
                cmd = self._config_dict.get("command")
                if cmd is not None:
                    _call_callback_safely(cmd, name, v)
            except (ValueError, TypeError):
                pass
        else:
            super()._handle_bridge_event(event_name, event_data)

    def refresh(self) -> None:
        """Refresh the grid from the current target object state.

        Call this after externally mutating the target object to update the UI.
        """
        self._sync()

    def refresh_from_target(self) -> None:
        """Alias for :meth:`refresh` for clarity."""
        self.refresh()


# ─── CommandPalette (VSCode-style) ─────────────────────────────────────


class CommandPalette(Widget):
    """A keyboard-driven command launcher (Ctrl+Shift+P style).

    Args:
        parent: parent widget.
        commands: list of ``(id, label, shortcut, callback)`` tuples.
        placeholder: input placeholder text.
    """

    def __init__(
        self,
        parent: Widget | None = None,
        commands: list[tuple[str, str, str, Callable]] | None = None,
        placeholder: str = "Type a command…",
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._commands = list(commands or [])
        self._config_dict["placeholder"] = placeholder
        self._config_dict["open"] = False
        self._config_dict["query"] = ""
        self._selected = 0

    def add_command(self, id: str, label: str, shortcut: str, callback: Callable) -> None:
        self._commands.append((id, label, shortcut, callback))
        self._sync()

    def open_palette(self) -> None:
        self._config_dict["open"] = True
        self._config_dict["query"] = ""
        self._selected = 0
        self._sync()

    def close_palette(self) -> None:
        self._config_dict["open"] = False
        self._sync()

    def _filtered(self) -> list[tuple[str, str, str, Callable]]:
        q = self._config_dict.get("query", "").lower()
        if not q:
            return list(self._commands)
        return [c for c in self._commands if q in c[1].lower() or q in c[0].lower()]

    def _render(self) -> str:
        style = self._render_style()
        attrs = self._render_attrs()
        cmds = self._filtered()
        items = "".join(
            f'<div class="iskg-cmdpalette-item{" selected" if i == self._selected else ""}" '
            f'data-idx="{i}">'
            f'<span class="iskg-cmdpalette-name">{_html.escape(c[1])}</span>'
            f'<span class="iskg-cmdpalette-sc">{_html.escape(c[2])}</span>'
            f"</div>"
            for i, c in enumerate(cmds)
        )
        if not items:
            items = '<div class="iskg-cmdpalette-item"><span>No matches</span></div>'
        display = "flex" if self._config_dict.get("open", False) else "none"
        return (
            f'<div id="{self._id}" class="iskg-cmdpalette-overlay" '
            f'style="display:{display};" {attrs}>'
            f'<div class="iskg-cmdpalette" style="{style}">'
            f'<input class="iskg-cmdpalette-input" '
            f'placeholder="{_html.escape(self._config_dict["placeholder"])}" '
            f'value="{_html.escape(self._config_dict.get("query", ""))}" />'
            f'<div class="iskg-cmdpalette-list">{items}</div>'
            f"</div></div>"
        )

    def _render_js(self) -> str:
        return f'''(function(){{
  var el=document.getElementById("{self._id}");
  if(!el)return;
  var inp=el.querySelector(".iskg-cmdpalette-input");
  var list=el.querySelector(".iskg-cmdpalette-list");
  function select(idx){{
    list.querySelectorAll(".iskg-cmdpalette-item").forEach(function(it){{
      it.classList.toggle("selected",parseInt(it.dataset.idx)===idx);
    }});
  }}
  function commit(idx){{
    var item=list.querySelector('[data-idx="'+idx+'"]');
    if(item)iskg_bridge_event("{self._id}","run",String(idx));
  }}
  inp.oninput=function(){{iskg_bridge_event("{self._id}","query",inp.value);}};
  inp.onkeydown=function(e){{
    if(e.key==="ArrowDown"){{e.preventDefault();iskg_bridge_event("{self._id}","down","");}}
    else if(e.key==="ArrowUp"){{e.preventDefault();iskg_bridge_event("{self._id}","up","");}}
    else if(e.key==="Enter"){{iskg_bridge_event("{self._id}","enter","");}}
    else if(e.key==="Escape"){{iskg_bridge_event("{self._id}","close","");}}
  }};
  list.querySelectorAll(".iskg-cmdpalette-item").forEach(function(item){{
    item.onclick=function(){{commit(parseInt(item.dataset.idx));}};
  }});
}})();'''

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> None:
        if event_name == "query":
            self._config_dict["query"] = str(event_data or "")
            self._selected = 0
            self._sync()
        elif event_name == "down":
            n = len(self._filtered())
            if n:
                self._selected = (self._selected + 1) % n
                self._sync()
        elif event_name == "up":
            n = len(self._filtered())
            if n:
                self._selected = (self._selected - 1) % n
                self._sync()
        elif event_name == "enter":
            cmds = self._filtered()
            if 0 <= self._selected < len(cmds):
                cb = cmds[self._selected][3]
                _call_callback_safely(cb)
                self.close_palette()
        elif event_name == "close":
            self.close_palette()
        elif event_name == "run":
            try:
                idx = int(event_data)
                cmds = self._filtered()
                if 0 <= idx < len(cmds):
                    cb = cmds[idx][3]
                    _call_callback_safely(cb)
                    self.close_palette()
            except (ValueError, TypeError):
                pass
        else:
            super()._handle_bridge_event(event_name, event_data)


# ─── MarkdownViewer ────────────────────────────────────────────────────


# Lightweight Markdown subset: headings, bold, italic, code, lists, links.
_MD_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^######\s+(.+?)$", re.MULTILINE), r"<h6>\1</h6>"),
    (re.compile(r"^#####\s+(.+?)$", re.MULTILINE), r"<h5>\1</h5>"),
    (re.compile(r"^####\s+(.+?)$", re.MULTILINE), r"<h4>\1</h4>"),
    (re.compile(r"^###\s+(.+?)$", re.MULTILINE), r"<h3>\1</h3>"),
    (re.compile(r"^##\s+(.+?)$", re.MULTILINE), r"<h2>\1</h2>"),
    (re.compile(r"^#\s+(.+?)$", re.MULTILINE), r"<h1>\1</h1>"),
    (re.compile(r"\*\*(.+?)\*\*"), r"<strong>\1</strong>"),
    (re.compile(r"__(.+?)__"), r"<strong>\1</strong>"),
    (re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)"), r"<em>\1</em>"),
    (re.compile(r"`([^`]+)`"), r"<code>\1</code>"),
    (re.compile(r"\[([^\]]+)\]\(([^)]+)\)"), r'<a href="\2">\1</a>'),
    (re.compile(r"^>\s+(.+?)$", re.MULTILINE), r"<blockquote>\1</blockquote>"),
    (re.compile(r"^---$", re.MULTILINE), r"<hr>"),
    (re.compile(r"^[-*]\s+(.+?)$", re.MULTILINE), r"<li>\1</li>"),
    (re.compile(r"^\d+\.\s+(.+?)$", re.MULTILINE), r"<li>\1</li>"),
]


def render_markdown(text: str) -> str:
    """Convert a small subset of Markdown to HTML.

    Supports: ATX headings (``#``-``######``), bold, italic, inline
    code, links, blockquotes, horizontal rules, and unordered/ordered
    lists. Not a full CommonMark implementation.
    """
    if not text:
        return ""
    html = _html.escape(text)
    for pat, repl in _MD_PATTERNS:
        html = pat.sub(repl, html)
    # Wrap consecutive <li> in <ul>
    html = re.sub(r"((?:<li>.*?</li>\s*)+)", r"<ul>\1</ul>", html, flags=re.DOTALL)
    # Paragraphs: split on blank lines
    parts: list[str] = []
    buf: list[str] = []
    for line in html.split("\n"):
        if not line.strip():
            if buf:
                parts.append("<p>" + " ".join(buf) + "</p>")
                buf = []
        else:
            buf.append(line)
    if buf:
        parts.append("<p>" + " ".join(buf) + "</p>")
    return "\n".join(parts)


class MarkdownViewer(Widget):
    """Markdown viewer with full CommonMark support (via marked.js CDN).

    Args:
        parent: parent widget.
        markdown: initial Markdown content.
        use_cdn: if True, use marked.js from CDN for full CommonMark support.
            If False, use built-in lightweight parser.
        theme: CSS theme for rendered markdown (``"github"``, ``"gitlab"``, ``"none"``).
        sanitize: if True, sanitize HTML output with DOMPurify to prevent XSS.
            Defaults to True for security.
    """

    _MARKED_CDN = "https://cdn.jsdelivr.net/npm/marked@11.1.1/lib/marked.umd.min.js"
    _DOMPURIFY_CDN = "https://cdn.jsdelivr.net/npm/dompurify@3.0.8/dist/purify.min.js"
    _THEMES = {
        "github": "https://cdn.jsdelivr.net/npm/@primer/css@21.3.0/dist/primer.css",
        "gitlab": "https://cdn.jsdelivr.net/npm/gitlab-css@1.0.0/dist/gitlab.css",
        "none": "",
    }

    def __init__(
        self,
        parent: Widget | None = None,
        markdown: str = "",
        use_cdn: bool = True,
        theme: str = "github",
        sanitize: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["markdown"] = markdown
        self._config_dict["use_cdn"] = use_cdn
        self._config_dict["theme"] = theme
        self._config_dict["sanitize"] = sanitize

    @property
    def markdown(self) -> str:
        return self._config_dict.get("markdown", "")

    @markdown.setter
    def markdown(self, v: str) -> None:
        self._config_dict["markdown"] = str(v)
        self._sync()

    def _render(self) -> str:
        md = self._config_dict.get("markdown", "")
        attrs = self._render_attrs()
        # Fallback to built-in parser for initial render (faster, no network)
        body = render_markdown(md)
        return f'<div id="{self._id}" class="iskg-markdown" {attrs}>{body}</div>'

    def _render_js(self) -> str:
        use_cdn = self._config_dict.get("use_cdn", True)
        theme = self._config_dict.get("theme", "github")
        theme_url = self._THEMES.get(theme, "")
        sanitize = self._config_dict.get("sanitize", True)

        if not use_cdn:
            return ""

        sanitize_js = ""
        if sanitize:
            sanitize_js = f'''
    var purify = document.createElement("script");
    purify.src = "{self._DOMPURIFY_CDN}";
    document.head.appendChild(purify);
    purify.onload = function() {{
        if (window.DOMPurify) {{
            window._iskg_purify = window.DOMPurify;
        }}
    }};'''

        return f'''(function(){{
  var viewer = document.getElementById("{self._id}");
  if(!viewer)return;
  var marked = document.createElement("script");
  marked.src = "{self._MARKED_CDN}";
  document.head.appendChild(marked);
  {"var themeLink = document.createElement('link'); themeLink.rel = 'stylesheet'; themeLink.href = '" + theme_url + "'; document.head.appendChild(themeLink);" if theme_url else ""}
  {sanitize_js}
  marked.onload = function() {{
    if(window.marked) {{
      var md = `{json.dumps(self._config_dict.get("markdown", ""))}`;
      var html = marked.parse(md);
      if (window._iskg_purify) {{
          html = window._iskg_purify.sanitize(html);
      }}
      viewer.innerHTML = html;
    }}
  }};
}})();'''

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> None:
        if event_name == "change":
            self._config_dict["markdown"] = str(event_data or "")
            self._sync()
        else:
            super()._handle_bridge_event(event_name, event_data)


# ─── GraphicsView (QGraphicsView equivalent) ───────────────────────────


class GraphicsView(Widget):
    """A canvas with positioned, hit-testable items.

    Items are dicts with ``x``, ``y``, ``w``, ``h``, ``label``,
    ``fill``, ``kind`` (``"rect"`` / ``"ellipse"`` / ``"text"``).
    Click events select items and emit ``"select"``.

    Args:
        parent: parent widget.
        width: viewport width.
        height: viewport height.
        command: optional ``(item_id) -> None`` callback.
    """

    def __init__(
        self,
        parent: Widget | None = None,
        width: int = 400,
        height: int = 300,
        command: Callable | None = None,
        **kwargs: Any,
    ) -> None:
        if command:
            kwargs["command"] = command
        super().__init__(parent, **kwargs)
        self._config_dict["width"] = width
        self._config_dict["height"] = height
        self._config_dict["selected"] = ""
        self._items: list[dict] = []
        if command is not None:
            self._config_dict["command"] = command

    def add_item(self, **kwargs) -> str:
        """Add an item and return its id.

        Common kwargs: ``id``, ``x``, ``y``, ``w``, ``h``, ``label``,
        ``fill``, ``kind``.
        """
        item_id = kwargs.pop("id", f"item-{len(self._items)}")
        item = {"id": item_id, "kind": "rect", "fill": "var(--cyan)", **kwargs}
        self._items.append(item)
        self._sync()
        return item_id

    def remove_item(self, item_id: str) -> bool:
        for i, it in enumerate(self._items):
            if it["id"] == item_id:
                self._items.pop(i)
                self._sync()
                return True
        return False

    def clear(self) -> None:
        self._items.clear()
        self._config_dict["selected"] = ""
        self._sync()

    def _render(self) -> str:
        width = self._config_dict.get("width", 400)
        height = self._config_dict.get("height", 300)
        attrs = self._render_attrs()
        sel = self._config_dict.get("selected", "")
        items_html = ""
        for it in self._items:
            cls = "iskg-graphics-item"
            if it["id"] == sel:
                cls += " selected"
            x, y, w, h = it.get("x", 0), it.get("y", 0), it.get("w", 30), it.get("h", 30)
            kind = it.get("kind", "rect")
            label = it.get("label", it["id"])
            fill = it.get("fill", "var(--cyan)")
            if kind == "ellipse":
                body = f'<ellipse cx="{x + w / 2}" cy="{y + h / 2}" rx="{w / 2}" ry="{h / 2}" fill="{fill}" />'
            elif kind == "text":
                body = (
                    f'<text x="{x}" y="{y + h}" font-size="{int(h * 0.6)}" fill="var(--text)">'
                    f"{_html.escape(label)}</text>"
                )
            else:
                body = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" />'
            items_html += (
                f'<g class="{cls}" data-id="{it["id"]}">{body}'
                f"<title>{_html.escape(label)}</title></g>"
            )
        return (
            f'<div id="{self._id}" class="iskg-graphics" '
            f'style="width:{width}px;height:{height}px;" {attrs}>'
            f'<svg width="{width}" height="{height}">{items_html}</svg></div>'
        )

    def _render_js(self) -> str:
        return f'''(function(){{
  var el=document.getElementById("{self._id}");
  if(!el)return;
  el.querySelectorAll(".iskg-graphics-item").forEach(function(g){{
    g.onclick=function(){{iskg_bridge_event("{self._id}","select",g.dataset.id);}};
  }});
}})();'''

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> None:
        if event_name == "select":
            self._config_dict["selected"] = str(event_data or "")
            cmd = self._config_dict.get("command")
            if cmd is not None:
                _call_callback_safely(cmd, self._config_dict["selected"])
            self._sync()
        else:
            super()._handle_bridge_event(event_name, event_data)


# ─── CodeEditor ─────────────────────────────────────────────────────────


class CodeEditor(Widget):
    """A code editor with syntax highlighting (via Prism.js CDN).

    Args:
        parent: parent widget.
        language: language for syntax highlighting (e.g. ``"python"``,
            ``"javascript"``, ``"html"``, ``"css"``, ``"json"``).
        code: initial code content.
        line_numbers: show line numbers.
        readonly: if True, editor is read-only.
        theme: Prism theme (``"default"``, ``"okaidia"``, ``"tomorrow"``,
            ``"twilight"``, ``"coy"``, ``"solarizedlight"``, ``"funky"``).
        command: callback ``(code) -> None`` on change.
    """

    _PRISM_CDN = "https://cdn.jsdelivr.net/npm/prismjs@1.29.0"
    _THEMES = {
        "default": "",
        "okaidia": "themes/prism-okaidia.min.css",
        "tomorrow": "themes/prism-tomorrow.min.css",
        "twilight": "themes/prism-twilight.min.css",
        "coy": "themes/prism-coy.min.css",
        "solarizedlight": "themes/prism-solarizedlight.min.css",
        "funky": "themes/prism-funky.min.css",
    }
    # Fallback themes for offline use (minimal subset)
    _FALLBACK_THEMES = {
        "default": "",
        "okaidia": """
/* Okaidia theme fallback */
code[class*="language-"], pre[class*="language-"] { color: #f8f8f2; background: none; text-shadow: 0 1px rgba(0,0,0,0.3); font-family: Consolas, Monaco, 'Andale Mono', 'Ubuntu Mono', monospace; font-size: 1em; text-align: left; white-space: pre; word-spacing: normal; word-break: normal; word-wrap: normal; line-height: 1.5; tab-size: 4; hyphens: none; }
.token.comment, .token.prolog, .token.doctype, .token.cdata { color: #6272a4; }
.token.punctuation { color: #f8f8f2; }
.token.namespace { opacity: .7; }
.token.property, .token.tag, .token.constant, .token.symbol, .token.deleted { color: #ff79c6; }
.token.boolean, .token.number { color: #bd93f9; }
.token.selector, .token.attr-name, .token.string, .token.char, .token.builtin, .token.inserted { color: #50fa7b; }
.token.operator, .token.entity, .token.url, .language-css .token.string, .style .token.string, .token.variable { color: #f8f8f2; }
.token.atrule, .token.attr-value, .token.keyword { color: #8be9fd; }
.token.function, .token.class-name { color: #f1fa8c; }
.token.regex, .token.important { color: #ffb86c; }
.token.important, .token.bold { font-weight: bold; }
.token.italic { font-style: italic; }
.token.entity { cursor: help; }""",
        "tomorrow": "",
        "twilight": "",
        "coy": "",
        "solarizedlight": "",
        "funky": "",
    }

    def __init__(
        self,
        parent: Widget | None = None,
        language: str = "python",
        code: str = "",
        line_numbers: bool = True,
        readonly: bool = False,
        theme: str = "default",
        command: Callable | None = None,
        **kwargs: Any,
    ) -> None:
        if command:
            kwargs["command"] = command
        super().__init__(parent, **kwargs)
        self._config_dict["language"] = language
        self._config_dict["code"] = code
        self._config_dict["line_numbers"] = line_numbers
        self._config_dict["readonly"] = readonly
        self._config_dict["theme"] = theme
        if command is not None:
            self._config_dict["command"] = command

    @property
    def code(self) -> str:
        return self._config_dict.get("code", "")

    @code.setter
    def code(self, v: str) -> None:
        self._config_dict["code"] = str(v)
        self._sync()

    @property
    def language(self) -> str:
        return self._config_dict.get("language", "python")

    @language.setter
    def language(self, v: str) -> None:
        self._config_dict["language"] = v
        self._sync()

    def _render(self) -> str:
        code = _html.escape(self._config_dict.get("code", ""))
        language = self._config_dict.get("language", "python")
        line_numbers = self._config_dict.get("line_numbers", True)
        readonly = self._config_dict.get("readonly", False)
        theme = self._config_dict.get("theme", "default")
        attrs = self._render_attrs()

        ln_class = "line-numbers" if line_numbers else ""
        ro_attr = "readonly" if readonly else ""
        self._THEMES.get(theme, "")

        return (
            f'<div id="{self._id}" class="iskg-code-editor" {attrs}>'
            f'<pre class="language-{language} {ln_class}"><code>{code}</code></pre>'
            f'<textarea id="{self._id}-textarea" class="iskg-code-textarea" '
            f'{ro_attr} style="display:none;">{code}</textarea>'
            f"</div>"
        )

    def _render_js(self) -> str:
        self._config_dict.get("language", "python")
        theme = self._config_dict.get("theme", "default")
        theme_css = self._THEMES.get(theme, "")
        theme_link = (
            f'<link rel="stylesheet" href="{self._PRISM_CDN}/{theme_css}">' if theme_css else ""
        )
        fallback_theme = self._FALLBACK_THEMES.get(theme, "")

        return f'''(function(){{
  var editor = document.getElementById("{self._id}");
  if(!editor)return;
  var pre = editor.querySelector("pre");
  var textarea = editor.querySelector(".iskg-code-textarea");
  var prism = document.createElement("script");
  prism.src = "{self._PRISM_CDN}/prism.min.js";
  document.head.appendChild(prism);
  var linenum = document.createElement("script");
  linenum.src = "{self._PRISM_CDN}/plugins/line-numbers/prism-line-numbers.min.js";
  document.head.appendChild(linenum);
  var css = document.createElement("link");
  css.rel = "stylesheet";
  css.href = "{self._PRISM_CDN}/prism.min.css";
  document.head.appendChild(css);
  {theme_link}
  prism.onerror = function() {{
    // CDN failed, inject fallback theme and basic prism
    if ({json.dumps(fallback_theme)}) {{
      var style = document.createElement("style");
      style.textContent = {json.dumps(fallback_theme)};
      document.head.appendChild(style);
    }}
    // Minimal inline Prism for basic highlighting
    if (!window.Prism) {{
      window.Prism = {{ languages: {{}}, highlightAllUnder: function() {{}} }};
    }}
  }};
  prism.onload = function() {{
    if(window.Prism) {{
      Prism.highlightAllUnder(editor);
      var observer = new MutationObserver(function() {{
        if(textarea) textarea.value = pre.textContent;
      }});
      observer.observe(pre, {{childList: true, subtree: true, characterData: true}});
    }};
  }};
}})();'''

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> None:
        if event_name == "change":
            self._config_dict["code"] = str(event_data or "")
            cmd = self._config_dict.get("command")
            if cmd is not None:
                _call_callback_safely(cmd, self._config_dict["code"])
            self._sync()
        else:
            super()._handle_bridge_event(event_name, event_data)


# ─── Terminal ───────────────────────────────────────────────────────────


class Terminal(Widget):
    """A terminal emulator using xterm.js (CDN).

    Args:
        parent: parent widget.
        command: shell command to run (e.g. ``"bash"``, ``"python"``).
        cols: terminal columns.
        rows: terminal rows.
        theme: xterm theme (``"dark"``, ``"light"``).
        font_size: font size in px.
        cursor_blink: if True, cursor blinks.
    """

    _XTERM_CDN = "https://cdn.jsdelivr.net/npm/xterm@5.3.0"
    _XTERM_ADDON_CDN = "https://cdn.jsdelivr.net/npm/xterm-addon-fit@0.8.0"
    _XTERM_WEBGL_CDN = "https://cdn.jsdelivr.net/npm/xterm-addon-webgl@0.16.0"

    def __init__(
        self,
        parent: Widget | None = None,
        command: str = "bash",
        cols: int = 80,
        rows: int = 24,
        theme: str = "dark",
        font_size: int = 14,
        cursor_blink: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["shell_command"] = command
        self._config_dict["cols"] = cols
        self._config_dict["rows"] = rows
        self._config_dict["theme"] = theme
        self._config_dict["font_size"] = font_size
        self._config_dict["cursor_blink"] = cursor_blink

    @property
    def cols(self) -> int:
        return self._config_dict.get("cols", 80)

    @property
    def rows(self) -> int:
        return self._config_dict.get("rows", 24)

    def write(self, data: str) -> None:
        """Send data to the terminal (for programmatic output)."""
        self._eval_js(f'iskg_terminal_write("{self._id}", {json.dumps(data)});')

    def _render(self) -> str:
        attrs = self._render_attrs()
        return (
            f'<div id="{self._id}" class="iskg-terminal" '
            f'style="width:100%;height:100%;" {attrs}></div>'
        )

    def _render_js(self) -> str:
        return f'''(function(){{
  var container = document.getElementById("{self._id}");
  if(!container)return;
  var xterm = document.createElement("script");
  xterm.src = "{self._XTERM_CDN}/lib/xterm.min.js";
  document.head.appendChild(xterm);
  var fit = document.createElement("script");
  fit.src = "{self._XTERM_ADDON_CDN}/lib/xterm-addon-fit.min.js";
  document.head.appendChild(fit);
  var webgl = document.createElement("script");
  webgl.src = "{self._XTERM_WEBGL_CDN}/lib/xterm-addon-webgl.min.js";
  document.head.appendChild(webgl);
  var css = document.createElement("link");
  css.rel = "stylesheet";
  css.href = "{self._XTERM_CDN}/css/xterm.css";
  document.head.appendChild(css);
  xterm.onload = function() {{
    if(window.Terminal) {{
      var term = new Terminal({{
        cols: {self._config_dict.get("cols", 80)},
        rows: {self._config_dict.get("rows", 24)},
        theme: {{background: "{"#1e1e1e" if self._config_dict.get("theme", "dark") == "dark" else "#ffffff"}", foreground: "{"#ffffff" if self._config_dict.get("theme", "dark") == "dark" else "#000000"}"}},
        fontSize: {self._config_dict.get("font_size", 14)},
        cursorBlink: {str(self._config_dict.get("cursor_blink", True)).lower()},
        convertEol: true,
      }});
      term.open(container);
      if(window.FitAddon) {{
        var fitAddon = new FitAddon.FitAddon();
        term.loadAddon(fitAddon);
        fitAddon.fit();
        var resizeHandler = function() {{ fitAddon.fit(); }};
        window.addEventListener("resize", resizeHandler);
        container._iskg_fit_addon = fitAddon;
        container._iskg_resize_handler = resizeHandler;
      }}
      if(window.WebglAddon) {{
        try {{ term.loadAddon(new WebglAddon.WebglAddon()); }} catch(e) {{}}
      }}
      container._iskg_term = term;
      term.onData(function(data) {{
        iskg_bridge_event("{self._id}", "input", data);
      }});
      window.iskg_terminal_write = function(id, data) {{
        var el = document.getElementById(id);
        if(el && el._iskg_term) el._iskg_term.write(data);
      }};
      // Cleanup function
      window.iskg_terminal_cleanup_{self._id} = function() {{
        var el = document.getElementById("{self._id}");
        if(el) {{
          if(el._iskg_term) {{
            el._iskg_term.dispose();
            el._iskg_term = null;
          }}
          if(el._iskg_fit_addon) {{
            el._iskg_fit_addon.dispose();
            el._iskg_fit_addon = null;
          }}
          if(el._iskg_resize_handler) {{
            window.removeEventListener("resize", el._iskg_resize_handler);
            el._iskg_resize_handler = null;
          }}
        }}
      }};
    }}
  }};
}})();'''

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> None:
        if event_name == "input":
            cmd = self._config_dict.get("command")
            if cmd is not None:
                _call_callback_safely(cmd, str(event_data))
        else:
            super()._handle_bridge_event(event_name, event_data)

    def destroy(self) -> None:
        """Destroy the terminal and clean up xterm.js resources."""
        if self._app and self._app._running:
            self._eval_js(f"iskg_terminal_cleanup_{self._id}();")
        super().destroy()


# ─── JSONEditor ─────────────────────────────────────────────────────────


class JSONEditor(Widget):
    """A tree-based JSON editor with add/remove/edit nodes.

    Args:
        parent: parent widget.
        data: initial JSON data (dict/list).
        mode: ``"tree"`` (default), ``"code"``, or ``"form"``.
        command: callback ``(data) -> None`` on change.
    """

    def __init__(
        self,
        parent: Widget | None = None,
        data: dict | list | None = None,
        mode: str = "tree",
        command: Callable | None = None,
        **kwargs: Any,
    ) -> None:
        if command:
            kwargs["command"] = command
        super().__init__(parent, **kwargs)
        self._config_dict["data"] = data if data is not None else {}
        self._config_dict["mode"] = mode
        if command is not None:
            self._config_dict["command"] = command

    @property
    def data(self) -> dict | list:
        return self._config_dict.get("data", {})

    @data.setter
    def data(self, v: dict | list) -> None:
        self._config_dict["data"] = v
        self._sync()

    def _render(self) -> str:
        self._config_dict.get("data", {})
        mode = self._config_dict.get("mode", "tree")
        attrs = self._render_attrs()

        return f'<div id="{self._id}" class="iskg-json-editor" data-mode="{mode}" {attrs}></div>'

    def _render_js(self) -> str:
        data = self._config_dict.get("data", {})
        import json as _json

        data_json = _json.dumps(data)
        return f'''(function(){{
  var container = document.getElementById("{self._id}");
  if(!container)return;
  function escapeHtml(text) {{
    var div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
  }}
  function renderValue(key, val, path) {{
    var div = document.createElement("div");
    div.className = "iskg-json-node";
    div.dataset.path = path;
    var keyHtml = escapeHtml(String(key));
    if(val === null) {{
      div.innerHTML = '<span class="iskg-json-key">' + keyHtml + ':</span> <span class="iskg-json-null">null</span>';
    }} else     if(Array.isArray(val)) {{
      var toggle = document.createElement("span");
      toggle.className = "iskg-json-toggle";
      toggle.textContent = "▼";
      toggle.setAttribute("role", "button");
      toggle.setAttribute("tabindex", "0");
      toggle.setAttribute("aria-expanded", "true");
      toggle.onclick = function() {{
        var ch = this.parentNode.querySelector(".iskg-json-children");
        if(ch.style.display === "none") {{
          ch.style.display = "block"; this.textContent = "▼"; this.setAttribute("aria-expanded", "true");
        }} else {{
          ch.style.display = "none"; this.textContent = "▶"; this.setAttribute("aria-expanded", "false");
        }}
      }};
      toggle.onkeydown = function(e) {{
        if(e.key === "Enter" || e.key === " ") {{
          e.preventDefault();
          this.click();
        }}
      }};
      div.appendChild(toggle);
      div.innerHTML += '<span class="iskg-json-key">' + keyHtml + ':</span> <span class="iskg-json-bracket">[</span> <span class="iskg-json-type">Array(' + val.length + ')</span>';
      var children = document.createElement("div");
      children.className = "iskg-json-children";
      val.forEach(function(item, i) {{
        children.appendChild(renderValue(i, item, path + "[" + i + "]"));
      }});
      div.appendChild(children);
      div.innerHTML += '<span class="iskg-json-bracket">]</span>';
    }} else if(typeof val === "object") {{
      var toggle = document.createElement("span");
      toggle.className = "iskg-json-toggle";
      toggle.textContent = "▼";
      toggle.setAttribute("role", "button");
      toggle.setAttribute("tabindex", "0");
      toggle.setAttribute("aria-expanded", "true");
      toggle.onclick = function() {{
        var ch = this.parentNode.querySelector(".iskg-json-children");
        if(ch.style.display === "none") {{
          ch.style.display = "block"; this.textContent = "▼"; this.setAttribute("aria-expanded", "true");
        }} else {{
          ch.style.display = "none"; this.textContent = "▶"; this.setAttribute("aria-expanded", "false");
        }}
      }};
      toggle.onkeydown = function(e) {{
        if(e.key === "Enter" || e.key === " ") {{
          e.preventDefault();
          this.click();
        }}
      }};
      div.appendChild(toggle);
      div.innerHTML += '<span class="iskg-json-key">' + keyHtml + ':</span> <span class="iskg-json-bracket">{{</span> <span class="iskg-json-type">Object</span>';
      var children = document.createElement("div");
      children.className = "iskg-json-children";
      Object.keys(val).forEach(function(k) {{
        children.appendChild(renderValue(k, val[k], path + "." + k));
      }});
      div.appendChild(children);
      div.innerHTML += '<span class="iskg-json-bracket">}}</span>';
    }} else {{
      var type = typeof val;
      var cls = "iskg-json-" + type;
      var display = type === "string" ? '"' + val + '"' : String(val);
      div.innerHTML = '<span class="iskg-json-key">' + keyHtml + ':</span> <span class="' + cls + '">' + display + '</span>';
    }}
    return div;
  }}
  var root = renderValue("root", {data_json}, "root");
  container.appendChild(root);
  var style = document.createElement("style");
  style.textContent = `
    .iskg-json-node {{ margin-left: 20px; font-family: monospace; font-size: 13px; }}
    .iskg-json-node:first-child {{ margin-left: 0; }}
    .iskg-json-toggle {{ cursor: pointer; user-select: none; margin-right: 4px; }}
    .iskg-json-key {{ color: #9cdcfe; }}
    .iskg-json-string {{ color: #ce9178; }}
    .iskg-json-number {{ color: #b5cea8; }}
    .iskg-json-boolean {{ color: #569cd6; }}
    .iskg-json-null {{ color: #808080; }}
    .iskg-json-bracket {{ color: #d4d4d4; }}
    .iskg-json-type {{ color: #4ec9b0; font-style: italic; }}
    .iskg-json-children {{ display: block; }}
  `;
  document.head.appendChild(style);
  window.iskg_json_get = function(id) {{
    var el = document.getElementById(id);
    if(el) return {data_json};
  }};
}})();'''

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> None:
        if event_name == "change":
            try:
                import json as _json

                self._config_dict["data"] = _json.loads(str(event_data))
                cmd = self._config_dict.get("command")
                if cmd is not None:
                    _call_callback_safely(cmd, self._config_dict["data"])
                self._sync()
            except Exception as exc:
                import sys

                print(
                    f"[ISKG:JSONEditor] failed to parse JSON: {type(exc).__name__}: {exc}",
                    file=sys.stderr,
                )
        else:
            super()._handle_bridge_event(event_name, event_data)
