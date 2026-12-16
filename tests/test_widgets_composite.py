"""Test composite widgets - run with: python tests/test_widgets_composite.py [--auto]"""

from _demo_auto import parse_auto_argv, run_auto

from iskg import (
    Accordion,
    Application,
    Avatar,
    Badge,
    Breadcrumb,
    Card,
    Chip,
    Label,
    Pagination,
    VBox,
)


def main() -> None:
    args = parse_auto_argv()
    app = Application("Composite Widgets Test", width=600, height=800)

    card = Card(text="Card Title")
    card.add(Label("Card content goes here"))

    acc = Accordion()
    acc.add_panel("Panel 1", Label("Accordion content 1"))
    acc.add_panel("Panel 2", Label("Accordion content 2"))

    bc = Breadcrumb(items=[("Home", "/"), ("Folder", "/folder"), ("File", "/folder/file")])
    bc.bind("navigate", lambda e: print(f"Breadcrumb -> {e}"))

    pg = Pagination(total_pages=100, current_page=1)
    pg.bind("pagechange", lambda e: print(f"Pagination: page {e}"))

    chip = Chip(text="Removable Chip", removable=True)
    chip.bind("remove", lambda e: print("Chip removed"))

    badge = Badge(text="5", variant="success")

    avatar = Avatar(initials="AB", size=40)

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
    if args.auto:
        run_auto(app, timeout_ms=args.timeout_ms)
    else:
        app.run()


if __name__ == "__main__":
    main()
