import subprocess
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk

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

_css_provider = None

def resolve_theme_mode(mode="auto"):
    if mode in ("light", "dark"):
        return mode
    try:
        out = subprocess.check_output(
            ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
            stderr=subprocess.DEVNULL, text=True
        ).strip().lower()
        if "prefer-light" in out:
            return "light"
        if "prefer-dark" in out:
            return "dark"
    except Exception:
        pass
    settings = Gtk.Settings.get_default()
    if settings and settings.get_property("gtk-application-prefer-dark-theme"):
        return "dark"
    return "dark"

def get_palette(mode="auto"):
    return PALETTES[resolve_theme_mode(mode)]

def apply_gtk_theme(mode="auto"):
    global _css_provider
    resolved = resolve_theme_mode(mode)
    p = PALETTES[resolved]

    settings = Gtk.Settings.get_default()
    if settings:
        settings.set_property("gtk-application-prefer-dark-theme", resolved == "dark")

    css = f"""
    window, .background {{ background-color: {p['bg']}; color: {p['text']}; font-family: sans-serif; font-size: 13px; }}
    .card {{ background-color: {p['surface']}; border: 1px solid {p['border']}; border-radius: 12px; padding: 14px; }}
    .dropzone {{ background-color: {p['drop_bg']}; border: 1.5px dashed {p['drop_border']}; border-radius: 10px; padding: 8px; }}
    .nav-pill {{ background-color: {p['surface']}; border: 1px solid {p['border']}; border-radius: 8px; padding: 3px; }}
    .nav-btn {{ background: transparent; color: {p['muted']}; border: none; border-radius: 6px; padding: 5px 16px; font-weight: 600; box-shadow: none; }}
    .nav-btn:checked {{ background-color: {p['accent']}; color: #ffffff; }}
    .title {{ color: {p['text']}; font-size: 17px; font-weight: 700; }}
    .subtitle {{ color: {p['muted']}; font-size: 12px; }}
    .section-title {{ color: {p['text']}; font-size: 13px; font-weight: 700; }}
    .field-label {{ color: {p['muted']}; font-size: 11px; font-weight: 700; }}
    .muted {{ color: {p['muted']}; font-size: 12px; }}
    entry, dropdown > button {{ background-color: {p['input']}; background-image: none; color: {p['text']}; border: 1px solid {p['border']}; border-radius: 7px; padding: 6px 10px; box-shadow: none; }}
    entry:focus {{ border-color: {p['accent']}; }}
    entry placeholder, passwordentry placeholder {{ color: {p['muted']}; opacity: 0.7; }}
    button {{ background-color: {p['input']}; background-image: none; color: {p['text']}; border: 1px solid {p['border']}; border-radius: 7px; padding: 6px 14px; font-weight: 600; box-shadow: none; }}
    button:hover {{ background-color: {p['hover']}; border-color: {p['accent']}; }}
    button.primary {{ background-color: {p['accent']}; color: {p['accent_fg']}; border: none; padding: 7px 18px; font-weight: 700; }}
    button.primary:hover {{ background-color: {p['accent_hover']}; }}
    button.primary:disabled {{ background-color: {p['border']}; color: {p['muted']}; }}
    button.danger {{ background-color: transparent; color: {p['danger']}; border: 1px solid {p['border']}; }}
    button.danger:hover {{ background-color: {p['danger_bg']}; border-color: {p['danger']}; }}
    textview, textview text {{ background-color: {p['input']}; color: {p['text']}; font-family: monospace; font-size: 12px; }}
    scrolledwindow, scrolledwindow viewport {{ border: 1px solid {p['border']}; border-radius: 8px; background-color: {p['input']}; }}
    listview, list, listbox {{ background-color: {p['input']}; color: {p['text']}; }}
    list > row, listbox > row {{ background-color: {p['input']}; color: {p['text']}; padding: 6px 10px; border-bottom: 1px solid {p['border']}; }}
    list > row:hover, listbox > row:hover {{ background-color: {p['hover']}; }}
    list > row:selected, listbox > row:selected {{ background-color: {p['accent']}; color: #ffffff; }}
    progressbar > trough {{ background-color: {p['input']}; border: none; border-radius: 3px; min-height: 6px; }}
    progressbar > trough > progress {{ background-color: {p['accent']}; border-radius: 3px; min-height: 6px; }}
    """.encode("utf-8")

    display = Gdk.Display.get_default()
    if _css_provider is None:
        _css_provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(display, _css_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    _css_provider.load_from_data(css)

def append_colored_log(text_view, text, mode="auto"):
    p = get_palette(mode)
    buf = text_view.get_buffer()
    tag_table = buf.get_tag_table()
    for name, color in (("dl", p["log_dl"]), ("ok", p["log_ok"]), ("warn", p["log_warn"]), ("err", p["log_err"]), ("norm", p["text"])):
        tag = tag_table.lookup(name)
        if not tag:
            tag = buf.create_tag(name)
        tag.set_property("foreground", color)

    for line in text.splitlines(keepends=True):
        if "[DOWNLOADING]" in line:
            tag_name = "dl"
        elif any(t in line for t in ("[SKIP EXISTING]", "[HISTORY MATCH]", "[MIGRATED]")) or line.startswith(("Done!", "Report saved")):
            tag_name = "ok"
        elif any(t in line for t in ("[COMPATIBILITY WARNING]", "[SKIP]", "[WARNING]")):
            tag_name = "warn"
        elif any(t in line for t in ("[ERROR]", "[FAILED]")) or line.startswith(" - "):
            tag_name = "err"
        else:
            tag_name = "norm"
        buf.insert_with_tags_by_name(buf.get_end_iter(), line, tag_name)

    end_mark = buf.create_mark(None, buf.get_end_iter(), False)
    text_view.scroll_mark_onscreen(end_mark)
    buf.delete_mark(end_mark)
