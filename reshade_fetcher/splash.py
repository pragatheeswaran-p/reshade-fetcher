import os
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk
from .installer import get_bundled_icon_path

def show_splash_and_launch(app, create_main_fn, delay_ms=550):
    splash = Gtk.Window(application=app, decorated=False, resizable=False)
    splash.set_default_size(360, 230)

    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, valign=Gtk.Align.CENTER)
    card.add_css_class("card")
    card.set_margin_top(12)
    card.set_margin_bottom(12)
    card.set_margin_start(12)
    card.set_margin_end(12)

    icon_path = get_bundled_icon_path()
    if os.path.isfile(icon_path):
        img = Gtk.Image.new_from_file(icon_path)
        img.set_pixel_size(92)
        img.set_margin_top(10)
        card.append(img)

    title = Gtk.Label(label="Reshade Fetcher")
    title.add_css_class("title")
    card.append(title)

    sub = Gtk.Label(label="Initializing shader resolver...")
    sub.add_css_class("muted")
    sub.set_margin_bottom(10)
    card.append(sub)

    splash.set_child(card)
    splash.present()

    def finish():
        win = create_main_fn(app)
        win.present()
        splash.destroy()
        return False

    GLib.timeout_add(delay_ms, finish)
