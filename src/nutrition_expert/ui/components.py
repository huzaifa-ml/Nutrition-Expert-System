"""Reusable presentation components shared by desktop pages."""

from pathlib import Path

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import QLabel, QWidget


class PhotoBanner(QLabel):
    """A rounded, crop-to-fill local photo with live asset refresh support."""

    def __init__(self, image_path, parent=None):
        super().__init__(parent)
        self.image_path = Path(image_path)
        self.setObjectName("photoBanner")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumHeight(150)
        self.setMaximumHeight(230)
        self._source = QPixmap()
        self.refresh_assets()

    def refresh_assets(self):
        self._source = QPixmap(str(self.image_path))
        self.setText("Food photography placeholder" if self._source.isNull() else "")
        self._render_image()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._render_image()

    def _render_image(self):
        if self._source.isNull() or self.width() <= 0 or self.height() <= 0:
            return
        scaled = self._source.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = max(0, (scaled.width() - self.width()) // 2)
        y = max(0, (scaled.height() - self.height()) // 2)
        self.setPixmap(scaled.copy(QRect(x, y, self.width(), self.height())))


class PhotoBackdrop(QWidget):
    """Crop a local photograph to fill a page with image-aware text shading."""

    def __init__(
        self,
        image_path,
        parent=None,
        overlay="welcome",
        horizontal_alignment=0.5,
    ):
        super().__init__(parent)
        self.image_path = Path(image_path)
        self.overlay = overlay
        self.horizontal_alignment = max(0.0, min(1.0, horizontal_alignment))
        self.setObjectName("photoBackdrop")
        self._source = QPixmap()
        self.refresh_assets()

    def refresh_assets(self):
        self._source = QPixmap(str(self.image_path))
        self.update()

    def paintEvent(self, event):
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        bounds = self.rect()

        if not self._source.isNull() and bounds.width() > 0 and bounds.height() > 0:
            scaled = self._source.scaled(
                bounds.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            x = round(
                (scaled.width() - bounds.width()) * self.horizontal_alignment
            )
            y = max(0, (scaled.height() - bounds.height()) // 2)
            painter.drawPixmap(bounds, scaled, QRect(x, y, bounds.width(), bounds.height()))
        else:
            painter.fillRect(bounds, QColor("#17130F"))

        if self.overlay == "welcome":
            shade = QLinearGradient(0, bounds.top(), 0, bounds.bottom())
            shade.setColorAt(0.0, QColor(13, 12, 11, 138))
            shade.setColorAt(0.36, QColor(13, 12, 11, 75))
            shade.setColorAt(0.72, QColor(13, 12, 11, 20))
            shade.setColorAt(1.0, QColor(13, 12, 11, 18))
            painter.fillRect(bounds, shade)
        elif self.overlay == "auth":
            # Authentication copy sits over the same welcome photograph;
            # keep a stronger, even charcoal tint so the text stays legible.
            shade = QLinearGradient(0, bounds.top(), 0, bounds.bottom())
            shade.setColorAt(0.0, QColor(13, 12, 11, 178))
            shade.setColorAt(0.38, QColor(13, 12, 11, 132))
            shade.setColorAt(0.72, QColor(13, 12, 11, 98))
            shade.setColorAt(1.0, QColor(13, 12, 11, 92))
            painter.fillRect(bounds, shade)
        elif self.overlay == "auth_soft":
            # Keep the blurred authentication photo warm while letting its
            # food composition remain visible behind the sharp widget copy.
            shade = QLinearGradient(0, bounds.top(), 0, bounds.bottom())
            shade.setColorAt(0.0, QColor(13, 12, 11, 106))
            shade.setColorAt(0.42, QColor(13, 12, 11, 76))
            shade.setColorAt(0.76, QColor(13, 12, 11, 54))
            shade.setColorAt(1.0, QColor(13, 12, 11, 48))
            painter.fillRect(bounds, shade)
        else:
            # The About and Tracking photographs keep their subjects on the
            # left, so reserve a shaded text column on the right.
            side_shade = QLinearGradient(bounds.left(), 0, bounds.right(), 0)
            side_shade.setColorAt(0.0, QColor(13, 12, 11, 0))
            side_shade.setColorAt(0.42, QColor(13, 12, 11, 8))
            side_shade.setColorAt(0.58, QColor(13, 12, 11, 110))
            side_shade.setColorAt(
                1.0,
                QColor(13, 12, 11, 205 if self.overlay == "right" else 178),
            )
            painter.fillRect(bounds, side_shade)
        painter.end()
