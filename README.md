> **Note:** This Python prototype has been superseded by the pure-Rust rewrite: **[pragatheeswaran-p/ShadeSync](https://github.com/pragatheeswaran-p/ShadeSync)**.

# Reshade Fetcher

**Reshade Fetcher** is a lightweight Linux desktop and CLI utility that parses a ReShade preset (`.ini`) file and automatically resolves, verifies, and downloads **only** the exact shaders (`.fx`), headers (`.fxh`), and textures (`.png`, `.dds`, `.jpg`, `.bmp`, `.tga`) required by that preset.

Instead of downloading gigabytes of full shader packs or hunting down broken preset dependencies manually, it indexes 34 mainstream ReShade repositories via the GitHub Trees API and populates a clean `reshade-shaders/` directory right next to your preset.

---

## Screenshots

<table>
  <tr>
    <td><img src="screenshots/reShade-Fetcher_00.png" alt="Screenshot 1"></td>
    <td><img src="screenshots/reShade-Fetcher_01.png" alt="Screenshot 2"></td>
  </tr>
  <tr>
    <td><img src="screenshots/reShade-Fetcher_02.png" alt="Screenshot 3"></td>
    <td><img src="screenshots/reShade-Fetcher_03.png" alt="Screenshot 4"></td>
  </tr>
</table>

---

## Features

* **Ultra-Compact Linux Builds:** Builds either a **~5 MB** self-contained XZ-compressed executable (`dist/reshade-fetcher-linux-x86_64`, with cached runtime extraction for instant startup) or a **~35 KB** native Python zipapp (`dist/reshade-fetcher.pyz`) powered by GTK4.
* **Recursive HLSL Dependency Resolution:** Strips HLSL comments (`//` and `/* */`) and analyzes `#include` directives, `#define` macros, and `source = "..."` texture/LUT references across `.fx` and `.fxh` files, resolving headers and LUTs from the exact same repository and commit as their parent shader.
* **Legacy Alias Migration:** Automatically maps renamed legacy shaders (such as `qUINT_mxao.fx` → `iMMERSE_MXAO.fx`) and writes an updated `<Preset>_migrated.ini` alongside the original preset.
* **Git Commit Time-Machine & GitHub Fallback:** Compares `.ini` slider keys against shader `uniform` variables to restore compatible historical commits, and falls back to GitHub code/commit search for deleted, renamed, or unlisted shaders.
* **Local Shader Verification:** Checks if required files already exist in the target folder and pass compatibility checks, skipping redundant downloads unless **Update Existing Shaders** (`--update`) is checked.
* **Audit Log Reports:** Saves a timestamped `<Preset>_fetcher.log` in the `.ini` directory detailing downloaded, skipped, migrated, and missing/private files (such as paid Patreon shaders or custom LUTs).
* **Linux Desktop Integration:**
  * Native Wayland & X11 drag-and-drop `.ini` file loading and automatic Wayland taskbar icon registration.
  * Live **Auto / Light / Dark** 3-button segmented theme switcher.
  * Customizable repository manager (`owner/repo@branch`) and local GitHub token storage (`~/.config/reshade-fetcher/config.json` with `0600` permissions) with live rate-limit status indicator.
  * One-click install and uninstall for `~/.local/bin`, `~/.local/share/icons`, and `~/.local/share/applications`.

---

## Installation & Quick Start

### System Requirements
* Linux (`x86_64` for the standalone binary; `x86_64` or `aarch64` for the `.pyz` zipapp)
* **GTK4** (`gtk4` on Arch/Fedora, `libgtk-4-1` on Debian/Ubuntu—pre-installed on most modern desktops)
* Standard `tar` and `xz` utilities (if using `reshade-fetcher-linux-x86_64`), or Python 3.10+ with `python-gobject` (if using `reshade-fetcher.pyz`)

### 1. Run or Install the Release Build
```bash
# Option A: Standalone Linux Executable (~5 MB)
chmod +x dist/reshade-fetcher-linux-x86_64
./dist/reshade-fetcher-linux-x86_64            # Launch GUI
./dist/reshade-fetcher-linux-x86_64 --install  # Install to ~/.local/bin & Application Menu

# Option B: Lightweight Python Zipapp (~35 KB)
chmod +x dist/reshade-fetcher.pyz
./dist/reshade-fetcher.pyz                     # Launch GUI
./dist/reshade-fetcher.pyz --install           # Install to ~/.local/bin & Application Menu
```

### 2. Fetch Shaders for a Preset
1. Open **Reshade Fetcher** from your application menu or terminal.
2. **Drag and drop** your game's ReShade `.ini` preset into the window (or click **Select INI...**). The output path automatically defaults to `<preset_folder>/reshade-shaders`.
3. Click **Download Shaders**.
4. Click **Open Report Log** to inspect resolved shaders or see if any private/paid files (e.g., RTGI) need manual placement.

### 3. Optional: Configure a GitHub Token
Unauthenticated GitHub API requests are rate-limited to **60 requests/hour**. To raise this to **5,000 requests/hour** (and enable global GitHub code fallback search):
1. Generate a **Fine-Grained Personal Access Token** on GitHub with **Public Repositories (read-only)** and **no account permissions**.
2. Open the **Settings** tab in the app, paste the token, and click **Save Token**.

---

## CLI Usage

Passing arguments runs the application headlessly in CLI mode:

```bash
# Fetch shaders into <preset_folder>/reshade-shaders
reshade-fetcher /path/to/ReShadePreset.ini

# Specify a custom output directory and overwrite existing local files
reshade-fetcher /path/to/ReShadePreset.ini -o /custom/output/dir --update

# Force refresh the 24-hour local repository index cache
reshade-fetcher /path/to/ReShadePreset.ini --refresh

# Provide and save a GitHub token via CLI
reshade-fetcher /path/to/ReShadePreset.ini -t YOUR_TOKEN --save-token

# Install or cleanly remove desktop integration (~/.local/bin, icon, .desktop entry, config & cache)
reshade-fetcher --install
reshade-fetcher --uninstall
```
## Building from Source

### Prerequisites
* Linux (`x86_64` or `aarch64`)
* Python 3.10+ with `venv` support
* System **GTK4** and **PyGObject (`gi`)** packages:
  * **Arch / Manjaro / EndeavourOS:** `sudo pacman -S gtk4 python-gobject`
  * **Ubuntu / Debian / Mint:** `sudo apt install -y python3-venv gir1.2-gtk-4.0 python3-gi`
  * **Fedora:** `sudo dnf install -y gtk4 python3-gobject`

### Build Commands
```bash
chmod +x build.sh

# Build ~5 MB standalone executable (dist/reshade-fetcher-linux-x86_64) + .sha256
./build.sh

# Build standalone executable and install to ~/.local/bin & Application Menu
./build.sh --install

# Build ~35 KB Python zipapp (dist/reshade-fetcher.pyz) + .sha256
./build.sh --zipapp --install

# Build BOTH release artifacts + .sha256 checksums into dist/
./build.sh --release

# Clean build artifacts (dist/, build/, .venv/, *.spec, __pycache__/)
./build.sh --clean

# Hard-clean all untracked files not listed in .build-manifest
./build.sh --clean-hard
```

---

## Project Structure

```text
reshade-fetcher/
├── .build-manifest               # Allowlist of essential repo files for --clean-hard
├── .gitignore                    # Git ignore rules for build outputs and local logs
├── build.sh                      # Automated PyInstaller + XZ & zipapp build script
├── LICENSE                       # MIT License
├── main.py                       # Unified CLI & GUI entrypoint
├── README.md                     # Project documentation
├── screenshots/
│   ├── reShade-Fetcher_00.png    # Startup splash screen preview
│   ├── reShade-Fetcher_01.png    # Main Fetcher tab preview
│   ├── reShade-Fetcher_02.png    # Dependency resolution log preview
│   └── reShade-Fetcher_03.png    # Settings & repository manager preview
└── reshade_fetcher/
    ├── __init__.py               # Package marker
    ├── config.py                 # Default repos, legacy aliases, cache paths & settings persistence
    ├── downloader.py             # Local file verification, downloads, INI migration & report writer
    ├── fetcher_tab.py            # Main GTK4 Fetcher view with native Gio.File drag-and-drop
    ├── github_api.py             # Stdlib urllib client, GitHub Trees API indexer & commit history lookup
    ├── gui.py                    # Main Gtk.ApplicationWindow with pill navigation & stack transitions
    ├── icon.svg                  # Custom vector SVG application icon
    ├── installer.py              # ~/.local/bin, SVG icon & .desktop entry installer/uninstaller
    ├── parser.py                 # Preset .ini parser, HLSL comment stripper & dependency analyzer
    ├── settings_tab.py           # Settings GTK4 view (theme toggle, token badge, repos, install/uninstall)
    ├── splash.py                 # Borderless theme-aware startup splash window
    └── theme.py                  # GTK4 CssProvider styling (Auto / Light / Dark)
```

---

## Credits & Indexed Shader Repositories

This tool does not host or redistribute shaders; it fetches files directly from their official upstream GitHub repositories. Full credit goes to **crosire** (creator of ReShade) and all shader authors whose repositories are indexed by default:

* **Core & Legacy:** [crosire/reshade-shaders](https://github.com) (`slim` & `legacy`), [CeeJayDK/SweetFX](https://github.com)
* **Marty McFly:** [martymcmodding/qUINT](https://github.com), [martymcmodding/iMMERSE](https://github.com), [martymcmodding/METEOR](https://github.com)
* **Post-Processing & Color Grading:**
  * [prod80/prod80-ReShade-Repository](https://github.com)
  * [FransBouma/OtisFX](https://github.com)
  * [BlueSkyDefender/AstrayFX](https://github.com) & [BlueSkyDefender/Depth3D](https://github.com)
  * [Fubaxiusz/fubax-shaders](https://github.com)
  * [luluco250/FXShaders](https://github.com)
  * [Daodan317081/reshade-shaders](https://github.com)
  * [brussell1/Shaders](https://github.com)
  * [originalnicodr/CorgiFX](https://github.com)
  * [LordKobra/CobraFX](https://github.com)
  * [LordOfLunacy/Insane-Shaders](https://github.com)
  * [AlucardDH/dh-reshade-shaders](https://github.com)
  * [vortigern11/vort_Shaders](https://github.com)
  * [mj-ehsan/NiceGuy-Shaders](https://github.com)
  * [rj200/Glamarye_Fast_Effects_for_ReShade](https://github.com)
  * [Heathen/Pirate-Shaders](https://github.com)
  * [IAmTreyM/SHADERDECK](https://github.com)
  * [Zenteon/ZN_FX](https://github.com) & [Zenteon/QuarkFX](https://github.com)
  * [papadanku/CShade](https://github.com)
  * [smolbbsoop/smolbbsoopshaders](https://github.com)
  * [AlexTuduran/FGFX](https://github.com)
  * [BarbatosAWLS/Reshade-Shaders](https://github.com)
* **HDR, Retro & Community Packs:**
  * [EndlesslyFlowering/ReShade_HDR_shaders](https://github.com)
  * [Filoppi/PumboAutoHDR](https://github.com)
  * [Matsilagi/RSRetroArch](https://github.com)
  * [akgunter/crt-royale-reshade](https://github.com)
  * [Mortalitas/GShade-Shaders](https://github.com)

---

## License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

## Disclaimer

> **AI-Generated Code Notice:** This project—including its Python backend, GTK4 (`PyGObject`) user interface, build script, vector SVG icon, and documentation—was created with the assistance of Artificial Intelligence. While tested for functionality and safety, users should review the source code before running it in critical environments. This is an independent community tool and is not affiliated with, endorsed by, or maintained by **crosire** or the official ReShade project.
