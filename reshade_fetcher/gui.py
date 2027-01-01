import os
import shutil
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk
from .config import load_settings
from .fetcher_tab import FetcherTab
from .installer import (
    RUNTIME_CACHE_DIR, cleanup_session_wayland_icon,
    get_bundled_icon_path, register_session_wayland_icon
)
from .settings_tab import SettingsTab
from .splash import show_splash_and_launch
from .theme import apply_gtk_theme

def _register_runtime_icon():
    icon_path = get_bundled_icon_path()
    if not os.path.isfile(icon_path):
        return
    theme_root = os.path.join(RUNTIME_CACHE_DIR, "icon-theme")
    apps_dir = os.path.join(theme_root, "hicolor", "scalable", "apps")
    os.makedirs(apps_dir, exist_ok=True)
    target_svg = os.path.join(apps_dir, "reshade-fetcher.svg")
    if not os.path.isfile(target_svg):
        shutil.copy2(icon_path, target_svg)

    display = Gdk.Display.get_default()
    if display:
        icon_theme = Gtk.IconTheme.get_for_display(display)
        icon_theme.add_search_path(theme_root)
    Gtk.Window.set_default_icon_name("reshade-fetcher")

class ReshadeWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Reshade Fetcher")
        self.set_default_size(840, 640)
        self.set_size_request(720, 540)
        self.set_icon_name("reshade-fetcher")

        icon_path = get_bundled_icon_path()
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        root.set_margin_top(16)
        root.set_margin_bottom(14)
        root.set_margin_start(20)
        root.set_margin_end(20)

        # Header Bar with Icon, Title & Pill Navigation
        header = Gtk.Box(spacing=12)
        if os.path.isfile(icon_path):
            img = Gtk.Image.new_from_file(icon_path)
            img.set_pixel_size(38)
            header.append(img)

        tbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1, hexpand=True)
        t1 = Gtk.Label(label="Reshade Fetcher", xalign=0)
        t1.add_css_class("title")
        t2 = Gtk.Label(label="Smart preset dependency resolver for Linux", xalign=0)
        t2.add_css_class("subtitle")
        tbox.append(t1)
        tbox.append(t2)
        header.append(tbox)

        pill = Gtk.Box(spacing=4)
        pill.add_css_class("nav-pill")
        self.btn_fetch = Gtk.ToggleButton(label="Fetcher", active=True)
        self.btn_fetch.add_css_class("nav-btn")
        self.btn_settings = Gtk.ToggleButton(label="Settings")
        self.btn_settings.add_css_class("nav-btn")
        self.btn_settings.set_group(self.btn_fetch)
        pill.append(self.btn_fetch)
        pill.append(self.btn_settings)
        header.append(pill)
        root.append(header)

        # Stack & Footer Status
        self.status_lbl = Gtk.Label(label="Ready — select or drop a ReShade .ini preset to begin.", xalign=0)
        self.status_lbl.add_css_class("subtitle")

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=140, vexpand=True)
        self.fetcher_tab = FetcherTab(self.status_lbl.set_text)
        self.settings_tab = SettingsTab(self.status_lbl.set_text, self.fetcher_tab.refresh_cache_label, apply_gtk_theme)
        self.stack.add_named(self.fetcher_tab, "fetcher")
        self.stack.add_named(self.settings_tab, "settings")
        root.append(self.stack)
        root.append(self.status_lbl)

        self.btn_fetch.connect("toggled", lambda w: self.stack.set_visible_child_name("fetcher") if w.get_active() else None)
        self.btn_settings.connect("toggled", lambda w: (self.stack.set_visible_child_name("settings"), self.settings_tab.sync_install_buttons()) if w.get_active() else None)

        self.set_child(root)
        self.settings_tab.sync_install_buttons()

def launch_gui():
    app = Gtk.Application(application_id="io.github.reshade_fetcher")

    def on_activate(gtk_app):
        register_session_wayland_icon()
        _register_runtime_icon()
        apply_gtk_theme(load_settings().get("theme", "auto"))
        show_splash_and_launch(gtk_app, ReshadeWindow, delay_ms=550)

    app.connect("activate", on_activate)
    app.connect("shutdown", lambda *_: cleanup_session_wayland_icon())
    app.run(None)
