"""DnD (drag-and-drop) y gestos táctiles (bloque #13).

Cubre:

1. ``Widget.register_dnd(role)`` / ``unregister_dnd(role)`` — marca un widget
   como source y/o target de HTML5 DnD. Un source recibe ``draggable="true"``
   en su HTML; un target recibe la clase CSS ``iskg-drop-target``.
2. ``Widget.register_gesture(swipe=, pinch=, longpress=)`` /
   ``unregister_gesture()`` — registra gestos táctiles (swipe, pinch,
   longpress) que emiten eventos ``"swipe"``, ``"pinch"``, ``"longpress"``.
3. ``widget.bind("drop"|"swipe"|"pinch"|"longpress", cb)`` — los eventos
   llegan al handler del widget y a ``app.bind_all`` observadores.
4. Los eventos de DnD y gestos están en ``_NON_DEBOUNCED``: dos swipes
   idénticos seguidos no se dedupean.
5. El JS emitido al construir la página incluye ``iskg_register_dnd`` y
   ``iskg_register_gesture`` para los widgets registrados.

    python -m pytest tests/test_dnd_gestures.py -v
"""

from __future__ import annotations

from iskg import Application, Frame, Label


def test_register_dnd_source_emits_draggable_html() -> None:
    """Un DnD source se renderiza con draggable="true"."""
    app = Application("t")
    src = Label(text="arrástrame", parent=None)
    app.add(src)
    loop = app.test_loop()
    # Registrar con la app corriendo: emite JS en caliente.
    src.register_dnd("source")
    js = "".join(loop.js_calls)
    assert f'iskg_register_dnd("{src._id}","source")' in js, js
    loop.refresh()
    assert 'draggable="true"' in loop.html
    loop.stop()


def test_register_dnd_target_emits_drop_target_class() -> None:
    """Un DnD target se renderiza con la clase iskg-drop-target."""
    app = Application("t")
    tgt = Label(text="suelta aquí", parent=None)
    app.add(tgt)
    loop = app.test_loop()
    tgt.register_dnd("target")
    js = "".join(loop.js_calls)
    assert f'iskg_register_dnd("{tgt._id}","target")' in js, js
    loop.refresh()
    assert "iskg-drop-target" in loop.html
    loop.stop()


def test_register_dnd_both() -> None:
    app = Application("t")
    w = Frame(text="ambos", parent=None)
    app.add(w)
    loop = app.test_loop()
    w.register_dnd("both")
    js = "".join(loop.js_calls)
    assert f'iskg_register_dnd("{w._id}","both")' in js, js
    loop.refresh()
    assert 'draggable="true"' in loop.html
    assert "iskg-drop-target" in loop.html
    loop.stop()


def test_unregister_dnd_removes_draggable() -> None:
    app = Application("t")
    src = Label(text="x", parent=None)
    app.add(src)
    loop = app.test_loop()
    src.register_dnd("source")
    js = "".join(loop.js_calls)
    assert f'iskg_register_dnd("{src._id}","source")' in js, js

    src.unregister_dnd("source")
    js = "".join(loop.js_calls)
    assert f'iskg_unregister_dnd("{src._id}","source")' in js, js
    loop.refresh()
    # El tag del widget ya no debe llevar draggable="true".
    import re

    tag = re.search(rf'<[a-z]+ id="{re.escape(src._id)}"[^>]*>', loop.html)
    assert tag is not None, f"widget {src._id} no encontrado en el HTML"
    assert 'draggable="true"' not in tag.group(0), tag.group(0)
    loop.stop()


def test_register_gesture_swipe_emits_js() -> None:
    app = Application("t")
    w = Label(text="golpeame", parent=None)
    app.add(w)
    loop = app.test_loop()
    w.register_gesture(swipe=True)
    js = "".join(loop.js_calls)
    assert f'iskg_register_gesture("{w._id}",' in js, js
    assert '"swipe": true' in js, js
    loop.stop()


def test_register_gesture_all() -> None:
    app = Application("t")
    w = Label(text="x", parent=None)
    app.add(w)
    loop = app.test_loop()
    w.register_gesture(swipe=True, pinch=True, longpress=800)
    js = "".join(loop.js_calls)
    assert f'iskg_register_gesture("{w._id}",' in js, js
    assert '"swipe": true' in js
    assert '"pinch": true' in js
    assert '"longpress": 800' in js
    loop.stop()


def test_unregister_gesture_removes_listeners() -> None:
    app = Application("t")
    w = Label(text="x", parent=None)
    app.add(w)
    loop = app.test_loop()
    w.register_gesture(swipe=True)

    w.unregister_gesture()
    js = "".join(loop.js_calls)
    assert f'iskg_unregister_gesture("{w._id}")' in js, js
    loop.stop()


def test_bind_drop_swipe_pinlongpress_reach_handler() -> None:
    """Los eventos de DnD y gestos llegan al handler del widget."""
    app = Application("t")
    w = Frame(parent=None)
    app.add(w)
    loop = app.test_loop()

    got: list[tuple[str, dict]] = []
    w.bind("drop", lambda d: got.append(("drop", d)))
    w.bind("swipe", lambda d: got.append(("swipe", d)))
    w.bind("pinch", lambda d: got.append(("pinch", d)))
    w.bind("longpress", lambda d: got.append(("longpress", d)))

    loop.fire(w._id, "drop", {"source": "iw1", "x": 5, "y": 7, "target": w._id})
    loop.fire(w._id, "swipe", {"direction": "right", "distance": 120, "duration": 200})
    loop.fire(w._id, "pinch", {"scale": 1.5})
    loop.fire(w._id, "longpress", {"x": 10, "y": 20})

    assert got[0][0] == "drop"
    assert got[0][1] == {"source": "iw1", "x": 5, "y": 7, "target": w._id}
    assert got[1][0] == "swipe"
    assert got[1][1] == {"direction": "right", "distance": 120, "duration": 200}
    assert got[2][0] == "pinch"
    assert got[2][1] == {"scale": 1.5}
    assert got[3][0] == "longpress"
    assert got[3][1] == {"x": 10, "y": 20}
    loop.stop()


def test_bind_all_receives_dnd_and_gesture_events() -> None:
    """app.bind_all observa eventos de DnD y gestos de cualquier widget."""
    app = Application("t")
    w1 = Frame(parent=None)
    w2 = Frame(parent=None)
    app.add(w1)
    app.add(w2)
    loop = app.test_loop()

    got: list[dict] = []
    app.bind_all("drop", got.append)
    app.bind_all("swipe", got.append)

    loop.fire(w1._id, "drop", {"source": "iw9", "x": 1, "y": 2, "target": w1._id})
    loop.fire(w2._id, "swipe", {"direction": "left", "distance": 50, "duration": 100})

    assert len(got) == 2
    assert got[0]["widget"] == w1._id
    assert got[0]["source"] == "iw9"
    assert got[1]["widget"] == w2._id
    assert got[1]["direction"] == "left"
    loop.stop()


def test_dnd_and_gestures_are_non_debounced() -> None:
    """Dos eventos idénticos seguidos no se dedupean (acciones deliberadas)."""
    app = Application("t")
    w = Frame(parent=None)
    app.add(w)
    loop = app.test_loop()

    got: list[dict] = []
    w.bind("swipe", got.append)

    payload = {"direction": "right", "distance": 100, "duration": 150}
    loop.fire(w._id, "swipe", payload)
    loop.fire(w._id, "swipe", payload)  # idéntico: no debe dedupearse

    assert len(got) == 2, "los eventos de gesto no deben dedupearse"
    loop.stop()


def test_register_dnd_invalid_role_raises() -> None:
    Application("t")
    w = Frame(parent=None)
    try:
        w.register_dnd("invalid")  # type: ignore[arg-type]
    except ValueError:
        pass
    else:
        raise AssertionError("register_dnd con rol inválido debió lanzar ValueError")


def test_register_dnd_and_gesture_are_callable() -> None:
    """register_dnd/register_gesture son métodos normales, no decoradores."""
    Application("t")
    w = Frame(parent=None)
    assert callable(w.register_dnd)
    assert callable(w.register_gesture)
