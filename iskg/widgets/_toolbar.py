"""Toolbar (movable, customizable), MDI subwindows, SystemTray, and UndoStack.

- :class:`ToolBar` — horizontal toolbar with toggleable buttons.
- :class:`MdiArea` — multi-document interface (overlapping subwindows).
- :class:`MdiSubWindow` — a movable/closable child window.
- :class:`SystemTray` — a notification-area icon with menu.
- :class:`UndoStack` / :class:`UndoCommand` — QUndoStack-style undo/redo.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from ..base import Widget, _call_callback_safely
from ._controls import Button
from ._layout import HBox

# ─── ToolBar ────────────────────────────────────────────────────────────


class ToolBar(Widget):
    """A horizontal toolbar with toggleable buttons.

    Buttons are registered with :meth:`add_action` and emitted as
    ``"action"`` events. The toolbar can be made floatable.

    Args:
        parent: parent widget.
        floating: if ``True`` the toolbar can be dragged free.
        command: optional callback ``(action_id) -> None``.
    """

    def __init__(
        self,
        parent: Widget | None = None,
        floating: bool = False,
        command: Callable | None = None,
        **kwargs: Any,
    ) -> None:
        if command:
            kwargs["command"] = command
        super().__init__(parent, **kwargs)
        self._config_dict["floating"] = floating
        self._config_dict["active_id"] = ""
        self._actions: list[dict] = []
        if command is not None:
            self._config_dict["command"] = command

    def add_action(
        self,
        id: str,
        label: str,
        *,
        icon: str = "",
        checkable: bool = False,
        tooltip: str = "",
    ) -> None:
        """Add a button. ``id`` is the unique key emitted on click."""
        self._actions.append(
            {
                "id": id,
                "label": label,
                "icon": icon,
                "checkable": checkable,
                "tooltip": tooltip,
            }
        )
        self._sync()

    def add_separator(self) -> None:
        self._actions.append({"separator": True})
        self._sync()

    def set_active(self, id: str) -> None:
        """Set the currently-checked action (radio-style)."""
        self._config_dict["active_id"] = id
        self._sync()

    def clear(self) -> None:
        self._actions.clear()
        self._config_dict["active_id"] = ""
        self._sync()

    def _render(self) -> str:
        attrs = self._render_attrs()
        parts: list[str] = []
        for a in self._actions:
            if a.get("separator"):
                parts.append('<span class="iskg-toolbar-sep"></span>')
                continue
            cls = "iskg-toolbar-btn"
            if a.get("checkable") and self._config_dict.get("active_id") == a["id"]:
                cls += " active"
            tt = f' title="{a.get("tooltip", "")}"' if a.get("tooltip") else ""
            ico = f'<span class="iskg-toolbar-ico">{a["icon"]}</span>' if a.get("icon") else ""
            parts.append(
                f'<button class="{cls}" data-id="{a["id"]}"{tt}>{ico}'
                f'<span class="iskg-toolbar-lbl">{a["label"]}</span></button>'
            )
        return f'<div id="{self._id}" class="iskg-toolbar" {attrs}>' + "".join(parts) + "</div>"

    def _render_js(self) -> str:
        return f'''(function(){{
  var el=document.getElementById("{self._id}");
  el.querySelectorAll(".iskg-toolbar-btn").forEach(function(b){{
    b.onclick=function(){{
      var id=b.dataset.id;
      iskg_bridge_event("{self._id}","action",id);
    }};
  }});
}})();'''

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> None:
        if event_name == "action":
            aid = str(event_data or "")
            self._config_dict["active_id"] = aid
            cmd = self._config_dict.get("command")
            if cmd is not None:
                _call_callback_safely(cmd, aid)
            self._sync()
        else:
            super()._handle_bridge_event(event_name, event_data)


# ─── MDI (Multi-Document Interface) ─────────────────────────────────────


class MdiSubWindow(Widget):
    """A movable, resizable, minimizable, maximizable, closable subwindow
    inside an :class:`MdiArea`.

    Args:
        parent: the parent :class:`MdiArea`.
        title: title-bar text.
        content: child widget shown inside the subwindow body.
        x, y: initial position in px (relative to the MDI area).
        width, height: initial size in px.
        closable: if ``True`` a × button is shown.
        minimizable: if ``True`` a minimize button is shown.
        maximizable: if ``True`` a maximize/restore button is shown.
    """

    # Window states
    STATE_NORMAL = "normal"
    STATE_MINIMIZED = "minimized"
    STATE_MAXIMIZED = "maximized"

    def __init__(
        self,
        parent: Widget | None = None,
        title: str = "SubWindow",
        content: Widget | None = None,
        x: int = 40,
        y: int = 40,
        width: int = 360,
        height: int = 240,
        closable: bool = True,
        minimizable: bool = True,
        maximizable: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["title"] = title
        self._config_dict["x"] = x
        self._config_dict["y"] = y
        self._config_dict["width"] = width
        self._config_dict["height"] = height
        self._config_dict["closable"] = closable
        self._config_dict["minimizable"] = minimizable
        self._config_dict["maximizable"] = maximizable
        self._config_dict["window_state"] = self.STATE_NORMAL
        self._config_dict["open"] = True
        # For restore after maximize
        self._restore_geometry: dict[str, int] | None = None
        self._content = content
        if content is not None:
            content._parent = self

    @property
    def title(self) -> str:
        return self._config_dict.get("title", "")

    @title.setter
    def title(self, v: str) -> None:
        self._config_dict["title"] = str(v)
        self._sync()

    @property
    def window_state(self) -> str:
        return self._config_dict.get("window_state", self.STATE_NORMAL)

    @property
    def content(self) -> Widget | None:
        return self._content

    @content.setter
    def content(self, v: Widget | None) -> None:
        self._content = v
        if v is not None:
            v._parent = self
        self._sync()

    def close(self) -> None:
        self._config_dict["open"] = False
        self._sync()

    def destroy(self) -> None:
        """Destroy the subwindow and clean up JS global event listeners."""
        if self._app and self._app._running:
            self._eval_js(f'iskg_cleanup("{self._id}");')
        super().destroy()

    def minimize(self) -> None:
        if self.window_state == self.STATE_MINIMIZED:
            return
        self._config_dict["window_state"] = self.STATE_MINIMIZED
        self._sync()

    def maximize(self) -> None:
        if self.window_state == self.STATE_MAXIMIZED:
            return
        # Save geometry for restore
        self._restore_geometry = {
            "x": self._config_dict.get("x", 0),
            "y": self._config_dict.get("y", 0),
            "width": self._config_dict.get("width", 360),
            "height": self._config_dict.get("height", 240),
        }
        self._config_dict["window_state"] = self.STATE_MAXIMIZED
        self._sync()

    def restore(self) -> None:
        if self.window_state == self.STATE_NORMAL:
            return
        if self._restore_geometry:
            self._config_dict["x"] = self._restore_geometry["x"]
            self._config_dict["y"] = self._restore_geometry["y"]
            self._config_dict["width"] = self._restore_geometry["width"]
            self._config_dict["height"] = self._restore_geometry["height"]
        self._config_dict["window_state"] = self.STATE_NORMAL
        self._sync()

    def toggle_maximize(self) -> None:
        if self.window_state == self.STATE_MAXIMIZED:
            self.restore()
        else:
            self.maximize()

    def _render(self) -> str:
        title = self._config_dict.get("title", "")
        x, y = self._config_dict.get("x", 0), self._config_dict.get("y", 0)
        w, h = self._config_dict.get("width", 360), self._config_dict.get("height", 240)
        state = self._config_dict.get("window_state", self.STATE_NORMAL)
        attrs = self._render_attrs()
        display = "block" if self._config_dict.get("open", True) else "none"
        closable = self._config_dict.get("closable", True)
        minimizable = self._config_dict.get("minimizable", True)
        maximizable = self._config_dict.get("maximizable", True)

        # Titlebar buttons
        buttons = []
        if minimizable:
            btn_char = "⎯" if state != self.STATE_MINIMIZED else "□"
            buttons.append(
                f'<span class="iskg-mdi-btn iskg-mdi-min" data-action="minimize" title="Minimizar">{btn_char}</span>'
            )
        if maximizable:
            btn_char = "□" if state != self.STATE_MAXIMIZED else "❐"
            buttons.append(
                f'<span class="iskg-mdi-btn iskg-mdi-max" data-action="maximize" title="Maximizar">{btn_char}</span>'
            )
        if closable:
            buttons.append(
                '<span class="iskg-mdi-btn iskg-mdi-close" data-action="close" title="Cerrar">\u2715</span>'
            )
        close_btn = "".join(buttons)

        # Resize handles
        handles = ""
        if state == self.STATE_NORMAL:
            handles = (
                '<div class="iskg-mdi-handle n" data-dir="n"></div>'
                '<div class="iskg-mdi-handle s" data-dir="s"></div>'
                '<div class="iskg-mdi-handle w" data-dir="w"></div>'
                '<div class="iskg-mdi-handle e" data-dir="e"></div>'
                '<div class="iskg-mdi-handle nw" data-dir="nw"></div>'
                '<div class="iskg-mdi-handle ne" data-dir="ne"></div>'
                '<div class="iskg-mdi-handle sw" data-dir="sw"></div>'
                '<div class="iskg-mdi-handle se" data-dir="se"></div>'
            )

        body = self._content._render() if self._content is not None else ""
        body_display = "none" if state == self.STATE_MINIMIZED else "block"

        return (
            f'<div id="{self._id}" class="iskg-mdi-sub iskg-mdi-state-{state}" '
            f'style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;display:{display};" {attrs}>'
            f"{handles}"
            f'<div class="iskg-mdi-titlebar">'
            f'<span class="title">{title}</span><span class="iskg-mdi-btns">{close_btn}</span></div>'
            f'<div class="iskg-mdi-body" style="display:{body_display};">{body}</div>'
            f"</div>"
        )

    def _render_js(self) -> str:
        self._config_dict.get("window_state", self.STATE_NORMAL)
        return f'''(function(){{
  var el=document.getElementById("{self._id}");
  if(!el)return;
  var bar=el.querySelector(".iskg-mdi-titlebar");
  var btns=el.querySelector(".iskg-mdi-btns");
  var body=el.querySelector(".iskg-mdi-body");
  var mdiArea = el.closest(".iskg-mdi-area");

  // --- Drag to move ---
  if(bar){{
    var dragging=false, ox=0, oy=0;
    bar.onmousedown=function(e){{
      if(e.target.classList.contains("iskg-mdi-btn")) return;
      // Bring to front
      if(mdiArea) mdiArea.style.zIndex = (parseInt(mdiArea.style.zIndex)||0)+1;
      el.style.zIndex = (parseInt(el.style.zIndex)||0)+1;
      dragging=true;
      ox=e.clientX-parseInt(el.style.left);
      oy=e.clientY-parseInt(el.style.top);
      document.body.style.userSelect="none";
      el.classList.add("iskg-mdi-dragging");
    }};
    var dragMove = function(e){{
      if(dragging){{
        var nx=e.clientX-ox, ny=e.clientY-oy;
        // Containment within MDI area
        if(mdiArea){{
          var areaRect=mdiArea.getBoundingClientRect();
          var elRect=el.getBoundingClientRect();
          nx=Math.max(0, Math.min(nx, areaRect.width - Math.min(elRect.width, 100)));
          ny=Math.max(0, Math.min(ny, areaRect.height - Math.min(elRect.height, 30)));
        }}
        el.style.left=nx+"px";
        el.style.top=ny+"px";
        iskg_bridge_event("{self._id}","move",nx+","+ny);
      }}
    }};
    var dragEnd = function(){{dragging=false;document.body.style.userSelect="";el.classList.remove("iskg-mdi-dragging");}};
    document.addEventListener("mousemove", dragMove);
    document.addEventListener("mouseup", dragEnd);
  }}

  // --- Titlebar buttons ---
  if(btns){{
    btns.onclick=function(e){{
      var btn=e.target.closest(".iskg-mdi-btn");
      if(!btn) return;
      var action=btn.dataset.action;
      iskg_bridge_event("{self._id}",action,"");
    }};
  }}

  // --- Resize handles ---
  var resizing=false, startX=0, startY=0, startW=0, startH=0, startL=0, startT=0, dir="";
  el.querySelectorAll(".iskg-mdi-handle").forEach(function(h){{
    h.onmousedown=function(e){{
      e.stopPropagation();
      resizing=true;
      dir=this.dataset.dir;
      startX=e.clientX; startY=e.clientY;
      startW=parseInt(el.style.width); startH=parseInt(el.style.height);
      startL=parseInt(el.style.left); startT=parseInt(el.style.top);
      document.body.style.userSelect="none";
      el.classList.add("iskg-mdi-resizing");
    }};
  }});
  var resizeMove = function(e){{
    if(!resizing) return;
    var dx=e.clientX-startX, dy=e.clientY-startY;
    var nx=startL, ny=startT, nw=startW, nh=startH;
    if(dir.includes("w")){{nw=startW-dx; nx=startL+dx;}}
    if(dir.includes("e")) nw=startW+dx;
    if(dir.includes("n")){{nh=startH-dy; ny=startT+dy;}}
    if(dir.includes("s")) nh=startH+dy;
    // Minimum size
    nw=Math.max(150,nw); nh=Math.max(80,nh);
    // Containment
    if(mdiArea){{
      var areaRect=mdiArea.getBoundingClientRect();
      nw=Math.min(nw, areaRect.width-nx);
      nh=Math.min(nh, areaRect.height-ny);
    }}
    el.style.width=nw+"px"; el.style.height=nh+"px";
    el.style.left=nx+"px"; el.style.top=ny+"px";
    iskg_bridge_event("{self._id}","resize",nw+","+nh+","+nx+","+ny);
  }};
  var resizeEnd = function(){{resizing=false;document.body.style.userSelect="";el.classList.remove("iskg-mdi-resizing");}};
  document.addEventListener("mousemove", resizeMove);
  document.addEventListener("mouseup", resizeEnd);

  // --- Click to focus (bring to front) ---
  el.onmousedown=function(){{
    if(mdiArea) mdiArea.style.zIndex = (parseInt(mdiArea.style.zIndex)||0)+1;
    el.style.zIndex = (parseInt(el.style.zIndex)||0)+1;
    iskg_bridge_event("{self._id}","focus","");
  }};
  // Register cleanup for global event listeners
  iskg_register_cleanup("{self._id}", function(){{
    document.removeEventListener("mousemove", dragMove);
    document.removeEventListener("mouseup", dragEnd);
    document.removeEventListener("mousemove", resizeMove);
    document.removeEventListener("mouseup", resizeEnd);
  }});
}})();'''

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> None:
        if event_name == "close":
            self.close()
        elif event_name == "minimize":
            self.minimize()
        elif event_name == "maximize":
            self.toggle_maximize()
        elif event_name == "move":
            try:
                x, y = (int(v) for v in str(event_data).split(","))
                self._config_dict["x"] = x
                self._config_dict["y"] = y
            except (ValueError, TypeError):
                pass
        elif event_name == "resize":
            try:
                parts = str(event_data).split(",")
                if len(parts) == 4:
                    w, h, x, y = (int(v) for v in parts)
                    self._config_dict["width"] = w
                    self._config_dict["height"] = h
                    self._config_dict["x"] = x
                    self._config_dict["y"] = y
            except (ValueError, TypeError):
                pass
        elif event_name == "focus":
            # Z-order handled in JS, but we can track active window
            pass
        else:
            super()._handle_bridge_event(event_name, event_data)


class MdiArea(Widget):
    """An area containing movable :class:`MdiSubWindow` children.

    Features: subwindow management, tile/cascade/arrange icons,
    window menu, scrollbars for overflow, keyboard navigation.

    Args:
        parent: parent widget.
        command: optional ``(action, subwindow_id) -> None`` callback
            fired on subwindow events (close, focus, etc.).
    """

    def __init__(
        self,
        parent: Widget | None = None,
        command: Callable | None = None,
        **kwargs: Any,
    ) -> None:
        if command:
            kwargs["command"] = command
        super().__init__(parent, **kwargs)
        self._subs: list[MdiSubWindow] = []
        self._active_sub: MdiSubWindow | None = None
        if command is not None:
            self._config_dict["command"] = command

    def add_subwindow(self, sub: MdiSubWindow) -> MdiSubWindow:
        sub._parent = self
        self._subs.append(sub)
        self._active_sub = sub
        self._sync()
        return sub

    def remove_subwindow(self, sub: MdiSubWindow) -> bool:
        if sub in self._subs:
            self._subs.remove(sub)
            if self._active_sub is sub:
                self._active_sub = self._subs[-1] if self._subs else None
            self._sync()
            return True
        return False

    def close_all(self) -> None:
        for s in self._subs:
            s.close()
        self._sync()

    def destroy(self) -> None:
        """Destroy the MDI area and all its subwindows."""
        for s in list(self._subs):
            s.destroy()
        self._subs.clear()
        super().destroy()

    def tile(self) -> None:
        n = len(self._subs)
        if n == 0:
            return
        cols = 1
        while cols * cols < n:
            cols += 1
        rows = (n + cols - 1) // cols
        w = self._config_dict.get("width", 600) // cols
        h = self._config_dict.get("height", 400) // rows
        for i, s in enumerate(self._subs):
            if s.window_state != MdiSubWindow.STATE_NORMAL:
                s.restore()
            r, c = i // cols, i % cols
            s._config_dict["x"] = c * w
            s._config_dict["y"] = r * h
            s._config_dict["width"] = w
            s._config_dict["height"] = h
        self._sync()

    def cascade(self) -> None:
        for i, s in enumerate(self._subs):
            if s.window_state != MdiSubWindow.STATE_NORMAL:
                s.restore()
            s._config_dict["x"] = 20 + i * 24
            s._config_dict["y"] = 20 + i * 24
        self._sync()

    def arrange_icons(self) -> None:
        """Arrange minimized windows at the bottom."""
        y = self._config_dict.get("height", 400) - 40
        x = 4
        for s in self._subs:
            if s.window_state == MdiSubWindow.STATE_MINIMIZED:
                s._config_dict["x"] = x
                s._config_dict["y"] = y
                s._config_dict["width"] = 160
                s._config_dict["height"] = 30
                x += 164
        self._sync()

    def next_window(self) -> MdiSubWindow | None:
        """Activate next window (Ctrl+Tab)."""
        if not self._subs:
            return None
        idx = self._subs.index(self._active_sub) if self._active_sub in self._subs else -1
        idx = (idx + 1) % len(self._subs)
        self._active_sub = self._subs[idx]
        self._sync()
        return self._active_sub

    def prev_window(self) -> MdiSubWindow | None:
        """Activate previous window (Ctrl+Shift+Tab)."""
        if not self._subs:
            return None
        idx = self._subs.index(self._active_sub) if self._active_sub in self._subs else 0
        idx = (idx - 1) % len(self._subs)
        self._active_sub = self._subs[idx]
        self._sync()
        return self._active_sub

    def get_window_menu(self) -> list[dict]:
        """Return list of windows for menu."""
        return [
            {
                "id": s._id,
                "title": s.title,
                "state": s.window_state,
                "active": s is self._active_sub,
            }
            for s in self._subs
            if s._config_dict.get("open", True)
        ]

    def _render(self) -> str:
        attrs = self._render_attrs()
        subs_html = "".join(s._render() for s in self._subs)
        return (
            f'<div id="{self._id}" class="iskg-mdi-area" '
            f'style="overflow:auto;position:relative;" {attrs}>'
            f"{subs_html}</div>"
        )

    def _render_js(self) -> str:
        return f'''(function(){{
  var area=document.getElementById("{self._id}");
  if(!area)return;
  // Scrollbar styling
  area.style.overflow="auto";
  // Handle keyboard navigation
  area.tabIndex = 0;
  area.onkeydown=function(e){{
    if(e.ctrlKey && e.key==="Tab"){{
      e.preventDefault();
      iskg_bridge_event("{self._id}","next_window", e.shiftKey ? "prev" : "next");
    }}
  }};
}})();'''

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> None:
        cmd = self._config_dict.get("command")
        if event_name == "close":
            if cmd:
                _call_callback_safely(cmd, "close", event_data)
        elif event_name == "focus":
            # Find and activate the window
            for s in self._subs:
                if s._id == event_data:
                    self._active_sub = s
                    break
            if cmd:
                _call_callback_safely(cmd, "focus", event_data)
        elif event_name == "next_window":
            if event_data == "next":
                self.next_window()
            elif event_data == "prev":
                self.prev_window()
            if cmd:
                _call_callback_safely(cmd, "next_window", event_data)
        else:
            super()._handle_bridge_event(event_name, event_data)


# ─── SystemTray (notification-area icon) ───────────────────────────────


class SystemTray:
    """Application notification-area / system-tray icon.

    Usage::

        tray = SystemTray(app, "MyApp", icon="")
        tray.set_tooltip("MyApp is running")
        tray.notify("Hello", "World")
    """

    def __init__(self, app: Any, name: str, icon: str = "") -> None:
        self.app = app
        self.name = name
        self._icon = icon
        self._tooltip = name
        self._menu_items: list[dict] = []

    def set_icon(self, icon: str) -> None:
        self._icon = icon

    def set_tooltip(self, text: str) -> None:
        self._tooltip = text

    def add_menu_item(self, label: str, callback: Callable) -> None:
        self._menu_items.append({"label": label, "callback": callback})

    def show(self) -> None:
        """Inject the tray icon into the running window."""
        items_js = json.dumps(
            [
                {
                    "label": item["label"],
                    "id": f"tray-{i}",
                }
                for i, item in enumerate(self._menu_items)
            ]
        )
        js = f"""
(function(){{
  var t=document.createElement('div');
  t.id='iskg-tray-{id(self)}';
  t.className='iskg-tray';
  t.innerHTML='<span class="iskg-tray-icon">{self._icon or "●"}</span><span class="iskg-tray-tooltip">{self._tooltip}</span>';
  t.oncontextmenu=function(e){{
    e.preventDefault();
    iskg_open_contextmenu(t.id, {items_js});
  }};
  t.onclick=function(){{iskg_bridge_event('iskg-tray-{id(self)}', 'click', '');}};
  document.body.appendChild(t);
}})();
"""
        self.app.inject_js(js)

    def hide(self) -> None:
        self.app.execute_js(
            f"var t=document.getElementById('iskg-tray-{id(self)}');if(t)t.remove();"
        )

    def notify(self, title: str, message: str) -> None:
        self.app.execute_js(
            f"if(window.Notification)new Notification({json.dumps(title)},"
            f"{{body:{json.dumps(message)}}})"
        )


# ─── Undo/Redo ──────────────────────────────────────────────────────────


class UndoCommand:
    """Base class for undoable actions (Qt ``QUndoCommand`` equivalent).

    Subclasses should override :meth:`undo` and :meth:`redo`.
    """

    def __init__(self, text: str = "") -> None:
        self._text = text
        self._undone = False

    @property
    def text(self) -> str:
        return self._text

    def undo(self) -> None:
        raise NotImplementedError

    def redo(self) -> None:
        raise NotImplementedError


class SetAttrCommand(UndoCommand):
    """Convenience command to undo/redo a single attribute set."""

    def __init__(self, widget: Any, attr: str, new_value: Any) -> None:
        super().__init__(f"Set {attr}")
        self._widget = widget
        self._attr = attr
        self._new = new_value
        self._old = getattr(widget, attr, None)

    def undo(self) -> None:
        setattr(self._widget, self._attr, self._old)

    def redo(self) -> None:
        setattr(self._widget, self._attr, self._new)


class UndoStack:
    """A stack of :class:`UndoCommand` instances with undo/redo.

    Example::

        stack = UndoStack()
        stack.push(SetAttrCommand(entry, "text", "new"))
        stack.undo()  # restores old text
        stack.redo()
    """

    def __init__(self, *, deferred: bool = False) -> None:
        self._undo: list[UndoCommand] = []
        self._redo: list[UndoCommand] = []
        self._on_change: Callable[[UndoStack], None] | None = None
        self._deferred = deferred  # When True, commands are not executed immediately

    def push(self, command: UndoCommand) -> None:
        if self._redo:
            self._redo.clear()
        self._undo.append(command)
        if not self._deferred:
            command.redo()
        self._emit()

    def undo(self) -> bool:
        if not self._undo:
            return False
        cmd = self._undo.pop()
        if not self._deferred:
            cmd.undo()
        self._redo.append(cmd)
        self._emit()
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        cmd = self._redo.pop()
        if not self._deferred:
            cmd.redo()
        self._undo.append(cmd)
        self._emit()
        return True

    def clear(self) -> None:
        self._undo.clear()
        self._redo.clear()
        self._emit()

    def on_change(self, callback: Callable[[UndoStack], None]) -> None:
        self._on_change = callback

    def _emit(self) -> None:
        if self._on_change is not None:
            _call_callback_safely(self._on_change, self)

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    @property
    def undo_text(self) -> str:
        return self._undo[-1].text if self._undo else ""

    @property
    def redo_text(self) -> str:
        return self._redo[-1].text if self._redo else ""

    # Headless/testing helpers
    def to_dict(self) -> dict:
        """Serialize stack state for testing/debugging."""
        return {
            "undo": [cmd.text for cmd in self._undo],
            "redo": [cmd.text for cmd in self._redo],
            "can_undo": self.can_undo,
            "can_redo": self.can_redo,
            "deferred": self._deferred,
        }

    @classmethod
    def from_dict(cls, data: dict) -> UndoStack:
        """Reconstruct stack from serialized state (for testing only)."""
        stack = cls(deferred=data.get("deferred", False))
        # Note: commands cannot be fully restored without their original objects
        # This is a placeholder for future enhancement
        return stack


class UndoButton(Button):
    """A button bound to an :class:`UndoStack` that calls :meth:`UndoStack.undo`.

    The button label shows ``"Deshacer: <command text>"`` when a command is
    available, and the button is disabled when ``can_undo`` is ``False``.
    """

    def __init__(
        self,
        parent: Widget | None = None,
        stack: UndoStack | None = None,
        label: str = "Deshacer",
        **kwargs: Any,
    ) -> None:
        self._stack = stack
        self._label = label
        super().__init__(parent, text=f"{label}: ", command=self._on_click, **kwargs)
        self._refresh()

    @property
    def stack(self) -> UndoStack | None:
        return self._stack

    @stack.setter
    def stack(self, value: UndoStack | None) -> None:
        self._stack = value
        self._refresh()

    def _refresh(self) -> None:
        if self._stack is None:
            self.text = self._label
            self.enabled = False
            return
        if self._stack.can_undo:
            self.text = f"{self._label}: {self._stack.undo_text}"
            self.enabled = True
        else:
            self.text = self._label
            self.enabled = False

    def _on_click(self) -> None:
        if self._stack is not None and self._stack.can_undo:
            self._stack.undo()
            self._refresh()

    def _render_js(self) -> str:
        # Button already wires onclick; we only need the label text update.
        return super()._render_js()


class RedoButton(Button):
    """A button bound to an :class:`UndoStack` that calls :meth:`UndoStack.redo`.

    The button label shows ``"Rehacer: <command text>"`` when a command is
    available, and the button is disabled when ``can_redo`` is ``False``.
    """

    def __init__(
        self,
        parent: Widget | None = None,
        stack: UndoStack | None = None,
        label: str = "Rehacer",
        **kwargs: Any,
    ) -> None:
        self._stack = stack
        self._label = label
        super().__init__(parent, text=f"{label}: ", command=self._on_click, **kwargs)
        self._refresh()

    @property
    def stack(self) -> UndoStack | None:
        return self._stack

    @stack.setter
    def stack(self, value: UndoStack | None) -> None:
        self._stack = value
        self._refresh()

    def _refresh(self) -> None:
        if self._stack is None:
            self.text = self._label
            self.enabled = False
            return
        if self._stack.can_redo:
            self.text = f"{self._label}: {self._stack.redo_text}"
            self.enabled = True
        else:
            self.text = self._label
            self.enabled = False

    def _on_click(self) -> None:
        if self._stack is not None and self._stack.can_redo:
            self._stack.redo()
            self._refresh()

    def _render_js(self) -> str:
        return super()._render_js()


# ─── Undo/Redo toolbar group ─────────────────────────────────────────────


class UndoRedoBar(HBox):
    """A horizontal bar with ``UndoButton`` and ``RedoButton`` side by side.

    Binds both buttons to the same :class:`UndoStack` (defaults to the
    application's stack when a parent app is available).
    """

    def __init__(
        self,
        parent: Widget | None = None,
        stack: UndoStack | None = None,
        **kwargs: Any,
    ) -> None:
        if stack is None and parent is not None:
            app = getattr(parent, "_app", None)
            if app is not None:
                stack = app.undo_stack
        super().__init__(parent, gap=6, **kwargs)
        self._undo_btn = UndoButton(stack=stack, label="Deshacer")
        self._redo_btn = RedoButton(stack=stack, label="Rehacer")
        self.add(self._undo_btn)
        self.add(self._redo_btn)
        self._stack = stack

    @property
    def stack(self) -> UndoStack | None:
        return self._stack

    @stack.setter
    def stack(self, value: UndoStack | None) -> None:
        self._stack = value
        self._undo_btn.stack = value
        self._redo_btn.stack = value

    @property
    def undo_button(self) -> UndoButton:
        return self._undo_btn

    @property
    def redo_button(self) -> RedoButton:
        return self._redo_btn
