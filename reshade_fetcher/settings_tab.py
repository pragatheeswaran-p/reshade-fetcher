import os
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk
from .config import CACHE_FILE, DEFAULT_REPOS, load_settings, save_settings
from .installer import DESKTOP_FILE, INSTALLED_BIN, install_app, is_app_installed, uninstall_app

class SettingsTab(Gtk.Box):
    def __init__(self, on_status, on_repos_changed, on_theme_changed):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.on_status = on_status
        self.on_repos_changed = on_repos_changed
        self.on_theme_changed = on_theme_changed
        settings = load_settings()

        # Appearance & Desktop Integration Card
        top_card = Gtk.Box(spacing=10)
        top_card.add_css_class("card")
        lbl_app = Gtk.Label(label="Appearance:")
        lbl_app.add_css_class("section-title")

        theme_pill = Gtk.Box(spacing=4)
        theme_pill.add_css_class("nav-pill")
        cur_theme = settings.get("theme", "auto")
        first_btn = None

        for tid, label in (("auto", "Auto"), ("light", "Light"), ("dark", "Dark")):
            btn = Gtk.ToggleButton(label=label, active=(cur_theme == tid))
            btn.add_css_class("nav-btn")
            if first_btn is None:
                first_btn = btn
            else:
                btn.set_group(first_btn)
            btn.connect("toggled", self._on_theme_toggled, tid, label)
            theme_pill.append(btn)

        spacer = Gtk.Box(hexpand=True)
        self.btn_install = Gtk.Button(label="Install to Menu")
        self.btn_install.connect("clicked", self._install)
        self.btn_uninstall = Gtk.Button(label="Uninstall")
        self.btn_uninstall.add_css_class("danger")
        self.btn_uninstall.connect("clicked", self._uninstall)

        top_card.append(lbl_app)
        top_card.append(theme_pill)
        top_card.append(spacer)
        top_card.append(self.btn_install)
        top_card.append(self.btn_uninstall)
        self.append(top_card)

        # GitHub Token Card
        tok_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        tok_card.add_css_class("card")

        tok_hdr = Gtk.Box(spacing=8)
        lbl_tok = Gtk.Label(label="GitHub Personal Access Token", xalign=0, hexpand=True)
        lbl_tok.add_css_class("section-title")
        self.tok_badge = Gtk.Label(xalign=1)
        tok_hdr.append(lbl_tok)
        tok_hdr.append(self.tok_badge)
        tok_card.append(tok_hdr)

        row_tok = Gtk.Box(spacing=8)
        self.token_entry = Gtk.PasswordEntry(show_peek_icon=True, hexpand=True)
        self.token_entry.set_text(settings.get("github_token", ""))
        self.token_entry.set_property("placeholder-text", "github_pat_... (optional, raises limit from 60 to 5,000 req/hr)")
        btn_save = Gtk.Button(label="Save Token")
        btn_save.add_css_class("primary")
        btn_save.connect("clicked", self._save_token)
        self.btn_clear_tok = Gtk.Button(label="Clear")
        self.btn_clear_tok.add_css_class("danger")
        self.btn_clear_tok.connect("clicked", self._clear_token)

        row_tok.append(self.token_entry)
        row_tok.append(btn_save)
        row_tok.append(self.btn_clear_tok)
        tok_card.append(row_tok)
        self.append(tok_card)
        self._refresh_token_badge()

        # Repositories Card
        repo_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, vexpand=True)
        repo_card.add_css_class("card")
        lbl_rep = Gtk.Label(label="Shader Repositories (Owner/Repo @ Branch)", xalign=0)
        lbl_rep.add_css_class("section-title")
        repo_card.append(lbl_rep)

        scroll = Gtk.ScrolledWindow(vexpand=True)
        self.repo_list = Gtk.ListBox()
        for owner, repo, branch in settings.get("repos", []):
            self._append_repo_row(f"{owner}/{repo}@{branch}")
        scroll.set_child(self.repo_list)
        repo_card.append(scroll)

        add_row = Gtk.Box(spacing=8)
        self.repo_input = Gtk.Entry(placeholder_text="owner/repo@branch (e.g. martymcmodding/iMMERSE@main)", hexpand=True)
        btn_add = Gtk.Button(label="Add Repo")
        btn_add.connect("clicked", self._add_repo)
        btn_rem = Gtk.Button(label="Remove Selected")
        btn_rem.add_css_class("danger")
        btn_rem.connect("clicked", self._remove_repo)
        btn_rst = Gtk.Button(label="Reset Defaults")
        btn_rst.connect("clicked", self._reset_repos)
        add_row.append(self.repo_input)
        add_row.append(btn_add)
        add_row.append(btn_rem)
        add_row.append(btn_rst)
        repo_card.append(add_row)
        self.append(repo_card)

    def _refresh_token_badge(self):
        has_tok = bool(load_settings().get("github_token", "").strip())
        self.btn_clear_tok.set_visible(has_tok)
        if has_tok:
            self.tok_badge.set_markup('<span foreground="#34d399" weight="bold">● Saved (5,000 req/hr)</span>')
        else:
            self.tok_badge.set_markup('<span alpha="70%">○ Not set (60 req/hr)</span>')

    def sync_install_buttons(self):
        installed = is_app_installed()
        self.btn_install.set_label("Reinstall / Update" if installed else "Install to Menu")
        self.btn_uninstall.set_visible(installed)

    def _append_repo_row(self, text):
        row = Gtk.ListBoxRow()
        row.repo_text = text
        row.set_child(Gtk.Label(label=text, xalign=0))
        self.repo_list.append(row)

    def _iter_rows(self):
        rows = []
        child = self.repo_list.get_first_child()
        while child:
            rows.append(child)
            child = child.get_next_sibling()
        return rows

    def _on_theme_toggled(self, btn, mode, label):
        if btn.get_active():
            save_settings(theme=mode)
            self.on_theme_changed(mode)
            self.on_status(f"Appearance set to {label}.")

    def _save_token(self, *_):
        tok = self.token_entry.get_text().strip()
        save_settings(token=tok)
        self._refresh_token_badge()
        self.on_status("GitHub token saved (5,000 req/hr)." if tok else "Saved token cleared.")

    def _clear_token(self, *_):
        self.token_entry.set_text("")
        save_settings(token="")
        self._refresh_token_badge()
        self.on_status("Saved GitHub token cleared.")

    def _persist_repos(self):
        repos = []
        for row in self._iter_rows():
            repo_part, branch = row.repo_text.split("@", 1)
            owner, repo = repo_part.split("/", 1)
            repos.append([owner, repo, branch])
        save_settings(repos=repos)
        if os.path.exists(CACHE_FILE):
            os.remove(CACHE_FILE)
        self.on_repos_changed()

    def _add_repo(self, *_):
        raw = self.repo_input.get_text().strip()
        if "@" not in raw or "/" not in raw.split("@", 1)[0]:
            return
        if any(r.repo_text.lower() == raw.lower() for r in self._iter_rows()):
            return
        self._append_repo_row(raw)
        self.repo_input.set_text("")
        self._persist_repos()
        self.on_status(f"Added repository: {raw}")

    def _remove_repo(self, *_):
        row = self.repo_list.get_selected_row()
        if row:
            txt = row.repo_text
            self.repo_list.remove(row)
            self._persist_repos()
            self.on_status(f"Removed repository: {txt}")

    def _reset_repos(self, *_):
        for row in self._iter_rows():
            self.repo_list.remove(row)
        for owner, repo, branch in DEFAULT_REPOS:
            self._append_repo_row(f"{owner}/{repo}@{branch}")
        self._persist_repos()
        self.on_status("Repository list reset to defaults.")

    def _install(self, *_):
        install_app()
        self.sync_install_buttons()
        self.on_status(f"Installed to {INSTALLED_BIN} & menu entry {DESKTOP_FILE}")

    def _uninstall(self, *_):
        uninstall_app()
        self.sync_install_buttons()
        self.token_entry.set_text("")
        self._refresh_token_badge()
        self.on_repos_changed()
        self.on_status("Uninstalled cleanly.")
