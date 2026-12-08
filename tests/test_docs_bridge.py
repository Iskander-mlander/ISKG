"""Paridad entre la referencia del puente (docs/bridge.rst) y el código.

La documentación de la capa JS (``BRIDGE_JS``) se generó a mano a partir de
``iskg/template.py``: sin este test, cualquier helper nuevo (o eliminado)
dejaría la referencia desincronizada — exactamente el problema que motivó
el bloque 0.4.55.

Comprueba ambos sentidos:

1. **Todo** lo definido en ``BRIDGE_JS`` (y en los helpers que inyectan
   widgets, ``iskg/widgets/*.py``) está documentado en ``docs/bridge.rst``.
2. **Todo** literal `` ``iskg_...`` `` del documento existe de verdad en
   el runtime: no se puede documentar un helper que nadie definió.

    python -m pytest tests/test_docs_bridge.py -v
"""

from __future__ import annotations

import re
from pathlib import Path

from iskg.template import BRIDGE_JS

DOCS = Path(__file__).resolve().parent.parent / "docs" / "bridge.rst"

# window.iskg_x = function ... / window.iskg_x = { ... } (iskg_key_aliases)
_DEF_RE = re.compile(r"window\.(iskg_[a-z_0-9]+)\s*=")
# Literales reST ``iskg_...`` en la página de documentación; se acepta la
# firma opcional dentro del literal (``iskg_set_text(id, text)``).
_DOC_RE = re.compile(r"``(iskg_[a-z_0-9]+)(?:\([^)]*\))?``")


def _runtime_helpers() -> set[str]:
    """Helpers definidos en BRIDGE_JS + los que inyectan widgets."""
    names = set(_DEF_RE.findall(BRIDGE_JS))
    widgets = Path(__file__).resolve().parent.parent / "iskg" / "widgets"
    for py in widgets.glob("*.py"):
        names.update(_DEF_RE.findall(py.read_text(encoding="utf8")))
    return names


def _documented_helpers() -> set[str]:
    return set(_DOC_RE.findall(DOCS.read_text(encoding="utf8")))


def test_every_runtime_helper_is_documented() -> None:
    """Ningún helper del runtime se queda sin referencia."""
    missing = sorted(_runtime_helpers() - _documented_helpers())
    assert not missing, (
        "helpers definidos en el código pero ausentes de docs/bridge.rst: " + ", ".join(missing)
    )


def test_every_documented_helper_exists() -> None:
    """Nada documentado que no exista en el runtime (nombres fantasma)."""
    ghost = sorted(_documented_helpers() - _runtime_helpers())
    assert not ghost, "helpers documentados que no existen en BRIDGE_JS/widgets: " + ", ".join(
        ghost
    )


def test_reference_covers_the_major_sections() -> None:
    """La página tiene las secciones de contrato (no es un mero listado)."""
    text = DOCS.read_text(encoding="utf8")
    for section in (
        "Page structure",
        "JS → Python",
        "Python → JS",
        "Helper reference",
        "Debugging",
        "Extending the bridge",
    ):
        assert section in text, f"sección {section!r} ausente de bridge.rst"
    # Los pseudo-ids del puente están documentados (contrato de despacho).
    for pseudo in ("__iskg_global__", "__iskg_focus__", "__iskg_window__"):
        assert pseudo in text, f"pseudo-id {pseudo!r} sin documentar"


def test_reference_is_in_the_toc() -> None:
    """La página está en el toctree: Sphinx la publica."""
    index = DOCS.parent / "index.rst"
    assert re.search(r"^\s+bridge\s*$", index.read_text(encoding="utf8"), re.M)
