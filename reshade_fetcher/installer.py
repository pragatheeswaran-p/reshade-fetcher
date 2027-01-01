import os
import shutil
import subprocess
import sys
from .config import CACHE_FILE, CONFIG_DIR

LOCAL_BIN_DIR = os.path.join(os.path.expanduser("~"), ".local", "bin")
INSTALLED_BIN = os.path.join(LOCAL_BIN_DIR, "reshade-fetcher")
DESKTOP_DIR = os.path.join(os.path.expanduser("~"), ".local", "share", "applications")
DESKTOP_FILE = os.path.join(DESKTOP_DIR, "reshade-fetcher.desktop")
ICON_DIR = os.path.join(os.path.expanduser("~"), ".local", "share", "icons", "hicolor", "scalable", "apps")
INSTALLED_ICON = os.path.join(ICON_DIR, "reshade-fetcher.svg")
RUNTIME_CACHE_DIR = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.join(os.path.expanduser("~"), ".cache")), "reshade-fetcher-runtime")

def get_bundled_icon_path():
    base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base_dir, "reshade_fetcher", "icon.svg")

def get_clean_env():
    env = os.environ.copy()
    env.pop("LD_LIBRARY_PATH", None)
    return env

def is_app_installed():
    return os.path.isfile(INSTALLED_BIN) and os.path.isfile(DESKTOP_FILE)

def install_app():
    os.makedirs(LOCAL_BIN_DIR, exist_ok=True)
    os.makedirs(DESKTOP_DIR, exist_ok=True)
    os.makedirs(ICON_DIR, exist_ok=True)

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

    icon_value = INSTALLED_ICON if os.path.isfile(INSTALLED_ICON) else "applications-graphics"

    desktop_content = "\n".join([
        "[Desktop Entry]",
        "Type=Application",
        "Name=Reshade Fetcher",
        "Comment=Download only the ReShade shaders and textures needed by a preset INI",
        f"Exec={INSTALLED_BIN}",
        f"Icon={icon_value}",
        "Terminal=false",
        "Categories=Utility;Game;",
        "StartupWMClass=reshade-fetcher",
    ]) + "\n"

    with open(DESKTOP_FILE, "w", encoding="utf-8") as f:
        f.write(desktop_content)
    os.chmod(DESKTOP_FILE, 0o644)

    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", DESKTOP_DIR], env=get_clean_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def uninstall_app():
    for path in (INSTALLED_BIN, DESKTOP_FILE, INSTALLED_ICON, CACHE_FILE):
        if os.path.isfile(path):
            os.remove(path)
    for folder in (CONFIG_DIR, RUNTIME_CACHE_DIR):
        if os.path.isdir(folder):
            shutil.rmtree(folder, ignore_errors=True)
    if shutil.which("update-desktop-database") and os.path.isdir(DESKTOP_DIR):
        subprocess.run(["update-desktop-database", DESKTOP_DIR], env=get_clean_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
