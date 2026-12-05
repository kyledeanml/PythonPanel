#!/usr/bin/env python3
"""
PythonPanel - Crisp HiDPI Vector UI Icons (Windows 11 / PySide6)
Generates resolution-independent monochrome and accent-tinted QIcons via QPainter
so toolbar controls, window chrome, sidebar actions, and file tree nodes look
uniform and sharp at 100%, 125%, 150%, and 200% Windows scaling.
"""

from functools import lru_cache
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def _render_icon_pixmap(name: str, color_hex: str, size: int = 16, dpr: int = 2) -> QPixmap:
    px = size * dpr
    pm = QPixmap(px, px)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    color = QColor(color_hex)

    # Normalize drawing to a 16x16 logical coordinate space
    scale = size / 16.0
    p.scale(scale, scale)

    pen = QPen(color, 1.45, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if name == "win_min":
        p.drawLine(QPointF(3.5, 8.5), QPointF(12.5, 8.5))

    elif name == "win_max":
        p.drawRoundedRect(QRectF(3.5, 3.5, 9.0, 9.0), 1.2, 1.2)

    elif name == "win_restore":
        p.drawRoundedRect(QRectF(3.0, 5.0, 7.5, 7.5), 1.0, 1.0)
        path = QPainterPath()
        path.moveTo(5.5, 5.0)
        path.lineTo(5.5, 3.2)
        path.lineTo(12.8, 3.2)
        path.lineTo(12.8, 10.5)
        path.lineTo(10.5, 10.5)
        p.drawPath(path)

    elif name == "win_close" or name == "close":
        p.drawLine(QPointF(4.0, 4.0), QPointF(12.0, 12.0))
        p.drawLine(QPointF(12.0, 4.0), QPointF(4.0, 12.0))

    elif name == "close_sm":
        pen.setWidthF(1.5)
        p.setPen(pen)
        p.drawLine(QPointF(4.8, 4.8), QPointF(11.2, 11.2))
        p.drawLine(QPointF(11.2, 4.8), QPointF(4.8, 11.2))

    elif name == "sidebar":
        p.drawRoundedRect(QRectF(2.2, 2.8, 11.6, 10.4), 1.8, 1.8)
        p.drawLine(QPointF(6.2, 3.0), QPointF(6.2, 13.0))

    elif name == "plus" or name == "new_file":
        p.drawLine(QPointF(8.0, 3.5), QPointF(8.0, 12.5))
        p.drawLine(QPointF(3.5, 8.0), QPointF(12.5, 8.0))

    elif name == "minus":
        p.drawLine(QPointF(3.8, 8.0), QPointF(12.2, 8.0))

    elif name == "folder_open":
        path = QPainterPath()
        path.moveTo(2.0, 4.2)
        path.lineTo(2.0, 12.5)
        path.lineTo(13.5, 12.5)
        path.lineTo(14.5, 6.8)
        path.lineTo(4.2, 6.8)
        path.lineTo(2.4, 12.2)
        p.drawPath(path)
        top = QPainterPath()
        top.moveTo(2.0, 4.2)
        top.lineTo(6.2, 4.2)
        top.lineTo(7.4, 5.4)
        top.lineTo(12.6, 5.4)
        top.lineTo(12.6, 6.8)
        p.drawPath(top)

    elif name == "new_folder":
        path = QPainterPath()
        path.moveTo(2.0, 4.0)
        path.lineTo(6.2, 4.0)
        path.lineTo(7.5, 5.4)
        path.lineTo(13.8, 5.4)
        path.lineTo(13.8, 12.5)
        path.lineTo(2.0, 12.5)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(8.0, 7.2), QPointF(8.0, 10.8))
        p.drawLine(QPointF(6.2, 9.0), QPointF(9.8, 9.0))

    elif name == "refresh":
        rect = QRectF(3.2, 3.2, 9.6, 9.6)
        p.drawArc(rect, 35 * 16, 290 * 16)
        p.drawLine(QPointF(12.5, 3.0), QPointF(12.5, 6.2))
        p.drawLine(QPointF(9.5, 6.2), QPointF(12.5, 6.2))

    elif name == "collapse_all":
        p.drawLine(QPointF(4.5, 4.5), QPointF(8.0, 7.4))
        p.drawLine(QPointF(11.5, 4.5), QPointF(8.0, 7.4))
        p.drawLine(QPointF(4.5, 11.8), QPointF(8.0, 8.9))
        p.drawLine(QPointF(11.5, 11.8), QPointF(8.0, 8.9))

    elif name == "chevron_left":
        p.drawLine(QPointF(10.0, 3.8), QPointF(5.8, 8.0))
        p.drawLine(QPointF(5.8, 8.0), QPointF(10.0, 12.2))

    elif name == "chevron_up":
        p.drawLine(QPointF(4.2, 10.0), QPointF(8.0, 6.0))
        p.drawLine(QPointF(8.0, 6.0), QPointF(11.8, 10.0))

    elif name == "chevron_down":
        p.drawLine(QPointF(4.2, 6.2), QPointF(8.0, 10.2))
        p.drawLine(QPointF(8.0, 10.2), QPointF(11.8, 6.2))

    elif name == "menu":
        p.drawLine(QPointF(2.8, 4.5), QPointF(13.2, 4.5))
        p.drawLine(QPointF(2.8, 8.0), QPointF(13.2, 8.0))
        p.drawLine(QPointF(2.8, 11.5), QPointF(13.2, 11.5))

    elif name == "run":
        path = QPainterPath()
        path.moveTo(4.6, 3.2)
        path.lineTo(12.8, 8.0)
        path.lineTo(4.6, 12.8)
        path.closeSubpath()
        p.setBrush(color)
        p.drawPath(path)

    elif name == "stop":
        p.setBrush(color)
        p.drawRoundedRect(QRectF(4.0, 4.0, 8.0, 8.0), 1.4, 1.4)

    elif name == "search":
        p.drawEllipse(QRectF(2.8, 2.8, 7.6, 7.6))
        p.drawLine(QPointF(9.4, 9.4), QPointF(13.2, 13.2))

    elif name == "shell":
        p.drawLine(QPointF(3.0, 4.8), QPointF(6.8, 8.0))
        p.drawLine(QPointF(6.8, 8.0), QPointF(3.0, 11.2))
        p.drawLine(QPointF(8.2, 11.4), QPointF(13.0, 11.4))

    elif name == "lint":
        p.drawLine(QPointF(3.2, 8.4), QPointF(6.5, 11.8))
        p.drawLine(QPointF(6.5, 11.8), QPointF(12.8, 4.4))

    elif name == "save":
        p.drawRoundedRect(QRectF(2.6, 2.6, 10.8, 10.8), 1.5, 1.5)
        p.drawRect(QRectF(5.2, 2.8, 5.2, 3.4))
        p.drawRect(QRectF(4.8, 8.6, 6.4, 4.6))

    elif name == "tree_folder":
        path = QPainterPath()
        path.moveTo(2.0, 3.8)
        path.lineTo(6.3, 3.8)
        path.lineTo(7.6, 5.2)
        path.lineTo(13.8, 5.2)
        path.lineTo(13.8, 12.6)
        path.lineTo(2.0, 12.6)
        path.closeSubpath()
        fill = QColor(color)
        fill.setAlpha(46)
        p.setBrush(fill)
        p.drawPath(path)

    elif name == "tree_file":
        path = QPainterPath()
        path.moveTo(3.4, 2.2)
        path.lineTo(9.4, 2.2)
        path.lineTo(12.6, 5.4)
        path.lineTo(12.6, 13.8)
        path.lineTo(3.4, 13.8)
        path.closeSubpath()
        fill = QColor(color)
        fill.setAlpha(22)
        p.setBrush(fill)
        p.drawPath(path)
        p.drawLine(QPointF(9.4, 2.4), QPointF(9.4, 5.4))
        p.drawLine(QPointF(9.4, 5.4), QPointF(12.4, 5.4))

    elif name == "tree_python":
        path = QPainterPath()
        path.moveTo(3.4, 2.2)
        path.lineTo(9.4, 2.2)
        path.lineTo(12.6, 5.4)
        path.lineTo(12.6, 13.8)
        path.lineTo(3.4, 13.8)
        path.closeSubpath()
        fill = QColor(color)
        fill.setAlpha(30)
        p.setBrush(fill)
        p.drawPath(path)
        p.drawLine(QPointF(9.4, 2.4), QPointF(9.4, 5.4))
        p.drawLine(QPointF(9.4, 5.4), QPointF(12.4, 5.4))
        # Subtle code chevrons inside the file icon
        inner_pen = QPen(color, 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(inner_pen)
        p.drawLine(QPointF(6.5, 8.0), QPointF(5.0, 9.6))
        p.drawLine(QPointF(5.0, 9.6), QPointF(6.5, 11.2))
        p.drawLine(QPointF(9.5, 8.0), QPointF(11.0, 9.6))
        p.drawLine(QPointF(11.0, 9.6), QPointF(9.5, 11.2))

    elif name == "tree_doc":
        path = QPainterPath()
        path.moveTo(3.4, 2.2)
        path.lineTo(9.4, 2.2)
        path.lineTo(12.6, 5.4)
        path.lineTo(12.6, 13.8)
        path.lineTo(3.4, 13.8)
        path.closeSubpath()
        fill = QColor(color)
        fill.setAlpha(22)
        p.setBrush(fill)
        p.drawPath(path)
        p.drawLine(QPointF(5.5, 8.2), QPointF(10.5, 8.2))
        p.drawLine(QPointF(5.5, 10.8), QPointF(9.2, 10.8))

    p.end()
    return pm


@lru_cache(maxsize=128)
def make_icon(
    name: str,
    color: str = "#cbd5e1",
    size: int = 16,
    active_color: Optional[str] = None,
    disabled_color: str = "#475569",
) -> QIcon:
    """Create a cached, HiDPI-crisp QIcon for normal, active, and disabled states."""
    icon = QIcon()
    normal_pm = _render_icon_pixmap(name, color, size=size, dpr=2)
    icon.addPixmap(normal_pm, QIcon.Mode.Normal, QIcon.State.Off)

    if active_color:
        act_pm = _render_icon_pixmap(name, active_color, size=size, dpr=2)
        icon.addPixmap(act_pm, QIcon.Mode.Active, QIcon.State.Off)
        icon.addPixmap(act_pm, QIcon.Mode.Selected, QIcon.State.Off)
        icon.addPixmap(act_pm, QIcon.Mode.Normal, QIcon.State.On)

    dis_pm = _render_icon_pixmap(name, disabled_color, size=size, dpr=2)
    icon.addPixmap(dis_pm, QIcon.Mode.Disabled, QIcon.State.Off)
    return icon
