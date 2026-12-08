from __future__ import annotations

from typing import Any

from ..base import Widget

# ─── Animation utilities ───────────────────────────────────────────────────

# CSS animation classes (referenced from ifaz.css)
ANIMATION_CLASSES = {
    "fade_in": "iskg-fade-in",
    "fade_out": "iskg-fade-out",
    "slide_in": "iskg-slide-in",
    "slide_out": "iskg-slide-out",
    "scale_in": "iskg-scale-in",
    "scale_out": "iskg-scale-out",
    "spin": "iskg-spin",
    "pulse": "iskg-pulse",
    "shake": "iskg-shake",
    "bounce": "iskg-bounce",
}


def animate_js(
    widget_id: str, animation: str, duration: float = 0.3, callback: str | None = None
) -> str:
    """Generate JS to trigger a CSS animation on a widget."""
    css_class = ANIMATION_CLASSES.get(animation, animation)
    cb = f"iskg_bridge_event('{widget_id}','animation_end','{animation}');" if callback else ""
    return f'''(function(){{
  var el=document.getElementById("{widget_id}");
  if(!el)return;
  el.classList.add("{css_class}");
  setTimeout(function(){{el.classList.remove("{css_class}");{cb}}},{int(duration * 1000)});
}})();'''


# ─── Animate widget ───────────────────────────────────────────────────────


class Animate(Widget):
    """A wrapper that applies CSS animations to its child on events.

    Args:
        parent: parent widget.
        child: the widget to animate.
        enter: animation when shown (``"fade_in"``, ``"slide_in"``, ``"scale_in"``).
        exit: animation when hidden (``"fade_out"``, ``"slide_out"``, ``"scale_out"``).
        duration: animation duration in seconds.
        show: initial visibility.
    """

    def __init__(
        self,
        parent: Widget | None = None,
        child: Widget | None = None,
        enter: str = "fade_in",
        exit: str = "fade_out",
        duration: float = 0.3,
        show: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["enter"] = enter
        self._config_dict["exit"] = exit
        self._config_dict["duration"] = duration
        self._config_dict["anim_show"] = show
        self._child = child
        if child is not None:
            child._parent = self

    @property
    def child(self) -> Widget | None:
        return self._child

    @child.setter
    def child(self, v: Widget | None) -> None:
        self._child = v
        if v is not None:
            v._parent = self
        self._sync()

    def set_visible(self, v: bool) -> None:
        old = self._config_dict.get("anim_show", True)
        self._config_dict["anim_show"] = v
        if v != old:
            self._sync()

    def is_visible(self) -> bool:
        return self._config_dict.get("anim_show", True)

    def _render(self) -> str:
        show = self._config_dict.get("anim_show", True)
        enter = self._config_dict.get("enter", "fade_in")
        duration = self._config_dict.get("duration", 0.3)
        attrs = self._render_attrs()
        body = self._child._render() if self._child is not None else ""
        anim_class = ANIMATION_CLASSES.get(enter, enter) if show else ""
        style = f"animation-duration:{duration}s;" if anim_class else ""
        return (
            f'<div id="{self._id}" class="iskg-animate" {attrs} style="{style}">'
            f'<div class="{anim_class}" style="{style}">{body}</div>'
            f"</div>"
        )

    def _render_js(self) -> str:
        enter = self._config_dict.get("enter", "fade_in")
        exit = self._config_dict.get("exit", "fade_out")
        duration = self._config_dict.get("duration", 0.3)
        enter_cls = ANIMATION_CLASSES.get(enter, enter)
        exit_cls = ANIMATION_CLASSES.get(exit, exit)
        return f'''(function(){{
  var el=document.getElementById("{self._id}");
  if(!el)return;
  var inner=el.querySelector("div");
  if(!inner)return;
  // Expose methods
  window.iskg_animate_show_{self._id} = function(show) {{
    var e=document.getElementById("{self._id}");
    if(!e)return;
    var i=e.querySelector("div");
    if(!i)return;
    i.classList.remove("{enter_cls}","{exit_cls}");
    void i.offsetWidth; // reflow
    i.classList.add(show ? "{enter_cls}" : "{exit_cls}");
    e.style.animationDuration="{duration}s";
  }};
}})();'''

    def _render_update_js(self) -> str:
        show = self._config_dict.get("anim_show", True)
        return f"window.iskg_animate_show_{self._id}({str(show).lower()});"

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> None:
        if event_name == "show":
            self.set_visible(str(event_data).lower() == "true")
        else:
            super()._handle_bridge_event(event_name, event_data)

    def _render_children_js(self) -> str:
        return ""


# ─── Responsive widget ───────────────────────────────────────────────────────


class Responsive(Widget):
    """Conditionally render child widget based on viewport breakpoint.

    Args:
        parent: parent widget.
        child: the widget to conditionally render.
        show_at: list of breakpoints where child should be visible
                 (e.g., ["md", "lg", "xl"]).
        hide_at: list of breakpoints where child should be hidden
                 (alternative to show_at).
    """

    _BREAKPOINTS = ["xs", "sm", "md", "lg", "xl", "2xl"]

    def __init__(
        self,
        parent: Widget | None = None,
        child: Widget | None = None,
        show_at: list[str] | None = None,
        hide_at: list[str] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._child = child
        if child is not None:
            child._parent = self
        if show_at is not None:
            self._config_dict["show_at"] = [bp for bp in show_at if bp in self._BREAKPOINTS]
        if hide_at is not None:
            self._config_dict["hide_at"] = [bp for bp in hide_at if bp in self._BREAKPOINTS]
        self._current_bp: str | None = None
        self._visible: bool = True

    @property
    def child(self) -> Widget | None:
        return self._child

    @child.setter
    def child(self, v: Widget | None) -> None:
        self._child = v
        if v is not None:
            v._parent = self
        self._sync()

    def _should_show(self, bp: str) -> bool:
        show_at = self._config_dict.get("show_at")
        hide_at = self._config_dict.get("hide_at")
        if show_at is not None:
            return bp in show_at
        if hide_at is not None:
            return bp not in hide_at
        return True

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> None:
        if event_name == "breakpoint":
            try:
                import json

                data = json.loads(event_data)
                bp = data.get("breakpoint")
                if bp:
                    self._current_bp = bp
                    new_visible = self._should_show(bp)
                    if new_visible != self._visible:
                        self._visible = new_visible
                        self._sync()
            except Exception:
                pass
        else:
            super()._handle_bridge_event(event_name, event_data)

    def _render(self) -> str:
        show = self._visible
        if self._current_bp is not None:
            show = self._should_show(self._current_bp)
        attrs = self._render_attrs()
        attrs = f" {attrs}" if attrs else ""
        if not show:
            return (
                f'<div id="{self._id}" class="iskg-responsive" style="display:none;"{attrs}></div>'
            )
        body = self._child._render() if self._child is not None else ""
        return f'<div id="{self._id}" class="iskg-responsive"{attrs}>{body}</div>'

    def _render_js(self) -> str:
        return f'iskg_register_breakpoint_listener("{self._id}");'

    def _render_children_js(self) -> str:
        return ""


# ─── Tooltip ──────────────────────────────────────────────────────────────


class Tooltip(Widget):
    """A tooltip that appears on hover."""

    _ARIA_ROLE = "tooltip"

    def __init__(
        self,
        parent: Widget | None = None,
        text: str = "",
        delay: int = 500,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["text"] = text
        self._config_dict["delay"] = delay

    def attach(self, target_id: str) -> str:
        text = self._config_dict.get("text", "")
        self._config_dict.get("delay", 500)
        self._tid = target_id
        return f'''(function(){{
  var target=document.getElementById("{target_id}");
  if(!target)return;
  var el=document.createElement("div");
  el.className="iskg-tooltip"; el.innerText="{text}";
  el.style.display="none"; document.body.appendChild(el);
  var timer=null;
  target.onmouseenter=function(e){{
    timer=setTimeout(function(){{
      var r=target.getBoundingClientRect();
      el.style.display="block";
      el.style.left=Math.min(e.clientX,document.documentElement.clientWidth-el.offsetWidth)+"px";
      var ty=Math.min(r.bottom+4,e.clientY+18);
      el.style.top=Math.min(ty,document.documentElement.clientHeight-el.offsetHeight-4)+"px";
    }},{{delay}});
  }};
  target.onmouseleave=function(){{clearTimeout(timer);el.style.display="none";}};
}})();'''

    def _render(self) -> str:
        return ""

    def _render_js(self) -> str:
        return ""

    def _render_children_js(self) -> str:
        return ""
