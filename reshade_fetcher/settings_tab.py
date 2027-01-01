import os
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QMessageBox, QPushButton, QVBoxLayout, QWidget
)
from .config import CACHE_FILE, DEFAULT_REPOS, load_settings, save_settings
from .installer import DESKTOP_FILE, INSTALLED_BIN, install_app, is_app_installed, uninstall_app

class SettingsTab(QWidget):
    status_changed = Signal(str)
    repos_changed = Signal()
    theme_changed = Signal(str)

    def __init__(self):
        super().__init__()
        settings = load_settings()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        top_card = QFrame(objectName="Card")
        tc_top = QHBoxLayout(top_card)
        tc_top.setContentsMargins(14, 12, 14, 12)
        tc_top.setSpacing(10)

        tc_top.addWidget(QLabel("Appearance:", objectName="CardTitle"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Auto (System)", "auto")
        self.theme_combo.addItem("Light", "light")
        self.theme_combo.addItem("Dark", "dark")
        idx = self.theme_combo.findData(settings.get("theme", "auto"))
        if idx >= 0:
            self.theme_combo.setCurrentIndex(idx)
        self.theme_combo.currentIndexChanged.connect(self._on_theme_change)
        tc_top.addWidget(self.theme_combo)

        tc_top.addStretch()
        self.btn_install = QPushButton("Install to Menu")
        self.btn_install.clicked.connect(self._install)
        self.btn_uninstall = QPushButton("Uninstall", objectName="Danger")
        self.btn_uninstall.clicked.connect(self._uninstall)
        tc_top.addWidget(self.btn_install)
        tc_top.addWidget(self.btn_uninstall)
        layout.addWidget(top_card)
        self._refresh_buttons()

        tok_card = QFrame(objectName="Card")
        tc = QVBoxLayout(tok_card)
        tc.setContentsMargins(14, 12, 14, 12)
        tc.setSpacing(8)
        tc.addWidget(QLabel("GitHub Personal Access Token", objectName="CardTitle"))

        row_tok = QHBoxLayout()
        self.token_edit = QLineEdit(settings.get("github_token", ""))
        self.token_edit.setEchoMode(QLineEdit.Password)
        self.token_edit.setPlaceholderText("github_pat_... (optional, raises limit from 60 to 5,000 req/hr)")
        chk_show = QCheckBox("Show")
        chk_show.toggled.connect(lambda on: self.token_edit.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password))
        btn_save = QPushButton("Save Token", objectName="Primary")
        btn_save.clicked.connect(self._save_token)
        row_tok.addWidget(self.token_edit)
        row_tok.addWidget(chk_show)
        row_tok.addWidget(btn_save)
        tc.addLayout(row_tok)
        layout.addWidget(tok_card)

        repo_card = QFrame(objectName="Card")
        rc = QVBoxLayout(repo_card)
        rc.setContentsMargins(14, 12, 14, 12)
        rc.setSpacing(8)
        rc.addWidget(QLabel("Shader Repositories (Owner/Repo @ Branch)", objectName="CardTitle"))

        self.repo_list = QListWidget()
        for owner, repo, branch in settings.get("repos", []):
            self.repo_list.addItem(f"{owner}/{repo}@{branch}")
        rc.addWidget(self.repo_list, stretch=1)

        add_row = QHBoxLayout()
        self.repo_input = QLineEdit()
        self.repo_input.setPlaceholderText("owner/repo@branch (e.g. martymcmodding/iMMERSE@main)")
        btn_add = QPushButton("Add Repo")
        btn_add.clicked.connect(self._add_repo)
        btn_rem = QPushButton("Remove Selected", objectName="Danger")
        btn_rem.clicked.connect(self._remove_repo)
        btn_rst = QPushButton("Reset Defaults")
        btn_rst.clicked.connect(self._reset_repos)
        add_row.addWidget(self.repo_input, stretch=1)
        add_row.addWidget(btn_add)
        add_row.addWidget(btn_rem)
        add_row.addWidget(btn_rst)
        rc.addLayout(add_row)
        layout.addWidget(repo_card, stretch=1)

    def _on_theme_change(self):
        mode = self.theme_combo.currentData()
        save_settings(theme=mode)
        self.theme_changed.emit(mode)
        self.status_changed.emit(f"Appearance set to {self.theme_combo.currentText()}.")

    def _save_token(self):
        tok = self.token_edit.text().strip()
        save_settings(token=tok)
        self.status_changed.emit("GitHub token saved." if tok else "Saved token cleared.")

    def _persist_repos(self):
        repos = []
        for i in range(self.repo_list.count()):
            repo_part, branch = self.repo_list.item(i).text().split("@", 1)
            owner, repo = repo_part.split("/", 1)
            repos.append([owner, repo, branch])
        save_settings(repos=repos)
        if os.path.exists(CACHE_FILE):
            os.remove(CACHE_FILE)
        self.repos_changed.emit()

    def _add_repo(self):
        raw = self.repo_input.text().strip()
        if "@" not in raw or "/" not in raw.split("@", 1)[0]:
            QMessageBox.warning(self, "Invalid Format", "Use format: owner/repo@branch")
            return
        for i in range(self.repo_list.count()):
            if self.repo_list.item(i).text().lower() == raw.lower():
                return
        self.repo_list.addItem(raw)
        self.repo_input.clear()
        self._persist_repos()
        self.status_changed.emit(f"Added repository: {raw}")

    def _remove_repo(self):
        row = self.repo_list.currentRow()
        if row >= 0:
            removed = self.repo_list.takeItem(row).text()
            self._persist_repos()
            self.status_changed.emit(f"Removed repository: {removed}")

    def _reset_repos(self):
        self.repo_list.clear()
        for owner, repo, branch in DEFAULT_REPOS:
            self.repo_list.addItem(f"{owner}/{repo}@{branch}")
        self._persist_repos()
        self.status_changed.emit("Repository list reset to defaults.")

    def _refresh_buttons(self):
        installed = is_app_installed()
        self.btn_install.setText("Reinstall / Update" if installed else "Install to Menu")
        self.btn_uninstall.setVisible(installed)

    def _install(self):
        try:
            install_app()
            self._refresh_buttons()
            self.status_changed.emit(f"Installed to {INSTALLED_BIN}")
            QMessageBox.information(self, "Installed", f"Installed to:\n{INSTALLED_BIN}\n\nMenu entry:\n{DESKTOP_FILE}")
        except Exception as e:
            QMessageBox.critical(self, "Install Failed", str(e))

    def _uninstall(self):
        if QMessageBox.question(self, "Confirm Uninstall", "Remove binary, menu entry, saved token, and cache?") != QMessageBox.Yes:
            return
        try:
            uninstall_app()
            self._refresh_buttons()
            self.token_edit.clear()
            self.repos_changed.emit()
            self.status_changed.emit("Uninstalled cleanly.")
        except Exception as e:
            QMessageBox.critical(self, "Uninstall Failed", str(e))
