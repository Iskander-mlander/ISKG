import os, sys
os.environ['WEBKIT_DISABLE_DMABUF_RENDERER'] = '1'
os.environ['GDK_BACKEND'] = 'x11'
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

"""Demo visual ISKG — ventana con ejemplo de todo lo implementado.

Ejecutar: python demo_visual.py
"""
import iskg
from iskg import Application, tr, set_language, available_languages, get_language

app = Application("Demo ISKG", width=900, height=700)

# ── I18n ──────────────────────────────────────────────────────────────
lang_box = iskg.HBox()
lang_label = iskg.Label("Idioma:")
lang_combo = iskg.ComboBox(values=available_languages())
lang_combo.value = get_language()


def on_lang_change(v):
    set_language(v)
    lang_label.text = tr("Language:")  # también traduce la etiqueta


lang_combo.bind("change", lambda e: on_lang_change(lang_combo.value))
lang_box.add(lang_label)
lang_box.add(lang_combo)

# ── Undo/Redo ─────────────────────────────────────────────────────────
undo_bar = iskg.UndoRedoBar(stack=app.undo_stack)
entry = iskg.Entry(text="Escribe y deshace (Ctrl+Z)")

# ── Drag & Drop ───────────────────────────────────────────────────────
src = iskg.Button(text="Arrástrame", draggable=True)
tgt = iskg.Frame(text="Suelta aquí", width=200, height=100)
drop_label = iskg.Label("—")
tgt.add(drop_label)
tgt.bind("<<Drop>>", lambda e: drop_label.configure(text=f"Recibido: {e['source']}"))

# ── Containers (M2) ───────────────────────────────────────────────────
card = iskg.Card(text="Contenido de la tarjeta (Card)")
acc = iskg.Accordion()
acc.add_panel("Panel 1", iskg.Label("Contenido panel 1"))
acc.add_panel("Panel 2", iskg.Label("Contenido panel 2"))
bc = iskg.Breadcrumb(items=["Home", "Sección", "Página"])
pg = iskg.Pagination(total_pages=5, current_page=1)

# ── Chips / Badges ────────────────────────────────────────────────────
chip = iskg.Chip(text="Chip removable", removable=True)
badge = iskg.Badge(text="Nuevo", variant="primary")

# ── Charts ────────────────────────────────────────────────────────────
bar = iskg.BarChart(data=[10, 25, 15, 30], width=350, height=150, show_values=True)
pie = iskg.PieChart(data=[40, 30, 20, 10], size=150)

# ── Layout ────────────────────────────────────────────────────────────
main = iskg.VBox(gap=10, padding=10)
main.add(lang_box)
main.add(undo_bar)
main.add(entry)
main.add(src)
main.add(tgt)
main.add(card)
main.add(acc)
main.add(bc)
main.add(pg)
main.add(chip)
main.add(badge)
main.add(iskg.Label("Gráficos:"))
main.add(bar)
main.add(pie)

app.add(main)
