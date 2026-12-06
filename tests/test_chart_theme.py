"""Las marcas de las gráficas deben adaptarse al tema activo.

Los números de escala usan ``var(--muted)`` y las líneas de rejilla
``var(--chart-grid)``. Ningún tema definía esas variables (se referenciaban en
``_charts2.py`` pero no existían en ``iskg.themes.THEMES``), así que el
navegador fallaba la sustitución ``var()`` y caía al valor inicial: negro.
En los temas oscuros (``ifaz`` por defecto) las marcas salían invisibles y en
los claros, accidentalmente visibles.

``iskg.themes._derive_secondary_vars()`` las calcula a partir de ``--text`` y
``--bg-primary``, de modo que salen claras en los temas oscuros y oscuras en
los claros.
"""

from __future__ import annotations

from iskg import Application, BarChart, Frame, GanttChart, TimeSeriesGraph
from iskg.theme import IFAZ_CSS
from iskg.themes import THEMES, available_themes

MARK_VARS = ("--muted", "--chart-grid")


def _lum(color: str) -> float:
    """Relative luminance 0..1 de un color ``#rgb`` / ``#rrggbb``."""
    h = color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255


def _build_html() -> tuple[str, str]:
    """Devuelve (html, js) de una app con las tres gráficas con rejilla."""
    app = Application("chart theme", 700, 500)
    root = Frame(parent=None)
    BarChart(parent=root, data=[("A", 10), ("B", 20), ("C", 15)])
    GanttChart(
        parent=root,
        tasks=[{"id": 1, "name": "T", "start": 0, "end": 10, "progress": 50}],
    )
    TimeSeriesGraph(parent=root, series={"s": "green"})
    app.add(root)
    loop = app.test_loop()
    html, js = loop.html, "".join(loop.js_calls)
    loop.stop()
    return html, js


class TestThemeVars:
    def test_every_theme_defines_mark_vars(self):
        for name in available_themes():
            theme = THEMES[name]
            for var in MARK_VARS:
                assert var in theme, f"el tema '{name}' no define {var}"

    def test_marks_contrast_with_background(self):
        """Claras en temas oscuros, oscuras en temas claros."""
        for name in available_themes():
            theme = THEMES[name]
            bg = _lum(theme["--bg-primary"])
            dark_theme = bg < 0.5
            for var in MARK_VARS:
                mark = _lum(theme[var])
                if dark_theme:
                    assert mark > bg, (
                        f"'{name}': {var}={theme[var]} debe ser MAS CLARO que "
                        f"el fondo {theme['--bg-primary']}"
                    )
                else:
                    assert mark < bg, (
                        f"'{name}': {var}={theme[var]} debe ser MAS OSCURO que "
                        f"el fondo {theme['--bg-primary']}"
                    )

    def test_marks_sit_between_background_and_text(self):
        """Las marcas son secundarias: entre el fondo y el texto, en ese orden.

        ``--chart-grid`` va además más cerca del fondo que ``--muted`` (es la
        marca más tenue), lo que se invierte en luminancia según el tema sea
        oscuro o claro, por eso se compara respecto a ``--bg-primary``.
        """
        for name in available_themes():
            theme = THEMES[name]
            bg = _lum(theme["--bg-primary"])
            text = _lum(theme["--text"])
            muted = _lum(theme["--muted"])
            grid = _lum(theme["--chart-grid"])

            lo, hi = sorted((bg, text))
            assert lo < muted < hi, (
                f"'{name}': --muted={theme['--muted']} debe estar entre el "
                f"fondo y --text={theme['--text']}"
            )
            assert min(bg, muted) < grid < max(bg, muted), (
                f"'{name}': --chart-grid={theme['--chart-grid']} debe estar "
                f"entre el fondo {theme['--bg-primary']} y "
                f"--muted={theme['--muted']}"
            )

    def test_default_theme_marks_are_light(self):
        """El tema por defecto debe usar marcas claras (casi blancas)."""
        theme = THEMES["ifaz"]
        assert _lum(theme["--muted"]) > 0.5, theme["--muted"]
        assert _lum(theme["--chart-grid"]) > 0.2, theme["--chart-grid"]

    def test_base_css_defines_mark_vars(self):
        """El primer pintado (antes de que corra el JS) también los necesita."""
        for var in MARK_VARS:
            assert f"{var}:" in IFAZ_CSS, f"IFAZ_CSS no define {var}"


class TestChartMarkup:
    @staticmethod
    def _timeseries_js() -> str:
        """JS de rejilla de TimeSeriesGraph (va embebido en el HTML)."""
        app = Application("ts", 320, 120)
        root = Frame(parent=None)
        ts = TimeSeriesGraph(parent=root, series={"s": "green"})
        app.add(root)
        return ts._render_update_js()

    def test_gridlines_use_theme_var(self):
        html, js = _build_html()
        blob = html + js
        assert "var(--chart-grid)" in blob, "rejilla con color fijo"

    def test_timeseries_gridlines_use_theme_var(self):
        js = self._timeseries_js()
        # El markup va JSON-escapeado dentro de svg.innerHTML=..., por eso se
        # busca la variable y no la atribución completa.
        assert "var(--chart-grid)" in js, "rejilla de TimeSeries con color fijo"
        assert "#1a2636" not in js

    def test_no_hardcoded_grid_colors(self):
        html, js = _build_html()
        blob = html + js + self._timeseries_js()
        for fixed in ("#1a2636", "#2a3a4a"):
            assert f'stroke="{fixed}"' not in blob, f"rejilla con {fixed} fijo"

    def test_scale_labels_use_theme_var(self):
        html, _ = _build_html()
        assert 'fill="var(--muted)"' in html, "números de escala sin var(--muted)"

    def test_bar_chart_marks_render(self):
        """La rejilla y los ticks se pintan de verdad en el HTML."""
        html, _ = _build_html()
        assert "<line" in html and "var(--chart-grid)" in html
