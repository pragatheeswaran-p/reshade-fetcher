import os
import sys
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel,
    QMainWindow, QPushButton, QStackedWidget, QVBoxLayout, QWidget
)
from .config import load_settings
from .fetcher_tab import FetcherTab
from .installer import get_bundled_icon_path
from .settings_tab import SettingsTab
from .splash import create_splash_screen, finish_splash
from .theme import apply_app_theme

class ReShadeWindow(QMainWindow):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.setWindowTitle("Reshade Fetcher")
        self.resize(840, 640)
        self.setMinimumSize(720, 540)

        icon_path = get_bundled_icon_path()
        if os.path.isfile(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(20, 16, 20, 14)
        root.setSpacing(14)

        # Top Header Bar: Icon + Title on left, Pill Navigation on right
        header = QHBoxLayout()
        header.setSpacing(12)

        if os.path.isfile(icon_path):
            logo_lbl = QLabel()
            logo_lbl.setPixmap(QPixmap(icon_path).scaled(38, 38, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            header.addWidget(logo_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        title_col.addWidget(QLabel("Reshade Fetcher", objectName="Title"))
        title_col.addWidget(QLabel("Smart preset dependency resolver for Linux", objectName="SubTitle"))
        header.addLayout(title_col)
        header.addStretch()

        nav_pill = QFrame(objectName="NavPill")
        nav_layout = QHBoxLayout(nav_pill)
        nav_layout.setContentsMargins(4, 4, 4, 4)
        nav_layout.setSpacing(4)

        self.btn_nav_fetch = QPushButton("Fetcher", objectName="NavBtn")
        self.btn_nav_fetch.setCheckable(True)
        self.btn_nav_fetch.setChecked(True)

        self.btn_nav_settings = QPushButton("Settings", objectName="NavBtn")
        self.btn_nav_settings.setCheckable(True)

        nav_group = QButtonGroup(self)
        nav_group.setExclusive(True)
        nav_group.addButton(self.btn_nav_fetch, 0)
        nav_group.addButton(self.btn_nav_settings, 1)
        nav_group.idClicked.connect(self._switch_page)

        nav_layout.addWidget(self.btn_nav_fetch)
        nav_layout.addWidget(self.btn_nav_settings)
        header.addWidget(nav_pill)
        root.addLayout(header)

        # Main Stacked Views
        self.stack = QStackedWidget()
        self.fetcher_tab = FetcherTab()
        self.settings_tab = SettingsTab()
        self.stack.addWidget(self.fetcher_tab)
        self.stack.addWidget(self.settings_tab)
        root.addWidget(self.stack, stretch=1)

        # Clean Footer Status Line
        self.status_lbl = QLabel("Ready — select or drop a ReShade .ini preset to begin.", objectName="SubTitle")
        root.addWidget(self.status_lbl)

        self.fetcher_tab.status_changed.connect(self.status_lbl.setText)
        self.settings_tab.status_changed.connect(self.status_lbl.setText)
        self.settings_tab.repos_changed.connect(self.fetcher_tab.refresh_cache_label)
        self.settings_tab.theme_changed.connect(self.apply_theme)

        if hasattr(self.app.styleHints(), "colorSchemeChanged"):
            self.app.styleHints().colorSchemeChanged.connect(self._on_system_theme_changed)

    def _switch_page(self, idx):
        self.stack.setCurrentIndex(idx)

    def apply_theme(self, mode):
        apply_app_theme(self.app, mode)

    def _on_system_theme_changed(self):
        if load_settings().get("theme", "auto") == "auto":
            self.apply_theme("auto")

def launch_gui():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    mode = load_settings().get("theme", "auto")
    apply_app_theme(app, mode)

    splash = create_splash_screen(mode)
    splash.show()
    app.processEvents()

    win = ReShadeWindow(app)
    finish_splash(splash, win, delay_ms=650)
    sys.exit(app.exec())
