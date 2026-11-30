"""Chart canvas that lets its containing page handle mouse-wheel scrolling."""

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg


class ScrollableFigureCanvas(FigureCanvasQTAgg):
    """Forward wheel movement to the nearest scrollable page ancestor."""

    def wheelEvent(self, event):
        from PySide6.QtWidgets import QScrollArea

        parent = self.parentWidget()
        while parent is not None and not isinstance(parent, QScrollArea):
            parent = parent.parentWidget()

        if parent is None:
            event.ignore()
            return

        bar = parent.verticalScrollBar()
        bar.setValue(bar.value() - event.angleDelta().y())
        event.accept()
