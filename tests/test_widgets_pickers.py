"""Test pickers - run with: python tests/test_widgets_pickers.py"""

from iskg import (
    Application,
    Calendar,
    Clock,
    ColorPicker,
    DatePicker,
    DateTimePicker,
    FontPicker,
    Label,
    VBox,
)


def main() -> None:
    app = Application("Pickers Test", width=600, height=800)

    cp = ColorPicker(color="#ff0000")
    cp.bind("change", lambda e: print(f"Color: {e}"))

    fp = FontPicker()
    fp.bind("change", lambda e: print(f"Font: {e}"))

    dp = DatePicker()
    dp.bind("change", lambda e: print(f"Date: {e}"))

    dtp = DateTimePicker()
    dtp.bind("change", lambda e: print(f"DateTime: {e}"))

    cal = Calendar()
    cal.bind("change", lambda e: print(f"Calendar: {e}"))

    clock = Clock()

    container = VBox(gap=15, padding=10)
    container.add(Label("=== Pickers Test ==="))
    container.add(Label("ColorPicker:"))
    container.add(cp)
    container.add(Label("FontPicker:"))
    container.add(fp)
    container.add(Label("DatePicker:"))
    container.add(dp)
    container.add(Label("DateTimePicker:"))
    container.add(dtp)
    container.add(Label("Calendar:"))
    container.add(cal)
    container.add(Label("Clock:"))
    container.add(clock)

    app.add(container)
    app.run()


if __name__ == "__main__":
    main()
