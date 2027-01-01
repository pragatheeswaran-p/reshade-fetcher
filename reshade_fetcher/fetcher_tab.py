import io
import os
import subprocess
import sys
import threading
import time
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk
from .config import CACHE_FILE, CACHE_TTL_SECONDS, load_settings
from .downloader import download_preset_assets
from .installer import get_clean_env
from .parser import parse_preset_ini
from .theme import append_colored_log

class UIStream(io.TextIOBase):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def write(self, text):
        if text:
            GLib.idle_add(self.callback, text)
        return len(text)

class FetcherTab(Gtk.Box):
    def __init__(self, on_status):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.on_status = on_status
        self.is_running = False
        self._pulse_id = None

        # Native GTK4 File DropTarget (Wayland + X11)
        drop_ctrl = Gtk.DropTarget.new(Gio.File, Gdk.DragAction.COPY)
        drop_ctrl.connect("drop", self._on_drop)
        self.add_controller(drop_ctrl)

        # Card 1: Preset & Destination
        card1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card1.add_css_class("card")

        drop_box = Gtk.Box()
        drop_box.add_css_class("dropzone")
        drop_lbl = Gtk.Label(label="Drag & drop a ReShade .ini file anywhere here, or browse below", hexpand=True)
        drop_lbl.add_css_class("muted")
        drop_box.append(drop_lbl)
        card1.append(drop_box)

        grid = Gtk.Grid(column_spacing=10, row_spacing=8)
        lbl_ini = Gtk.Label(label="PRESET INI", xalign=0)
        lbl_ini.add_css_class("field-label")
        self.preset_entry = Gtk.Entry(placeholder_text="/path/to/ReShadePreset.ini", hexpand=True)
        btn_ini = Gtk.Button(label="Select INI...")
        btn_ini.connect("clicked", self._browse_preset)
        grid.attach(lbl_ini, 0, 0, 1, 1)
        grid.attach(self.preset_entry, 1, 0, 1, 1)
        grid.attach(btn_ini, 2, 0, 1, 1)

        lbl_out = Gtk.Label(label="OUTPUT DIR", xalign=0)
        lbl_out.add_css_class("field-label")
        self.output_entry = Gtk.Entry(text=os.path.join(os.getcwd(), "reshade-shaders"), hexpand=True)
        btn_out = Gtk.Button(label="Browse...")
        btn_out.connect("clicked", self._browse_output)
        grid.attach(lbl_out, 0, 1, 1, 1)
        grid.attach(self.output_entry, 1, 1, 1, 1)
        grid.attach(btn_out, 2, 1, 1, 1)
        card1.append(grid)

        self.summary_lbl = Gtk.Label(label="No preset loaded yet.", xalign=0)
        self.summary_lbl.add_css_class("muted")
        card1.append(self.summary_lbl)

        opts = Gtk.Box(spacing=12)
        self.cache_lbl = Gtk.Label(label=self._cache_status(), xalign=0, hexpand=True)
        self.cache_lbl.add_css_class("muted")
        self.chk_update = Gtk.CheckButton(label="Update Existing Shaders")
        self.chk_refresh = Gtk.CheckButton(label="Force Refresh Index")
        opts.append(self.cache_lbl)
        opts.append(self.chk_update)
        opts.append(self.chk_refresh)
        card1.append(opts)
        self.append(card1)

        # Card 2: Resolution Log
        card2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, vexpand=True)
        card2.add_css_class("card")

        hdr = Gtk.Box()
        hdr_lbl = Gtk.Label(label="Resolution & Download Log", xalign=0, hexpand=True)
        hdr_lbl.add_css_class("section-title")
        btn_clear = Gtk.Button(label="Clear")
        btn_clear.connect("clicked", lambda *_: self.log_view.get_buffer().set_text(""))
        hdr.append(hdr_lbl)
        hdr.append(btn_clear)
        card2.append(hdr)

        scroll = Gtk.ScrolledWindow(vexpand=True)
        self.log_view = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        self.log_view.set_left_margin(8)
        self.log_view.set_right_margin(8)
        self.log_view.set_top_margin(6)
        self.log_view.set_bottom_margin(6)
        scroll.set_child(self.log_view)
        card2.append(scroll)
        self.append(card2)

        # Bottom Action Row
        act = Gtk.Box(spacing=8)
        self.progress = Gtk.ProgressBar(hexpand=True, valign=Gtk.Align.CENTER)
        btn_log = Gtk.Button(label="Open Report Log")
        btn_log.connect("clicked", self._open_log)
        btn_open = Gtk.Button(label="Open Output Folder")
        btn_open.connect("clicked", self._open_folder)
        self.btn_start = Gtk.Button(label="Download Shaders")
        self.btn_start.add_css_class("primary")
        self.btn_start.connect("clicked", self._start)

        act.append(self.progress)
        act.append(btn_log)
        act.append(btn_open)
        act.append(self.btn_start)
        self.append(act)

    def _on_drop(self, _ctrl, value, _x, _y):
        if isinstance(value, Gio.File):
            path = value.get_path()
            if path and path.lower().endswith(".ini") and os.path.isfile(path):
                self._load_preset_path(path)
                return True
        return False

    def _load_preset_path(self, path):
        self.preset_entry.set_text(path)
        self.output_entry.set_text(os.path.join(os.path.dirname(os.path.abspath(path)), "reshade-shaders"))
        self.on_status(f"Loaded preset: {os.path.basename(path)}")
        try:
            needed, _ = parse_preset_ini(path)
            if needed:
                preview = ", ".join(needed[:6]) + (f" (+{len(needed) - 6} more)" if len(needed) > 6 else "")
                self.summary_lbl.set_text(f"Detected {len(needed)} required asset(s): {preview}")
            else:
                self.summary_lbl.set_text("Warning: No active shaders found in the 'Techniques' line of this INI.")
        except Exception:
            self.summary_lbl.set_text("Preset selected.")

    def _cache_status(self):
        count = len(load_settings().get("repos", []))
        if os.path.exists(CACHE_FILE):
            age = time.time() - os.path.getmtime(CACHE_FILE)
            if age < CACHE_TTL_SECONDS:
                return f"Index: Cached ({count} repos, ~{max(1, int((CACHE_TTL_SECONDS - age) / 3600))}h left)"
        return f"Index: Ready to build ({count} repos configured)"

    def refresh_cache_label(self):
        self.cache_lbl.set_text(self._cache_status())

    def _browse_preset(self, *_):
        dlg = Gtk.FileDialog(title="Select ReShade Preset INI")
        flt = Gtk.FileFilter()
        flt.set_name("ReShade Preset (*.ini)")
        flt.add_pattern("*.ini")
        flt.add_pattern("*.INI")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(flt)
        dlg.set_filters(filters)

        def on_done(source, res):
            try:
                f = source.open_finish(res)
                if f and f.get_path():
                    self._load_preset_path(f.get_path())
            except Exception:
                pass

        dlg.open(self.get_root(), None, on_done)

    def _browse_output(self, *_):
        dlg = Gtk.FileDialog(title="Select Output Folder")

        def on_done(source, res):
            try:
                folder = source.select_folder_finish(res)
                if folder and folder.get_path():
                    self.output_entry.set_text(folder.get_path())
            except Exception:
                pass

        dlg.select_folder(self.get_root(), None, on_done)

    def _alert(self, title, body):
        dlg = Gtk.AlertDialog(message=title, detail=body)
        dlg.show(self.get_root())

    def _open_log(self, *_):
        preset = self.preset_entry.get_text().strip()
        if not preset:
            self._alert("No Preset", "Select a preset .ini file first.")
            return
        stem = os.path.splitext(os.path.basename(preset))[0]
        log_path = os.path.join(os.path.dirname(os.path.abspath(preset)), f"{stem}_fetcher.log")
        if not os.path.isfile(log_path):
            self._alert("Log Not Found", f"Click 'Download Shaders' first to generate:\n{log_path}")
            return
        subprocess.Popen(["xdg-open", log_path], env=get_clean_env())

    def _open_folder(self, *_):
        out_dir = self.output_entry.get_text().strip()
        if not os.path.isdir(out_dir):
            self._alert("Folder Not Found", f"Output folder does not exist yet:\n{out_dir}")
            return
        subprocess.Popen(["xdg-open", out_dir], env=get_clean_env())

    def _start(self, *_):
        if self.is_running:
            return
        preset = self.preset_entry.get_text().strip()
        out_dir = self.output_entry.get_text().strip()
        if not preset or not os.path.isfile(preset):
            self._alert("Missing Preset", "Please select a valid ReShade .ini preset file.")
            return
        if not out_dir:
            self._alert("Missing Output Folder", "Please choose an output destination folder.")
            return

        self.is_running = True
        self.btn_start.set_sensitive(False)
        self._pulse_id = GLib.timeout_add(80, lambda: (self.progress.pulse(), True)[1])
        self.on_status("Resolving dependencies and checking local shaders...")
        append_colored_log(self.log_view, f"=== Processing: {os.path.basename(preset)} ===\n", load_settings().get("theme", "auto"))

        refresh = self.chk_refresh.get_active()
        update = self.chk_update.get_active()

        def worker():
            old_out, old_err = sys.stdout, sys.stderr
            stream = UIStream(lambda t: append_colored_log(self.log_view, t, load_settings().get("theme", "auto")))
            sys.stdout = stream
            sys.stderr = stream
            msg = "Completed — shaders, textures & report log are ready."
            try:
                download_preset_assets(preset, out_dir, refresh, "", update)
            except SystemExit as e:
                msg = f"Stopped (exit code {e.code})."
            except Exception as e:
                stream.write(f"\n[ERROR] {e}\n")
                msg = "Failed with errors."
            finally:
                sys.stdout, sys.stderr = old_out, old_err
                GLib.idle_add(self._done, msg)

        threading.Thread(target=worker, daemon=True).start()

    def _done(self, msg):
        if self._pulse_id:
            GLib.source_remove(self._pulse_id)
            self._pulse_id = None
        self.progress.set_fraction(1.0)
        self.btn_start.set_sensitive(True)
        self.chk_refresh.set_active(False)
        self.is_running = False
        self.refresh_cache_label()
        self.on_status(msg)
