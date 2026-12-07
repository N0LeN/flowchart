"""WYSIWYG vector/raster export of the editable Qt scene."""
from pathlib import Path
from PySide6.QtCore import QRectF, QSizeF, Qt
from PySide6.QtGui import QPainter, QImage, QPageSize, QPdfWriter
from PySide6.QtSvg import QSvgGenerator


def export_graphics_scene(scene, filename, png_scale=2, margin=24):
    path = Path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    bounds = scene.itemsBoundingRect().adjusted(-margin, -margin, margin, margin)
    if bounds.isEmpty():
        raise ValueError('Cannot export empty scene')
    ext = path.suffix.lower()
    if ext == '.png':
        width, height = max(1, int(bounds.width()*png_scale)), max(1, int(bounds.height()*png_scale))
        if width * height > 80_000_000:
            raise ValueError('PNG too large; reduce scale or use SVG/PDF')
        device = QImage(width, height, QImage.Format.Format_ARGB32)
        device.fill(Qt.GlobalColor.white)
        painter = QPainter(device)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        scene.render(painter, QRectF(0, 0, width, height), bounds)
        painter.end()
        if not device.save(str(path)): raise IOError('PNG save failed')
    elif ext == '.svg':
        device = QSvgGenerator()
        device.setFileName(str(path))
        device.setSize(bounds.size().toSize())
        device.setViewBox(QRectF(0, 0, bounds.width(), bounds.height()).toRect())
        painter = QPainter(device)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        scene.render(painter, QRectF(0, 0, bounds.width(), bounds.height()), bounds)
        painter.end()
    elif ext == '.pdf':
        device = QPdfWriter(str(path))
        device.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        device.setResolution(144)
        painter = QPainter(device)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        viewport = QRectF(40, 40, device.width()-80, device.height()-80)
        scene.render(painter, viewport, bounds, Qt.AspectRatioMode.KeepAspectRatio)
        painter.end()
    else:
        raise ValueError('Expected .pdf, .svg or .png')
