"""Estilos geométricos (no temas) para ISKG.

Un **tema** aporta colores (vars `--*`); un **estilo** aporta geometría
(height/padding/radios/bordes/sombra/transición/gap) vía vars CSS `--s-*`.
Se combinan en runtime: ``app.set_style("compacto")`` + ``app.set_theme(...)``.

Los estilos son independientes del tema y se aplican con el mismo mecanismo
que los temas (``iskg_apply_theme({...})`` sobre ``:root``).

Este módulo no depende de ``themes.py`` para no crear ciclos; ``STYLES`` es
self-contained con vars CSS `--s-*`.

V0: estilos base ``ifaz`` (default, idéntico al CSS actual), ``compacto``,
``amplio``, ``redondeado``, ``plano`` y el compuesto ``compacto+flat``.
"""

from __future__ import annotations

# Valores de altura (px) para botón/entrada según tamaño.
_BUTTON_HEIGHTS = {"sm": 24, "md": 30, "lg": 36, "tiny": 18}
_ENTRY_HEIGHTS = {"sm": 24, "md": 28, "lg": 36, "xs": 20}

# Escala de fuente por tamaño (px).
_FONT_SCALE = {"tiny": 8, "sm": 11, "md": 12, "lg": 14}

# Radios por categoría. Los pills quedan 50% (indicadores/switches/avatares).
_PILL = "50%"


def _r(value: str | int) -> str:
    """Normaliza un radio a valor CSS string."""
    if isinstance(value, str):
        return value
    return f"{value}px"


def _style(
    *,
    button_height: int = 30,
    button_padding_x: int = 16,
    button_font_size: int = 12,
    entry_height: int = 28,
    entry_padding_x: int = 10,
    entry_font_size: int = 12,
    radius_button: str | int = 2,
    radius_entry: str | int = 2,
    radius_frame: str | int = 3,
    radius_card: str | int = 6,
    radius_pill: str | int = _PILL,
    label_font_size: int = 11,
    frame_padding: int = 6,
    progress_height: int = 16,
    progress_radius: str | int = 8,
    control_gap: int = 6,
    control_font_size: int = 11,
    control_padding: int = 6,
    scrollbar_size: int = 10,
    menubar_height: int = 24,
    menubar_font_size: int = 11,
    menu_item_padding_y: int = 3,
    list_item_padding_y: int = 3,
    list_item_padding_x: int = 8,
    grid_font_size: int = 11,
    grid_cell_padding_y: int = 3,
    tree_font_size: int = 11,
    menubar_item_padding_x: int = 8,
    menu_radius: str | int = 4,
    menu_sep_margin_y: int = 3,
    menu_sep_margin_x: int = 8,
    menu_sc_font_size: int = 9,
    menu_ico_font_size: int = 12,
    border_width: int = 1,
    border_style: str = "solid",
    border_width_left: int | None = None,
    border_width_right: int | None = None,
    border_width_top: int | None = None,
    border_width_bottom: int | None = None,
    shadow_strength: float = 1.0,
    glow_enabled: bool = True,
    transition_speed: float = 0.12,
    gap_default: int = 4,
) -> dict[str, str]:
    """Construye el dict de vars CSS `--s-*` para un estilo."""
    # Mapeo de campos a vars CSS `--s-*` (las que consume el CSS base).
    # Los overrides por lado solo se emiten si difieren del base.
    vars_: dict[str, str] = {
        "--s-btn-height": f"{button_height}px",
        "--s-btn-pad-x": f"{button_padding_x}px",
        "--s-btn-font-size": f"{button_font_size}px",
        "--s-entry-height": f"{entry_height}px",
        "--s-entry-pad-x": f"{entry_padding_x}px",
        "--s-entry-font-size": f"{entry_font_size}px",
        "--s-radius-button": _r(radius_button),
        "--s-radius-entry": _r(radius_entry),
        "--s-radius-frame": _r(radius_frame),
        "--s-radius-card": _r(radius_card),
        "--s-radius-pill": _r(radius_pill),
        "--s-label-font-size": f"{label_font_size}px",
        "--s-frame-padding": f"{frame_padding}px",
        "--s-progress-height": f"{progress_height}px",
        "--s-progress-radius": _r(progress_radius),
        "--s-control-gap": f"{control_gap}px",
        "--s-control-font-size": f"{control_font_size}px",
        "--s-control-padding": f"2px {control_padding}px",
        "--s-scrollbar-size": f"{scrollbar_size}px",
        "--s-menubar-height": f"{menubar_height}px",
        "--s-menubar-font-size": f"{menubar_font_size}px",
        "--s-menu-item-padding-y": f"{menu_item_padding_y}px",
        "--s-list-item-padding-y": f"{list_item_padding_y}px",
        "--s-list-item-padding-x": f"{list_item_padding_x}px",
        "--s-grid-font-size": f"{grid_font_size}px",
        "--s-grid-cell-padding-y": f"{grid_cell_padding_y}px",
        "--s-tree-font-size": f"{tree_font_size}px",
        "--s-menubar-item-padding-x": f"{menubar_item_padding_x}px",
        "--s-menu-radius": _r(menu_radius),
        "--s-menu-sep-margin-y": f"{menu_sep_margin_y}px",
        "--s-menu-sep-margin-x": f"{menu_sep_margin_x}px",
        "--s-menu-sc-font-size": f"{menu_sc_font_size}px",
        "--s-menu-ico-font-size": f"{menu_ico_font_size}px",
        "--s-border-width": f"{border_width}px",
        "--s-border-style": border_style,
        "--s-shadow-strength": f"{shadow_strength}",
        "--s-glow": "1" if glow_enabled else "0",
        "--s-transition-speed": f"{transition_speed}s" if transition_speed else "0s",
        "--s-gap-default": f"{gap_default}px",
    }
    if border_width_left is not None:
        vars_["--s-border-left-width"] = f"{border_width_left}px"
    if border_width_right is not None:
        vars_["--s-border-right-width"] = f"{border_width_right}px"
    if border_width_top is not None:
        vars_["--s-border-top-width"] = f"{border_width_top}px"
    if border_width_bottom is not None:
        vars_["--s-border-bottom-width"] = f"{border_width_bottom}px"
    return vars_


#: Registro de estilos disponibles (nombre → vars CSS `--s-*`).
STYLES: dict[str, dict[str, str]] = {
    # Default: idéntico al CSS actual (heights 30/28, radius 2/6, sombra 1, etc.)
    "ifaz": _style(),
    # Compacto: menor densidad (heights/paddings/fonts menores).
    "compacto": _style(
        button_height=_BUTTON_HEIGHTS["sm"],
        button_padding_x=10,
        button_font_size=_FONT_SCALE["sm"],
        entry_height=_ENTRY_HEIGHTS["sm"],
        entry_padding_x=8,
        entry_font_size=11,
        label_font_size=10,
        frame_padding=4,
        progress_height=14,
        progress_radius=6,
        control_gap=4,
        control_font_size=10,
        control_padding=4,
        scrollbar_size=8,
        menubar_height=22,
        menubar_font_size=10,
        menu_item_padding_y=2,
        list_item_padding_y=2,
        grid_font_size=10,
        tree_font_size=10,
        menubar_item_padding_x=6,
        transition_speed=0.08,
        gap_default=2,
    ),
    # Amplio: mayor densidad (heights/paddings/fonts mayores).
    "amplio": _style(
        button_height=_BUTTON_HEIGHTS["lg"],
        button_padding_x=22,
        button_font_size=_FONT_SCALE["lg"],
        entry_height=_ENTRY_HEIGHTS["lg"],
        entry_padding_x=14,
        entry_font_size=14,
        label_font_size=12,
        frame_padding=10,
        progress_height=20,
        progress_radius=10,
        control_gap=8,
        control_font_size=12,
        control_padding=8,
        scrollbar_size=12,
        menubar_height=28,
        menubar_font_size=12,
        menu_item_padding_y=4,
        list_item_padding_y=5,
        grid_font_size=12,
        tree_font_size=12,
        menubar_item_padding_x=10,
        menu_radius=6,
        menu_sep_margin_y=5,
        menu_sep_margin_x=10,
        menu_sc_font_size=10,
        menu_ico_font_size=14,
        transition_speed=0.2,
        gap_default=8,
    ),
    # Redondeado: radios grandes (botón/frame/card 6-8, pills 50%).
    "redondeado": _style(
        radius_button=8,
        radius_entry=4,
        radius_frame=8,
        radius_card=10,
        radius_pill=_PILL,
        progress_radius=10,
        list_item_padding_y=4,
        grid_font_size=12,
        tree_font_size=12,
        menubar_item_padding_x=10,
    ),
    # Plano: sin sombra/glow, borde sólido 1px (contorno conservado).
    "plano": _style(
        shadow_strength=0.0,
        glow_enabled=False,
        transition_speed=0.0,
    ),
    # Compuesto: compacto + flat (sin sombra/glow).
    "compacto+flat": _style(
        button_height=_BUTTON_HEIGHTS["sm"],
        button_padding_x=10,
        button_font_size=_FONT_SCALE["sm"],
        entry_height=_ENTRY_HEIGHTS["sm"],
        entry_padding_x=8,
        entry_font_size=11,
        label_font_size=10,
        frame_padding=4,
        progress_height=14,
        progress_radius=6,
        control_gap=4,
        control_font_size=10,
        control_padding=4,
        scrollbar_size=8,
        menubar_height=22,
        menubar_font_size=10,
        menu_item_padding_y=2,
        list_item_padding_y=2,
        grid_font_size=10,
        tree_font_size=10,
        menubar_item_padding_x=6,
        menu_radius=4,
        menu_sep_margin_y=2,
        menu_sep_margin_x=6,
        menu_sc_font_size=9,
        menu_ico_font_size=12,
        shadow_strength=0.0,
        glow_enabled=False,
        transition_speed=0.0,
        gap_default=2,
    ),
}


def available_styles() -> list[str]:
    """Nombres de estilos registrados."""
    return list(STYLES.keys())


def resolve_style(name: str) -> dict[str, str]:
    """Devuelve las vars CSS de ``name``; fallback a ``"ifaz"``."""
    return STYLES.get(name, STYLES["ifaz"])


def style_js(name: str) -> str:
    """Snippet JS que aplica el estilo en el navegador (``iskg_apply_theme``)."""
    overrides = resolve_style(name)
    pairs = ",".join(f'"{k}":"{v}"' for k, v in overrides.items())
    return f"iskg_apply_theme({{{pairs}}});"


def style_css(name: str) -> str:
    """Bloque CSS ``:root`` para el render inicial del estilo."""
    overrides = resolve_style(name)
    rules = "".join(f"  {k}: {v};\n" for k, v in overrides.items())
    return f":root {{\n{rules}}}\n"


def style_vars(name: str) -> dict[str, str]:
    """Alias de :func:`resolve_style` (por compatibilidad)."""
    return resolve_style(name)


__all__ = [
    "STYLES",
    "available_styles",
    "resolve_style",
    "style_vars",
    "style_js",
    "style_css",
    "_style",
]
