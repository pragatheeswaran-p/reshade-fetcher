from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QApplication

PALETTES = {
    "dark": {
        "bg": "#111318", "surface": "#191c24", "input": "#222631", "hover": "#2a2f3d",
        "border": "#2d3343", "text": "#f1f5f9", "muted": "#94a3b8",
        "accent": "#3b82f6", "accent_hover": "#2563eb", "accent_fg": "#ffffff",
        "danger": "#f87171", "danger_bg": "#2c181d",
        "drop_bg": "#161d2c", "drop_border": "#2d4a7c",
        "log_dl": "#60a5fa", "log_ok": "#34d399", "log_warn": "#fbbf24", "log_err": "#f87171",
    },
    "light": {
        "bg": "#f1f5f9", "surface": "#ffffff", "input": "#f8fafc", "hover": "#e2e8f0",
        "border": "#cbd5e1", "text": "#0f172a", "muted": "#64748b",
        "accent": "#2563eb", "accent_hover": "#1d4ed8", "accent_fg": "#ffffff",
        "danger": "#dc2626", "danger_bg": "#fef2f2",
        "drop_bg": "#eff6ff", "drop_border": "#93c5fd",
        "log_dl": "#2563eb", "log_ok": "#059669", "log_warn": "#d97706", "log_err": "#dc2626",
    },
}

def resolve_theme_mode(mode="auto"):
    if mode in ("light", "dark"):
        return mode
    app = QApplication.instance()
    if app and hasattr(app.styleHints(), "colorScheme"):
        if app.styleHints().colorScheme() == Qt.ColorScheme.Light:
            return "light"
    return "dark"

def get_palette(mode="auto"):
    return PALETTES[resolve_theme_mode(mode)]

def apply_app_theme(app, mode="auto"):
    p = get_palette(mode)
    qpal = QPalette()
    qpal.setColor(QPalette.Window, QColor(p["bg"]))
    qpal.setColor(QPalette.WindowText, QColor(p["text"]))
    qpal.setColor(QPalette.Base, QColor(p["input"]))
    qpal.setColor(QPalette.AlternateBase, QColor(p["surface"]))
    qpal.setColor(QPalette.Text, QColor(p["text"]))
    qpal.setColor(QPalette.Button, QColor(p["input"]))
    qpal.setColor(QPalette.ButtonText, QColor(p["text"]))
    qpal.setColor(QPalette.Highlight, QColor(p["accent"]))
    qpal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    app.setPalette(qpal)

    app.setStyleSheet(f"""
    QMainWindow, QWidget {{ background-color: {p['bg']}; color: {p['text']}; font-family: "Inter", "Cantarell", "Noto Sans", sans-serif; font-size: 13px; }}
    QFrame#Card {{ background-color: {p['surface']}; border: 1px solid {p['border']}; border-radius: 12px; }}
    QFrame#DropZone {{ background-color: {p['drop_bg']}; border: 1.5px dashed {p['drop_border']}; border-radius: 10px; }}
    QFrame#NavPill {{ background-color: {p['surface']}; border: 1px solid {p['border']}; border-radius: 8px; }}
    QLabel {{ background: transparent; border: none; }}
    QLabel#Title {{ color: {p['text']}; font-size: 17px; font-weight: 700; }}
    QLabel#SubTitle {{ color: {p['muted']}; font-size: 12px; }}
    QLabel#SectionTitle {{ color: {p['text']}; font-size: 13px; font-weight: 700; }}
    QLabel#FieldLabel {{ color: {p['muted']}; font-size: 12px; font-weight: 600; }}
    QLabel#Muted {{ color: {p['muted']}; font-size: 12px; }}
    QPushButton#NavBtn {{ background-color: transparent; color: {p['muted']}; border: none; border-radius: 6px; padding: 6px 16px; font-weight: 600; }}
    QPushButton#NavBtn:hover {{ color: {p['text']}; }}
    QPushButton#NavBtn:checked {{ background-color: {p['accent']}; color: #ffffff; }}
    QLineEdit, QListWidget, QComboBox {{ background-color: {p['input']}; color: {p['text']}; border: 1px solid {p['border']}; border-radius: 7px; padding: 7px 10px; }}
    QLineEdit:focus, QListWidget:focus, QComboBox:focus {{ border: 1px solid {p['accent']}; }}
    QListWidget::item {{ padding: 6px 8px; border-radius: 5px; }}
    QListWidget::item:selected {{ background-color: {p['accent']}; color: #ffffff; }}
    QComboBox::drop-down {{ border: none; width: 24px; }}
    QComboBox QAbstractItemView {{ background-color: {p['surface']}; color: {p['text']}; border: 1px solid {p['border']}; selection-background-color: {p['accent']}; }}
    QCheckBox {{ color: {p['text']}; font-size: 12px; background: transparent; spacing: 8px; }}
    QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid {p['border']}; background-color: {p['input']}; }}
    QCheckBox::indicator:checked {{ background-color: {p['accent']}; border-color: {p['accent']}; }}
    QPushButton {{ background-color: {p['input']}; color: {p['text']}; border: 1px solid {p['border']}; border-radius: 7px; padding: 7px 14px; font-weight: 600; }}
    QPushButton:hover {{ background-color: {p['hover']}; border-color: {p['accent']}; }}
    QPushButton#Primary {{ background-color: {p['accent']}; color: {p['accent_fg']}; border: none; padding: 8px 20px; font-weight: 700; }}
    QPushButton#Primary:hover {{ background-color: {p['accent_hover']}; }}
    QPushButton#Primary:disabled {{ background-color: {p['border']}; color: {p['muted']}; }}
    QPushButton#Danger {{ background-color: transparent; color: {p['danger']}; border: 1px solid {p['border']}; padding: 7px 12px; }}
    QPushButton#Danger:hover {{ background-color: {p['danger_bg']}; border-color: {p['danger']}; }}
    QTextEdit {{ background-color: {p['input']}; color: {p['text']}; border: 1px solid {p['border']}; border-radius: 8px; padding: 8px; font-family: "JetBrains Mono", "Fira Code", monospace; font-size: 12px; }}
    QProgressBar {{ background-color: {p['input']}; border: none; border-radius: 3px; height: 5px; }}
    QProgressBar::chunk {{ background-color: {p['accent']}; border-radius: 3px; }}
    QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {p['border']}; border-radius: 4px; min-height: 24px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
    """)

def append_colored_log(text_edit, text, mode="auto"):
    p = get_palette(mode)
    cursor = text_edit.textCursor()
    cursor.movePosition(QTextCursor.End)
    for line in text.splitlines(keepends=True):
        fmt = QTextCharFormat()
        if "[DOWNLOADING]" in line:
            fmt.setForeground(QColor(p["log_dl"]))
        elif any(t in line for t in ("[SKIP EXISTING]", "[HISTORY MATCH]", "[MIGRATED]")) or line.startswith(("Done!", "Report saved")):
            fmt.setForeground(QColor(p["log_ok"]))
        elif any(t in line for t in ("[COMPATIBILITY WARNING]", "[SKIP]", "[WARNING]")):
            fmt.setForeground(QColor(p["log_warn"]))
        elif any(t in line for t in ("[ERROR]", "[FAILED]")) or line.startswith(" - "):
            fmt.setForeground(QColor(p["log_err"]))
        else:
            fmt.setForeground(QColor(p["text"]))
        cursor.insertText(line, fmt)
    text_edit.setTextCursor(cursor)
    text_edit.ensureCursorVisible()
