import os
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QSplashScreen
from .installer import get_bundled_icon_path
from .theme import get_palette

def create_splash_screen(mode="auto"):
    p = get_palette(mode)
    width, height = 380, 250

    pixmap = QPixmap(width, height)
    pixmap.fill(Qt.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)

    # Rounded Background Card
    painter.setBrush(QColor(p["surface"]))
    painter.setPen(QColor(p["border"]))
    painter.drawRoundedRect(1, 1, width - 2, height - 2, 16, 16)

    # Center SVG Icon
    icon_path = get_bundled_icon_path()
    if os.path.isfile(icon_path):
        renderer = QSvgRenderer(icon_path)
        icon_size = 96
        icon_x = (width - icon_size) // 2
        renderer.render(painter, QRectF(icon_x, 34, icon_size, icon_size))

    # App Title
    painter.setPen(QColor(p["text"]))
    painter.setFont(QFont("Sans", 14, QFont.Bold))
    painter.drawText(0, 145, width, 28, Qt.AlignCenter, "Reshade Fetcher")

    # Subtitle / Loading Text
    painter.setPen(QColor(p["muted"]))
    painter.setFont(QFont("Sans", 10))
    painter.drawText(0, 175, width, 22, Qt.AlignCenter, "Initializing shader resolver...")
    painter.end()

    splash = QSplashScreen(pixmap, Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
    splash.setAttribute(Qt.WA_TranslucentBackground)
    return splash

def finish_splash(splash, main_window, delay_ms=650):
    QTimer.singleShot(delay_ms, lambda: (splash.finish(main_window), main_window.show()))
