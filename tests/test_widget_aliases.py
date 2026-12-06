"""Alias históricos de la API y atributos ``onclick`` inline.

Dos regresiones de 2026-12:

1. Los demos antiguos escribían ``Card(header=...)``, ``Avatar(text=...)``,
   ``Pagination(total=, page=)``, ``Slider(min=, max=)`` y
   ``Breadcrumb(items=...)``. El toolkit acepta **cualquier** kwarg (sirve
   para CSS inline), así que esos nombres se tragaban en silencio y el
   widget salía vacío o con los valores por defecto: "no funciona".
2. ``Breadcrumb``/``Pagination`` generaban
   ``onclick="...iskg_bridge_event("iw7",...)">``: ``json.dumps`` mete
   comillas dobles dentro de un atributo delimitado por comillas dobles,
   el atributo se corta y el JS resultante no compila → el clic no hace
   nada.
"""

from __future__ import annotations

from html.parser import HTMLParser

from iskg import Avatar, Breadcrumb, Card, Pagination, Slider, SpinBox


class _Attrs(HTMLParser):
    """Extrae los atributos ``onclick`` y ``data-path`` tal como los ve el navegador."""

    def __init__(self) -> None:
        super().__init__()
        self.onclick: list[str] = []
        self.data_path: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for key, value in attrs:
            if key == "onclick":
                self.onclick.append(value or "")
            elif key == "data-path":
                self.data_path.append(value or "")


def _parse(html: str) -> _Attrs:
    parser = _Attrs()
    parser.feed(html)
    return parser


class TestCardHeaderAlias:
    def test_header_alias_sets_text(self):
        assert Card(header="Titulo").text == "Titulo"

    def test_canonical_text_wins_over_header(self):
        assert Card(text="canon", header="alias").text == "canon"

    def test_default_is_empty(self):
        assert Card().text == ""


class TestBreadcrumbItems:
    def test_items_tuples(self):
        bc = Breadcrumb(items=[("Home", "/"), ("File", "/f")])
        assert bc.crumbs == [
            {"label": "Home", "path": "/"},
            {"label": "File", "path": "/f"},
        ]

    def test_items_plain_labels(self):
        bc = Breadcrumb(items=["Solo"])
        assert bc.crumbs == [{"label": "Solo", "path": ""}]

    def test_items_with_none_path(self):
        bc = Breadcrumb(items=[("Home", None)])
        assert bc.crumbs == [{"label": "Home", "path": ""}]

    def test_add_crumb_still_works(self):
        bc = Breadcrumb()
        bc.add_crumb("A", "/a")
        assert bc.crumbs == [{"label": "A", "path": "/a"}]

    def test_inline_onclick_survives_html_parsing(self):
        """El atributo no debe cortarse: el JS completo llega al navegador."""
        bc = Breadcrumb(items=[("Home", "/"), ("File", "/f")])
        parsed = _parse(bc._render())
        assert parsed.onclick, "Breadcrumb no generó ningún onclick"
        for js in parsed.onclick:
            assert js.startswith("event.preventDefault();iskg_bridge_event(")
            assert js.endswith(");")
            assert "'navigate'" in js

    def test_data_path_survives_html_parsing(self):
        # Solo las migas no finales son clickeables: la última es un <span>.
        bc = Breadcrumb(items=[("Home", "/"), ("Middle", "/m"), ("File", "/f")])
        parsed = _parse(bc._render())
        assert parsed.data_path == ["/", "/m"]


class TestPaginationAliases:
    def test_total_and_page_aliases(self):
        pg = Pagination(total=100, page=3)
        assert pg.total_pages == 100
        assert pg.current_page == 3

    def test_canonical_wins(self):
        pg = Pagination(total_pages=10, total=99, current_page=2, page=7)
        assert pg.total_pages == 10
        assert pg.current_page == 2

    def test_defaults_unchanged(self):
        pg = Pagination()
        assert (pg.total_pages, pg.current_page) == (1, 1)

    def test_inline_onclick_survives_html_parsing(self):
        pg = Pagination(total_pages=10, current_page=3)
        parsed = _parse(pg._render())
        assert parsed.onclick, "Pagination no generó ningún onclick"
        for js in parsed.onclick:
            assert js.startswith("event.preventDefault();iskg_bridge_event(")
            assert "'pagechange'" in js

    def test_visible_page_buttons_keep_active_class(self):
        html = Pagination(total_pages=10, current_page=3)._render()
        assert 'class="iskg-pagination-btn active"' in html


class TestAvatarInitialsAlias:
    def test_text_alias_sets_initials(self):
        assert Avatar(text="AB")._config_dict["initials"] == "AB"

    def test_canonical_initials_wins(self):
        assert Avatar(initials="ZZ", text="AB")._config_dict["initials"] == "ZZ"

    def test_default_is_question_mark(self):
        assert Avatar()._config_dict["initials"] == "?"


class TestSliderSpinBoxMinMax:
    def test_slider_min_max_alias(self):
        sl = Slider(min=5, max=50)
        assert sl._config_dict["from"] == 5
        assert sl._config_dict["to"] == 50

    def test_slider_canonical_wins(self):
        sl = Slider(min_value=3, max_value=7, min=9, max=99)
        assert sl._config_dict["from"] == 3
        assert sl._config_dict["to"] == 7

    def test_spinbox_min_max_alias(self):
        sp = SpinBox(value=5, min=0, max=10)
        assert sp._config_dict["from"] == 0
        assert sp._config_dict["to"] == 10

    def test_spinbox_js_uses_the_configured_max(self):
        """Antes el JS iba con 0..100 fijos e ignoraba min/max."""
        js = SpinBox(value=5, min=0, max=10)._render_js()
        assert "if(v<10)" in js
        assert "Math.min(v+1,10)" in js

    def test_spinbox_js_clamps_instead_of_overshooting(self):
        js = SpinBox(value=5, min=0, max=10, step=4)._render_js()
        assert "Math.min(v+4,10)" in js
        assert "Math.max(v-4,0)" in js
