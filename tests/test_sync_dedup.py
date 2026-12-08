"""Sync dedup y ``force_sync()`` (bloque #12).

Cubre el comportamiento de ``Widget._sync()`` y su dedup contra
``_last_sync_js``:

1. Un valor idéntico al último sync no se re-emite (dedup).
2. ``force_sync()`` invalida el dedup y fuerza la re-emisión.
3. Un evento ``input``/``change`` desde el DOM (usuario editando) invalida
   el dedup, así que restaurar el mismo valor desde Python se re-emite.

    python -m pytest tests/test_sync_dedup.py -v
"""

from __future__ import annotations

from iskg import Application, Entry


def _js_calls(loop) -> list[str]:
    return list(loop.js_calls)


def test_sync_dedup_skips_unchanged_value() -> None:
    """Segundo _sync() con mismo valor: no hay nuevo JS."""
    app = Application("t")
    entry = Entry(parent=None, text="hola")
    app.add(entry)
    loop = app.test_loop()

    # Primera emisión: establece _last_sync_js.
    entry.text = "hola"
    before = len(_js_calls(loop))
    assert before >= 1, "el primer sync debió emitir JS"
    # Segundo sync con mismo valor: dedup debe descartar.
    entry.text = "hola"
    assert len(_js_calls(loop)) == before, "dedup no descartó el sync duplicado"
    loop.stop()


def test_force_sync_forces_resend_when_value_unchanged() -> None:
    """force_sync() re-emite aunque el valor sea idéntico al último sync."""
    app = Application("t")
    entry = Entry(parent=None, text="hola")
    app.add(entry)
    loop = app.test_loop()

    entry.text = "hola"
    before = len(_js_calls(loop))
    entry.text = "hola"  # dedup: no emite
    assert len(_js_calls(loop)) == before

    entry.force_sync()  # fuerza re-emisión
    assert len(_js_calls(loop)) == before + 1, "force_sync no forzó la re-emisión"
    loop.stop()


def test_dom_input_invalidates_sync_dedup() -> None:
    """Evento input desde el DOM invalida el dedup: text= mismo valor se re-emite."""
    app = Application("t")
    entry = Entry(parent=None, text="hola")
    app.add(entry)
    loop = app.test_loop()

    entry.text = "hola"  # establece _last_sync_js
    before = len(_js_calls(loop))
    entry.text = "hola"  # dedup: no emite
    assert len(_js_calls(loop)) == before

    # El usuario editó el Entry desde el DOM (simulado).
    loop.fire(entry._id, "input", "mundo")

    # Restaurar el mismo valor que Python envió originalmente: ahora debe
    # re-emitirse porque el dedup fue invalidado por el evento del DOM.
    entry.text = "hola"
    assert len(_js_calls(loop)) == before + 1, (
        "el evento input del DOM debió invalidar el dedup de _sync()"
    )
    loop.stop()


def test_force_sync_noop_when_not_running() -> None:
    """force_sync() es no-op sin app corriendo (no rompe)."""
    app = Application("t")
    entry = Entry(parent=None, text="hola")
    app.add(entry)
    # Sin test_loop(): _running es False, _app es None.
    entry.force_sync()  # no debe lanzar
