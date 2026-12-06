"""Test charts - run with: python tests/test_widgets_charts.py"""

from iskg import (
    Application,
    BarChart,
    GanttChart,
    Heatmap,
    Label,
    PieChart,
    ScatterPlot,
    VBox,
)


def main() -> None:
    app = Application("Charts Test", width=800, height=800)

    bar = BarChart(data=[("A", 10), ("B", 20), ("C", 15)])
    pie = PieChart(data=[("X", 30), ("Y", 70)])
    heatmap = Heatmap(data=[[1, 2, 3], [4, 5, 6], [7, 8, 9]])
    scatter = ScatterPlot(data=[{"x": i, "y": i * 2} for i in range(10)])
    gantt = GanttChart(
        tasks=[
            {"id": 1, "name": "Task 1", "start": 0, "end": 10, "progress": 50},
            {"id": 2, "name": "Task 2", "start": 5, "end": 15, "progress": 30},
        ]
    )

    container = VBox(gap=15, padding=10)
    container.add(Label("=== Charts Test ==="))
    container.add(bar)
    container.add(pie)
    container.add(heatmap)
    container.add(scatter)
    container.add(gantt)

    app.add(container)
    app.run()


if __name__ == "__main__":
    main()
