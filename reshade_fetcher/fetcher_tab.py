import io
import os
import subprocess
import sys
import time
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QProgressBar, QPushButton, QTextEdit, QVBoxLayout, QWidget
)
from .config import CACHE_FILE, CACHE_TTL_SECONDS, load_settings
from .downloader import download_preset_assets
from .installer import get_clean_env
from .parser import parse_preset_ini
from .theme import append_colored_log

class SignalStream(io.TextIOBase):
    def __init__(self, signal):
        super().__init__()
        self.signal = signal

    def write(self, text):
        if text:
            self.signal.emit(text)
        return len(text)

class DownloadWorker(QThread):
    log_signal = Signal(str)
    finished_signal = Signal(str)

    def __init__(self, preset_path, output_dir, force_refresh, update_shaders):
        super().__init__()
        self.preset_path = preset_path
        self.output_dir = output_dir
        self.force_refresh = force_refresh
        self.update_shaders = update_shaders

    def run(self):
        old_out, old_err = sys.stdout, sys.stderr
        stream = SignalStream(self.log_signal)
        sys.stdout = stream
        sys.stderr = stream
        try:
            download_preset_assets(self.preset_path, self.output_dir, self.force_refresh, "", self.update_shaders)
            self.finished_signal.emit("Completed — shaders, textures & report log are ready.")
        except SystemExit as e:
            self.finished_signal.emit(f"Stopped (exit code {e.code}).")
        except Exception as e:
            self.log_signal.emit(f"\n[ERROR] {e}\n")
            self.finished_signal.emit("Failed with errors.")
        finally:
            sys.stdout = old_out
            sys.stderr = old_err

class FetcherTab(QWidget):
    status_changed = Signal(str)

    def __init__(self):
        super().__init__()
        self.worker = None
        self.setAcceptDrops(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # Card 1: Preset & Destination
        card1 = QFrame(objectName="Card")
        c1 = QVBoxLayout(card1)
        c1.setContentsMargins(16, 14, 16, 14)
        c1.setSpacing(10)

        drop_banner = QFrame(objectName="DropZone")
        db_lay = QHBoxLayout(drop_banner)
        db_lay.setContentsMargins(12, 8, 12, 8)
        db_lbl = QLabel("Drag & drop a ReShade .ini file anywhere here, or browse below", objectName="Muted")
        db_lbl.setAlignment(Qt.AlignCenter)
        db_lay.addWidget(db_lbl)
        c1.addWidget(drop_banner)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(1, 1)

        grid.addWidget(QLabel("PRESET INI", objectName="FieldLabel"), 0, 0)
        self.preset_edit = QLineEdit()
        self.preset_edit.setPlaceholderText("/path/to/ReShadePreset.ini")
        btn_ini = QPushButton("Select INI...")
        btn_ini.clicked.connect(self._browse_preset)
        grid.addWidget(self.preset_edit, 0, 1)
        grid.addWidget(btn_ini, 0, 2)

        grid.addWidget(QLabel("OUTPUT DIR", objectName="FieldLabel"), 1, 0)
        self.output_edit = QLineEdit(os.path.join(os.getcwd(), "reshade-shaders"))
        btn_out = QPushButton("Browse...")
        btn_out.clicked.connect(self._browse_output)
        grid.addWidget(self.output_edit, 1, 1)
        grid.addWidget(btn_out, 1, 2)
        c1.addLayout(grid)

        self.summary_lbl = QLabel("No preset loaded yet.", objectName="Muted")
        c1.addWidget(self.summary_lbl)

        opts_row = QHBoxLayout()
        self.cache_lbl = QLabel(self._cache_status(), objectName="Muted")
        self.chk_update = QCheckBox("Update Existing Shaders")
        self.chk_refresh = QCheckBox("Force Refresh Index")
        opts_row.addWidget(self.cache_lbl)
        opts_row.addStretch()
        opts_row.addWidget(self.chk_update)
        opts_row.addWidget(self.chk_refresh)
        c1.addLayout(opts_row)
        layout.addWidget(card1)

        # Card 2: Activity Log
        card2 = QFrame(objectName="Card")
        c2 = QVBoxLayout(card2)
        c2.setContentsMargins(16, 14, 16, 14)
        c2.setSpacing(8)
        hdr = QHBoxLayout()
        hdr.addWidget(QLabel("Resolution & Download Log", objectName="SectionTitle"))
        hdr.addStretch()
        btn_clear = QPushButton("Clear")
        btn_clear.clicked.connect(lambda: self.log_box.clear())
        hdr.addWidget(btn_clear)
        c2.addLayout(hdr)

        self.log_box = QTextEdit(readOnly=True)
        self.log_box.setAcceptDrops(False)
        c2.addWidget(self.log_box)
        layout.addWidget(card2, stretch=1)

        # Bottom Action Row
        act = QHBoxLayout()
        act.setSpacing(8)
        self.progress = QProgressBar(textVisible=False)
        self.progress.setRange(0, 1)
        btn_log = QPushButton("Open Report Log")
        btn_log.clicked.connect(self._open_log)
        btn_open = QPushButton("Open Output Folder")
        btn_open.clicked.connect(self._open_folder)
        self.btn_start = QPushButton("Download Shaders", objectName="Primary")
        self.btn_start.clicked.connect(self._start)
        act.addWidget(self.progress, stretch=1)
        act.addWidget(btn_log)
        act.addWidget(btn_open)
        act.addWidget(self.btn_start)
        layout.addLayout(act)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile() and url.toLocalFile().lower().endswith(".ini"):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            if url.isLocalFile():
                path = url.toLocalFile()
                if path.lower().endswith(".ini") and os.path.isfile(path):
                    self._load_preset_path(path)
                    event.acceptProposedAction()
                    return

    def _load_preset_path(self, path):
        self.preset_edit.setText(path)
        out_dir = os.path.join(os.path.dirname(os.path.abspath(path)), "reshade-shaders")
        self.output_edit.setText(out_dir)
        self.status_changed.emit(f"Loaded preset: {os.path.basename(path)}")
        try:
            needed, _ = parse_preset_ini(path)
            if needed:
                preview = ", ".join(needed[:6]) + (f" (+{len(needed) - 6} more)" if len(needed) > 6 else "")
                self.summary_lbl.setText(f"Detected {len(needed)} required asset(s): {preview}")
            else:
                self.summary_lbl.setText("Warning: No active shaders found in the 'Techniques' line of this INI.")
        except Exception:
            self.summary_lbl.setText("Preset selected.")

    def _cache_status(self):
        count = len(load_settings().get("repos", []))
        if os.path.exists(CACHE_FILE):
            age = time.time() - os.path.getmtime(CACHE_FILE)
            if age < CACHE_TTL_SECONDS:
                return f"Index: Cached ({count} repos, ~{max(1, int((CACHE_TTL_SECONDS - age) / 3600))}h left)"
        return f"Index: Ready to build ({count} repos configured)"

    def refresh_cache_label(self):
        self.cache_lbl.setText(self._cache_status())

    def _browse_preset(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select ReShade Preset INI", "", "ReShade Preset (*.ini);;All Files (*)")
        if path:
            self._load_preset_path(path)

    def _browse_output(self):
        path = QFileDialog.getExistingDirectory(self, "Select Output Folder")
        if path:
            self.output_edit.setText(path)

    def _open_log(self):
        preset = self.preset_edit.text().strip()
        if not preset:
            QMessageBox.information(self, "No Preset", "Select a preset .ini file first.")
            return
        stem = os.path.splitext(os.path.basename(preset))[0]
        log_path = os.path.join(os.path.dirname(os.path.abspath(preset)), f"{stem}_fetcher.log")
        if not os.path.isfile(log_path):
            QMessageBox.information(self, "Log Not Found", f"Click 'Download Shaders' first to generate:\n{log_path}")
            return
        try:
            subprocess.Popen(["xdg-open", log_path], env=get_clean_env())
        except Exception:
            with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
                QMessageBox.information(self, f"{stem}_fetcher.log", f.read())

    def _open_folder(self):
        out_dir = self.output_edit.text().strip()
        if not os.path.isdir(out_dir):
            QMessageBox.information(self, "Folder Not Found", f"Output folder does not exist yet:\n{out_dir}")
            return
        subprocess.Popen(["xdg-open", out_dir], env=get_clean_env())

    def _start(self):
        if self.worker and self.worker.isRunning():
            return
        preset = self.preset_edit.text().strip()
        out_dir = self.output_edit.text().strip()
        if not preset or not os.path.isfile(preset):
            QMessageBox.critical(self, "Missing Preset", "Please select a valid ReShade .ini preset file.")
            return
        if not out_dir:
            QMessageBox.critical(self, "Missing Output Folder", "Please choose an output destination folder.")
            return

        self.btn_start.setEnabled(False)
        self.progress.setRange(0, 0)
        self.status_changed.emit("Resolving dependencies and checking local shaders...")
        mode = load_settings().get("theme", "auto")
        append_colored_log(self.log_box, f"=== Processing: {os.path.basename(preset)} ===\n", mode)

        self.worker = DownloadWorker(preset, out_dir, self.chk_refresh.isChecked(), self.chk_update.isChecked())
        self.worker.log_signal.connect(lambda t: append_colored_log(self.log_box, t, load_settings().get("theme", "auto")))
        self.worker.finished_signal.connect(self._done)
        self.worker.start()

    def _done(self, msg):
        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        self.btn_start.setEnabled(True)
        self.chk_refresh.setChecked(False)
        self.refresh_cache_label()
        self.status_changed.emit(msg)
