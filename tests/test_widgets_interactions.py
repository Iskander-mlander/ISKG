"""Test interactions - run with: python tests/test_widgets_interactions.py [--auto]"""

from _demo_auto import parse_auto_argv, run_auto

from iskg import Animate, Application, Button, DropTarget, Frame, Label, VBox


def main() -> None:
    args = parse_auto_argv()
    app = Application("Interactions Test", width=600, height=600)

    # Animate
    anim_box = Animate(
        child=Frame(
            width=100, height=100, style="background:linear-gradient(45deg,#00d4ff,#7c3aed);"
        ),
        enter="scale_in",
        exit="scale_out",
        duration=0.4,
    )
    anim_btn = Button(text="Toggle Animation")
    anim_btn.bind("click", lambda e: anim_box.set_visible(not anim_box.is_visible()))

    # Drag & Drop
    drag_source = Button(text="📦 Drag Me", draggable=True)
    drop_target = DropTarget(text="Drop Here →", width=300, height=150)
    drop_target.bind("drop", lambda e: print(f"Drop: {e}"))

    # Gestures (touch)
    swipe_area = Frame(
        width=300, height=100, style="background:#1a2a3a;border:2px dashed #2d3d4d;"
    )
    swipe_area.add(Label("👆 Swipe here"))
    swipe_area.bind("swipe", lambda e: print(f"Swipe: {e}"))

    pinch_area = Frame(
        width=300, height=100, style="background:#1a3a2a;border:2px dashed #2d4d2d;"
    )
    pinch_area.add(Label("🤏 Pinch here"))
    pinch_area.bind("pinch", lambda e: print(f"Pinch: {e}"))

    container = VBox(gap=15, padding=10)
    container.add(Label("=== Interactions Test ==="))
    container.add(Label("Animation:"))
    container.add(anim_btn)
    container.add(anim_box)
    container.add(Label("Drag & Drop:"))
    container.add(drag_source)
    container.add(drop_target)
    container.add(Label("Swipe Gesture:"))
    container.add(swipe_area)
    container.add(Label("Pinch Gesture:"))
    container.add(pinch_area)

    app.add(container)
    if args.auto:
        run_auto(app, timeout_ms=args.timeout_ms)
    else:
        app.run()


if __name__ == "__main__":
    main()
