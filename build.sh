#!/usr/bin/env bash
set -euo pipefail

APP_NAME="reshade-fetcher"
BIN_NAME="${APP_NAME}-linux-x86_64"
ZIP_NAME="${APP_NAME}.pyz"
ENTRY_POINT="main.py"
VENV_DIR=".venv"
MANIFEST_FILE=".build-manifest"

clean_temp_artifacts() {
    rm -rf "$VENV_DIR" build "${APP_NAME}.spec" "dist/${APP_NAME}-dir" "dist/payload.tar.xz"
    find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
    find . -type f -name "*.py[co]" -delete 2>/dev/null || true
}

clean_build_artifacts() {
    echo "==> Cleaning build artifacts & Python caches..."
    clean_temp_artifacts
    rm -rf dist
}

clean_hard() {
    if [[ ! -f "$MANIFEST_FILE" ]]; then
        echo "[ERROR] Missing $MANIFEST_FILE — aborting --clean-hard."
        exit 1
    fi

    clean_build_artifacts
    mapfile -t ALLOWED < <(grep -vE '^\s*(#|$)' "$MANIFEST_FILE" | sed 's:/*$::')

    is_allowed() {
        local target="${1#./}"
        for keep in "${ALLOWED[@]}"; do
            [[ "$target" == "$keep" || "$target" == "$keep/"* || "$keep" == "$target/"* ]] && return 0
        done
        return 1
    }

    UNTRACKED_ITEMS=()
    while IFS= read -r -d '' item; do
        rel="${item#./}"
        [[ "$rel" == "." ]] && continue
        is_allowed "$rel" || UNTRACKED_ITEMS+=("$rel")
    done < <(find . -mindepth 1 -maxdepth 3 -print0 | sort -z)

    if [[ ${#UNTRACKED_ITEMS[@]} -eq 0 ]]; then
        echo "==> Repository is already clean!"
        return
    fi

    echo "==> Non-manifest items to remove:"
    printf '  - %s\n' "${UNTRACKED_ITEMS[@]}"

    if [[ "${1:-}" != "--yes" ]]; then
        read -r -p "Proceed with --clean-hard? [y/N]: " confirm
        [[ "${confirm,,}" == "y" ]] || { echo "Aborted."; exit 0; }
    fi

    for item in "${UNTRACKED_ITEMS[@]}"; do
        rm -rf "./$item"
    done
    find . -mindepth 1 -type d -empty -delete 2>/dev/null || true
    echo "==> Hard clean complete."
}

build_zipapp() {
    clean_temp_artifacts
    rm -f "dist/${ZIP_NAME}" "dist/${ZIP_NAME}.sha256"

    echo "==> [1/2] Validating Python syntax & GTK4 bindings..."
    python3 -v -m py_compile "$ENTRY_POINT" reshade_fetcher/*.py 2>&1 | grep -E "compiling|wrote" || true
    python3 -c "import gi; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk"

    echo "==> [2/2] Packing ~35 KB Python zipapp (dist/${ZIP_NAME})..."
    mkdir -p build/zipapp_stage dist
    cp -v "$ENTRY_POINT" build/zipapp_stage/__main__.py
    cp -rv reshade_fetcher build/zipapp_stage/
    find build/zipapp_stage -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true

    python3 -m zipapp build/zipapp_stage \
        -o "dist/${ZIP_NAME}" \
        -p "/usr/bin/env python3" \
        -c

    rm -rf build
    chmod +x "dist/${ZIP_NAME}"
    (cd dist && sha256sum "$ZIP_NAME" > "${ZIP_NAME}.sha256")
    echo "==> Zipapp complete: dist/${ZIP_NAME} ($(du -h "dist/${ZIP_NAME}" | cut -f1))"
}

build_app() {
    START_TIME=$(date +%s)
    clean_temp_artifacts
    rm -f "dist/${BIN_NAME}" "dist/${BIN_NAME}.sha256"
    mkdir -p dist

    echo "==> [1/6] Validating Python syntax & GTK4 bindings..."
    python3 -v -m py_compile "$ENTRY_POINT" reshade_fetcher/*.py 2>&1 | grep -E "compiling|wrote" || true
    python3 -c "import gi; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk"

    echo "==> [2/6] Setting up isolated build environment ($VENV_DIR)..."
    python3 -m venv --system-site-packages "$VENV_DIR"
    "$VENV_DIR/bin/pip" install --upgrade pip
    "$VENV_DIR/bin/pip" install pyinstaller

    echo "==> [3/6] Generating allowlist-filtered GTK4 spec..."
    cat > "${APP_NAME}.spec" << 'EOF'
# -*- mode: python ; coding: utf-8 -*-

EXCLUDED_MODULES = [
    'PySide6', 'PyQt6', 'PyQt5', 'wx', 'tkinter',
    'unittest', 'pydoc', 'doctest', 'xmlrpc', 'ftplib', 'imaplib',
    'poplib', 'smtplib', 'telnetlib', 'cgi', 'cgitb', 'turtle', 'sqlite3',
    'http.server', 'multiprocessing', 'curses', 'pdb', 'profile', 'pstats',
]

ALLOWED_TYPELIBS = (
    'Gtk-4.0.typelib', 'Gdk-4.0.typelib', 'Gio-2.0.typelib', 'GLib-2.0.typelib',
    'GObject-2.0.typelib', 'Pango-1.0.typelib', 'GdkPixbuf-2.0.typelib',
    'Graphene-1.0.typelib', 'Gsk-4.0.typelib', 'HarfBuzz-0.0.typelib', 'cairo-1.0.typelib',
)

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('reshade_fetcher/icon.svg', 'reshade_fetcher')],
    hiddenimports=['gi', 'gi.repository.Gtk', 'gi.repository.Gdk', 'gi.repository.Gio', 'gi.repository.GLib'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDED_MODULES,
    noarchive=False,
)

a.binaries = [
    b for b in a.binaries
    if 'lib-dynload' in b[1].replace('\\', '/')
    or b[0].split('/')[-1].startswith(('libpython3', '_gi', 'libgirepository'))
]

a.datas = [
    d for d in a.datas
    if not d[0].replace('\\', '/').startswith(('share/', 'lib/girepository-1.0/'))
    or d[0].endswith(ALLOWED_TYPELIBS)
]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='reshade-fetcher',
    debug=False,
    bootloader_ignore_signals=False,
    strip=True,
    upx=False,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=True,
    upx=False,
    name='reshade-fetcher-dir',
)
EOF

    echo "==> [4/6] Building filtered onedir bundle..."
    "$VENV_DIR/bin/pyinstaller" --clean --log-level=INFO "${APP_NAME}.spec"

    echo "==> [5/6] Stripping debug symbols..."
    SO_COUNT=$(find "dist/${APP_NAME}-dir" -type f -name "*.so*" | wc -l)
    echo "    -> Stripping $SO_COUNT kept libraries..."
    find "dist/${APP_NAME}-dir" -type f -name "*.so*" -exec strip --strip-unneeded {} + 2>/dev/null || true
    UNCOMPRESSED_SIZE=$(du -sh "dist/${APP_NAME}-dir" | cut -f1)
    echo "    -> Uncompressed runtime size: $UNCOMPRESSED_SIZE"

    echo "==> [6/6] Compressing runtime with XZ (-9e -T0)..."
    PAYLOAD_TAR="dist/payload.tar.xz"
    tar -C "dist/${APP_NAME}-dir" -cvf - . | xz -9e -v -T0 > "$PAYLOAD_TAR"
    HASH=$(sha256sum "$PAYLOAD_TAR" | cut -c1-16)
    echo "    -> Payload SHA256 prefix: $HASH"

    cat > "dist/${BIN_NAME}" << EOF
#!/usr/bin/env bash
set -e
CACHE_DIR="\${XDG_CACHE_HOME:-\$HOME/.cache}/reshade-fetcher-runtime/${HASH}"
BIN="\${CACHE_DIR}/${APP_NAME}"
if [[ ! -x "\$BIN" ]]; then
    rm -rf "\${XDG_CACHE_HOME:-\$HOME/.cache}/reshade-fetcher-runtime"
    mkdir -p "\$CACHE_DIR"
    ARCHIVE_LINE=\$(awk '/^__ARCHIVE_BELOW__/ {print NR + 1; exit 0;}' "\$0")
    tail -n+"\$ARCHIVE_LINE" "\$0" | tar -xJf - -C "\$CACHE_DIR"
    chmod +x "\$BIN"
fi
export SELF_EXECUTABLE="\$(readlink -f "\$0")"
exec "\$BIN" "\$@"
__ARCHIVE_BELOW__
EOF

    cat "$PAYLOAD_TAR" >> "dist/${BIN_NAME}"
    clean_temp_artifacts

    chmod +x "dist/${BIN_NAME}"
    (cd dist && sha256sum "$BIN_NAME" > "${BIN_NAME}.sha256")

    ELAPSED=$(( $(date +%s) - START_TIME ))
    FINAL_SIZE=$(du -h "dist/${BIN_NAME}" | cut -f1)
    echo "==> Build complete in ${ELAPSED}s: dist/${BIN_NAME} (${FINAL_SIZE})"
    echo "    -> Checksum saved to: dist/${BIN_NAME}.sha256"
}

case "${1:-}" in
    --clean)
        clean_build_artifacts
        echo "==> Clean complete."
        ;;
    --clean-hard)
        clean_hard "${2:-}"
        ;;
    --zipapp)
        build_zipapp
        [[ "${2:-}" == "--install" ]] && "./dist/${ZIP_NAME}" --install
        ;;
    --release)
        build_app
        build_zipapp
        echo "==> All 4 release assets ready in dist/:"
        ls -lh dist/
        ;;
    --install)
        build_app
        echo "==> Installing to ~/.local/bin and Application Menu..."
        "./dist/${BIN_NAME}" --install
        ;;
    --help|-h)
        echo "Usage: ./build.sh [OPTION]"
        echo "  (no args)             Build ~5 MB standalone executable (dist/${BIN_NAME})"
        echo "  --install             Build standalone executable and install to ~/.local/bin"
        echo "  --zipapp [--install]  Build ~35 KB Python zipapp (dist/${ZIP_NAME})"
        echo "  --release             Build BOTH ${BIN_NAME} and ${ZIP_NAME} + .sha256 files"
        echo "  --clean               Remove dist/, build/, .venv/, *.spec, and __pycache__"
        echo "  --clean-hard [--yes]  Remove everything not listed in .build-manifest"
        ;;
    "")
        build_app
        ;;
    *)
        echo "[ERROR] Unknown option: $1 (use --help)"
        exit 1
        ;;
esac
