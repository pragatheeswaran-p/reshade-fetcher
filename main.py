#!/usr/bin/env python3
import argparse
import os
import sys

if os.environ.get("LANG", "").startswith("en_IN") and "UTF-8" not in os.environ.get("LANG", "").upper():
    os.environ["LANG"] = "en_US.UTF-8"

from reshade_fetcher.config import load_settings, save_settings
from reshade_fetcher.downloader import download_preset_assets
from reshade_fetcher.gui import launch_gui
from reshade_fetcher.installer import DESKTOP_FILE, INSTALLED_BIN, install_app, uninstall_app

def main():
    if len(sys.argv) > 1:
        parser = argparse.ArgumentParser(description="Download required ReShade shaders and textures from a preset INI.")
        parser.add_argument("preset", nargs="?", help="Path to the ReShade preset .ini file")
        parser.add_argument("-o", "--output", default=None, help="Output directory (default: <preset_folder>/reshade-shaders)")
        parser.add_argument("-t", "--token", default="", help="GitHub Personal Access Token (overrides saved token)")
        parser.add_argument("--save-token", action="store_true", help="Save the provided --token locally for future runs")
        parser.add_argument("--refresh", action="store_true", help="Force refresh the local repository cache")
        parser.add_argument("--update", action="store_true", help="Overwrite and update existing local shaders")
        parser.add_argument("--install", action="store_true", help="Install executable to ~/.local/bin and add desktop menu entry")
        parser.add_argument("--uninstall", action="store_true", help="Remove installed binary, menu entry, cache, and config")
        args = parser.parse_args()

        if args.install:
            install_app()
            print(f"Installed to {INSTALLED_BIN} and created menu shortcut {DESKTOP_FILE}")
            return
        if args.uninstall:
            uninstall_app()
            print("Uninstalled ReShade Shader Fetcher and cleared config/cache.")
            return
        if not args.preset:
            parser.print_help()
            sys.exit(1)

        tok = args.token.strip() or load_settings().get("github_token", "")
        if args.save_token and args.token.strip():
            save_settings(token=args.token.strip())
            print("Saved GitHub token to ~/.config/reshade-fetcher/config.json")

        out_dir = args.output or os.path.join(os.path.dirname(os.path.abspath(args.preset)), "reshade-shaders")
        download_preset_assets(args.preset, out_dir, force_refresh=args.refresh, token=tok, update_shaders=args.update)
        return

    launch_gui()

if __name__ == "__main__":
    main()
