from __future__ import annotations

import contextlib
import json
from collections.abc import Callable
from typing import Any

from ..base import Widget, _call_callback_safely
from ..metrics import (
    LABEL_FONT_SIZE,
    LABEL_HEIGHT,
    LABEL_LINE_HEIGHT,
    LABEL_PAD_X,
    estimate_text_width,
)


class Label(Widget):
    """A static text label.

    Config options: ``text``, ``wraplength``, ``anchor``, ``justify``,
    plus all CSS properties from ``_CONFIG_TO_CSS`` (``fg``, ``bg``,
    ``font_size``, ``padding``, etc.).
    """

    _FIRST_POSITIONAL_AS_TEXT = True

    def __init__(
        self,
        *args: Any,
        parent: Widget | None = None,
        text: str = "",
        wraplength: int | None = None,
        anchor: str = "",
        justify: str = "",
        **kwargs: Any,
    ) -> None:
        args, kwargs = self._swap_first_positional_str(args, kwargs)
        if args:
            parent = args[0]
        # ``text`` was already keyword-bound by Python; if the swap helper
        # promoted a positional string into ``kwargs['text']`` we need to
        # read it back from kwargs (Python's parameter binding only goes
        # one way: explicit ``text=`` wins, otherwise kwargs is the source).
        if "text" in kwargs and text == "":
            text = kwargs.pop("text")
        super().__init__(parent, **kwargs)
        self._config_dict["text"] = (
            self._textvariable.get() if self._textvariable is not None else text
        )
        if wraplength is not None:
            self._config_dict["wraplength"] = wraplength
        if anchor:
            self._config_dict["anchor"] = anchor
        if justify:
            self._config_dict["justify"] = justify

    @property
    def text(self) -> str:
        return self._config_dict.get("text", "")

    @text.setter
    def text(self, value: str) -> None:
        self._config_dict["text"] = str(value)
        self._sync()

    @property
    def wraplength(self) -> int | None:
        return self._config_dict.get("wraplength")

    @wraplength.setter
    def wraplength(self, value: int | None) -> None:
        if value is not None:
            self._config_dict["wraplength"] = value
        else:
            self._config_dict.pop("wraplength", None)
        self._sync()

    @property
    def anchor(self) -> str:
        return self._config_dict.get("anchor", "")

    @anchor.setter
    def anchor(self, value: str) -> None:
        self._config_dict["anchor"] = value
        self._sync()

    @property
    def justify(self) -> str:
        return self._config_dict.get("justify", "")

    @justify.setter
    def justify(self, value: str) -> None:
        self._config_dict["justify"] = value
        self._sync()

    def _own_min_size(self) -> tuple[int, int]:
        text = self._config_dict.get("text", "")
        raw_fs = self._config_dict.get(
            "font_size", self._config_dict.get("font-size", LABEL_FONT_SIZE)
        )
        try:
            font_size = float(raw_fs)
        except (TypeError, ValueError):
            font_size = LABEL_FONT_SIZE
        # Fase 4 residual: si hay estilo activo, respeta --s-label-font-size
        # salvo que el usuario haya fijado un font_size explícito.
        if "font_size" not in self._config_dict and "font-size" not in self._config_dict:
            try:
                from ._controls import _active_style_overrides

                ov = _active_style_overrides(self)
                if ov is not None and ov.get("label_fs") is not None:
                    font_size = float(ov["label_fs"])
            except Exception:
                pass
        lines = str(text if text is not None else "").splitlines() or [""]
        h = LABEL_HEIGHT if len(lines) <= 1 else LABEL_LINE_HEIGHT * len(lines)
        return (estimate_text_width(text, font_size, pad_x=LABEL_PAD_X), h)

    def _render(self) -> str:
        text = self._config_dict.get("text", "")
        escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        cls = "iskg-label"
        color = self._config_dict.get("color", "")
        if color:
            cls += f" {color}"
        style = self._render_style()
        wl = self._config_dict.get("wraplength")
        if wl is not None:
            style += f"max-width:{wl}px;"
        anc = self._config_dict.get("anchor", "") or self._config_dict.get("justify", "")
        if anc == "center":
            style += "text-align:center;"
        elif anc == "e" or anc == "right":
            style += "text-align:right;"
        elif anc == "w" or anc == "left":
            style += "text-align:left;"
        has_click = "click" in self._bindings or self._config_dict.get("command")
        attrs = self._render_attrs()
        attrs = f" {attrs}" if attrs else ""
        if has_click:
            style += "cursor:pointer;"
            return f'<span id="{self._id}" class="{cls}" style="{style}"{attrs} onclick="iskg_bridge_event(\'{self._id}\',\'click\',\'\')">{escaped}</span>'
        return f'<span id="{self._id}" class="{cls}" style="{style}"{attrs}>{escaped}</span>'

    def _var_updated(self, var: Any) -> None:
        if var is self._textvariable:
            self._config_dict["text"] = var.get()
            self._sync()

    def _render_update_js(self) -> str:
        text = self._config_dict.get("text", "")
        escaped = text.replace("\\", "\\\\").replace("'", "\\'")
        return f'iskg_set_text("{self._id}","{escaped}");'


class ProgressBar(Widget):
    """A clickable progress bar widget.

    Supports click-to-set-value, ``command`` callbacks, ``bind("change", cb)``,
    and variable binding.

    Config options: ``value``, ``max``, ``show_text`` (bool, show percentage),
    ``width``, plus all CSS properties.
    """

    _ARIA_ROLE = "progressbar"

    def _render_aria_attrs(self) -> str:
        val = self._config_dict.get("value", 0)
        mx = self._config_dict.get("max", 100)
        pct = min(100, max(0, (val / mx * 100))) if mx > 0 else 0
        result = f' role="progressbar" aria-valuenow="{val}" aria-valuemin="0" aria-valuemax="{mx}" aria-valuetext="{int(pct)}%"'
        if self._config_dict.get("disabled"):
            result += ' aria-disabled="true"'
        return result

    def __init__(
        self,
        parent: Widget | None = None,
        value: float = 0,
        max_: int = 100,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["value"] = value
        self._config_dict["max"] = max_

    @property
    def value(self) -> float:
        return self._config_dict.get("value", 0)

    @value.setter
    def value(self, v: float) -> None:
        self._config_dict["value"] = float(v)
        self._sync()

    @property
    def max_(self) -> float:
        return self._config_dict.get("max", 100)

    @max_.setter
    def max_(self, v: float) -> None:
        self._config_dict["max"] = float(v)
        self._sync()

    @property
    def show_text(self) -> bool:
        return self._get_cfg("show-text", False)

    @show_text.setter
    def show_text(self, v: bool) -> None:
        self._config_dict["show-text"] = bool(v)
        self._sync()

    @property
    def enabled(self) -> bool:
        return not self._config_dict.get("disabled", False)

    @enabled.setter
    def enabled(self, value: bool) -> None:
        self._set_state("normal" if value else "disabled")

    def _render(self) -> str:
        val = self._config_dict.get("value", 0)
        mx = self._config_dict.get("max", 100)
        pct = min(100, max(0, (val / mx * 100))) if mx > 0 else 0
        show_text = self._get_cfg("show-text", False)
        style = self._render_style()
        attrs = self._render_attrs()
        width = self._config_dict.get("width")
        w = f"width:{width}px;" if width is not None else ""
        text_html = ""
        if show_text:
            text_html = f'<span class="iskg-progress-text">{int(pct)}%</span>'
        return f'''<div class="iskg-progress-wrap" id="{self._id}" style="{style}{w}" {attrs}>
  <div class="iskg-progress-fill" id="{self._id}-fill" style="width:{pct}%"></div>
  {text_html}
</div>'''

    def _render_update_js(self) -> str:
        val = self._config_dict.get("value", 0)
        mx = self._config_dict.get("max", 100)
        pct = min(100, max(0, (val / mx * 100))) if mx > 0 else 0
        return f'''var el=document.getElementById("{self._id}-fill");
if(el)el.style.width="{pct}%";
var t=document.getElementById("{self._id}").querySelector(".iskg-progress-text");
if(t)t.innerText="{int(pct)}%";'''

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> str | None:
        if event_name == "change":
            with contextlib.suppress(ValueError, TypeError):
                self._config_dict["value"] = float(event_data)
        return super()._handle_bridge_event(event_name, event_data)

    def _render_js(self) -> str:
        mx = self._config_dict.get("max", 100)
        return f'''document.getElementById("{self._id}").onclick=function(e){{
  var r=this.getBoundingClientRect();
  var pct=Math.max(0,Math.min(100,(e.clientX-r.left)/r.width*100));
  var val=pct/100*{mx};
  this.querySelector(".iskg-progress-fill").style.width=pct+"%";
  var t=this.querySelector(".iskg-progress-text");
  if(t)t.innerText=Math.round(pct)+"%";
  iskg_bridge_event("{self._id}","change",val.toString());
}};'''


class LEDDisplay(Widget):
    """A seven-segment LED-style digital display."""

    def __init__(
        self,
        parent: Widget | None = None,
        value: Any = 0,
        digits: int = 4,
        color: str = "green",
        label: str = "",
        height: int = 32,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["value"] = value
        self._config_dict["digits"] = digits
        self._config_dict["color"] = color
        self._config_dict["label"] = label
        self._config_dict["height"] = height

    @property
    def value(self) -> Any:
        return self._config_dict.get("value", 0)

    @value.setter
    def value(self, v: Any) -> None:
        self._config_dict["value"] = v
        self._sync()

    @property
    def digits(self) -> int:
        return self._config_dict.get("digits", 4)

    @digits.setter
    def digits(self, v: int) -> None:
        self._config_dict["digits"] = max(1, int(v))
        self._sync()

    @property
    def color(self) -> str:
        return self._config_dict.get("color", "green")

    @color.setter
    def color(self, v: str) -> None:
        self._config_dict["color"] = str(v)
        self._sync()

    @property
    def label(self) -> str:
        return self._config_dict.get("label", "")

    @label.setter
    def label(self, v: str) -> None:
        self._config_dict["label"] = str(v)
        self._sync()

    def _render(self) -> str:
        digits = self._config_dict.get("digits", 4)
        val = self._config_dict.get("value", 0)
        color = self._config_dict.get("color", "green")
        label = self._config_dict.get("label", "")
        height = self._config_dict.get("height", 32)
        style = self._render_style()
        disp = str(val).rjust(digits, "0")[:digits]
        font_size = max(12, height - 10)
        padt = (height - font_size) // 2
        lbl_html = f'<div class="iskg-led-label">{label}</div>' if label else ""
        attrs = self._render_attrs()
        attrs = f" {attrs}" if attrs else ""
        return f'''<div id="{self._id}" class="iskg-led-wrap" style="{style}"{attrs}>
  {lbl_html}
  <div class="iskg-led-digits iskg-led-{color}" style="font-size:{font_size}px;height:{height}px;line-height:{height - padt * 2}px;padding:{padt}px 8px;">
    {disp}
  </div>
</div>'''

    def _render_update_js(self) -> str:
        digits = self._config_dict.get("digits", 4)
        val = self._config_dict.get("value", 0)
        disp = str(val).rjust(digits, "0")[:digits]
        return f'''var el=document.getElementById("{self._id}");
if(el)el.querySelector(".iskg-led-digits").innerText="{disp}";'''


class IndicatorLED(Widget):
    """A small colored indicator light."""

    def __init__(
        self,
        parent: Widget | None = None,
        color: str = "green",
        size: int = 8,
        active: bool = True,
        label: str = "",
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["color"] = color
        self._config_dict["size"] = size
        self._config_dict["active"] = active
        self._config_dict["label"] = label

    @property
    def active(self) -> bool:
        return self._config_dict.get("active", True)

    @active.setter
    def active(self, v: bool) -> None:
        self._config_dict["active"] = bool(v)
        self._sync()

    @property
    def color(self) -> str:
        return self._config_dict.get("color", "green")

    @color.setter
    def color(self, value: str) -> None:
        self._config_dict["color"] = str(value)
        self._sync()

    @property
    def label(self) -> str:
        return self._config_dict.get("label", "")

    @label.setter
    def label(self, v: str) -> None:
        self._config_dict["label"] = str(v)
        self._sync()

    @property
    def size(self) -> int:
        return self._config_dict.get("size", 8)

    @size.setter
    def size(self, v: int) -> None:
        self._config_dict["size"] = int(v)
        self._sync()

    def _col_map(self) -> dict[str, str]:
        return {
            "green": "#4ade80",
            "red": "#ef4444",
            "amber": "#f59e0b",
            "cyan": "#22d3ee",
            "blue": "#60a5fa",
        }

    def _render(self) -> str:
        size = self._config_dict.get("size", 8)
        color = self._config_dict.get("color", "green")
        active = self._config_dict.get("active", True)
        label = self._config_dict.get("label", "")
        style = self._render_style()
        col_map = {
            "green": "#4ade80",
            "red": "#ef4444",
            "amber": "#f59e0b",
            "cyan": "#22d3ee",
            "blue": "#60a5fa",
        }
        col = col_map.get(color, "#4ade80")
        on_cls = "iskg-indicator-on" if active else "iskg-indicator-off"
        shadow = f"0 0 {size}px {col}" if active else "none"
        lbl_html = f'<span class="iskg-indicator-label">{label}</span>' if label else ""
        attrs = self._render_attrs()
        attrs = f" {attrs}" if attrs else ""
        return f'''<div id="{self._id}" class="iskg-indicator" style="{style}"{attrs}>
  <span class="iskg-indicator-dot {on_cls}" style="width:{size}px;height:{size}px;background:{col};box-shadow:{shadow};"></span>
  {lbl_html}
</div>'''

    def _render_update_js(self) -> str:
        active = self._config_dict.get("active", True)
        color = self._config_dict.get("color", "green")
        size = self._config_dict.get("size", 8)
        label = self._config_dict.get("label", "")
        on_cls = "iskg-indicator-on" if active else "iskg-indicator-off"
        col_map = self._col_map()
        col = col_map.get(color, "#4ade80")
        shadow = f"0 0 {size}px {col}" if active else "none"

        return f'''var el=document.getElementById("{self._id}");
if(el){{var d=el.querySelector(".iskg-indicator-dot");
if(d){{d.className="iskg-indicator-dot {on_cls}";d.style.width="{size}px";d.style.height="{size}px";d.style.background="{col}";d.style.boxShadow="{shadow}";}}
var lbl=el.querySelector(".iskg-indicator-label");
if(lbl){{lbl.innerText={json.dumps(label)};}}}}'''


class RadialGauge(Widget):
    """A radial gauge dial for displaying values."""

    def __init__(
        self,
        parent: Widget | None = None,
        from_: int = 0,
        to: int = 100,
        value: float = 50,
        size: int = 100,
        label: str = "",
        units: str = "",
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["from"] = from_
        self._config_dict["to"] = to
        self._config_dict["value"] = value
        self._config_dict["size"] = size
        self._config_dict["label"] = label
        self._config_dict["units"] = units

    @property
    def value(self) -> float:
        return self._config_dict.get("value", 0)

    @value.setter
    def value(self, v: float) -> None:
        self._config_dict["value"] = float(v)
        self._sync()

    @property
    def from_(self) -> int:
        return self._config_dict.get("from", 0)

    @from_.setter
    def from_(self, v: int) -> None:
        self._config_dict["from"] = int(v)
        self._sync()

    @property
    def to(self) -> int:
        return self._config_dict.get("to", 100)

    @to.setter
    def to(self, v: int) -> None:
        self._config_dict["to"] = int(v)
        self._sync()

    @property
    def label(self) -> str:
        return self._config_dict.get("label", "")

    @label.setter
    def label(self, v: str) -> None:
        self._config_dict["label"] = str(v)
        self._sync()

    @property
    def units(self) -> str:
        return self._config_dict.get("units", "")

    @units.setter
    def units(self, v: str) -> None:
        self._config_dict["units"] = str(v)
        self._sync()

    def _render(self) -> str:
        size = self._config_dict.get("size", 100)
        label = self._config_dict.get("label", "")
        units = self._config_dict.get("units", "")
        style = self._render_style()
        lbl_html = (
            f'<div class="iskg-gauge-label">{label}{" " + units if units else ""}</div>'
            if label or units
            else ""
        )
        attrs = self._render_attrs()
        attrs = f" {attrs}" if attrs else ""
        return f'''<div id="{self._id}" class="iskg-gauge-wrap" style="{style}width:{size}px;"{attrs}>
  <canvas id="{self._id}-cv" class="iskg-gauge-canvas" width="{size}" height="{size + 20}"></canvas>
  {lbl_html}
</div>'''

    def _render_js(self) -> str:
        size = self._config_dict.get("size", 100)
        lo = self._config_dict.get("from", 0)
        hi = self._config_dict.get("to", 100)
        val = self._config_dict.get("value", 50)
        cx, cy = size // 2, size // 2 + 5
        r = cx - 10
        return f'''(function(){{
  var cv=document.getElementById("{self._id}-cv");
  var ctx=cv.getContext("2d");
  var cx={cx},cy={cy},r={r},lo={lo},hi={hi},val={val};
  var arcStart=135,arcSweep=270;
  function draw(v){{
    ctx.clearRect(0,0,cv.width,cv.height);
    var p=(v-lo)/(hi-lo);
    var endA=arcStart+p*arcSweep;
    ctx.strokeStyle="#1a2636"; ctx.lineWidth=12;
    ctx.beginPath();
    ctx.arc(cx,cy,r,(-arcStart-arcSweep)*Math.PI/180,-arcStart*Math.PI/180);
    ctx.stroke();
    var grad=ctx.createLinearGradient(0,0,cv.width,0);
    grad.addColorStop(0,"#4ade80"); grad.addColorStop(0.5,"#f59e0b"); grad.addColorStop(1,"#ef4444");
    ctx.strokeStyle=grad; ctx.lineWidth=10;
    ctx.shadowColor="#22d3ee"; ctx.shadowBlur=8;
    ctx.beginPath();
    ctx.arc(cx,cy,r,-endA*Math.PI/180,-arcStart*Math.PI/180);
    ctx.stroke();
    ctx.shadowBlur=0;
    for(var i=0;i<=10;i++){{
      var a=(arcStart+i/10*arcSweep)*Math.PI/180;
      var len=i%5==0?8:4;
      ctx.strokeStyle=i%5==0?"#c8d6e5":"#4a5a6a";
      ctx.lineWidth=i%5==0?1.5:1;
      ctx.beginPath();
      ctx.moveTo(cx+(r-2)*Math.cos(-a),cy+(r-2)*Math.sin(-a));
      ctx.lineTo(cx+(r-len)*Math.cos(-a),cy+(r-len)*Math.sin(-a));
      ctx.stroke();
    }}
    ctx.fillStyle="#c8d6e5";
    ctx.font="bold "+Math.round({size}/8)+"px 'Share Tech Mono',monospace";
    ctx.textAlign="center"; ctx.textBaseline="middle";
    ctx.fillText(Math.round(v),cx,cy+r*0.6);
  }}
  draw(val);
  window.iskg_gauge_{self._id}=draw;
}})();'''

    def _render_update_js(self) -> str:
        val = self._config_dict.get("value", 0)
        return f"var fn=window.iskg_gauge_{self._id};if(fn)fn({val});"


class StatusBar(Widget):
    """A status bar with multiple sections."""

    _ARIA_ROLE = "status"

    def __init__(
        self,
        parent: Widget | None = None,
        sections: list | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["sections"] = sections or []

    @property
    def text(self) -> str:
        sections = self._config_dict.get("sections", [])
        return sections[0].get("text", "") if sections else ""

    @text.setter
    def text(self, value: str) -> None:
        # Build a new sections list (no in-place mutation of the existing
        # list, so callers can keep their own reference and watch for
        # changes).
        sections = list(self._config_dict.get("sections", []))
        if sections:
            sections[0] = {**sections[0], "text": str(value)}
        else:
            sections = [{"text": str(value)}]
        self._config_dict["sections"] = sections
        self._sync()

    @property
    def sections(self) -> list:
        return list(self._config_dict.get("sections", []))

    @sections.setter
    def sections(self, value: list) -> None:
        self._config_dict["sections"] = list(value or [])
        self._sync()

    def _render(self) -> str:
        sections = self._config_dict.get("sections", [])
        style = self._render_style()
        attrs = self._render_attrs()
        parts = []
        for sec in sections:
            if isinstance(sec, dict):
                text = sec.get("text", "")
                color = sec.get("color", "")
                style_attr = f"color:var(--{color})" if color else ""
                parts.append(
                    f'<span class="iskg-statusbar-section" style="{style_attr}">{text}</span>'
                )
            else:
                parts.append(f'<span class="iskg-statusbar-section">{sec}</span>')
        inner = "".join(parts)
        return f'''<div id="{self._id}" class="iskg-statusbar" style="{style}" {attrs}>
  {inner}
</div>'''

    def _render_update_js(self) -> str:
        sections = self._config_dict.get("sections", [])
        inner = "".join(
            f'<span class="iskg-statusbar-section">{s.get("text", "") if isinstance(s, dict) else s}</span>'
            for s in sections
        )
        return f'document.getElementById("{self._id}").innerHTML={json.dumps(inner)};'


class IconLabel(Widget):
    """A label with an inline icon."""

    _FIRST_POSITIONAL_AS_TEXT = True

    def __init__(
        self,
        *args: Any,
        parent: Widget | None = None,
        text: str = "",
        icon: str = "",
        icon_size: int = 14,
        **kwargs: Any,
    ) -> None:
        args, kwargs = self._swap_first_positional_str(args, kwargs)
        if args:
            parent = args[0]
        if "text" in kwargs and text == "":
            text = kwargs.pop("text")
        super().__init__(parent, **kwargs)
        self._config_dict["text"] = text
        self._config_dict["icon"] = icon
        self._config_dict["icon_size"] = icon_size

    @property
    def text(self) -> str:
        return self._config_dict.get("text", "")

    @text.setter
    def text(self, value: str) -> None:
        self._config_dict["text"] = str(value)
        self._sync()

    @property
    def icon(self) -> str:
        return self._config_dict.get("icon", "")

    @icon.setter
    def icon(self, value: str) -> None:
        self._config_dict["icon"] = str(value)
        self._sync()

    @property
    def icon_size(self) -> int:
        return self._config_dict.get("icon_size", 14)

    @icon_size.setter
    def icon_size(self, value: int) -> None:
        self._config_dict["icon_size"] = int(value)
        self._sync()

    def _render(self) -> str:
        text = self._config_dict.get("text", "")
        icon = self._config_dict.get("icon", "")
        icon_size = self._get_cfg("icon-size", 14)
        style = self._render_style()
        icon_html = ""
        if icon:
            if icon.startswith("<"):
                icon_html = f'<span class="iskg-icon" style="width:{icon_size}px;height:{icon_size}px;">{icon}</span>'
            else:
                icon_html = f'<span class="iskg-icon" style="font-size:{icon_size}px;width:{icon_size}px;height:{icon_size}px;">{icon}</span>'
        attrs = self._render_attrs()
        attrs = f" {attrs}" if attrs else ""
        return f'''<span id="{self._id}" class="iskg-iconlabel" style="{style}"{attrs}>
  {icon_html}
  <span class="iskg-iconlabel-text">{text}</span>
</span>'''

    def _render_update_js(self) -> str:
        text = self._config_dict.get("text", "")
        icon = self._config_dict.get("icon", "")
        icon_size = self._get_cfg("icon-size", 14)
        if icon:
            if icon.startswith("<"):
                icon_html = (
                    f'<span class="iskg-icon" style="width:{icon_size}px;'
                    f'height:{icon_size}px;">{icon}</span>'
                )
            else:
                icon_html = (
                    f'<span class="iskg-icon" style="font-size:{icon_size}px;'
                    f'width:{icon_size}px;height:{icon_size}px;">{icon}</span>'
                )
        else:
            icon_html = ""
        return f'''var el=document.getElementById("{self._id}");
if(el){{var t=el.querySelector(".iskg-iconlabel-text");
if(t)t.innerText={json.dumps(text)};
var ic=el.querySelector(".iskg-icon");
if(ic)ic.outerHTML={json.dumps(icon_html)};
else if({json.dumps(bool(icon))})el.insertAdjacentHTML("afterbegin",{json.dumps(icon_html)});}}'''


class ImageBox(Widget):
    """A widget that displays an image."""

    _VALID_FITS = {"contain", "cover", "fill", "none", "scale-down"}

    def __init__(
        self,
        parent: Widget | None = None,
        src: str = "",
        width: int | str = 100,
        height: int | str = 100,
        fit: str = "contain",
        command: Callable | None = None,
        **kwargs: Any,
    ) -> None:
        if fit not in self._VALID_FITS:
            raise ValueError(
                f"ImageBox.fit must be one of {sorted(self._VALID_FITS)}, got {fit!r}"
            )
        if command:
            kwargs["command"] = command
        super().__init__(parent, **kwargs)
        self._config_dict["src"] = src
        self._config_dict["width"] = width
        self._config_dict["height"] = height
        self._config_dict["fit"] = fit
        if command is not None:
            self._config_dict["command"] = command

    @property
    def src(self) -> str:
        return self._config_dict.get("src", "")

    @src.setter
    def src(self, value: str) -> None:
        self._config_dict["src"] = str(value)
        self._sync()

    @property
    def fit(self) -> str:
        return self._config_dict.get("fit", "contain")

    @fit.setter
    def fit(self, value: str) -> None:
        if value not in self._VALID_FITS:
            raise ValueError(
                f"ImageBox.fit must be one of {sorted(self._VALID_FITS)}, got {value!r}"
            )
        self._config_dict["fit"] = str(value)
        self._sync()

    def _render(self) -> str:
        src = self._config_dict.get("src", "")
        width = self._config_dict.get("width", 100)
        height = self._config_dict.get("height", 100)
        fit = self._config_dict.get("fit", "contain")
        style = self._render_style()
        if self._config_dict.get("command"):
            style += "cursor:pointer;"
        w = f"{width}px" if isinstance(width, int) else width
        h = f"{height}px" if isinstance(height, int) else height
        attrs = self._render_attrs()
        attrs = f" {attrs}" if attrs else ""
        return f'''<div id="{self._id}" class="iskg-imagebox" style="{style}width:{w};height:{h};"{attrs}>
  <img src="{src}" style="object-fit:{fit};"/>
</div>'''

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> str | None:
        if event_name == "click":
            cmd = self._config_dict.get("command")
            if cmd is not None:
                _call_callback_safely(cmd)
        return super()._handle_bridge_event(event_name, event_data)

    def _render_update_js(self) -> str:
        src = self._config_dict.get("src", "")
        return f'var el=document.getElementById("{self._id}");if(el){{var img=el.querySelector("img");if(img)img.src={json.dumps(src)};}}'

    def _render_js(self) -> str:
        cmd = self._config_dict.get("command")
        if cmd:
            return (
                super()._render_js()
                + f'''document.getElementById("{self._id}").onclick=function(){{
  iskg_bridge_event("{self._id}","click","");
}};'''
            )
        return super()._render_js()
