"""Tests de estilos (geometría) y de la API Application.set_style (headless).

Cubre:
- ``iskg.styles.STYLES`` con los 5 base + compuesto, y vars ``--s-*`` válidas.
- ``resolve_style`` fallback a ``ifaz`` para nombres inválidos.
- ``style_js``/``style_css`` producen JS/CSS aplicables.
- ``Application.set_style/current_style/register_style`` headless: estado,
  evento ``style-changed``, broadcast JS, y fallback a ``ifaz``.

No abren ventana (headless). Ver ``test_e2e_dnd_live.py`` para ventana real.
"""

from __future__ import annotations

from iskg import Application
from iskg.styles import (
    STYLES,
    available_styles,
    resolve_style,
    style_css,
    style_js,
    style_vars,
)


def test_available_styles_base() -> None:
    # Los 5 base + el compuesto deben existir.
    for name in ("ifaz", "compacto", "amplio", "redondeado", "plano", "compacto+flat"):
        assert name in STYLES, name
    assert "ifaz" in available_styles()


def test_ifaz_matches_css_defaults() -> None:
    # El estilo "ifaz" debe coincidir con las métricas del CSS actual
    # (botón 30px / pad 16 / font 12; entrada 28px / pad 10 / font 12).
    v = resolve_style("ifaz")
    assert v["--s-btn-height"] == "30px"
    assert v["--s-btn-pad-x"] == "16px"
    assert v["--s-btn-font-size"] == "12px"
    assert v["--s-entry-height"] == "28px"
    assert v["--s-entry-pad-x"] == "10px"
    assert v["--s-entry-font-size"] == "12px"
    assert v["--s-radius-button"] == "2px"
    assert v["--s-radius-card"] == "6px"
    assert v["--s-border-width"] == "1px"
    assert v["--s-shadow-strength"] == "1.0"
    assert v["--s-glow"] == "1"


def _px(v: str) -> int:
    """Convierte '24px' a 24 (asume enteros en px)."""
    return int(str(v).rstrip("px"))


def test_styles_have_expected_geometries() -> None:
    c = resolve_style("compacto")
    a = resolve_style("amplio")
    r = resolve_style("redondeado")
    p = resolve_style("plano")
    cf = resolve_style("compacto+flat")

    # compacto: más chico que ifaz
    assert _px(c["--s-btn-height"]) < _px(resolve_style("ifaz")["--s-btn-height"])
    assert _px(c["--s-btn-pad-x"]) < _px(resolve_style("ifaz")["--s-btn-pad-x"])
    # amplio: más grande
    assert _px(a["--s-btn-height"]) > _px(resolve_style("ifaz")["--s-btn-height"])
    assert _px(a["--s-btn-pad-x"]) > _px(resolve_style("ifaz")["--s-btn-pad-x"])
    # redondeado: radios mayores
    assert _px(r["--s-radius-card"]) > _px(resolve_style("ifaz")["--s-radius-card"])
    # plano: sin sombra/glow, transición 0
    assert float(p["--s-shadow-strength"]) == 0.0
    assert p["--s-glow"] == "0"
    assert p["--s-transition-speed"] == "0s"
    # compuesto: compacto + flat
    assert _px(cf["--s-btn-height"]) == _px(c["--s-btn-height"])
    assert float(cf["--s-shadow-strength"]) == 0.0
    assert cf["--s-glow"] == "0"
    # campos ampliados: frame/label/progress coherentes entre estilos
    assert _px(resolve_style("ifaz")["--s-frame-padding"]) == 6
    assert resolve_style("ifaz")["--s-label-font-size"] == "11px"
    assert _px(resolve_style("ifaz")["--s-progress-height"]) == 16
    assert _px(resolve_style("amplio")["--s-frame-padding"]) > _px(
        resolve_style("ifaz")["--s-frame-padding"]
    )
    assert _px(resolve_style("redondeado")["--s-progress-radius"]) > _px(
        resolve_style("ifaz")["--s-progress-radius"]
    )
    assert _px(cf["--s-frame-padding"]) == _px(c["--s-frame-padding"])
    # campos de controles/menubar/scrollbar coherentes
    assert resolve_style("ifaz")["--s-control-gap"] == "6px"
    assert resolve_style("ifaz")["--s-menubar-height"] == "24px"
    assert (
        resolve_style("amplio")["--s-menubar-height"] > resolve_style("ifaz")["--s-menubar-height"]
    )
    assert _px(resolve_style("amplio")["--s-scrollbar-size"]) > _px(
        resolve_style("ifaz")["--s-scrollbar-size"]
    )
    assert resolve_style("compacto")["--s-control-gap"] == "4px"
    # menú / separador / icones coherentes
    assert resolve_style("ifaz")["--s-menu-radius"] == "4px"
    assert resolve_style("ifaz")["--s-menu-sep-margin-y"] == "3px"
    assert _px(resolve_style("amplio")["--s-menu-radius"]) > _px(
        resolve_style("ifaz")["--s-menu-radius"]
    )
    assert resolve_style("ifaz")["--s-menu-sc-font-size"] == "9px"


def test_style_js_and_css() -> None:
    js = style_js("compacto")
    assert js.startswith("iskg_apply_theme({")
    assert '"--s-btn-height":"24px"' in js
    css = style_css("plano")
    assert css.startswith(":root {")
    assert "--s-shadow-strength: 0.0;" in css
    # alias
    assert style_vars("amplio") is resolve_style("amplio")


def test_resolve_style_fallback() -> None:
    assert resolve_style("inexistente") is resolve_style("ifaz")


def _css_root_vars() -> dict[str, str]:
    """Lee las vars --s-* del :root de ifaz.css (defaults)."""
    import re
    from pathlib import Path

    css = Path(__file__).resolve().parent.parent / "iskg" / "themes" / "ifaz.css"
    text = css.read_text(encoding="utf-8")
    root = text[: text.index("}")]
    return dict(re.findall(r"(--s-[a-z0-9-]+):\s*([^;]+);", root))


def test_css_defaults_match_ifaz_style() -> None:
    """Las vars --s-* del :root (Fase 2) deben coincidir con el estilo ifaz."""
    css_vars = _css_root_vars()
    ifaz = resolve_style("ifaz")
    assert css_vars, "no se encontraron vars --s- en el :root de ifaz.css"
    for key, val in ifaz.items():
        assert key in css_vars, f"falta {key} en :root"
        assert css_vars[key].strip() == val, f"{key}: CSS={css_vars[key]!r} != ifaz={val!r}"


def _collect_broadcast(app: Application) -> list[str]:
    """Captura los JS emitidos por _broadcast_js (headless)."""
    out: list[str] = []
    orig = app._broadcast_js
    app._broadcast_js = lambda js: (out.append(js), orig(js))[1]  # type: ignore[method-assign]
    return out


def test_set_style_broadcast_and_event() -> None:
    app = Application("t")
    events: list[str] = []
    app.on("style-changed", lambda name: events.append(name))
    js = _collect_broadcast(app)

    app.set_style("compacto")
    assert app.current_style() == "compacto"
    assert events == ["compacto"]
    assert js and js[-1].startswith("iskg_apply_theme({")
    assert '"--s-btn-height":"24px"' in js[-1]

    app.set_style("amplio")
    assert events == ["compacto", "amplio"]
    assert app.current_style() == "amplio"


def test_set_style_invalid_falls_back_to_ifaz() -> None:
    app = Application("t")
    events: list[str] = []
    app.on("style-changed", lambda n: events.append(n))
    app.set_style("no-existe")
    assert app.current_style() == "ifaz"
    assert events == ["ifaz"]


def test_register_style() -> None:
    app = Application("t")
    try:
        app.register_style("mio", {"--s-btn-height": "22px", "--s-radius-button": "0px"})
        assert "mio" in STYLES
        app.set_style("mio")
        assert app.current_style() == "mio"
    finally:
        # ``register_style`` muta el registro global: sin esta limpieza,
        # "mio" (2 vars) contamina a ``test_all_styles_have_core_fields``
        # cuando ambos tests caen en el mismo worker de xdist.
        STYLES.pop("mio", None)


def test_frame_and_label_min_size_follow_style() -> None:
    """Fase 4 residual: Frame (padding) y Label (font-size) siguen al estilo."""
    from iskg import Frame, Label

    app = Application("t")
    frame = Frame(text="título", parent=None)
    label = Label(text="hola", parent=None)
    app.add(frame)
    app.add(label)

    # ifaz: frame chrome = 2*(6+1)=14 + header 20 = 34
    assert frame._own_min_size()[1] == 34
    # compacto: frame padding 4 -> chrome 2*(4+1)=10 + 20 = 30
    app.set_style("compacto")
    assert frame._own_min_size()[1] == 30
    # amplio: frame padding 10 -> chrome 2*(10+1)=22 + 20 = 42
    app.set_style("amplio")
    assert frame._own_min_size()[1] == 42

    # Label: ifaz font 11; amplio font 12 (más ancho). Verificamos el ancho
    # crece con el font del estilo (misma text).
    assert label._own_min_size()[0] > 0
    app.set_style("amplio")
    w_wide = label._own_min_size()[0]
    app.set_style("compacto")
    w_narrow = label._own_min_size()[0]
    assert w_wide > w_narrow


def test_set_style_returns_self() -> None:
    app = Application("t")
    try:
        assert app.set_style("compacto") is app
        assert app.register_style("x", {}) is app
    finally:
        # Misma limpieza que en ``test_register_style``: "x" (estilo vacío)
        # no debe contaminar ``test_all_styles_have_core_fields``.
        STYLES.pop("x", None)


def test_all_styles_have_core_fields() -> None:
    """Todo estilo debe exponer las vars clave del modelo (sin faltantes)."""
    core = [
        "--s-btn-height",
        "--s-btn-pad-x",
        "--s-btn-font-size",
        "--s-entry-height",
        "--s-entry-pad-x",
        "--s-entry-font-size",
        "--s-radius-button",
        "--s-radius-entry",
        "--s-radius-frame",
        "--s-radius-card",
        "--s-radius-pill",
        "--s-border-width",
        "--s-border-style",
        "--s-shadow-strength",
        "--s-glow",
        "--s-transition-speed",
        "--s-gap-default",
        # campos ampliados
        "--s-label-font-size",
        "--s-frame-padding",
        "--s-progress-height",
        "--s-progress-radius",
        "--s-control-gap",
        "--s-control-font-size",
        "--s-control-padding",
        "--s-scrollbar-size",
        "--s-menubar-height",
        "--s-menubar-font-size",
        "--s-menu-item-padding-y",
        "--s-list-item-padding-y",
        "--s-list-item-padding-x",
        "--s-grid-font-size",
        "--s-grid-cell-padding-y",
        "--s-tree-font-size",
        "--s-menubar-item-padding-x",
        "--s-menu-radius",
        "--s-menu-sep-margin-y",
        "--s-menu-sep-margin-x",
        "--s-menu-sc-font-size",
        "--s-menu-ico-font-size",
    ]
    for name in available_styles():
        v = resolve_style(name)
        missing = [k for k in core if k not in v]
        assert not missing, f"{name} falta: {missing}"


def test_content_min_size_follows_active_style() -> None:
    """Fase 4: el tamaño mínimo de un Button/Entry base sigue al estilo activo."""
    from iskg import Button, Entry

    app = Application("t")
    btn = Button(text="A", parent=None)
    entry = Entry(text="x", parent=None)

    # Sin estilo explícito -> ifaz (alturas base 30/28).
    app.add(btn)
    app.add(entry)
    assert btn._content_min_size()[1] == 30
    assert entry._content_min_size()[1] == 28

    # compacto -> botón 24 (y entrada 24 en el modelo).
    app.set_style("compacto")
    assert btn._content_min_size()[1] == 24
    assert entry._content_min_size()[1] == 24

    # amplio -> botón 36.
    app.set_style("amplio")
    assert btn._content_min_size()[1] == 36
