"""Persistencia de estilos personalizados (JSON) en el directorio de configuración.

Los estilos built-in (ifaz/compacto/amplio/redondeado/plano/compacto+flat) viven
en :mod:`iskg.styles`. Los del usuario se guardan como JSON en
``user_config_dir()/styles/<nombre>.json`` con el dict de vars CSS `--s-*`.

Se fusionan con los built-in al cargar (el usuario puede sobreescribir/añadir).
Un estilo guardado es simplemente un dict de vars, reutilizable con
``Application.register_style`` / ``set_style``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ._platform import user_config_dir
from .styles import STYLES, available_styles, resolve_style

STYLES_DIRNAME = "styles"


def styles_dir() -> Path:
    """Directorio donde se guardan los estilos del usuario (crea si falta)."""
    d = user_config_dir() / STYLES_DIRNAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def _path_for(name: str) -> Path:
    # Nombres seguos para archivo: sin "/", normalizos espacios.
    safe = "".join(c if (c.isalnum() or c in "-_.") else "_" for c in name)
    return styles_dir() / f"{safe}.json"


def save_style(name: str, vars_: dict[str, str]) -> Path:
    """Guarda ``vars_`` como estilo ``name`` en disco. Devuelve la ruta."""
    path = _path_for(name)
    payload = {"name": name, "vars": dict(vars_)}
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return path


def load_style(name: str) -> dict[str, str] | None:
    """Carga un estilo guardado por nombre; None si no existe."""
    path = _path_for(name)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    vars_ = data.get("vars")
    if not isinstance(vars_, dict):
        return None
    return {str(k): str(v) for k, v in vars_.items()}


def delete_style(name: str) -> bool:
    """Borra un estilo guardado (no afecta a los built-in). Devuelve éxito."""
    path = _path_for(name)
    if not path.is_file():
        return False
    try:
        path.unlink()
        return True
    except OSError:
        return False


def list_user_styles() -> list[str]:
    """Nombres de estilos guardados por el usuario (sin built-in)."""
    d = styles_dir()
    if not d.is_dir():
        return []
    out: list[str] = []
    for f in sorted(d.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        name = data.get("name")
        if isinstance(name, str) and name not in available_styles():
            out.append(name)
    return out


def all_styles() -> dict[str, dict[str, str]]:
    """Fusión: built-in + user (el usuario gana si hay nombre repetido)."""
    merged: dict[str, dict[str, str]] = {k: dict(v) for k, v in STYLES.items()}
    for name in list_user_styles():
        loaded = load_style(name)
        if loaded is not None:
            merged[name] = loaded
    return merged


def register_user_styles(app: Any) -> list[str]:
    """Registra en ``app`` todos los estilos guardados (runtime). Devuelve nombres.

    Útil al arrancar una app para que el usuario use sus estilos guardados.
    """
    names: list[str] = []
    for name in list_user_styles():
        loaded = load_style(name)
        if loaded is not None:
            app.register_style(name, loaded)
            names.append(name)
    return names


def export_style(name: str, dest: Path | str) -> bool:
    """Exporta un estilo (built-in o user) a un JSON arbitrary (p.ej. para compartir)."""
    src = load_style(name)
    if src is None:
        src = resolve_style(name)
    if src is None:
        return False
    Path(dest).write_text(
        json.dumps({"name": name, "vars": src}, indent=2, sort_keys=True), encoding="utf-8"
    )
    return True


def import_style(path: Path | str, *, overwrite: bool = False) -> str | None:
    """Importa un JSON de estilo. Devuelve el nombre importado o None.

    Si el nombre ya es un built-in y no ``overwrite``, renombra con sufijo.
    """
    p = Path(path)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    name = data.get("name")
    vars_ = data.get("vars")
    if not isinstance(name, str) or not isinstance(vars_, dict):
        return None
    if name in STYLES and not overwrite:
        # Evita sobrescribir built-in: sufijo "-user".
        base = name
        i = 1
        while f"{base}-user{i}" in STYLES:
            i += 1
        name = f"{base}-user{i}"
    save_style(name, {str(k): str(v) for k, v in vars_.items()})
    return name


__all__ = [
    "styles_dir",
    "save_style",
    "load_style",
    "delete_style",
    "list_user_styles",
    "all_styles",
    "register_user_styles",
    "export_style",
    "import_style",
]
