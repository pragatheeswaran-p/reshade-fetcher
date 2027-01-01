import os
import shutil
import subprocess
import sys
import zipimport
from .config import CACHE_FILE, CONFIG_DIR

LOCAL_BIN_DIR = os.path.join(os.path.expanduser("~"), ".local", "bin")
INSTALLED_BIN = os.path.join(LOCAL_BIN_DIR, "reshade-fetcher")
DESKTOP_DIR = os.path.join(os.path.expanduser("~"), ".local", "share", "applications")
DESKTOP_FILE = os.path.join(DESKTOP_DIR, "io.github.reshade_fetcher.desktop")
OLD_DESKTOP_FILE = os.path.join(DESKTOP_DIR, "reshade-fetcher.desktop")
ICON_DIR = os.path.join(os.path.expanduser("~"), ".local", "share", "icons", "hicolor", "scalable", "apps")
INSTALLED_ICON = os.path.join(ICON_DIR, "reshade-fetcher.svg")
RUNTIME_CACHE_DIR = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.join(os.path.expanduser("~"), ".cache")), "reshade-fetcher-runtime")
_SESSION_FILES = []

def get_bundled_icon_path():
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, "reshade_fetcher", "icon.svg")

    pkg_dir = os.path.dirname(os.path.abspath(__file__))
    direct_path = os.path.join(pkg_dir, "icon.svg")
    if os.path.isfile(direct_path):
        return direct_path

    archive_path = os.path.dirname(pkg_dir)
    if os.path.isfile(archive_path):
        try:
            os.makedirs(RUNTIME_CACHE_DIR, exist_ok=True)
            cached_icon = os.path.join(RUNTIME_CACHE_DIR, "icon.svg")
            data = zipimport.zipimporter(archive_path).get_data("reshade_fetcher/icon.svg")
            with open(cached_icon, "wb") as f:
                f.write(data)
            return cached_icon
        except Exception:
            pass

    return direct_path

def get_clean_env():
    env = os.environ.copy()
    env.pop("LD_LIBRARY_PATH", None)
    return env

def is_app_installed():
    return os.path.isfile(INSTALLED_BIN) and os.path.isfile(DESKTOP_FILE)

def register_session_wayland_icon():
    """Registers a temporary NoDisplay .desktop + icon so Wayland taskbars show the icon without --install."""
    if is_app_installed():
        return
    os.makedirs(DESKTOP_DIR, exist_ok=True)
    os.makedirs(ICON_DIR, exist_ok=True)

    bundled_icon = get_bundled_icon_path()
    if os.path.isfile(bundled_icon) and not os.path.isfile(INSTALLED_ICON):
        shutil.copy2(bundled_icon, INSTALLED_ICON)
        _SESSION_FILES.append(INSTALLED_ICON)

    if not os.path.isfile(DESKTOP_FILE):
        with open(DESKTOP_FILE, "w", encoding="utf-8") as f:
            f.write("\n".join([
                "[Desktop Entry]",
                "Type=Application",
                "Name=Reshade Fetcher",
                "Icon=reshade-fetcher",
                "NoDisplay=true",
                "StartupWMClass=io.github.reshade_fetcher",
            ]) + "\n")
        _SESSION_FILES.append(DESKTOP_FILE)

def cleanup_session_wayland_icon():
    if is_app_installed():
        _SESSION_FILES.clear()
        return
    while _SESSION_FILES:
        path = _SESSION_FILES.pop()
        if os.path.isfile(path):
            try:
                os.remove(path)
            except OSError:
                pass

def install_app():
    _SESSION_FILES.clear()
    os.makedirs(LOCAL_BIN_DIR, exist_ok=True)
    os.makedirs(DESKTOP_DIR, exist_ok=True)
    os.makedirs(ICON_DIR, exist_ok=True)

    if os.path.isfile(OLD_DESKTOP_FILE):
        os.remove(OLD_DESKTOP_FILE)

    current_exe = os.environ.get("SELF_EXECUTABLE") or os.path.abspath(
        sys.executable if getattr(sys, "frozen", False) else sys.argv[0]
    )
    if current_exe != INSTALLED_BIN:
        shutil.copy2(current_exe, INSTALLED_BIN)
    os.chmod(INSTALLED_BIN, 0o755)

    bundled_icon = get_bundled_icon_path()
    if os.path.isfile(bundled_icon):
        shutil.copy2(bundled_icon, INSTALLED_ICON)
        os.chmod(INSTALLED_ICON, 0o644)

    desktop_content = "\n".join([
        "[Desktop Entry]",
        "Type=Application",
        "Name=Reshade Fetcher",
        "Comment=Download only the ReShade shaders and textures needed by a preset INI",
        f"Exec={INSTALLED_BIN}",
        "Icon=reshade-fetcher",
        "Terminal=false",
        "Categories=Utility;Game;",
        "StartupWMClass=io.github.reshade_fetcher",
    ]) + "\n"

    with open(DESKTOP_FILE, "w", encoding="utf-8") as f:
        f.write(desktop_content)
    os.chmod(DESKTOP_FILE, 0o644)

    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", DESKTOP_DIR], env=get_clean_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if shutil.which("gtk-update-icon-cache"):
        hicolor_dir = os.path.join(os.path.expanduser("~"), ".local", "share", "icons", "hicolor")
        subprocess.run(["gtk-update-icon-cache", "-f", "-t", hicolor_dir], env=get_clean_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def uninstall_app():
    _SESSION_FILES.clear()
    for path in (INSTALLED_BIN, DESKTOP_FILE, OLD_DESKTOP_FILE, INSTALLED_ICON, CACHE_FILE):
        if os.path.isfile(path):
            os.remove(path)
    for folder in (CONFIG_DIR, RUNTIME_CACHE_DIR):
        if os.path.isdir(folder):
            shutil.rmtree(folder, ignore_errors=True)
    if shutil.which("update-desktop-database") and os.path.isdir(DESKTOP_DIR):
        subprocess.run(["update-desktop-database", DESKTOP_DIR], env=get_clean_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
