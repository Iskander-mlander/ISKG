"""Additional chart widgets: BarChart, PieChart, ScatterPlot, Heatmap,
LineChart (multi-series), Sparkline variants.
"""

from __future__ import annotations

import contextlib
import json
from collections.abc import Callable
from typing import Any

from ..base import Widget


def _safe_color(i: int, total: int) -> str:
    """Pick a stable IFAZ theme color for a series index."""
    palette = [
        "#22d3ee",  # cyan
        "#4ade80",  # green
        "#f59e0b",  # amber
        "#f43f5e",  # red
        "#a78bfa",  # purple
        "#fb923c",  # orange
        "#34d399",  # emerald
        "#60a5fa",  # blue
    ]
    return palette[i % len(palette)]


# ─── BarChart ──────────────────────────────────────────────────────────


class BarChart(Widget):
    """Vertical bar chart.

    Args:
        parent: parent widget.
        data: list of ``(label, value)`` pairs, or list of values,
            or for multi-series: dict with "labels" and "series" keys.
        width: chart width in px.
        height: chart height in px.
        show_values: if ``True`` show the value at the top of each bar.
        color: bar color (CSS string) or list of colors for multi-series.
        x_label: label for X axis.
        y_label: label for Y axis.
        legend: if ``True`` show legend (for multi-series).
        tooltip: if ``True`` show value tooltip on hover.
        grid: if ``True`` show horizontal grid lines.
        command: optional ``(label) -> None`` callback when a bar is clicked.
    """

    def __init__(
        self,
        parent: Widget | None = None,
        data: list[Any] | dict[str, Any] | None = None,
        width: int = 300,
        height: int = 200,
        show_values: bool = False,
        color: str | list[str] = "var(--cyan)",
        x_label: str = "",
        y_label: str = "",
        legend: bool = False,
        tooltip: bool = True,
        grid: bool = True,
        command: Callable | None = None,
        **kwargs: Any,
    ) -> None:
        if command:
            kwargs["command"] = command
        super().__init__(parent, **kwargs)
        self._config_dict["data"] = self._normalize(data)
        self._config_dict["width"] = width
        self._config_dict["height"] = height
        self._config_dict["show_values"] = show_values
        self._config_dict["color"] = color
        self._config_dict["x_label"] = x_label
        self._config_dict["y_label"] = y_label
        self._config_dict["legend"] = legend
        self._config_dict["show_tooltip"] = tooltip
        self._config_dict["grid"] = grid
        if command is not None:
            self._config_dict["command"] = command

    @staticmethod
    def _normalize(data: list[Any] | dict[str, Any] | None) -> dict[str, Any]:
        """Normalize data to a dict with 'labels', 'series', 'colors'."""
        if not data:
            return {"labels": [], "series": [], "colors": []}

        # Multi-series format: {"labels": [...], "series": {"Series1": [...], ...}}
        if isinstance(data, dict) and "labels" in data and "series" in data:
            labels = [str(lbl) for lbl in data["labels"]]
            series = {}
            colors = data.get("colors", [])
            for i, (name, values) in enumerate(data["series"].items()):
                series[name] = [float(v) for v in values]
            return {"labels": labels, "series": series, "colors": colors}

        # Simple format: list of (label, value) or just values
        out_labels = []
        out_series = {"default": []}
        for i, item in enumerate(data):
            if not isinstance(item, tuple):
                out_labels.append(f"#{i + 1}")
                out_series["default"].append(float(item))
            elif len(item) == 2:
                out_labels.append(str(item[0]))
                out_series["default"].append(float(item[1]))
        return {"labels": out_labels, "series": out_series, "colors": []}

    @property
    def data(self) -> list[tuple[str, float]]:
        """Return data as list of (label, value) for backward compatibility.

        For multi-series, returns the first series.
        """
        data = self._config_dict.get("data", {})
        labels = data.get("labels", [])
        series = data.get("series", {})
        if not series:
            return []
        first_series = next(iter(series.values()))
        return [(labels[i], first_series[i]) for i in range(min(len(labels), len(first_series)))]

    @data.setter
    def data(self, v: list[Any] | dict[str, Any]) -> None:
        self._config_dict["data"] = self._normalize(v)
        self._sync()

    def _render(self) -> str:
        data = self._config_dict.get("data", {})
        width = self._config_dict.get("width", 300)
        height = self._config_dict.get("height", 200)
        show_values = self._config_dict.get("show_values", False)
        colors = self._config_dict.get("color", "var(--cyan)")
        x_label = self._config_dict.get("x_label", "")
        y_label = self._config_dict.get("y_label", "")
        show_legend = self._config_dict.get("legend", False)
        show_tooltip = self._config_dict.get("show_tooltip", True)
        show_grid = self._config_dict.get("grid", True)
        attrs = self._render_attrs()

        labels = data.get("labels", [])
        series = data.get("series", {})
        series_colors = data.get("colors", [])

        if not labels or not series:
            return (
                f'<div id="{self._id}" class="iskg-barchart" '
                f'style="width:{width}px;height:{height}px;" {attrs}></div>'
            )

        # Handle colors: single color or list
        color_list = [colors] * len(series) if isinstance(colors, str) else list(colors)

        # Merge with series_colors
        for i, c in enumerate(series_colors):
            if i < len(color_list):
                color_list[i] = c

        num_series = len(series)
        series_names = list(series.keys())

        # Layout
        margin_left = 50 if y_label else 40
        margin_right = 20
        margin_top = 24
        margin_bottom = 40 if x_label else 30
        legend_height = 24 if show_legend and num_series > 1 else 0
        chart_height = height - margin_top - margin_bottom - legend_height
        chart_width = width - margin_left - margin_right

        # Find max value across all series
        all_values = []
        for vals in series.values():
            all_values.extend(vals)
        max_v = max(all_values) if all_values else 1
        min_v = min(all_values) if all_values else 0
        if min_v > 0:
            min_v = 0  # Start from zero for bar charts
        val_range = max_v - min_v or 1

        # Build SVG parts
        svg_parts = []

        # Y-axis grid lines and labels
        if show_grid:
            num_ticks = 5
            for i in range(num_ticks + 1):
                y = margin_top + (i / num_ticks) * chart_height
                val = max_v - (i / num_ticks) * val_range
                svg_parts.append(
                    f'<line x1="{margin_left}" y1="{y:.1f}" '
                    f'x2="{width - margin_right}" y2="{y:.1f}" '
                    f'stroke="#2a3a4a" stroke-width="1" opacity="0.3"/>'
                )
                svg_parts.append(
                    f'<text x="{margin_left - 6}" y="{y + 4:.1f}" '
                    f'text-anchor="end" font-size="10" fill="var(--muted)">{val:.1f}</text>'
                )

        # Y-axis label
        if y_label:
            svg_parts.append(
                f'<text x="12" y="{margin_top + chart_height / 2:.1f}" '
                f'text-anchor="middle" font-size="11" fill="var(--text)" '
                f'transform="rotate(-90, 12, {margin_top + chart_height / 2:.1f})">{y_label}</text>'
            )

        # X-axis line
        axis_y = margin_top + chart_height
        svg_parts.append(
            f'<line x1="{margin_left}" y1="{axis_y:.1f}" '
            f'x2="{width - margin_right}" y2="{axis_y:.1f}" '
            f'stroke="var(--border)" stroke-width="1"/>'
        )

        # X-axis label
        if x_label:
            svg_parts.append(
                f'<text x="{width / 2:.1f}" y="{height - 6}" '
                f'text-anchor="middle" font-size="11" fill="var(--text)">{x_label}</text>'
            )

        # Bars
        num_labels = len(labels)
        group_width = chart_width / max(1, num_labels)
        bar_width = group_width / max(1, num_series + 0.5)
        spacing = (group_width - num_series * bar_width) / max(1, num_series + 1)

        for i, label in enumerate(labels):
            group_x = margin_left + i * group_width + spacing

            for s_idx, s_name in enumerate(series_names):
                vals = series[s_name]
                if i >= len(vals):
                    continue
                value = vals[i]
                color = color_list[s_idx % len(color_list)]

                h = (value / val_range) * chart_height if val_range > 0 else 0
                x = group_x + s_idx * (bar_width + spacing)
                y = axis_y - h

                # Tooltip using SVG title
                tooltip_html = ""
                if show_tooltip:
                    tooltip_html = f"<title>{s_name}: {label} = {value:g}</title>"

                svg_parts.append(
                    f'<rect class="iskg-bc-bar" x="{x:.1f}" y="{y:.1f}" '
                    f'width="{bar_width:.1f}" height="{h:.1f}" '
                    f'fill="{color}" data-label="{label}" data-series="{s_name}" '
                    f'data-value="{value:g}" rx="2">{tooltip_html}</rect>'
                )

                # Value label on top
                if show_values and h > 12:
                    svg_parts.append(
                        f'<text class="iskg-bc-val" x="{x + bar_width / 2:.1f}" '
                        f'y="{y - 3:.1f}" text-anchor="middle" '
                        f'font-size="9" fill="var(--text)">{value:g}</text>'
                    )

            # X-axis label
            label_x = group_x + group_width / 2
            svg_parts.append(
                f'<text class="iskg-bc-label" x="{label_x:.1f}" y="{axis_y + 16:.1f}" '
                f'text-anchor="middle" font-size="10" fill="var(--muted)">{label}</text>'
            )

        # Legend
        if show_legend and num_series > 1:
            legend_y = height - margin_bottom - legend_height + 8
            legend_item_w = chart_width / num_series
            for s_idx, s_name in enumerate(series_names):
                lx = margin_left + s_idx * legend_item_w + legend_item_w / 2
                color = color_list[s_idx % len(color_list)]
                svg_parts.append(
                    f'<rect x="{lx - 30:.1f}" y="{legend_y - 6:.1f}" width="12" height="12" '
                    f'fill="{color}" rx="2"/>'
                )
                svg_parts.append(
                    f'<text x="{lx - 15:.1f}" y="{legend_y + 4:.1f}" '
                    f'text-anchor="start" font-size="10" fill="var(--text)">{s_name}</text>'
                )

        return (
            f'<div id="{self._id}" class="iskg-barchart" '
            f'style="width:{width}px;height:{height}px;" {attrs}>'
            f'<svg width="{width}" height="{height}">{"".join(svg_parts)}</svg>'
            f"</div>"
        )

    def _render_js(self) -> str:
        return f'''(function(){{
  var el=document.getElementById("{self._id}");
  if(!el)return;
  el.querySelectorAll(".iskg-bc-bar").forEach(function(b){{
    b.onclick=function(){{iskg_bridge_event("{self._id}","click",b.dataset.label);}};
  }});
}})();'''

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> None:
        if event_name == "click":
            cmd = self._config_dict.get("command")
            if cmd is not None:
                with contextlib.suppress(Exception):
                    cmd(str(event_data))
        super()._handle_bridge_event(event_name, event_data)

    def _render_update_js(self) -> str:
        return f'var el=document.getElementById("{self._id}");if(el){{el.innerHTML={json.dumps(self._render().split(">", 1)[1].rsplit("<", 1)[0])};}}'


# ─── PieChart ──────────────────────────────────────────────────────────


class PieChart(Widget):
    """Pie chart with SVG.

    Args:
        parent: parent widget.
        data: list of ``(label, value)`` pairs.
        size: chart diameter in px.
        show_percent: if ``True`` show percentage on slices.
        show_legend: if ``True`` show legend.
        tooltip: if ``True`` show tooltip on hover.
        inner_radius: inner radius for donut chart (0 = pie, >0 = donut).
        colors: list of colors for slices.
        command: optional ``(label) -> None`` callback.
    """

    def __init__(
        self,
        parent: Widget | None = None,
        data: list[Any] | None = None,
        size: int = 200,
        show_percent: bool = True,
        show_legend: bool = False,
        tooltip: bool = True,
        inner_radius: float = 0.0,
        colors: list[str] | None = None,
        command: Callable | None = None,
        **kwargs: Any,
    ) -> None:
        if command:
            kwargs["command"] = command
        super().__init__(parent, **kwargs)
        self._config_dict["data"] = self._normalize(data)
        self._config_dict["size"] = size
        self._config_dict["show_percent"] = show_percent
        self._config_dict["show_legend"] = show_legend
        self._config_dict["show_tooltip"] = tooltip
        self._config_dict["inner_radius"] = max(0.0, min(0.8, inner_radius))
        self._config_dict["colors"] = colors or []
        if command is not None:
            self._config_dict["command"] = command

    @staticmethod
    def _normalize(data: list[Any] | None) -> list[tuple[str, float]]:
        if not data:
            return []
        out: list[tuple[str, float]] = []
        for i, item in enumerate(data):
            if not isinstance(item, tuple):
                out.append((f"#{i + 1}", float(item)))
            elif len(item) == 2:
                out.append((str(item[0]), float(item[1])))
        return out

    @property
    def data(self) -> list[tuple[str, float]]:
        return list(self._config_dict.get("data", []))

    @data.setter
    def data(self, v: list[Any]) -> None:
        self._config_dict["data"] = self._normalize(v)
        self._sync()

    def _render(self) -> str:
        data = self._config_dict.get("data", [])
        size = self._config_dict.get("size", 200)
        show_percent = self._config_dict.get("show_percent", True)
        show_legend = self._config_dict.get("show_legend", False)
        show_tooltip = self._config_dict.get("show_tooltip", True)
        inner_ratio = self._config_dict.get("inner_radius", 0.0)
        custom_colors = self._config_dict.get("colors", [])
        attrs = self._render_attrs()

        if not data:
            return (
                f'<div id="{self._id}" class="iskg-piechart" '
                f'style="width:{size}px;height:{size}px;" {attrs}></div>'
            )

        total = sum(v for _, v in data) or 1
        r = size / 2 - 2
        cx = cy = size / 2
        inner_r = r * inner_ratio
        angle = -90.0
        slices = ""
        legend_items = []

        for i, (label, value) in enumerate(data):
            sweep = (value / total) * 360.0
            end = angle + sweep
            large = 1 if sweep > 180 else 0
            import math as _m

            x1 = cx + r * _m.cos(_m.radians(angle))
            y1 = cy + r * _m.sin(_m.radians(angle))
            x2 = cx + r * _m.cos(_m.radians(end))
            y2 = cy + r * _m.sin(_m.radians(end))

            if inner_r > 0:
                ix1 = cx + inner_r * _m.cos(_m.radians(angle))
                iy1 = cy + inner_r * _m.sin(_m.radians(angle))
                ix2 = cx + inner_r * _m.cos(_m.radians(end))
                iy2 = cy + inner_r * _m.sin(_m.radians(end))
                d = (
                    f"M{cx:.1f},{cy:.1f} L{x1:.1f},{y1:.1f} "
                    f"A{r},{r} 0 {large} 1 {x2:.1f},{y2:.1f} "
                    f"L{ix2:.1f},{iy2:.1f} A{inner_r},{inner_r} 0 {large} 0 {ix1:.1f},{iy1:.1f} Z"
                )
            else:
                d = f"M{cx:.1f},{cy:.1f} L{x1:.1f},{y1:.1f} A{r},{r} 0 {large} 1 {x2:.1f},{y2:.1f} Z"

            color = custom_colors[i] if i < len(custom_colors) else _safe_color(i, len(data))
            percent = (value / total) * 100

            # Tooltip
            tooltip_html = ""
            if show_tooltip:
                tooltip_html = f"<title>{label}: {value:g} ({percent:.1f}%)</title>"

            slices += (
                f'<path class="iskg-pc-slice" d="{d}" fill="{color}" '
                f'data-label="{label}" data-value="{value:g}" data-percent="{percent:.1f}" '
                f'data-idx="{i}" stroke="var(--bg)" stroke-width="1.5">{tooltip_html}</path>'
            )

            # Percentage label on slice
            if show_percent and sweep > 15:  # Only show if slice is large enough
                mid_angle = angle + sweep / 2
                label_r = inner_r + (r - inner_r) * 0.6
                lx = cx + label_r * _m.cos(_m.radians(mid_angle))
                ly = cy + label_r * _m.sin(_m.radians(mid_angle))
                slices += (
                    f'<text x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="middle" '
                    f'font-size="11" font-weight="bold" fill="white">{percent:.0f}%</text>'
                )

            # Label outside for small slices or legend items
            legend_items.append((label, value, percent, color))

            angle = end

        # Build legend if requested
        legend_html = ""
        legend_width = 0
        if show_legend and legend_items:
            legend_width = 140
            item_height = 18
            legend_x = size + 10
            legend_y = 10
            for idx, (label, value, percent, color) in enumerate(legend_items):
                y = legend_y + idx * item_height
                legend_html += (
                    f'<rect x="{legend_x}" y="{y}" width="12" height="12" fill="{color}" rx="2"/>'
                )
                legend_html += (
                    f'<text x="{legend_x + 18}" y="{y + 10}" font-size="10" fill="var(--text)">'
                    f"{label}: {percent:.1f}%</text>"
                )

        total_width = size + legend_width
        total_height = max(size, len(legend_items) * 20 + 20)

        return (
            f'<div id="{self._id}" class="iskg-piechart" '
            f'style="width:{total_width}px;height:{total_height}px;" {attrs}>'
            f'<svg width="{total_width}" height="{total_height}">'
            f'<g transform="translate(0,0)">{slices}</g>{legend_html}</svg>'
            f"</div>"
        )

    def _render_js(self) -> str:
        return f'''(function(){{
  var el=document.getElementById("{self._id}");
  if(!el)return;
  el.querySelectorAll(".iskg-pc-slice").forEach(function(s){{
    s.onclick=function(){{iskg_bridge_event("{self._id}","click",s.dataset.label);}};
  }});
}})();'''

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> None:
        if event_name == "click":
            cmd = self._config_dict.get("command")
            if cmd is not None:
                with contextlib.suppress(Exception):
                    cmd(str(event_data))
        super()._handle_bridge_event(event_name, event_data)


# ─── ScatterPlot ───────────────────────────────────────────────────────


class ScatterPlot(Widget):
    """A scatter plot with optional trend.

    Args:
        parent: parent widget.
        points: list of ``(x, y)`` pairs.
        width: chart width.
        height: chart height.
        color: marker color.
        show_trend: if ``True`` draw a best-fit line.
    """

    def __init__(
        self,
        parent: Widget | None = None,
        points: list[tuple[float, float]] | None = None,
        width: int = 300,
        height: int = 200,
        color: str = "var(--cyan)",
        show_trend: bool = False,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["points"] = [list(p) for p in (points or [])]
        self._config_dict["width"] = width
        self._config_dict["height"] = height
        self._config_dict["color"] = color
        self._config_dict["show_trend"] = show_trend

    @property
    def points(self) -> list[tuple[float, float]]:
        return [tuple(p) for p in self._config_dict.get("points", [])]

    @points.setter
    def points(self, v: list[tuple[float, float]]) -> None:
        self._config_dict["points"] = [list(p) for p in v]
        self._sync()

    def _render(self) -> str:
        points = self._config_dict.get("points", [])
        width = self._config_dict.get("width", 300)
        height = self._config_dict.get("height", 200)
        color = self._config_dict.get("color", "var(--cyan)")
        show_trend = self._config_dict.get("show_trend", False)
        attrs = self._render_attrs()
        if not points:
            return f'<div id="{self._id}" class="iskg-scatter" {attrs}></div>'
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        x_min, x_max = min(xs), max(xs)
        y_min, y_max = min(ys), max(ys)
        x_range = x_max - x_min or 1
        y_range = y_max - y_min or 1
        margin = 20
        dots = ""
        for x, y in points:
            px = margin + (x - x_min) / x_range * (width - 2 * margin)
            py = height - margin - (y - y_min) / y_range * (height - 2 * margin)
            dots += f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3" fill="{color}" />'
        trend = ""
        if show_trend and len(points) > 1:
            # Simple linear regression
            n = len(points)
            sx, sy, sxy, sxx = sum(xs), sum(ys), 0, 0
            for x, y in points:
                sxy += x * y
                sxx += x * x
            denom = n * sxx - sx * sx or 1
            slope = (n * sxy - sx * sy) / denom
            intercept = (sy - slope * sx) / n
            x1, x2 = x_min, x_max
            y1l = slope * x1 + intercept
            y2l = slope * x2 + intercept
            px1 = margin
            py1 = height - margin - (y1l - y_min) / y_range * (height - 2 * margin)
            px2 = width - margin
            py2 = height - margin - (y2l - y_min) / y_range * (height - 2 * margin)
            trend = (
                f'<line x1="{px1:.1f}" y1="{py1:.1f}" x2="{px2:.1f}" y2="{py2:.1f}" '
                f'stroke="var(--green)" stroke-width="1.5" stroke-dasharray="4,2" />'
            )
        return (
            f'<div id="{self._id}" class="iskg-scatter" '
            f'style="width:{width}px;height:{height}px;" {attrs}>'
            f'<svg width="{width}" height="{height}">{trend}{dots}</svg>'
            f"</div>"
        )


# ─── Heatmap ───────────────────────────────────────────────────────────


class Heatmap(Widget):
    """A 2D matrix heatmap (cells coloured by value).

    Args:
        parent: parent widget.
        matrix: 2D list of values (``matrix[row][col]``).
        cmap: name of the colormap (``"viridis"``, ``"inferno"``,
            ``"grayscale"``, ``"ifaz"``). Default ``"ifaz"``.
        cell_size: pixel size of each cell.
    """

    _CMAPS = {
        "ifaz": [
            (0.0, "#0c111a"),
            (0.25, "#1a2636"),
            (0.5, "#22d3ee"),
            (0.75, "#f59e0b"),
            (1.0, "#ef4444"),
        ],
        "viridis": [
            (0.0, "#440154"),
            (0.5, "#21908C"),
            (1.0, "#FDE725"),
        ],
        "inferno": [
            (0.0, "#000004"),
            (0.5, "#BB3754"),
            (1.0, "#FCFFA4"),
        ],
        "grayscale": [
            (0.0, "#000000"),
            (1.0, "#ffffff"),
        ],
    }

    def __init__(
        self,
        parent: Widget | None = None,
        matrix: list[list[float]] | None = None,
        cmap: str = "ifaz",
        cell_size: int = 16,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["matrix"] = matrix or []
        self._config_dict["cmap"] = cmap
        self._config_dict["cell_size"] = cell_size

    @property
    def matrix(self) -> list[list[float]]:
        return self._config_dict.get("matrix", [])

    @matrix.setter
    def matrix(self, v: list[list[float]]) -> None:
        self._config_dict["matrix"] = v
        self._sync()

    def _lerp(self, t: float, cmap: list[tuple[float, str]]) -> str:
        for i in range(len(cmap) - 1):
            a_t, a_c = cmap[i]
            b_t, b_c = cmap[i + 1]
            if a_t <= t <= b_t:
                f = (t - a_t) / (b_t - a_t) if b_t > a_t else 0
                # Simple hex lerp
                ax, ay, az = int(a_c[1:3], 16), int(a_c[3:5], 16), int(a_c[5:7], 16)
                bx, by, bz = int(b_c[1:3], 16), int(b_c[3:5], 16), int(b_c[5:7], 16)
                rx, gy, bz2 = (
                    int(ax + (bx - ax) * f),
                    int(ay + (by - ay) * f),
                    int(az + (bz - az) * f),
                )
                return f"#{rx:02x}{gy:02x}{bz2:02x}"
        return cmap[-1][1]

    def _render(self) -> str:
        matrix = self._config_dict.get("matrix", [])
        cmap_name = self._config_dict.get("cmap", "ifaz")
        cell_size = self._config_dict.get("cell_size", 16)
        attrs = self._render_attrs()
        cmap = self._CMAPS.get(cmap_name, self._CMAPS["ifaz"])
        if not matrix:
            return f'<div id="{self._id}" class="iskg-heatmap" {attrs}></div>'
        rows = len(matrix)
        cols = max((len(r) for r in matrix), default=0)
        all_vals = [v for row in matrix for v in row]
        vmin = min(all_vals) if all_vals else 0
        vmax = max(all_vals) if all_vals else 1
        rng = vmax - vmin or 1
        cells = ""
        for r, row in enumerate(matrix):
            for c, v in enumerate(row):
                t = (v - vmin) / rng
                color = self._lerp(t, cmap)
                cells += (
                    f'<rect x="{c * cell_size}" y="{r * cell_size}" '
                    f'width="{cell_size}" height="{cell_size}" '
                    f'fill="{color}" data-val="{v}">'
                    f"<title>{v}</title></rect>"
                )
        w = cols * cell_size
        h = rows * cell_size
        return (
            f'<div id="{self._id}" class="iskg-heatmap" '
            f'style="width:{w}px;height:{h}px;" {attrs}>'
            f'<svg width="{w}" height="{h}">{cells}</svg></div>'
        )


# ─── GanttChart ─────────────────────────────────────────────────────────


class GanttChart(Widget):
    """A Gantt chart for task scheduling visualization.

    Args:
        parent: parent widget.
        tasks: list of dicts with keys:
            - "name": task name (str)
            - "start": start time (float, days since epoch or relative)
            - "end": end time (float)
            - "color": optional bar color (CSS string)
            - "progress": optional progress 0..1 (float)
        width: chart width in px.
        height: chart height in px.
        time_scale: "days" | "weeks" | "months" - time unit for x-axis.
        show_labels: if True show task names on the left.
    """

    def __init__(
        self,
        parent: Widget | None = None,
        tasks: list[dict[str, Any]] | None = None,
        width: int = 600,
        height: int = 300,
        time_scale: str = "days",
        show_labels: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self._config_dict["tasks"] = tasks or []
        self._config_dict["width"] = width
        self._config_dict["height"] = height
        self._config_dict["time_scale"] = time_scale
        self._config_dict["show_labels"] = show_labels

    @property
    def tasks(self) -> list[dict[str, Any]]:
        return list(self._config_dict.get("tasks", []))

    @tasks.setter
    def tasks(self, v: list[dict[str, Any]]) -> None:
        self._config_dict["tasks"] = v
        self._sync()

    def _render(self) -> str:
        tasks = self._config_dict.get("tasks", [])
        width = self._config_dict.get("width", 600)
        height = self._config_dict.get("height", 300)
        time_scale = self._config_dict.get("time_scale", "days")
        show_labels = self._config_dict.get("show_labels", True)
        attrs = self._render_attrs()

        label_width = 120 if show_labels else 0
        chart_width = width - label_width
        row_height = 28
        margin_top = 24
        margin_bottom = 10

        if not tasks:
            return (
                f'<div id="{self._id}" class="iskg-gantt" '
                f'style="width:{width}px;height:{height}px;" {attrs}>'
                f'<svg width="{width}" height="{height}"></svg></div>'
            )

        # Compute time bounds
        starts = [t["start"] for t in tasks]
        ends = [t["end"] for t in tasks]
        t_min = min(starts) if starts else 0
        t_max = max(ends) if ends else 1
        t_range = t_max - t_min or 1

        # Time scale formatting
        scale_labels = {
            "days": lambda d: f"D{int(d)}",
            "weeks": lambda d: f"W{int(d / 7)}",
            "months": lambda d: f"M{int(d / 30)}",
        }
        fmt = scale_labels.get(time_scale, lambda d: str(int(d)))

        # Build SVG
        svg_parts = []

        # Time axis (top)
        tick_count = min(10, max(3, int(chart_width / 50)))
        for i in range(tick_count + 1):
            x = label_width + (i / tick_count) * chart_width
            val = t_min + (i / tick_count) * t_range
            svg_parts.append(
                f'<line x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{height - margin_bottom}" '
                f'stroke="#2a3a4a" stroke-width="1" opacity="0.3"/>'
            )
            svg_parts.append(
                f'<text x="{x:.1f}" y="16" text-anchor="middle" '
                f'font-size="10" fill="var(--muted)">{fmt(val)}</text>'
            )

        # Task rows
        for row_idx, task in enumerate(tasks):
            y = margin_top + row_idx * row_height
            name = task.get("name", f"Task {row_idx + 1}")
            start = task["start"]
            end = task["end"]
            color = task.get("color", _safe_color(row_idx, len(tasks)))
            progress = task.get("progress", None)

            # Task label
            if show_labels:
                svg_parts.append(
                    f'<text x="{label_width - 8}" y="{y + row_height / 2 + 4:.1f}" '
                    f'text-anchor="end" font-size="11" fill="var(--text)">{name}</text>'
                )

            # Background track
            svg_parts.append(
                f'<rect x="{label_width}" y="{y}" width="{chart_width}" height="{row_height - 4}" '
                f'fill="#1a2636" rx="2"/>'
            )

            # Task bar
            x1 = label_width + ((start - t_min) / t_range) * chart_width
            x2 = label_width + ((end - t_min) / t_range) * chart_width
            bar_w = max(2, x2 - x1)
            svg_parts.append(
                f'<rect class="iskg-gantt-bar" x="{x1:.1f}" y="{y + 1}" '
                f'width="{bar_w:.1f}" height="{row_height - 6}" '
                f'fill="{color}" rx="2" data-name="{name}" '
                f'data-start="{start}" data-end="{end}"/>'
            )

            # Progress overlay
            if progress is not None and progress > 0:
                prog_w = bar_w * min(1, max(0, progress))
                svg_parts.append(
                    f'<rect x="{x1:.1f}" y="{y + 1}" width="{prog_w:.1f}" '
                    f'height="{row_height - 6}" fill="var(--green)" rx="2" opacity="0.7"/>'
                )

            # Duration label
            dur = end - start
            if bar_w > 50:
                svg_parts.append(
                    f'<text x="{(x1 + x2) / 2:.1f}" y="{y + row_height / 2 + 3:.1f}" '
                    f'text-anchor="middle" font-size="9" fill="white">{dur:.1f}{time_scale[0]}</text>'
                )

        w = width
        h = margin_top + len(tasks) * row_height + margin_bottom
        return (
            f'<div id="{self._id}" class="iskg-gantt" '
            f'style="width:{w}px;height:{h}px;" {attrs}>'
            f'<svg width="{w}" height="{h}">{"".join(svg_parts)}</svg></div>'
        )

    def _render_js(self) -> str:
        return f'''(function(){{
  var el=document.getElementById("{self._id}");
  if(!el)return;
  el.querySelectorAll(".iskg-gantt-bar").forEach(function(b){{
    b.onclick=function(){{iskg_bridge_event("{self._id}","click",b.dataset.name);}};
  }});
}})();'''

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> None:
        if event_name == "click":
            cmd = self._config_dict.get("command")
            if cmd is not None:
                with contextlib.suppress(Exception):
                    cmd(str(event_data))
        super()._handle_bridge_event(event_name, event_data)
