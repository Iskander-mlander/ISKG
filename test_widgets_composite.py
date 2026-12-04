"""Test composite widgets - run with: python test_widgets_composite.py"""

from iskg import (
    Application,
    VBox,
    Label,
    Card,
    Accordion,
    Breadcrumb,
    Pagination,
    Chip,
    Badge,
    Avatar,
)

app = Application("Composite Widgets Test", width=600, height=800)

card = Card(header="Card Title")
card.add(Label("Card content goes here"))

acc = Accordion()
acc.add_panel("Panel 1", Label("Accordion content 1"))
acc.add_panel("Panel 2", Label("Accordion content 2"))

bc = Breadcrumb(items=[("Home", None), ("Folder", None), ("File", "file")])
bc.bind("change", lambda e: print(f"Breadcrumb: {e}"))

pg = Pagination(total=100, page=1, page_size=10)
pg.bind("change", lambda e: print(f"Pagination: {e}"))

chip = Chip(text="Removable Chip", removable=True)
chip.bind("remove", lambda e: print("Chip removed"))

badge = Badge(text="5", variant="success")

avatar = Avatar(text="AB", size=40)

container = VBox(gap=15, padding=10)
container.add(Label("=== Composite Widgets Test ==="))
container.add(card)
container.add(acc)
container.add(bc)
container.add(pg)
container.add(chip)
container.add(badge)
container.add(avatar)

app.add(container)
app.run()
